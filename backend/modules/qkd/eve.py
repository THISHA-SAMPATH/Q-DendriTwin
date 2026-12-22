"""Eavesdropper models, and what actually detects each of them.

The blueprint's security benchmark is:

> 100% session abort rate when simulated intercept-resend or
> Photon-Number-Splitting attacks elevate QBER above 11%

**Photon-number splitting does not elevate QBER.** That is the entire point of
the attack: Eve keeps one photon from each multi-photon pulse and forwards the
rest undisturbed, so Bob's error rate is exactly the honest channel's. An
abort rule that watches QBER alone does not see it at any strength.

What does see it is the decoy-state yield structure. Eve must suppress
single-photon pulses (she cannot split them) and over-transmit multi-photon
ones to keep the signal gain looking normal. That choice cannot simultaneously
reproduce the gain at a second intensity, so the decoy estimate of the
single-photon yield collapses and the GLLP rate goes non-positive.

Each model below therefore declares which signal exposes it, and
`experiments/m4_eve_detection.py` verifies those declarations numerically
rather than asserting them.

Nothing here is an attack on a physical system. These are statistical models of
what Bob's counters would show.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from modules.qkd.channel import E_DARK, ChannelConfig, gain, quantum_bit_error_rate


@dataclass(frozen=True, slots=True)
class Observation:
    """What Bob measures for one intensity: a gain and an error rate."""

    intensity: float
    gain: float
    qber: float


@runtime_checkable
class Eavesdropper(Protocol):
    """Anything that transforms Bob's observed statistics."""

    name: str
    #: Which signal reveals this attack. Verified, not assumed.
    detected_by: str

    def observe(self, intensity: float, config: ChannelConfig) -> Observation: ...


@dataclass(frozen=True, slots=True)
class NoEavesdropper:
    """The honest channel."""

    name: str = "none"
    detected_by: str = "nothing -- there is nothing to detect"

    def observe(self, intensity: float, config: ChannelConfig) -> Observation:
        return Observation(
            intensity=intensity,
            gain=gain(intensity, config),
            qber=quantum_bit_error_rate(intensity, config),
        )


@dataclass(frozen=True, slots=True)
class InterceptResend:
    """Eve measures each intercepted pulse in a random basis and resends.

    On the fraction she touches she guesses the basis correctly half the time;
    when she guesses wrong, Bob's bit is random. The resulting error on
    intercepted pulses is 1/4, which is the classic BB84 signature and is large
    enough that QBER monitoring alone catches it.

    She also *restores* loss on what she intercepts -- she resends a fresh
    bright pulse -- so the gain rises rather than falls. That is a second,
    independent tell.
    """

    fraction: float = 1.0
    name: str = "intercept-resend"
    detected_by: str = "QBER -- approaches 25% at full interception"

    def __post_init__(self) -> None:
        if not 0.0 <= self.fraction <= 1.0:
            msg = f"fraction must be in [0, 1], got {self.fraction}"
            raise ValueError(msg)

    def observe(self, intensity: float, config: ChannelConfig) -> Observation:
        honest_gain = gain(intensity, config)
        honest_qber = quantum_bit_error_rate(intensity, config)

        # Eve resends over her own short, low-loss link. Her detector sees the
        # pulse with the same efficiency, but the fibre loss is hers to absorb.
        resent = ChannelConfig(
            distance_km=0.0,
            loss_db_per_km=config.loss_db_per_km,
            detector_efficiency=config.detector_efficiency,
            dark_count_rate=config.dark_count_rate,
            misalignment=config.misalignment,
            error_correction_efficiency=config.error_correction_efficiency,
        )
        eve_gain = gain(intensity, resent)

        mixed_gain = (1.0 - self.fraction) * honest_gain + self.fraction * eve_gain
        if mixed_gain <= 0.0:
            return Observation(intensity, mixed_gain, honest_qber)

        # Error on Eve's share: 1/4 from the basis guess, plus the channel's own
        # misalignment on the half where she guessed right.
        eve_error = 0.25 + 0.5 * config.misalignment
        mixed_errors = (
            1.0 - self.fraction
        ) * honest_gain * honest_qber + self.fraction * eve_gain * eve_error
        return Observation(intensity, mixed_gain, mixed_errors / mixed_gain)


