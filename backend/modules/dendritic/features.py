"""Radiomic feature extraction.

Eighteen features computed from an image and its lesion mask. These are the
dendritic model's input (ADR-0007): the blueprint's own worked example — "IF
margin_irregularity > 0.7 AND echo_pattern < 0.3 THEN ..." — already assumes
feature-level input, so this is the formulation the blueprint describes rather
than a departure from it.

**Every feature is scaled to [0, 1] by a fixed, documented range, never by a
range fitted to the data.** A fitted scaler would make every extracted rule
threshold meaningless outside the exact dataset it was fitted on, and the whole
point of the rules is that a reader can interpret the numbers.

The ranges in `FEATURE_SPECS` were set from the 1st and 99th percentiles of 120
synthetic phantoms generated with seed 7 — a different seed from any training
or evaluation set, so they leak no label information. They are nonetheless
calibrated **to the phantom generator**, and will need recalibrating against
real data before any figure measured here transfers to BUSI. Until then, a
feature's absolute value is meaningful only relative to this generator.

Implemented with NumPy and Pillow only. scikit-image and OpenCV would each give
better texture and shape descriptors, and neither is installed: the API
environment is deliberately 202 MB (ADR-0002). Where that costs accuracy it is
noted on the feature.

The BI-RADS-flavoured names describe what each number measures. They do **not**
mean the feature is a validated BI-RADS descriptor; none of this is clinically
validated.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class FeatureSpec:
    """One feature, with the fixed range used to scale it."""

    name: str
    description: str
    low: float
    high: float
    group: str

    def scale(self, raw: float) -> float:
        if not np.isfinite(raw):
            return 0.0
        span = self.high - self.low
        if span <= 0:
            return 0.0
        return float(np.clip((raw - self.low) / span, 0.0, 1.0))


FEATURE_SPECS: tuple[FeatureSpec, ...] = (
    # --- first-order intensity, inside the mask -----------------------------
    FeatureSpec(
        "echo_mean", "Mean lesion intensity. Low means hypoechoic.", 0.1, 0.4, "intensity"
    ),
    FeatureSpec(
        "echo_sd", "Intensity standard deviation inside the lesion.", 0.03, 0.16, "intensity"
    ),
    FeatureSpec(
        "echo_skew", "Intensity skewness, shifted so 0.5 is symmetric.", -1.0, 2.0, "intensity"
    ),
    FeatureSpec(
        "echo_kurtosis", "Excess kurtosis of lesion intensity.", -1.0, 3.0, "intensity"
    ),
    FeatureSpec(
        "echo_entropy",
        "Shannon entropy of the 32-bin intensity histogram.",
        2.2,
        4.2,
        "intensity",
    ),
    FeatureSpec("echo_uniformity", "Histogram angular second moment.", 0.05, 0.25, "intensity"),
    # --- shape ---------------------------------------------------------------
    FeatureSpec("area_fraction", "Lesion area as a fraction of the image.", 0.0, 0.25, "shape"),
    FeatureSpec(
        "circularity", "4*pi*area / perimeter^2. 1.0 is a perfect disc.", 0.2, 1.3, "shape"
    ),
    FeatureSpec("elongation", "Ratio of minor to major second-moment axis.", 0.5, 1.0, "shape"),
    FeatureSpec(
        "height_width_ratio",
        "Taller-than-wide orientation. >1 is a malignant sign.",
        0.5,
        1.8,
        "shape",
    ),
    FeatureSpec("extent", "Lesion area divided by its bounding-box area.", 0.5, 0.9, "shape"),
    FeatureSpec(
        "perimeter_roughness",
        "Perimeter divided by that of an equal-area disc.",
        0.85,
        2.3,
        "shape",
    ),
    # --- margin --------------------------------------------------------------
    FeatureSpec(
        "margin_gradient",
        "Mean intensity gradient on the lesion boundary.",
        0.04,
        0.17,
        "margin",
    ),
    FeatureSpec(
        "margin_irregularity",
        "Standard deviation of the boundary radius.",
        0.02,
        0.22,
        "margin",
    ),
    FeatureSpec(
        "margin_definition", "Boundary gradient divided by its own spread.", 1.4, 3.6, "margin"
    ),
    # --- acoustic ------------------------------------------------------------
    FeatureSpec(
        "posterior_ratio",
        "Intensity below the lesion over lesion intensity.",
        1.1,
        2.6,
        "acoustic",
    ),
    FeatureSpec(
        "lesion_to_background",
        "Lesion intensity over surrounding intensity.",
        0.25,
        0.95,
        "acoustic",
    ),
    FeatureSpec(
        "contrast_glcm",
        "Grey-level co-occurrence contrast, 4 offsets averaged.",
        0.0,
        0.08,
        "texture",
    ),
)

FEATURE_NAMES: list[str] = [spec.name for spec in FEATURE_SPECS]
N_FEATURES: int = len(FEATURE_SPECS)


def _histogram_stats(values: Array, bins: int = 32) -> tuple[float, float]:
    counts, _ = np.histogram(values, bins=bins, range=(0.0, 1.0))
    total = counts.sum()
    if total == 0:
        return 0.0, 0.0
    probability = counts / total
    nonzero = probability[probability > 0]
    entropy = float(-(nonzero * np.log2(nonzero)).sum())
    uniformity = float((probability**2).sum())
    return entropy, uniformity


def _perimeter(mask: NDArray[np.bool_]) -> float:
    """Boundary pixel count via 4-neighbour erosion.

    A chain-code perimeter would be more faithful; this over-estimates a
    diagonal boundary by up to sqrt(2). `perimeter_roughness` and `circularity`
    inherit that bias, which is consistent across samples and therefore does not
    distort a comparison, but does make the absolute values approximate.
    """
    if not mask.any():
        return 0.0
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    interior = (
        padded[1:-1, 1:-1]
        & padded[:-2, 1:-1]
        & padded[2:, 1:-1]
        & padded[1:-1, :-2]
        & padded[1:-1, 2:]
    )
    return float(mask.sum() - interior.sum())


def _boundary_mask(mask: NDArray[np.bool_]) -> NDArray[np.bool_]:
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    interior = (
        padded[1:-1, 1:-1]
        & padded[:-2, 1:-1]
        & padded[2:, 1:-1]
        & padded[1:-1, :-2]
        & padded[1:-1, 2:]
    )
    return mask & ~interior


def _gradient_magnitude(image: Array) -> Array:
    """Central-difference gradient magnitude. No scipy, so done with slices."""
    gy = np.zeros_like(image)
    gx = np.zeros_like(image)
    gy[1:-1, :] = (image[2:, :] - image[:-2, :]) * 0.5
    gx[:, 1:-1] = (image[:, 2:] - image[:, :-2]) * 0.5
    return np.sqrt(gy**2 + gx**2)


def _second_moments(mask: NDArray[np.bool_]) -> tuple[float, float]:
    """Return (elongation, height/width) from the mask's second moments."""
    rows, cols = np.nonzero(mask)
    if rows.size < 3:
        return 0.0, 1.0
    row_centred = rows - rows.mean()
    col_centred = cols - cols.mean()
    covariance = np.cov(np.stack([row_centred, col_centred]))
    eigenvalues = np.linalg.eigvalsh(covariance)
    eigenvalues = np.clip(eigenvalues, 0.0, None)
    major = float(np.sqrt(eigenvalues[-1]))
    minor = float(np.sqrt(eigenvalues[0]))
    elongation = minor / major if major > 0 else 0.0

    height = float(rows.max() - rows.min() + 1)
    width = float(cols.max() - cols.min() + 1)
    return elongation, height / width if width > 0 else 1.0


