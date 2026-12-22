"""One decoy-state BB84 session: sampling, sifting, and the abort decision.

`run_session` draws finite counts rather than using the closed-form gains, so
the estimator sees statistical fluctuation the way a real run would. With a
million pulses at 50 km only a few thousand clicks arrive, and the decoy
estimate is built from a few hundred -- small enough that the bounds move
noticeably between runs, which is itself worth seeing.

## What the abort rule is, and why

The blueprint aborts when QBER exceeds ~11%. That rule is kept and reported,
because it is a real signal for intercept-resend, but it is **not** the
security criterion. The criterion is `R > 0`: a non-positive GLLP rate means no
secret key can be extracted, whatever the error rate looks like. Measured
consequences (see `experiments/m4_eve_detection.py`):

- Photon-number splitting leaves QBER at the honest value and would pass the
  11% test at every attack strength, while driving R negative.
- An honest link past about 190 km fails with QBER still under 10%, so the QBER
  rule would keep a dead link open.

Both criteria are evaluated and both are reported; the session aborts if either
fires. See ADR-0006.

## What the "key" is

The abort decision and the key *length* come from the simulation. The key
*bytes* do not -- they are drawn from the OS random source and stretched with
HKDF. There is no quantum channel here to extract entropy from. Anything in
this repository that calls itself a quantum-derived key means "a key whose
length and authorisation were decided by a simulated protocol run", and that is
stated wherever it is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np

from modules.qkd.channel import ChannelConfig
from modules.qkd.eve import NoEavesdropper, Observation, PhotonNumberSplitting
from modules.qkd.keyrate import (
    BLUEPRINT_QBER_THRESHOLD,
    DecoyEstimate,
    estimate_decoy,
    secure_key_rate,
)


class AbortReason(StrEnum):
    """Why a session refused to produce a key."""

    NONE = "none"
    #: The GLLP rate is non-positive. This is the security criterion.
    NON_POSITIVE_KEY_RATE = "non_positive_key_rate"
    #: QBER above the blueprint's threshold. Reported, but not sufficient alone.
    QBER_THRESHOLD = "qber_threshold"
    #: The decoy bound certified no single-photon contribution at all.
    VACUOUS_DECOY_BOUND = "vacuous_decoy_bound"
    #: Too few detections to estimate anything.
    INSUFFICIENT_DETECTIONS = "insufficient_detections"


@dataclass(frozen=True, slots=True)
class SessionResult:
    """Everything one session measured, and what it decided."""

    secure: bool
    abort_reasons: tuple[AbortReason, ...]
    key_rate_per_pulse: float
    secure_key_bits: int
    estimate: DecoyEstimate
    observations: dict[str, Observation]
    counts: dict[str, int]
    pulses_sent: int
    distance_km: float
    eavesdropper: str
    seed: int
    #: True when QBER alone would have flagged this session. Compared against
    #: `secure` to show where the blueprint's rule and the real criterion differ.
    flagged_by_qber_rule: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def qber_signal(self) -> float:
        return self.estimate.qber_signal

    @property
    def missed_by_qber_rule(self) -> bool:
        """An insecure session the blueprint's QBER rule would have passed."""
        return (not self.secure) and (not self.flagged_by_qber_rule)


def _sample(rng: np.random.Generator, pulses: int, observation: Observation) -> tuple[int, int]:
    """Draw (clicks, errors) for one intensity."""
    probability = float(np.clip(observation.gain, 0.0, 1.0))
    clicks = int(rng.binomial(pulses, probability)) if pulses > 0 else 0
    error_probability = float(np.clip(observation.qber, 0.0, 1.0))
    errors = int(rng.binomial(clicks, error_probability)) if clicks > 0 else 0
    return clicks, errors