@dataclass(frozen=True, slots=True)
class PhotonNumberSplitting:
    """Eve blocks single-photon pulses and splits multi-photon ones.

    She stores one photon from every pulse containing two or more, forwards the
    remainder over a lossless line, and blocks a `suppression` share of the
    single-photon pulses she cannot touch. She then tunes her forwarding
    probability so the **signal** gain matches what an honest lossy channel
    would have produced, leaving Bob with no anomaly at that intensity.

    QBER is untouched: the photons Bob receives were never measured. The attack
    is visible only because the forwarding probability that fixes the signal
    gain cannot also fix the decoy gain -- the photon-number distributions
    differ -- so the decoy estimate of Y_1 collapses.

    `feasible` reports whether the masking actually works at this intensity and
    distance. At short distance there are not enough multi-photon pulses to
    carry the expected gain, so Eve cannot hide, and a real attacker would not
    attempt it there.
    """

    suppression: float = 1.0
    name: str = "photon-number-splitting"
    detected_by: str = "decoy-state yield structure -- NOT QBER (ADR-0006)"

    def __post_init__(self) -> None:
        if not 0.0 <= self.suppression <= 1.0:
            msg = f"suppression must be in [0, 1], got {self.suppression}"
            raise ValueError(msg)

    @staticmethod
    def _multiphoton_probability(intensity: float) -> float:
        """P(n >= 2 | mu)."""
        return 1.0 - math.exp(-intensity) - intensity * math.exp(-intensity)

    def forwarding_probability(self, config: ChannelConfig, signal_intensity: float) -> float:
        """The t that makes the signal gain look honest.

        Solves Y_0 + (1 - Y_0) t P(n>=2 | mu) = Q_mu^honest for t, with single
        photons fully suppressed. Values above 1 mean the masking is infeasible.
        """
        target = gain(signal_intensity, config)
        y0 = config.dark_count_rate
        multi = self._multiphoton_probability(signal_intensity)
        if multi <= 0.0:
            return float("inf")
        surplus = target - y0
        if surplus <= 0.0:
            return 0.0
        return surplus / ((1.0 - y0) * multi)

    def feasible(self, config: ChannelConfig, signal_intensity: float) -> bool:
        return self.forwarding_probability(config, signal_intensity) <= 1.0

    def observe(
        self, intensity: float, config: ChannelConfig, *, signal_intensity: float | None = None
    ) -> Observation:
        """Bob's statistics under the attack.

        `signal_intensity` is the intensity Eve calibrated against. It matters:
        her forwarding probability is fixed once, from the signal, and then
        applied to every intensity. Passing the decoy intensity here instead
        would model an attacker who can retune per pulse while knowing which
        intensity each pulse carries -- which is precisely what decoy states
        deny her.
        """
        reference = signal_intensity if signal_intensity is not None else intensity
        t = self.forwarding_probability(config, reference)
        if not math.isfinite(t):
            return Observation(intensity, config.dark_count_rate, E_DARK)
        t = min(t, 1.0)

        y0 = config.dark_count_rate
        multi = self._multiphoton_probability(intensity)
        single = intensity * math.exp(-intensity)

        # Single photons survive only at the rate she lets through, and then
        # only over the honest channel's transmittance.
        leaked_single = (1.0 - self.suppression) * single * config.transmittance
        detected = t * multi + leaked_single
        observed_gain = y0 + (1.0 - y0) * detected

        if observed_gain <= 0.0:
            return Observation(intensity, observed_gain, 0.0)

        # The forwarded photons are undisturbed: they carry only the receiver's
        # own misalignment. Dark counts remain random.
        errors = E_DARK * y0 + config.misalignment * (1.0 - y0) * detected
        return Observation(intensity, observed_gain, errors / observed_gain)


@dataclass(frozen=True, slots=True)
class BeamSplitter:
    """Eve taps a fixed share of the light and passes the rest.

    The honest and attacked channels are then indistinguishable in both gain and
    QBER -- she simply looks like extra loss, which is why this is the weakest
    of the three and why no abort rule catches it. Its security cost is
    accounted for by the GLLP bound itself: the rate falls because the channel
    looks lossier, not because an alarm fires.
    """

    tap: float = 0.5
    name: str = "beam-splitter"
    detected_by: str = (
        "nothing -- indistinguishable from loss; costed by the rate, not an alarm"
    )

    def __post_init__(self) -> None:
        if not 0.0 <= self.tap < 1.0:
            msg = f"tap must be in [0, 1), got {self.tap}"
            raise ValueError(msg)

    def observe(self, intensity: float, config: ChannelConfig) -> Observation:
        attenuated = ChannelConfig(
            distance_km=config.distance_km,
            loss_db_per_km=config.loss_db_per_km,
            detector_efficiency=config.detector_efficiency * (1.0 - self.tap),
            dark_count_rate=config.dark_count_rate,
            misalignment=config.misalignment,
            error_correction_efficiency=config.error_correction_efficiency,
        )
        return Observation(
            intensity=intensity,
            gain=gain(intensity, attenuated),
            qber=quantum_bit_error_rate(intensity, attenuated),
        )


def observe_all(
    eavesdropper: object,
    config: ChannelConfig,
    *,
    mu: float,
    nu: float,
) -> tuple[Observation, Observation, Observation]:
    """Signal, decoy and vacuum observations under one eavesdropper.

    PNS is given the signal intensity explicitly for every call, so its single
    calibration is applied consistently -- see `PhotonNumberSplitting.observe`.
    """
    if isinstance(eavesdropper, PhotonNumberSplitting):
        return (
            eavesdropper.observe(mu, config, signal_intensity=mu),
            eavesdropper.observe(nu, config, signal_intensity=mu),
            eavesdropper.observe(0.0, config, signal_intensity=mu),
        )
    return (
        eavesdropper.observe(mu, config),
        eavesdropper.observe(nu, config),
        eavesdropper.observe(0.0, config),
    )
