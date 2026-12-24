"""Real adapters for Module 2: QKD sessions and federated aggregation.

These are genuine implementations — a decoy-state BB84 session is simulated and
its GLLP rate computed from sampled counts, and a real AES-256-GCM key is
derived and used. What they are **not** is quantum-secure communication: there
is no quantum channel, and the key bytes come from the OS CSPRNG. Every response
carries that distinction, and `docs/SECURITY_MODEL.md` states it in full.
"""

from __future__ import annotations

import json
import logging
import zlib
from pathlib import Path

from app.adapters.protocols import AggregationResult, QKDSessionResult, RoundRecord
from app.errors import AdapterUnavailableError

log = logging.getLogger(__name__)

#: Link length the API simulates when a caller does not specify one.
DEFAULT_DISTANCE_KM = 50.0
#: Pulses per session. Large enough that the decoy bounds are stable, small
#: enough that a request returns promptly: measured at about 40 ms.
DEFAULT_PULSES = 2_000_000


class SimulatedQKD:
    """Runs one decoy-state BB84 session per call.

    `eve=True` switches on a photon-number-splitting attacker rather than
    intercept-resend, deliberately: intercept-resend is the easy case that QBER
    monitoring already catches, and PNS is the one the blueprint's stated abort
    rule would miss entirely (ADR-0006). The default attack is therefore the
    one that actually tests the security logic.
    """

    #: Attack names this adapter accepts, mapped to their models.
    ATTACKS = ("intercept_resend", "pns", "beam_splitter")

    def __init__(self, *, seed: int = 20261222) -> None:
        self._seed = seed

    def _seed_for(self, distance_km: float, attack: str | None) -> int:
        """A seed that depends only on the request, and on nothing else.

        `zlib.crc32`, not `hash()`. Python salts string hashing per process
        unless PYTHONHASHSEED is set, so `hash(str(attack))` produced a
        different seed every time the API restarted -- which made the
        reproducibility this method exists to provide, and which the route
        docstring promises, false across restarts.

        It also made `test_a_distant_link_fails_below_the_qber_threshold` fail
        roughly one run in five: at 200 km the GLLP rate sits just below zero,
        so a different draw occasionally produced a positive rate and no abort.
        That looked like flakiness in the physics and was flakiness in the seed.
        """
        salt = zlib.crc32((attack or "none").encode("utf-8"))
        return (self._seed + int(distance_km * 100) + salt % 9973) % (2**32)

    def exchange(
        self, *, distance_km: float, pulses: int, attack: str | None
    ) -> QKDSessionResult:
        from modules.qkd.bb84 import AbortReason, run_session
        from modules.qkd.channel import ChannelConfig
        from modules.qkd.eve import (
            BeamSplitter,
            InterceptResend,
            NoEavesdropper,
            PhotonNumberSplitting,
        )

        if attack is not None and attack not in self.ATTACKS:
            msg = f"unknown attack {attack!r}; expected one of {self.ATTACKS} or None"
            raise AdapterUnavailableError(msg)

        attackers = {
            None: NoEavesdropper(),
            "intercept_resend": InterceptResend(),
            "pns": PhotonNumberSplitting(),
            "beam_splitter": BeamSplitter(),
        }

        config = ChannelConfig(distance_km=distance_km)
        # Seeded from the parameters, so identical requests replay identically:
        # the telemetry panel re-reads a session when a user reopens a run.
        result = run_session(
            config,
            eavesdropper=attackers[attack],
            pulses=pulses,
            seed=self._seed_for(distance_km, attack),
        )

        if result.missed_by_qber_rule:
            log.info(
                "insecure session at %.0f km with QBER %.4f, below the 11%% "
                "threshold: caught by the decoy bound, not by QBER",
                distance_km,
                result.qber_signal,
            )

        return QKDSessionResult(
            distance_km=distance_km,
            qber=result.qber_signal,
            y1_lower=result.estimate.y1_lower,
            e1_upper=result.estimate.e1_upper,
            key_rate=result.key_rate_per_pulse,
            pns_flagged=AbortReason.VACUOUS_DECOY_BOUND in result.abort_reasons,
            aborted=not result.secure,
            abort_reason=(
                None
                if result.secure
                else ", ".join(reason.value for reason in result.abort_reasons)
            ),
            pulses=pulses,
        )


