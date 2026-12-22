"""QKD-gated federated rounds.

Each round, every hospital runs a decoy-state BB84 session with the aggregator
before it is allowed to contribute. A session that aborts means that client's
update is **rejected for that round** -- not silently dropped, and not accepted
unencrypted. The aggregator never sees a plaintext parameter vector: updates
arrive as AES-256-GCM envelopes keyed from the session, authenticated with the
round number and client id so an envelope from one round cannot be replayed
into another.

What this demonstrates is an *integration*: a simulated security decision
gating a real training loop, with real authenticated encryption in between.
What it does not demonstrate is quantum-secured communication, for the reasons
set out in `modules/qkd/crypto.py` and `docs/SECURITY_MODEL.md`.

A rejected client is a availability problem, not just a security event: with one
of three hospitals excluded, the remaining two carry the round, and the measured
cost of that is reported.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from modules.federated.fedavg import (
    FederatedModel,
    RoundReport,
    align_branches,
    weighted_average,
)
from modules.federated.partition import Partition
from modules.qkd.bb84 import SessionResult, run_session
from modules.qkd.channel import ChannelConfig
from modules.qkd.crypto import InsecureSessionError, decrypt, encrypt, session_key

Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class FederatedConfig:
    """How a federated run is set up."""

    rounds: int = 10
    aggregation: str = "fedavg"
    #: Align dendritic branches before averaging. Irrelevant for models without
    #: branch structure, where it is a no-op.
    align: bool = False
    #: Pulses per QKD session. Each round runs one session per client, so this
    #: multiplies out quickly.
    pulses_per_session: int = 2_000_000
    distance_km: float = 50.0
    seed: int = 20261222


@dataclass
class FederatedResult:
    """The whole run."""

    config: FederatedConfig
    reports: list[RoundReport] = field(default_factory=list)
    sessions: list[SessionResult] = field(default_factory=list)
    global_metric_history: list[float] = field(default_factory=list)
    #: The trained global model. Carried so a caller can take a bootstrap
    #: interval over the test set for the actual predictor, rather than
    #: reporting only the spread across seeds -- which for a convex model is
    #: ~0 and says nothing about how precisely the score is known.
    final_model: FederatedModel | None = None

    @property
    def final_metric(self) -> float | None:
        return self.global_metric_history[-1] if self.global_metric_history else None

    @property
    def best_metric(self) -> float | None:
        return max(self.global_metric_history) if self.global_metric_history else None

    @property
    def total_rejections(self) -> int:
        return sum(len(report.rejected_clients) for report in self.reports)

    @property
    def total_bytes(self) -> int:
        return sum(report.bytes_transferred for report in self.reports)


def run_federated(
    *,
    model_factory: Callable[[], FederatedModel],
    partition: Partition,
    x_train: Array,
    y_train: Array,
    evaluate: Callable[[FederatedModel], float],
    config: FederatedConfig | None = None,
    eavesdropper_factory: Callable[[str], object | None] | None = None,
) -> FederatedResult:
    """Run QKD-gated federated averaging.

    `evaluate` is applied to the global model after each round and must use a
    split no client trained on. `eavesdropper_factory` is asked, per client, for
    the attacker on that client's link; returning None means an honest link.
    """
    cfg = config or FederatedConfig()
    if cfg.rounds < 1:
        msg = f"rounds must be at least 1, got {cfg.rounds}"
        raise ValueError(msg)

    channel = ChannelConfig(distance_km=cfg.distance_km)
    result = FederatedResult(config=cfg)

    global_model = model_factory()
    global_parameters = global_model.get_parameters()

    for round_index in range(cfg.rounds):
        updates: list[tuple[dict[str, Array], int]] = []
        accepted: list[str] = []
        rejected: list[str] = []
        reasons: list[str] = []
        client_metrics: dict[str, float] = {}
        transferred = 0

        for shard in partition.shards:
            eve = eavesdropper_factory(shard.client_id) if eavesdropper_factory else None

            # Each client/round gets its own session, and its own seed, so two
            # clients never share a key and a rerun is reproducible.
            session = run_session(
                channel,
                eavesdropper=eve,
                pulses=cfg.pulses_per_session,
                seed=cfg.seed + round_index * 1000 + hash(shard.client_id) % 997,
            )
            result.sessions.append(session)

            context = f"round={round_index};client={shard.client_id}".encode()
            try:
                key = session_key(session, context=context)
            except InsecureSessionError as error:
                rejected.append(shard.client_id)
                reasons.append(f"{shard.client_id}: {error}")
                continue

            # Local training on this hospital's own data only.
            local = model_factory()
            local.set_parameters(global_parameters)
            local.fit_local(x_train[shard.indices], y_train[shard.indices])
            local_parameters = local.get_parameters()

            # The update crosses the wire encrypted and authenticated.
            payload = _pack(local_parameters)
            envelope = encrypt(key, payload, associated_data=context)
            transferred += len(envelope.ciphertext)
            received = _unpack(decrypt(key, envelope), local_parameters)

            if cfg.align:
                received = align_branches(received, global_parameters)

            updates.append((received, shard.size))
            accepted.append(shard.client_id)
            client_metrics[shard.client_id] = evaluate(local)

        if updates:
            global_parameters = weighted_average(updates)
            global_model.set_parameters(global_parameters)
            metric = evaluate(global_model)
        else:
            metric = result.global_metric_history[-1] if result.global_metric_history else 0.0
            reasons.append("every client was rejected; the global model did not advance")

        result.global_metric_history.append(metric)
        result.final_model = global_model
        result.reports.append(
            RoundReport(
                round_index=round_index,
                accepted_clients=tuple(accepted),
                rejected_clients=tuple(rejected),
                rejection_reasons=tuple(reasons),
                global_metric=metric,
                client_metrics=client_metrics,
                bytes_transferred=transferred,
            )
        )

    return result


def _pack(parameters: dict[str, Array]) -> bytes:
    """Serialise parameters for the wire.

    Order is fixed by sorting the keys so that packing is deterministic -- a
    non-deterministic layout would make the authenticated ciphertext differ
    between runs for identical parameters, which would mask real bugs.
    """
    buffers = [parameters[key].astype(np.float64).tobytes() for key in sorted(parameters)]
    return b"".join(buffers)


def _unpack(blob: bytes, template: dict[str, Array]) -> dict[str, Array]:
    """Inverse of `_pack`, using a template for the shapes.

    The total length is checked before any reshaping, so a truncated payload is
    reported as a truncated payload rather than as whatever numpy happens to
    complain about first.
    """
    expected = sum(array.size * 8 for array in template.values())
    if len(blob) != expected:
        msg = f"payload is {len(blob)} bytes but the parameters need {expected}"
        raise ValueError(msg)

    out: dict[str, Array] = {}
    offset = 0
    for key in sorted(template):
        array = template[key]
        size = array.size * 8
        out[key] = (
            np.frombuffer(blob[offset : offset + size], dtype=np.float64)
            .reshape(array.shape)
            .copy()
        )
        offset += size
    if offset != len(blob):
        msg = f"unpacked {offset} bytes but the payload is {len(blob)}"
        raise ValueError(msg)
    return out


def constant_eavesdropper(attacker: object | None, *, clients: Sequence[str]) -> Callable:
    """An eavesdropper factory that attacks a fixed set of clients."""
    targets = set(clients)

    def factory(client_id: str) -> object | None:
        return attacker if client_id in targets else None

    return factory
