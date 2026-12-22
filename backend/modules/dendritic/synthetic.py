"""Synthetic lesion phantoms.

**This is not ultrasound data.** It is a parametric phantom generator whose
output carries provenance SYNTHETIC everywhere it surfaces. It exists so the
pipeline — features, model, pruning, rule extraction, serving — can be built and
tested before the BUSI dataset is on disk, and so the test suite never depends
on a download.

What it establishes: that the implementation works, end to end, on data whose
ground truth is known by construction.

**The label is a disjunction of conjunctions, by design.** A phantom is
"malignant-like" iff

    (irregular_margin AND hypoechoic) OR (taller_than_wide AND posterior_shadow)

over four independent binary traits, each expressed through *overlapping*
continuous parameter ranges so that no single feature separates the classes.
This is deliberately a function the dendritic model represents natively — its
branches are conjunctions, OR-ed at the membrane — and that is a bias in the
benchmark's favour, which any reading of the results has to account for. It
demonstrates that the mechanism works; it is not evidence of superiority on
real data, where the true decision function is unknown and almost certainly not
a clean two-term DNF.

An earlier version drew each class's parameters from disjoint ranges. That made
the task trivially linearly separable: logistic regression with 19 parameters
reached 1.000 accuracy and a depth-3 tree reached 0.994 from the single
condition `echo_mean <= 0.481`. A saturated benchmark cannot discriminate
between models, so the generator was rebuilt around overlapping traits.

What it does **not** establish: anything about real tissue, real scanners, or
clinical performance. The generator encodes BI-RADS-flavoured distinctions
(margin, orientation, echo pattern, posterior features) that are drawn from the
descriptive literature, which means a model trained on it is learning the
generator's own assumptions. Numbers from this data are **never** a result about
breast ultrasound, and a figure measured here may not survive contact with BUSI.

The speckle model is multiplicative Rayleigh noise. Real B-mode speckle is
correlated and depth-dependent; this is not.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
BoolArray = NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class Phantom:
    image: Array
    mask: BoolArray
    label: int
    """1 = malignant-like, 0 = benign-like. Known by construction."""
    parameters: dict[str, float]


@dataclass(frozen=True, slots=True)
class PhantomConfig:
    size: int = 128
    speckle: float = 0.22
    background: float = 0.42


def _radial_boundary(
    rng: np.random.Generator,
    *,
    n_angles: int,
    base_radius: float,
    roughness: float,
    n_lobes: int,
) -> Array:
    """A closed boundary as radius against angle.

    Low-frequency lobes give the gross shape; a high-frequency term gives
    spiculation. Both are smoothed circularly so the contour stays closed and
    continuous.
    """
    angles = np.linspace(0.0, 2.0 * np.pi, n_angles, endpoint=False)
    radius = np.full(n_angles, base_radius)

    for harmonic in range(2, 2 + n_lobes):
        amplitude = roughness * base_radius * rng.uniform(0.2, 0.6) / harmonic
        radius += amplitude * np.sin(harmonic * angles + rng.uniform(0, 2 * np.pi))

    if roughness > 0.25:  # spiculation, malignant-like only
        spikes = roughness * base_radius * 0.25 * rng.standard_normal(n_angles)
        kernel = np.array([0.25, 0.5, 0.25])
        spikes = np.convolve(np.r_[spikes[-1:], spikes, spikes[:1]], kernel, mode="same")[1:-1]
        radius += spikes

    return np.clip(radius, base_radius * 0.35, base_radius * 1.9)


@dataclass(frozen=True, slots=True)
class Traits:
    """The four independent binary traits the label is built from."""

    irregular_margin: bool
    hypoechoic: bool
    taller_than_wide: bool
    posterior_shadow: bool

    @property
    def label(self) -> int:
        """(irregular AND hypoechoic) OR (taller AND shadow).

        Not linearly separable in trait space, so a linear model cannot fit it
        exactly however many features it is given.
        """
        return int(
            (self.irregular_margin and self.hypoechoic)
            or (self.taller_than_wide and self.posterior_shadow)
        )

    def as_dict(self) -> dict[str, float]:
        return {
            "irregular_margin": float(self.irregular_margin),
            "hypoechoic": float(self.hypoechoic),
            "taller_than_wide": float(self.taller_than_wide),
            "posterior_shadow": float(self.posterior_shadow),
        }


def sample_traits(rng: np.random.Generator, *, probability: float = 0.5) -> Traits:
    draw = rng.random(4) < probability
    return Traits(bool(draw[0]), bool(draw[1]), bool(draw[2]), bool(draw[3]))


def generate_phantom(
    rng: np.random.Generator,
    *,
    traits: Traits | None = None,
    config: PhantomConfig | None = None,
) -> Phantom:
    """Render one phantom from its traits.

    Each trait shifts its parameter's distribution but the two distributions
    **overlap**, so a feature derived from that parameter is informative without
    being decisive. The overlap is what keeps the benchmark from saturating.
    """
    config = config or PhantomConfig()
    traits = traits if traits is not None else sample_traits(rng)
    size = config.size
    centre = size / 2.0

    # Overlapping ranges: present vs absent share most of their support.
    roughness = rng.uniform(0.20, 0.55) if traits.irregular_margin else rng.uniform(0.02, 0.32)
    edge_blur = rng.uniform(1.0, 2.6) if traits.irregular_margin else rng.uniform(0.5, 1.8)
    n_lobes = int(rng.integers(3, 6)) if traits.irregular_margin else int(rng.integers(1, 4))

    echo_level = rng.uniform(0.10, 0.27) if traits.hypoechoic else rng.uniform(0.19, 0.36)
    heterogeneity = rng.uniform(0.05, 0.14) if traits.hypoechoic else rng.uniform(0.02, 0.09)

    vertical_stretch = (
        rng.uniform(0.95, 1.45) if traits.taller_than_wide else rng.uniform(0.60, 1.05)
    )

    posterior = rng.uniform(0.55, 1.02) if traits.posterior_shadow else rng.uniform(0.92, 1.35)

    base_radius = rng.uniform(0.12, 0.22) * size

    n_angles = 360
    radius_profile = _radial_boundary(
        rng, n_angles=n_angles, base_radius=base_radius, roughness=roughness, n_lobes=n_lobes
    )

    rows, cols = np.mgrid[0:size, 0:size].astype(np.float64)
    dy = (rows - centre) / vertical_stretch
    dx = cols - centre
    distance = np.sqrt(dy**2 + dx**2)
    angle = np.mod(np.arctan2(dy, dx), 2.0 * np.pi)
    index = np.minimum((angle / (2.0 * np.pi) * n_angles).astype(np.int64), n_angles - 1)
    boundary_radius = radius_profile[index]

    mask: BoolArray = distance <= boundary_radius

    image = np.full((size, size), config.background, dtype=np.float64)

    softness = np.clip((boundary_radius - distance) / edge_blur, 0.0, 1.0)
    image = image * (1.0 - softness) + echo_level * softness
    image += heterogeneity * rng.standard_normal((size, size)) * softness

    occupied = mask.any(axis=0)
    if occupied.any():
        lowest = int(np.nonzero(mask.any(axis=1))[0].max())
        band_end = min(size, lowest + int(base_radius * 1.3))
        if band_end > lowest + 1:
            band = np.s_[lowest + 1 : band_end, :]
            column_weight = occupied.astype(np.float64)[None, :]
            depth = np.linspace(1.0, 0.0, band_end - lowest - 1)[:, None]
            image[band] *= 1.0 + (posterior - 1.0) * depth * column_weight

    speckle = rng.rayleigh(scale=1.0, size=(size, size))
    speckle /= speckle.mean()
    image *= 1.0 + config.speckle * (speckle - 1.0)
    image = np.clip(image, 0.0, 1.0)

    return Phantom(
        image=image,
        mask=mask,
        label=traits.label,
        parameters={
            **traits.as_dict(),
            "base_radius": float(base_radius),
            "roughness": float(roughness),
            "vertical_stretch": float(vertical_stretch),
            "echo_level": float(echo_level),
            "posterior": float(posterior),
            "edge_blur": float(edge_blur),
        },
    )


def generate_dataset(
    n_samples: int,
    *,
    seed: int = 20261222,
    config: PhantomConfig | None = None,
) -> list[Phantom]:
    """A reproducible set of phantoms, deterministic for a given seed."""
    config = config or PhantomConfig()
    rng = np.random.default_rng(seed)
    return [generate_phantom(rng, config=config) for _ in range(n_samples)]
