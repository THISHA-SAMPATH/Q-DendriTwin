"""Fiber channel and detector model for weak-coherent-pulse BB84.

Follows the standard practical-decoy-state treatment (Ma, Qi, Zhao & Lo,
*Phys. Rev. A* **72**, 012326 (2005)). Alice sends phase-randomised weak
coherent pulses, so the photon number in each pulse is Poissonian with mean
`intensity`; the channel is lossy, the detector has a dark-count rate, and the
polarisation reference drifts.

**This is a simulation of the statistics, not a quantum system.** No quantum
state is represented anywhere in this module. Phase-randomised WCP BB84 reduces
exactly to classical photon-counting statistics, which is why no state-vector
simulator is needed and why `qiskit` is not a dependency of this module
(contrary to the blueprint's software list). Nothing here establishes any
security property of a physical device.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

#: Standard telecom fibre loss at 1550 nm, the figure the blueprint specifies.
FIBER_LOSS_DB_PER_KM = 0.2

#: A dark count is uncorrelated with Alice's bit, so it is wrong half the time.
#: This is not a tunable parameter; it is what "random" means.
E_DARK = 0.5


@dataclass(frozen=True, slots=True)
class ChannelConfig:
    """Physical parameters of one fibre link and its receiver.

    Defaults are representative values for a decoy-state experiment, not
    measurements of any real apparatus.
    """

    distance_km: float = 50.0
    loss_db_per_km: float = FIBER_LOSS_DB_PER_KM
    detector_efficiency: float = 0.1
    #: Dark-count probability per gate, per pulse. Dominates at long distance.
    dark_count_rate: float = 1e-6
    #: Probability a photon that arrives is measured in the wrong polarisation.
    misalignment: float = 0.015
    #: Error-correction inefficiency f(E) in the GLLP rate. 1.0 is the Shannon
    #: limit; real codes do not reach it.
    error_correction_efficiency: float = 1.16

    def __post_init__(self) -> None:
        if self.distance_km < 0:
            msg = f"distance_km must be non-negative, got {self.distance_km}"
            raise ValueError(msg)
        if not 0.0 < self.detector_efficiency <= 1.0:
            msg = f"detector_efficiency must be in (0, 1], got {self.detector_efficiency}"
            raise ValueError(msg)
        if not 0.0 <= self.dark_count_rate < 1.0:
            msg = f"dark_count_rate must be in [0, 1), got {self.dark_count_rate}"
            raise ValueError(msg)
        if not 0.0 <= self.misalignment <= 0.5:
            # Above 0.5 the receiver would do better by flipping every bit.
            msg = f"misalignment must be in [0, 0.5], got {self.misalignment}"
            raise ValueError(msg)
        if self.error_correction_efficiency < 1.0:
            msg = (
                f"error_correction_efficiency is f(E) >= 1; {self.error_correction_efficiency} "
                f"would beat the Shannon limit"
            )
            raise ValueError(msg)

    @property
    def transmittance(self) -> float:
        """End-to-end transmittance eta = eta_detector * 10^(-alpha L / 10)."""
        fiber = 10.0 ** (-self.loss_db_per_km * self.distance_km / 10.0)
        return self.detector_efficiency * fiber


def yield_n(photon_number: int, config: ChannelConfig) -> float:
    """Probability Bob registers a click given Alice sent exactly n photons.

    Y_n = Y_0 + eta_n - Y_0 * eta_n, with eta_n = 1 - (1 - eta)^n: either a dark
    count fires or at least one photon survives, minus the double-count.
    """
    if photon_number < 0:
        msg = f"photon_number must be non-negative, got {photon_number}"
        raise ValueError(msg)
    y0 = config.dark_count_rate
    eta_n = 1.0 - (1.0 - config.transmittance) ** photon_number
    return y0 + eta_n - y0 * eta_n


def error_rate_n(photon_number: int, config: ChannelConfig) -> float:
    """Error rate conditioned on an n-photon pulse producing a click.

    e_n = (e_0 Y_0 + e_d eta_n) / Y_n. Dark counts contribute errors at 1/2;
    real detections contribute at the misalignment rate.
    """
    total = yield_n(photon_number, config)
    if total <= 0.0:
        return 0.0
    eta_n = 1.0 - (1.0 - config.transmittance) ** photon_number
    return (E_DARK * config.dark_count_rate + config.misalignment * eta_n) / total


def gain(intensity: float, config: ChannelConfig) -> float:
    """Overall gain Q_mu: probability any given pulse yields a click.

    Summing the Poisson mixture in closed form gives
    Q_mu = Y_0 + 1 - exp(-eta mu), which is exact -- no truncation of the
    photon-number sum is involved.
    """
    if intensity < 0:
        msg = f"intensity must be non-negative, got {intensity}"
        raise ValueError(msg)
    y0 = config.dark_count_rate
    return (
        y0
        + 1.0
        - math.exp(-config.transmittance * intensity)
        - y0 * (1.0 - math.exp(-config.transmittance * intensity))
    )


def quantum_bit_error_rate(intensity: float, config: ChannelConfig) -> float:
    """Measured QBER E_mu for a given intensity.

    E_mu Q_mu = e_0 Y_0 + e_d (1 - exp(-eta mu)), again in closed form.
    """
    total = gain(intensity, config)
    if total <= 0.0:
        return 0.0
    detected = 1.0 - math.exp(-config.transmittance * intensity)
    return (E_DARK * config.dark_count_rate + config.misalignment * detected) / total


def photon_number_distribution(intensity: float, max_n: int = 12) -> Array:
    """Poisson P(n | mu) for a phase-randomised coherent pulse."""
    n = np.arange(max_n + 1)
    with np.errstate(over="ignore"):
        probabilities = (
            np.exp(-intensity) * intensity**n / np.array([math.factorial(int(k)) for k in n])
        )
    return probabilities


def multiphoton_fraction(intensity: float) -> float:
    """Share of non-empty pulses carrying more than one photon.

    This is what a photon-number-splitting attacker exploits, and it is the
    reason weak coherent pulses need decoy states at all.
    """
    if intensity <= 0.0:
        return 0.0
    non_empty = 1.0 - math.exp(-intensity)
    single = intensity * math.exp(-intensity)
    if non_empty <= 0.0:
        return 0.0
    return (non_empty - single) / non_empty