def run_session(
    config: ChannelConfig,
    *,
    eavesdropper: object | None = None,
    pulses: int = 2_000_000,
    mu: float = 0.5,
    nu: float = 0.1,
    signal_share: float = 0.7,
    decoy_share: float = 0.15,
    seed: int = 20261222,
    min_detections: int = 50,
) -> SessionResult:
    """Simulate one session and decide whether it yields a key.

    The remaining share after signal and decoy goes to vacuum pulses, which
    measure the dark-count rate directly. Alice chooses each pulse's intensity
    at random and reveals the choice afterwards, which is what prevents Eve from
    treating the intensities differently.
    """
    if not 0.0 < signal_share < 1.0:
        msg = f"signal_share must be in (0, 1), got {signal_share}"
        raise ValueError(msg)
    if not 0.0 < decoy_share < 1.0:
        msg = f"decoy_share must be in (0, 1), got {decoy_share}"
        raise ValueError(msg)
    vacuum_share = 1.0 - signal_share - decoy_share
    if vacuum_share <= 0.0:
        msg = (
            f"signal_share + decoy_share must leave room for vacuum pulses; "
            f"got {signal_share} + {decoy_share}"
        )
        raise ValueError(msg)

    eve = eavesdropper if eavesdropper is not None else NoEavesdropper()
    rng = np.random.default_rng(seed)

    if isinstance(eve, PhotonNumberSplitting):
        signal_obs = eve.observe(mu, config, signal_intensity=mu)
        decoy_obs = eve.observe(nu, config, signal_intensity=mu)
        vacuum_obs = eve.observe(0.0, config, signal_intensity=mu)
    else:
        signal_obs = eve.observe(mu, config)
        decoy_obs = eve.observe(nu, config)
        vacuum_obs = eve.observe(0.0, config)

    n_signal = int(pulses * signal_share)
    n_decoy = int(pulses * decoy_share)
    n_vacuum = pulses - n_signal - n_decoy

    signal_clicks, signal_errors = _sample(rng, n_signal, signal_obs)
    decoy_clicks, decoy_errors = _sample(rng, n_decoy, decoy_obs)
    vacuum_clicks, _ = _sample(rng, n_vacuum, vacuum_obs)

    counts = {
        "signal_pulses": n_signal,
        "signal_clicks": signal_clicks,
        "signal_errors": signal_errors,
        "decoy_pulses": n_decoy,
        "decoy_clicks": decoy_clicks,
        "decoy_errors": decoy_errors,
        "vacuum_pulses": n_vacuum,
        "vacuum_clicks": vacuum_clicks,
    }

    reasons: list[AbortReason] = []
    notes: list[str] = []

    if signal_clicks < min_detections or decoy_clicks < min_detections:
        reasons.append(AbortReason.INSUFFICIENT_DETECTIONS)
        notes.append(
            f"only {signal_clicks} signal and {decoy_clicks} decoy detections; "
            f"below the {min_detections} needed to estimate anything"
        )

    measured_signal = Observation(
        mu,
        signal_clicks / n_signal if n_signal else 0.0,
        signal_errors / signal_clicks if signal_clicks else 0.0,
    )
    measured_decoy = Observation(
        nu,
        decoy_clicks / n_decoy if n_decoy else 0.0,
        decoy_errors / decoy_clicks if decoy_clicks else 0.0,
    )
    measured_vacuum = Observation(0.0, vacuum_clicks / n_vacuum if n_vacuum else 0.0, 0.0)

    estimate = estimate_decoy(
        gain_signal=measured_signal.gain,
        gain_decoy=measured_decoy.gain,
        gain_vacuum=measured_vacuum.gain,
        qber_signal=measured_signal.qber,
        qber_decoy=measured_decoy.qber,
        mu=mu,
        nu=nu,
    )
    rate = secure_key_rate(
        estimate, error_correction_efficiency=config.error_correction_efficiency
    )

    flagged_by_qber = measured_signal.qber > BLUEPRINT_QBER_THRESHOLD
    if flagged_by_qber:
        reasons.append(AbortReason.QBER_THRESHOLD)
    if estimate.vacuous:
        reasons.append(AbortReason.VACUOUS_DECOY_BOUND)
        notes.append(
            "the decoy bound certifies no single-photon contribution: the yield "
            "structure is inconsistent with an honest lossy channel"
        )
    if rate <= 0.0:
        reasons.append(AbortReason.NON_POSITIVE_KEY_RATE)

    secure = not reasons
    if not secure and not flagged_by_qber:
        notes.append(
            f"QBER is {measured_signal.qber:.4f}, below the "
            f"{BLUEPRINT_QBER_THRESHOLD:.0%} threshold: a QBER-only abort rule "
            f"would have passed this session"
        )

    return SessionResult(
        secure=secure,
        abort_reasons=tuple(reasons) or (AbortReason.NONE,),
        key_rate_per_pulse=rate,
        secure_key_bits=max(0, int(rate * pulses)) if secure else 0,
        estimate=estimate,
        observations={
            "signal": measured_signal,
            "decoy": measured_decoy,
            "vacuum": measured_vacuum,
        },
        counts=counts,
        pulses_sent=pulses,
        distance_km=config.distance_km,
        eavesdropper=getattr(eve, "name", type(eve).__name__),
        seed=seed,
        flagged_by_qber_rule=flagged_by_qber,
        notes=tuple(notes),
    )