def _glcm_contrast(patch: Array, levels: int = 16) -> float:
    """Co-occurrence contrast averaged over four unit offsets.

    Normalised by (levels - 1)^2 so the value does not depend on the
    quantisation level count.
    """
    if patch.size < 4:
        return 0.0
    quantised = np.clip((patch * (levels - 1)).round().astype(np.int64), 0, levels - 1)
    offsets = ((0, 1), (1, 0), (1, 1), (1, -1))
    height, width = quantised.shape
    contrasts = []
    for dy, dx in offsets:
        y0, y1 = max(0, -dy), height - max(0, dy)
        x0, x1 = max(0, -dx), width - max(0, dx)
        if y1 <= y0 or x1 <= x0:
            continue
        a = quantised[y0:y1, x0:x1].astype(np.float64)
        b = quantised[y0 + dy : y1 + dy, x0 + dx : x1 + dx].astype(np.float64)
        contrasts.append(float(np.mean((a - b) ** 2)))
    if not contrasts:
        return 0.0
    return float(np.mean(contrasts)) / ((levels - 1) ** 2)


def extract_features(
    image: Array,
    mask: NDArray[np.bool_],
    *,
    scaled: bool = True,
) -> dict[str, float]:
    """Compute the eighteen features from one image and its mask.

    `image` must be 2D with values in [0, 1]. `mask` must have the same shape.
    An empty mask returns all zeros rather than raising: a segmenter that finds
    nothing is a legitimate outcome, and the caller sees `area_fraction == 0`.
    """
    image = np.asarray(image, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)

    if image.ndim != 2:
        msg = f"expected a 2D image, got shape {image.shape}"
        raise ValueError(msg)
    if image.shape != mask.shape:
        msg = f"image shape {image.shape} does not match mask shape {mask.shape}"
        raise ValueError(msg)

    raw: dict[str, float] = dict.fromkeys(FEATURE_NAMES, 0.0)

    if not mask.any():
        return dict.fromkeys(FEATURE_NAMES, 0.0) if scaled else raw

    inside = image[mask]
    outside_ring = image[~mask]

    mean = float(inside.mean())
    sd = float(inside.std())
    raw["echo_mean"] = mean
    raw["echo_sd"] = sd
    if sd > 1e-9:
        centred = (inside - mean) / sd
        raw["echo_skew"] = float(np.mean(centred**3))
        raw["echo_kurtosis"] = float(np.mean(centred**4) - 3.0)
    entropy, uniformity = _histogram_stats(inside)
    raw["echo_entropy"] = entropy
    raw["echo_uniformity"] = uniformity

    area = float(mask.sum())
    perimeter = _perimeter(mask)
    raw["area_fraction"] = area / mask.size
    if perimeter > 0:
        raw["circularity"] = float(4.0 * np.pi * area / (perimeter**2))
        equivalent = 2.0 * np.sqrt(np.pi * area)
        raw["perimeter_roughness"] = perimeter / equivalent if equivalent > 0 else 1.0

    elongation, height_width = _second_moments(mask)
    raw["elongation"] = elongation
    raw["height_width_ratio"] = height_width

    rows, cols = np.nonzero(mask)
    box = (rows.max() - rows.min() + 1) * (cols.max() - cols.min() + 1)
    raw["extent"] = area / box if box > 0 else 0.0

    boundary = _boundary_mask(mask)
    gradient = _gradient_magnitude(image)
    if boundary.any():
        boundary_gradient = gradient[boundary]
        raw["margin_gradient"] = float(boundary_gradient.mean())
        spread = float(boundary_gradient.std())
        raw["margin_definition"] = (
            float(boundary_gradient.mean() / spread) if spread > 1e-9 else 0.0
        )
        centre_row, centre_col = rows.mean(), cols.mean()
        b_rows, b_cols = np.nonzero(boundary)
        radii = np.sqrt((b_rows - centre_row) ** 2 + (b_cols - centre_col) ** 2)
        raw["margin_irregularity"] = (
            float(radii.std() / radii.mean()) if radii.mean() > 1e-9 else 0.0
        )

    # Acoustic shadowing: the band directly beneath the lesion, same columns.
    below_top = int(rows.max()) + 1
    below_bottom = min(
        image.shape[0], below_top + max(4, int(0.25 * (rows.max() - rows.min())))
    )
    if below_bottom > below_top:
        band = image[below_top:below_bottom, int(cols.min()) : int(cols.max()) + 1]
        if band.size:
            raw["posterior_ratio"] = float(band.mean() / mean) if mean > 1e-9 else 0.0

    if outside_ring.size:
        background = float(outside_ring.mean())
        raw["lesion_to_background"] = mean / background if background > 1e-9 else 0.0

    patch = image[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
    raw["contrast_glcm"] = _glcm_contrast(patch)

    if not scaled:
        return raw
    return {spec.name: spec.scale(raw[spec.name]) for spec in FEATURE_SPECS}


def features_to_vector(features: dict[str, float]) -> Array:
    return np.array([features[name] for name in FEATURE_NAMES], dtype=np.float64)
