"""Decoy-state parameter estimation and the GLLP secure key rate.

Implements the two-decoy (signal / weak decoy / vacuum) estimator and the
asymptotic key-rate bound from Gottesman, Lo, Lutkenhaus & Preskill, with the
practical decoy formulation of Ma, Qi, Zhao & Lo, *Phys. Rev. A* **72**, 012326
(2005), equations 34-37.

The blueprint states the rate as

    R >= q { -Q_mu f(E_mu) H2(E_mu) + Q_1 [1 - H2(e_1)] }

which is correct, and is what `secure_key_rate` computes. `q = 1/2` for BB84
with an unbiased basis choice: half the sifted bits are discarded to basis
mismatch.

**The security argument is not simulated.** These are the formulas a real
experiment would apply to measured counts. Running them over simulated counts
tells you whether the *protocol accounting* works, not whether any physical
channel is secure. See `docs/SECURITY_MODEL.md`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from modules.qkd.channel import E_DARK, ChannelConfig, gain, quantum_bit_error_rate

#: Basis-sifting factor for BB84 with an unbiased basis choice.
SIFTING_FACTOR = 0.5

#: The QBER figure the blueprint names as the abort threshold. It is retained
#: because it is a genuine signal for intercept-resend, but it is NOT the
#: security criterion -- see ADR-0006 and `SecurityVerdict` below.
BLUEPRINT_QBER_THRESHOLD = 0.11


def binary_entropy(probability: float) -> float:
    """H2(p) = -p log2 p - (1-p) log2(1-p), with H2(0) = H2(1) = 0."""
    if probability <= 0.0 or probability >= 1.0:
        return 0.0
    return -probability * math.log2(probability) - (1.0 - probability) * math.log2(
        1.0 - probability
    )


@dataclass(frozen=True, slots=True)
class DecoyEstimate:
    """Bounds on the single-photon contribution, from the decoy statistics.

    `y1_lower` and `e1_upper` are a *lower* bound on the single-photon yield and
    an *upper* bound on its error rate. Both are one-sided: that asymmetry is
    what makes the resulting key rate a guarantee rather than an estimate.
    """

    y1_lower: float
    e1_upper: float
    q1_lower: float
    gain_signal: float
    qber_signal: float
    #: True when the bound is vacuous -- the data cannot certify any
    #: single-photon contribution at all. Not an error: it is the correct answer
    #: when loss, noise or an attack has destroyed the single-photon channel.
    vacuous: bool

    @property
    def single_photon_fraction(self) -> float:
        """Share of signal detections certified as single-photon."""
        if self.gain_signal <= 0.0:
            return 0.0
        return self.q1_lower / self.gain_signal


def estimate_decoy(
    *,
    gain_signal: float,
    gain_decoy: float,
    gain_vacuum: float,
    qber_signal: float,
    qber_decoy: float,
    mu: float,
    nu: float,
) -> DecoyEstimate:
    """Bound the single-photon yield and error rate from three intensities.

    `gain_vacuum` is Y_0 directly: with no photons sent, every click is a dark
    count. That measured value is what makes the rest of the estimate possible.

    Returns a vacuous estimate rather than raising when the bound collapses,
    because a collapsed bound is a meaningful physical result -- it is exactly
    what a photon-number-splitting attack produces.
    """
    if not 0.0 < nu < mu:
        msg = f"require 0 < nu < mu; got nu={nu}, mu={mu}"
        raise ValueError(msg)

    y0 = gain_vacuum
    denominator = mu * nu - nu * nu
    if denominator <= 0.0:  # pragma: no cover - excluded by the check above
        msg = f"degenerate decoy intensities: mu={mu}, nu={nu}"
        raise ValueError(msg)

    # Ma et al. eq. 35 with the vacuum decoy nu_2 = 0.
    y1_lower = (mu / denominator) * (
        gain_decoy * math.exp(nu)
        - y0
        - (nu * nu / (mu * mu)) * (gain_signal * math.exp(mu) - y0)
    )

    if y1_lower <= 0.0:
        return DecoyEstimate(
            y1_lower=0.0,
            e1_upper=0.5,
            q1_lower=0.0,
            gain_signal=gain_signal,
            qber_signal=qber_signal,
            vacuous=True,
        )

    # Ma et al. eq. 37. The vacuum contribution is subtracted because dark
    # counts are not Eve's doing and must not be charged to her.
    numerator = qber_decoy * gain_decoy * math.exp(nu) - E_DARK * y0
    e1_upper = numerator / (y1_lower * nu)

    # An error rate above 1/2 carries no information; clamp and mark vacuous,
    # since 1 - H2(1/2) = 0 makes the single-photon term vanish anyway.
    if e1_upper >= 0.5 or e1_upper < 0.0:
        return DecoyEstimate(
            y1_lower=y1_lower,
            e1_upper=0.5,
            q1_lower=mu * math.exp(-mu) * y1_lower,
            gain_signal=gain_signal,
            qber_signal=qber_signal,
            vacuous=True,
        )

    return DecoyEstimate(
        y1_lower=y1_lower,
        e1_upper=e1_upper,
        q1_lower=mu * math.exp(-mu) * y1_lower,
        gain_signal=gain_signal,
        qber_signal=qber_signal,
        vacuous=False,
    )


def secure_key_rate(estimate: DecoyEstimate, *, error_correction_efficiency: float) -> float:
    """Asymptotic GLLP key rate per pulse.

    R = q { -Q_mu f(E_mu) H2(E_mu) + Q_1 [1 - H2(e_1)] }

    The first term is what error correction leaks; the second is what the
    certified single-photon detections contribute after privacy amplification.
    **A negative result is meaningful**: it says no secret key can be extracted,
    and it is returned as-is rather than clamped to zero, because the magnitude
    says how far from viable the link is.
    """
    leaked = (
        estimate.gain_signal
        * error_correction_efficiency
        * binary_entropy(estimate.qber_signal)
    )
    privacy = estimate.q1_lower * (1.0 - binary_entropy(estimate.e1_upper))
    return SIFTING_FACTOR * (privacy - leaked)


def analytic_rate(
    config: ChannelConfig, *, mu: float = 0.5, nu: float = 0.1
) -> tuple[DecoyEstimate, float]:
    """Key rate from the channel model directly, with no sampling.

    Useful for key-rate-versus-distance curves, where Monte Carlo noise would
    obscure the shape and millions of pulses per point would be needed to
    suppress it.
    """
    estimate = estimate_decoy(
        gain_signal=gain(mu, config),
        gain_decoy=gain(nu, config),
        gain_vacuum=gain(0.0, config),
        qber_signal=quantum_bit_error_rate(mu, config),
        qber_decoy=quantum_bit_error_rate(nu, config),
        mu=mu,
        nu=nu,
    )
    return estimate, secure_key_rate(
        estimate, error_correction_efficiency=config.error_correction_efficiency
    )


def optimal_signal_intensity(
    config: ChannelConfig, *, nu: float = 0.1, grid: int = 60
) -> tuple[float, float]:
    """Signal intensity maximising the rate, by grid search.

    A coarse search is adequate: the rate is smooth and single-peaked in mu, and
    the optimum is shallow, so a finer search buys nothing a plot would show.
    """
    best_mu, best_rate = 0.0, float("-inf")
    for index in range(1, grid + 1):
        candidate = index / grid  # mu in (0, 1]
        if candidate <= nu:
            continue
        _, rate = analytic_rate(config, mu=candidate, nu=nu)
        if rate > best_rate:
            best_mu, best_rate = candidate, rate
    return best_mu, best_rate