class FedAvgStrategy:
    """Federated averaging over the project's own models.

    Flower is not used. It pins `cryptography<51.0.0`, `fastapi<0.139.0` and
    `protobuf<7.0.0`, all of which this project exceeds, so installing it would
    downgrade the very cryptography library Module 2 depends on (ADR-0019). The
    `StrategyProtocol` boundary is unchanged, so a Flower transport can be
    substituted later in an isolated environment.
    """

    RESULTS_NAME = "m4_federated.json"

    def __init__(self, results_dir: Path) -> None:
        self._results_dir = results_dir

    @property
    def results_path(self) -> Path:
        return self._results_dir / self.RESULTS_NAME

    def _rounds(self, *, eve: bool) -> list[dict]:
        """Every recorded round of one condition, in order.

        Shared by `aggregate` and `progression` so the two can never disagree
        about which run or which condition they are reading.
        """
        if not self.results_path.exists():
            msg = (
                f"no recorded federated run at {self.results_path}. Run "
                f"experiments/m4_federated.py to produce it."
            )
            raise AdapterUnavailableError(msg)

        payload = json.loads(self.results_path.read_text(encoding="utf-8"))
        condition = "attacked" if eve else "honest"
        runs = payload.get("runs", {})
        if condition not in runs:
            msg = f"the recorded run has no {condition!r} condition; it holds {sorted(runs)}"
            raise AdapterUnavailableError(msg)

        rounds = runs[condition].get("rounds", [])
        if not rounds:
            msg = f"the recorded {condition!r} run contains no rounds"
            raise AdapterUnavailableError(msg)
        return list(rounds)

    def client_names(self) -> list[str]:
        """The clients in the recorded run, in the record's own order.

        The run stores names only inside the partition's human-readable
        description ("hospital-A: n=94, positive=0.000 | hospital-B: ..."), so
        they are parsed out of it. Parsing a prose field is fragile, which is
        why a failure returns an empty list rather than a guess: a drawing with
        no names is honest, and a drawing with invented names is not.
        """
        if not self.results_path.exists():
            return []
        payload = json.loads(self.results_path.read_text(encoding="utf-8"))
        partition = payload.get("partition", {})
        description = ""
        for shape in ("non_iid", "iid"):
            text = partition.get(shape, {}).get("description")
            if text:
                description = str(text)
                break
        if not description:
            return []
        names = []
        for part in description.split("|"):
            name = part.split(":")[0].strip()
            if name:
                names.append(name)
        return names

    def progression(self, *, eve: bool) -> list[RoundRecord]:
        """The whole run, round by round.

        The single-round endpoint reduces fifteen rounds to one number, which
        hides the thing the experiment was run to show: the global metric
        climbing, and the bytes transferred dropping by exactly one client's
        share when a client is refused.
        """
        return [
            RoundRecord(
                index=int(record["round"]),
                accepted_clients=int(record["accepted"]),
                rejected_clients=int(record["rejected"]),
                global_metric=record.get("global_metric"),
                bytes_transferred=int(record.get("bytes_transferred", 0)),
                rejected_reasons=list(record.get("rejection_reasons", [])),
            )
            for record in self._rounds(eve=eve)
        ]

    def aggregate(self, *, round_id: str, eve: bool) -> AggregationResult:
        """Serve the recorded round.

        One federated round retrains every client from scratch, which takes
        minutes — far beyond a request. So this reads the recorded run and
        labels the result `recorded:...`. It does not recompute, and it does not
        pretend to.
        """
        rounds = self._rounds(eve=eve)

        try:
            index = int(round_id)
        except ValueError:
            index = len(rounds) - 1
        index = max(0, min(index, len(rounds) - 1))
        record = rounds[index]

        return AggregationResult(
            accepted_clients=int(record["accepted"]),
            rejected_clients=int(record["rejected"]),
            global_metric=record.get("global_metric"),
            source=f"recorded:{self.RESULTS_NAME}",
            rejected_reasons=list(record.get("rejection_reasons", [])),
        )
