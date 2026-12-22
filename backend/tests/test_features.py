"""Radiomic feature extraction."""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.features import (
    FEATURE_NAMES,
    FEATURE_SPECS,
    N_FEATURES,
    extract_features,
    features_to_vector,
)


def _disc(size: int = 128, radius: int = 30, fill: float = 0.15, background: float = 0.45):
    image = np.full((size, size), background, dtype=np.float64)
    rows, cols = np.mgrid[0:size, 0:size]
    mask = ((rows - size // 2) ** 2 + (cols - size // 2) ** 2) < radius**2
    image[mask] = fill
    return image, mask


def test_eighteen_features_with_unique_names() -> None:
    assert N_FEATURES == 18
    assert len(set(FEATURE_NAMES)) == N_FEATURES


def test_every_spec_has_a_usable_range() -> None:
    for spec in FEATURE_SPECS:
        assert spec.high > spec.low, f"{spec.name} has an empty range"
        assert spec.description.strip()


def test_all_features_land_in_the_unit_interval() -> None:
    image, mask = _disc()
    values = extract_features(image, mask)
    assert set(values) == set(FEATURE_NAMES)
    for name, value in values.items():
        assert 0.0 <= value <= 1.0, f"{name} = {value} is outside [0, 1]"


def test_an_empty_mask_returns_zeros_rather_than_raising() -> None:
    """A segmenter that finds nothing is a legitimate outcome."""
    image, _ = _disc()
    values = extract_features(image, np.zeros(image.shape, dtype=bool))
    assert set(values.values()) == {0.0}


def test_mismatched_shapes_are_rejected() -> None:
    image, _ = _disc()
    with pytest.raises(ValueError, match="does not match"):
        extract_features(image, np.zeros((8, 8), dtype=bool))


def test_a_non_2d_image_is_rejected() -> None:
    with pytest.raises(ValueError, match="2D"):
        extract_features(np.zeros((4, 4, 3)), np.zeros((4, 4), dtype=bool))


def test_a_perfect_disc_is_maximally_circular() -> None:
    image, mask = _disc()
    raw = extract_features(image, mask, scaled=False)
    assert raw["circularity"] > 0.95
    assert raw["elongation"] > 0.95


def test_a_uniform_fill_has_no_internal_variation() -> None:
    image, mask = _disc()
    raw = extract_features(image, mask, scaled=False)
    assert raw["echo_sd"] == pytest.approx(0.0, abs=1e-12)


def test_glcm_contrast_is_nonzero_on_a_textured_patch() -> None:
    """Regression: the offset slicing silently skipped every offset and the
    feature was identically zero on all inputs."""
    rng = np.random.default_rng(0)
    size = 64
    image = rng.uniform(0.0, 1.0, size=(size, size))
    rows, cols = np.mgrid[0:size, 0:size]
    mask = ((rows - 32) ** 2 + (cols - 32) ** 2) < 400
    raw = extract_features(image, mask, scaled=False)
    assert raw["contrast_glcm"] > 0.01


def test_glcm_contrast_is_zero_on_a_genuinely_flat_patch() -> None:
    """A uniform region has no co-occurrence contrast.

    The patch is the mask's bounding box, so a disc on a different background
    still shows contrast at its edge; the mask here covers the whole image.
    """
    image = np.full((64, 64), 0.3, dtype=np.float64)
    mask = np.ones((64, 64), dtype=bool)
    assert extract_features(image, mask, scaled=False)["contrast_glcm"] == pytest.approx(0.0)


def test_a_hypoechoic_lesion_reads_darker_than_a_bright_one() -> None:
    dark, mask = _disc(fill=0.12)
    bright, _ = _disc(fill=0.34)
    assert (
        extract_features(dark, mask, scaled=False)["echo_mean"]
        < extract_features(bright, mask, scaled=False)["echo_mean"]
    )


def test_a_tall_mask_reads_taller_than_a_wide_one() -> None:
    size = 128
    rows, cols = np.mgrid[0:size, 0:size]
    image = np.full((size, size), 0.45)
    tall = ((rows - 64) ** 2 / 40**2 + (cols - 64) ** 2 / 20**2) < 1
    wide = ((rows - 64) ** 2 / 20**2 + (cols - 64) ** 2 / 40**2) < 1
    tall_ratio = extract_features(image, tall, scaled=False)["height_width_ratio"]
    wide_ratio = extract_features(image, wide, scaled=False)["height_width_ratio"]
    assert tall_ratio > 1.5
    assert wide_ratio < 0.7


def test_scaling_clips_rather_than_extrapolating() -> None:
    spec = FEATURE_SPECS[0]
    assert spec.scale(spec.low - 100.0) == 0.0
    assert spec.scale(spec.high + 100.0) == 1.0


def test_scaling_handles_non_finite_input() -> None:
    assert FEATURE_SPECS[0].scale(float("nan")) == 0.0
    assert FEATURE_SPECS[0].scale(float("inf")) == 0.0


def test_vector_order_matches_the_declared_name_order() -> None:
    image, mask = _disc()
    values = extract_features(image, mask)
    vector = features_to_vector(values)
    assert vector.shape == (N_FEATURES,)
    assert vector[3] == pytest.approx(values[FEATURE_NAMES[3]])


def test_extraction_is_deterministic() -> None:
    image, mask = _disc()
    assert extract_features(image, mask) == extract_features(image, mask)
