"""Module 2 endpoints — simulated QKD sessions and federated aggregation.

**Nothing here provides cryptographic security.** The channel is a statistical
model, there are no photons, and the AES-256-GCM key bytes used elsewhere in the
module come from the OS CSPRNG. `docs/SECURITY_MODEL.md` §1 states the limits;
every response carries SIMULATED provenance so a client cannot render these
figures as measurements by accident.

The two detectors are reported separately on every session, because they catch
different attacks. QBER catches intercept-resend. Only the decoy-state bound
catches photon-number splitting, which introduces no errors at all (ADR-0006).
`missed_by_qber_rule` exists so a client can show, per session, where the
blueprint's stated criterion would have been wrong.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.adapters.protocols import QKDSessionResult
from app.adapters.registry import Adapters
from app.config import Settings, get_settings
from app.db.session import get_session
from app.dependencies import get_adapters
from app.errors import UnsupportedMediaError
from app.runs import create_run
from app.schemas.common import Envelope, Provenance, Quantity
from app.schemas.security import (
    ATTACK_NAMES,
    MAX_DISTANCE_KM,
    AggregationRoundData,
    KeyRateCurveData,
    KeyRatePoint,
    ProgressionData,
    QKDSessionData,
    QKDSessionRequest,
    RoundPointData,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/security", tags=["security"])

#: Distances the curve is sampled at. Dense out to 100 km, which is the range
#: the blueprint asks about, then coarser to the cutoff and past it so a client
#: can see the link actually die rather than inferring it from a trend.
CURVE_DISTANCES_KM = (
    0.0,
    10.0,
    20.0,
    30.0,
    40.0,
    50.0,
    60.0,
    70.0,
    80.0,
    90.0,
    100.0,
    125.0,
    150.0,
    175.0,
    190.0,
    200.0,
    225.0,
    250.0,
)

_QBER_THRESHOLD = 0.11

#: Repeated on every simulated quantity, so the label is never the only warning.
_SIM_NOTE = "simulated channel statistics; no quantum hardware is involved"
_CONFIG_NOTE = "channel configuration for this session, not a measurement"


def _simulated(value: float, unit: str | None = None, note: str = _SIM_NOTE) -> Quantity:
    return Quantity(value=value, unit=unit, provenance=Provenance.SIMULATED, note=note)


def _interpret(result: QKDSessionResult, qber_would_abort: bool) -> str:
    """One sentence naming which detector fired, and which did not."""
    if not result.aborted:
        return (
            "Session accepted: the estimated secure key rate is positive and the "
            "decoy bound certifies a single-photon contribution."
        )
    if result.pns_flagged and not qber_would_abort:
        return (
            "Aborted by the decoy-state bound, which collapsed. QBER is "
            f"{result.qber:.4f} - below the {_QBER_THRESHOLD:.0%} threshold - so a "
            "QBER-only rule would have accepted this session. This is the "
            "photon-number-splitting signature."
        )
    if qber_would_abort:
        return (
            f"Aborted on QBER ({result.qber:.4f}), which exceeds the "
            f"{_QBER_THRESHOLD:.0%} threshold. Consistent with an intercept-resend "
            "attacker, who randomises half of what she forwards."
        )
    return (
        "Aborted because the estimated secure key rate is non-positive, with QBER "
        "still below the threshold. A long or lossy link fails this way with no "
        "attacker present."
    )


@router.post(
    "/qkd/session",
    response_model=Envelope[QKDSessionData],
    summary="Run one simulated decoy-state BB84 session",
)
def qkd_session(
    request: QKDSessionRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    adapters: Adapters = Depends(get_adapters),
) -> Envelope[QKDSessionData]:
    """Simulate a session and report both abort criteria.

    Identical requests replay identically: the adapter seeds from the request
    parameters, so re-opening a run shows the same figures rather than fresh
    noise.
    """
    if request.attack is not None and request.attack not in ATTACK_NAMES:
        msg = (
            f"unknown attack {request.attack!r}; expected one of "
            f"{', '.join(ATTACK_NAMES)} or null"
        )
        raise UnsupportedMediaError(msg)

    result = adapters.qkd.exchange(
        distance_km=request.distance_km,
        pulses=request.pulses,
        attack=request.attack,
    )

    qber_would_abort = result.qber > _QBER_THRESHOLD
    missed = result.aborted and not qber_would_abort

    if missed:
        log.info(
            "session aborted with QBER %.4f below the %.0f%% threshold: caught by "
            "the decoy bound, not by QBER",
            result.qber,
            _QBER_THRESHOLD * 100,
        )

    run = create_run(
        session,
        settings,
        model_version="bb84-decoy-v1",
        note=f"qkd session, {request.distance_km:.0f} km, attack={request.attack}",
    )

    provenance_note = "synthetic fixture, not a simulation" if adapters.is_fake else _SIM_NOTE

    data = QKDSessionData(
        distance_km=_simulated(result.distance_km, "km", _CONFIG_NOTE),
        pulses=_simulated(float(result.pulses), "pulses", _CONFIG_NOTE),
        attack=request.attack,
        qber=_simulated(result.qber, None, provenance_note),
        y1_lower=_simulated(result.y1_lower, None, provenance_note),
        e1_upper=_simulated(result.e1_upper, None, provenance_note),
        key_rate=_simulated(result.key_rate, "bits/pulse", provenance_note),
        secure=not result.aborted,
        aborted=result.aborted,
        abort_reason=result.abort_reason,
        pns_flagged=result.pns_flagged,
        qber_rule_would_abort=qber_would_abort,
        missed_by_qber_rule=missed,
        interpretation=_interpret(result, qber_would_abort),
    )
    return Envelope(data=data, run=run)


@router.get(
    "/qkd/key-rate-curve",
    response_model=Envelope[KeyRateCurveData],
    summary="Secure key rate against distance",
)
def key_rate_curve(
    max_distance_km: float = Query(
        default=250.0,
        ge=10.0,
        le=MAX_DISTANCE_KM,
        description="Longest distance to include.",
    ),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Envelope[KeyRateCurveData]:
    """The curve, computed analytically rather than sampled.

    Does not go through the adapter: the adapter runs *sessions*, and a curve
    built from 18 sampled sessions would be dominated by finite-key noise at
    these rates. This is the protocol's shape, which is what a reader needs in
    order to interpret a single session.
    """
    from modules.qkd.channel import ChannelConfig
    from modules.qkd.keyrate import analytic_rate

    points: list[KeyRatePoint] = []
    cutoff_low: float | None = None
    cutoff_high: float | None = None
    qber_at_cutoff: float | None = None

    previous_secure = True
    for distance in CURVE_DISTANCES_KM:
        if distance > max_distance_km:
            break
        config = ChannelConfig(distance_km=distance)
        estimate, rate = analytic_rate(config)
        secure = rate > 0.0

        if previous_secure and not secure and cutoff_high is None:
            cutoff_high = distance
            qber_at_cutoff = estimate.qber_signal
            if points:
                cutoff_low = points[-1].distance_km.value
        previous_secure = secure

        points.append(
            KeyRatePoint(
                distance_km=_simulated(distance, "km", _CONFIG_NOTE),
                transmittance=_simulated(config.transmittance),
                gain_signal=_simulated(estimate.gain_signal, "per pulse"),
                qber=_simulated(estimate.qber_signal),
                y1_lower=_simulated(estimate.y1_lower),
                key_rate=_simulated(rate, "bits/pulse"),
                secure=secure,
            )
        )

    note = (
        "Computed from the channel model directly, with no sampling. The abort "
        "criterion is a non-positive key rate, not a QBER threshold: this link "
        "stops producing key while QBER is still well under 11% (ADR-0006)."
    )
    run = create_run(session, settings, model_version="bb84-decoy-v1", note="key rate curve")

    data = KeyRateCurveData(
        points=points,
        cutoff_low_km=_simulated(cutoff_low, "km", _CONFIG_NOTE) if cutoff_low else None,
        cutoff_high_km=_simulated(cutoff_high, "km", _CONFIG_NOTE) if cutoff_high else None,
        qber_at_cutoff=_simulated(qber_at_cutoff) if qber_at_cutoff is not None else None,
        note=note,
    )
    return Envelope(data=data, run=run)


#: One sentence, shared by both federated endpoints. Two copies of a caveat
#: drift, and the caveat is the part that must not.
GLOBAL_METRIC_NOTE = (
    "measured on 128 held-out BUSI scans using U-Net predicted masks; not clinically validated"
)

FEDERATED_RESULTS_NAME = "m4_federated.json"

PROGRESSION_NOTE = (
    "A recorded run replayed, not a live federation. The layout of clients in "
    "any drawing of this is illustrative -- the record holds counts, a metric "
    "and a payload size per round, not positions. What is real: which clients "
    "were accepted or refused, why, how the global metric moved, and how many "
    "bytes crossed the wire."
)


@router.get(
    "/federated/round",
    response_model=Envelope[AggregationRoundData],
    summary="One federated round from the recorded run",
)
def federated_round(
    round_id: str = Query(default="latest", description="Round index, or 'latest'."),
    eve: bool = Query(
        default=False,
        description="Whether to read the condition where one client is under attack.",
    ),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    adapters: Adapters = Depends(get_adapters),
) -> Envelope[AggregationRoundData]:
    """Serve a recorded federated round.

    One round retrains every client from scratch and takes minutes, so this does
    **not** recompute. The `source` field names the recording, and a missing
    recording returns 503 with instructions rather than an empty result
    (ADR-0020).
    """
    result = adapters.strategy.aggregate(round_id=round_id, eve=eve)
    run = create_run(
        session,
        settings,
        model_version="fedavg-v1",
        note=f"federated round {round_id}, eve={eve}",
    )

    # The accuracy figures come from real BUSI scans, so they are DERIVED, not
    # SIMULATED -- unlike everything the QKD endpoints return. Client counts are
    # exact properties of the recorded run.
    counts_note = "exact count from the recorded run"
    data = AggregationRoundData(
        round_id=round_id,
        eve=eve,
        accepted_clients=Quantity(
            value=float(result.accepted_clients),
            unit="clients",
            provenance=Provenance.DERIVED,
            note=counts_note,
        ),
        rejected_clients=Quantity(
            value=float(result.rejected_clients),
            unit="clients",
            provenance=Provenance.DERIVED,
            note=counts_note,
        ),
        global_metric=(
            Quantity(
                value=result.global_metric,
                unit="ROC AUC",
                provenance=Provenance.DERIVED,
                note=GLOBAL_METRIC_NOTE,
            )
            if result.global_metric is not None
            else None
        ),
        rejected_reasons=list(result.rejected_reasons),
        source=result.source,
        note=(
            "Aggregation is not computed per request: one round retrains every "
            "client and takes minutes. These are the figures recorded by "
            "experiments/m4_federated.py. See docs/EXPERIMENTS.md M4.3 for what "
            "they do and do not establish."
        ),
    )
    return Envelope(data=data, run=run)


@router.get(
    "/federated/progression",
    response_model=Envelope[ProgressionData],
    summary="Every round of the recorded federated run",
)
def federated_progression(
    eve: bool = Query(
        default=False,
        description="Whether to read the condition where one client is under attack.",
    ),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    adapters: Adapters = Depends(get_adapters),
) -> Envelope[ProgressionData]:
    """Serve the whole recorded run.

    Same recording as `/federated/round`, read whole rather than one round at a
    time. Nothing is recomputed here either: the figures are what
    `experiments/m4_federated.py` produced.
    """
    rounds = adapters.strategy.progression(eve=eve)
    run = create_run(
        session,
        settings,
        model_version="fedavg-v1",
        note=f"federated progression, eve={eve}",
    )

    #: Accepted plus refused: a client that was turned away was still part of
    #: the round, and a count of only the accepted ones would make the attacked
    #: condition look like a smaller federation rather than a gated one.
    first = rounds[0]
    n_clients = first.accepted_clients + first.rejected_clients

    counts_note = "exact count from the recorded run"
    data = ProgressionData(
        eve=eve,
        client_names=adapters.strategy.client_names(),
        n_clients=Quantity(
            value=float(n_clients),
            unit="clients",
            provenance=Provenance.DERIVED,
            note=counts_note,
        ),
        rounds=[
            RoundPointData(
                index=record.index,
                accepted_clients=Quantity(
                    value=float(record.accepted_clients),
                    unit="clients",
                    provenance=Provenance.DERIVED,
                    note=counts_note,
                ),
                rejected_clients=Quantity(
                    value=float(record.rejected_clients),
                    unit="clients",
                    provenance=Provenance.DERIVED,
                    note=counts_note,
                ),
                global_metric=(
                    None
                    if record.global_metric is None
                    else Quantity(
                        value=float(record.global_metric),
                        unit="ROC AUC",
                        provenance=Provenance.DERIVED,
                        note=GLOBAL_METRIC_NOTE,
                    )
                ),
                bytes_transferred=Quantity(
                    value=float(record.bytes_transferred),
                    unit="bytes",
                    provenance=Provenance.DERIVED,
                    note="payload size recorded for this round",
                ),
                rejected_reasons=list(record.rejected_reasons),
            )
            for record in rounds
        ],
        source=f"recorded:{FEDERATED_RESULTS_NAME}",
        note=PROGRESSION_NOTE,
    )
    return Envelope(data=data, run=run)
