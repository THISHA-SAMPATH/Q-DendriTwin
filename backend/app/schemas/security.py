"""Request and response models for Module 2 — QKD and federated aggregation.

Every numeric in these responses is a `Quantity` carrying a provenance label,
per ADR-0004 and the contract test. Three labels appear here and the distinction
between them is the point:

- **SIMULATED** — produced by the channel/protocol simulation. Gains, QBER, the
  decoy bounds and the key rate. There is no quantum channel behind them.
- **DERIVED** — computed from measured data. The federated accuracy figures,
  which come from real BUSI scans.
- Channel *configuration* echoed back (distance, pulse count) is also labelled
  SIMULATED, with a note saying plainly that it is an input rather than a
  measurement. It is wrapped rather than allowlisted so that the one rule --
  every number in a response is labelled -- has no exceptions to remember.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import QDTModel, Quantity

#: Attack names the API accepts. `None` means an honest channel.
ATTACK_NAMES = ("intercept_resend", "pns", "beam_splitter")

#: Pulse-count bounds. The lower bound is where the decoy estimate stops having
#: enough detections to mean anything at any distance.
#:
#: The upper bound is high because sampling is O(1) in the pulse count -- the
#: session draws binomial counts rather than iterating pulses, measured at
#: 0.2 ms whether it is sending a million or a billion. A lower cap would not
#: save time; it would only make the interesting regime unreachable. Near the
#: 175-190 km cutoff the decoy gain is ~2e-6, so roughly 1.7e8 pulses are needed
#: before the decoy estimate has even 50 detections to work with, and an earlier
#: 5e7 cap meant every request in that range aborted for want of data rather
#: than on the physics.
MIN_PULSES = 100_000
MAX_PULSES = 1_000_000_000

MAX_DISTANCE_KM = 500.0


class QKDSessionRequest(QDTModel):
    """Parameters for one simulated decoy-state BB84 session."""

    distance_km: float = Field(
        default=50.0,
        ge=0.0,
        le=MAX_DISTANCE_KM,
        description="Fibre length in kilometres. Loss is 0.2 dB/km.",
    )
    pulses: int = Field(
        default=2_000_000,
        ge=MIN_PULSES,
        le=MAX_PULSES,
        description="Pulses sent in the session, split across signal, decoy and vacuum.",
    )
    attack: str | None = Field(
        default=None,
        description=(
            "One of 'intercept_resend', 'pns', 'beam_splitter', or null for an honest channel."
        ),
    )


class QKDSessionData(QDTModel):
    """What one session measured and what it decided.

    `aborted` and `abort_reason` are the decision. `qber` and `pns_flagged` are
    the two independent detectors, reported separately because they catch
    different attacks (ADR-0006) -- a client that renders only one of them will
    mislead its reader about photon-number splitting.
    """

    distance_km: Quantity
    pulses: Quantity
    attack: str | None
    qber: Quantity
    y1_lower: Quantity = Field(
        description="Lower bound on the single-photon yield, from the decoy statistics."
    )
    e1_upper: Quantity = Field(description="Upper bound on the single-photon error rate.")
    key_rate: Quantity = Field(description="GLLP secure key rate per pulse.")
    secure: bool
    aborted: bool
    abort_reason: str | None
    pns_flagged: bool = Field(
        description=(
            "Set when the decoy bound collapsed, which is the only reliable "
            "photon-number-splitting signal. PNS does NOT raise QBER."
        )
    )
    qber_rule_would_abort: bool = Field(
        description=(
            "Whether a QBER > 11% rule -- the blueprint's stated criterion -- "
            "would have aborted this session."
        )
    )
    missed_by_qber_rule: bool = Field(
        description=(
            "True when this session is insecure but a QBER-only rule would have "
            "passed it. Measured at 100% of photon-number-splitting sessions."
        )
    )
    interpretation: str = Field(
        description="One sentence a reader can act on, stating which detector fired."
    )


class KeyRatePoint(QDTModel):
    """One point on the key-rate-versus-distance curve."""

    distance_km: Quantity
    transmittance: Quantity
    gain_signal: Quantity
    qber: Quantity
    y1_lower: Quantity
    key_rate: Quantity
    secure: bool


class KeyRateCurveData(QDTModel):
    """Key rate against distance, computed analytically.

    No sampling: the curve shows the protocol's shape rather than finite-key
    noise, which at these rates would dominate the plot. Use the session
    endpoint for sampled figures.
    """

    points: list[KeyRatePoint]
    cutoff_low_km: Quantity | None = Field(
        default=None, description="Last distance that still produces key."
    )
    cutoff_high_km: Quantity | None = Field(
        default=None, description="First distance that does not."
    )
    qber_at_cutoff: Quantity | None = Field(
        default=None,
        description=(
            "QBER where the link dies. Below 11% for this channel, which is why "
            "the abort criterion is the key rate and not QBER (ADR-0006)."
        ),
    )
    note: str


class RoundPointData(QDTModel):
    """One round in a recorded federated run."""

    index: int = Field(description="Round number, from 0.")
    accepted_clients: Quantity
    rejected_clients: Quantity
    global_metric: Quantity | None
    bytes_transferred: Quantity = Field(
        description=(
            "Payload size for this round. It falls by exactly one client's "
            "share when a client is refused, which is the record's own "
            "evidence that the gate withheld an update rather than merely "
            "flagging it."
        )
    )
    rejected_reasons: list[str]


class ProgressionData(QDTModel):
    """A whole recorded federated run, round by round.

    The single-round endpoint answers "what happened in this round". This
    answers "what did fifteen rounds cost", which is the question the
    experiment was run to settle and which one round cannot show.
    """

    eve: bool
    rounds: list[RoundPointData]
    client_names: list[str] = Field(
        description=(
            "Clients in the recorded run, in the record's own order. Empty if "
            "the recording does not name them, in which case a drawing should "
            "number them rather than invent names."
        )
    )
    n_clients: Quantity = Field(
        description="Clients in the recorded run, accepted and refused together."
    )
    source: str
    note: str


class AggregationRoundData(QDTModel):
    """One federated round, read from the recorded experiment run.

    `source` is required and says where these figures came from. Aggregation
    retrains every client and takes minutes, so it cannot run inside a request;
    this endpoint serves the published run and says so rather than recomputing a
    smaller version or presenting a recording as live (ADR-0020).
    """

    round_id: str
    eve: bool
    accepted_clients: Quantity
    rejected_clients: Quantity
    global_metric: Quantity | None
    rejected_reasons: list[str]
    source: str
    note: str
