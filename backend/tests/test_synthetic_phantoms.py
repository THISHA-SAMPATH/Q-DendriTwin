"""The phantom generator.

These tests guard the properties the benchmark depends on: the label is the
intended DNF, the traits overlap so the task is not trivially separable, and
generation is reproducible.
"""

from __future__ import annotations

import numpy as np

from modules.dendritic.features import FEATURE_NAMES, extract_features
from modules.dendritic.synthetic import (
    PhantomConfig,
    Traits,
    generate_dataset,
    generate_phantom,
)


def test_label_is_the_intended_disjunction_of_conjunctions() -> None:
    assert Traits(True, True, False, False).label == 1
    assert Traits(False, False, True, True).label == 1
    assert Traits(True, False, True, False).label == 0
    assert Traits(False, True, False, True).label == 0
    assert Traits(False, False, False, False).label == 0
    assert Traits(True, True, True, True).label == 1


def test_label_is_not_linearly_separable_in_trait_space() -> None:
    """(a AND b) OR (c AND d) is XOR-like: no single hyperplane fits it.

    Checked by brute force over the 16 trait combinations, so a linear model
    provably cannot reach 100% however many features it is handed.
    """
    import itertools

    points = [
        (np.array(combo, dtype=float), Traits(*map(bool, combo)).label)
        for combo in itertools.product([0, 1], repeat=4)
    ]
    x = np.array([p for p, _ in points])
    y = np.array([label for _, label in points], dtype=float)

    # A perceptron on a separable set converges; here it must fail to separate.
    weights = np.zeros(4)
    bias = 0.0
    for _ in range(2000):
        errors = 0
        for row, target in zip(x, y, strict=True):
            prediction = 1.0 if row @ weights + bias > 0 else 0.0
            if prediction != target:
                weights += (target - prediction) * row
                bias += target - prediction
                errors += 1
        if errors == 0:
            break
    predictions = ((x @ weights + bias) > 0).astype(float)
    assert not np.array_equal(predictions, y), "trait space should not be separable"


def test_image_and_mask_are_well_formed() -> None:
    rng = np.random.default_rng(0)
    phantom = generate_phantom(rng, traits=Traits(True, True, False, False))
    assert phantom.image.shape == (128, 128)
    assert phantom.mask.shape == phantom.image.shape
    assert phantom.image.min() >= 0.0
    assert phantom.image.max() <= 1.0
    assert phantom.mask.any()
    assert phantom.label == 1


def test_generation_is_reproducible_for_a_seed() -> None:
    first = generate_dataset(6, seed=42)
    second = generate_dataset(6, seed=42)
    for a, b in zip(first, second, strict=True):
        assert np.array_equal(a.image, b.image)
        assert a.label == b.label


def test_a_different_seed_gives_different_phantoms() -> None:
    assert not np.array_equal(
        generate_dataset(3, seed=1)[0].image, generate_dataset(3, seed=2)[0].image
    )


def test_traits_are_recorded_on_every_phantom() -> None:
    phantom = generate_phantom(np.random.default_rng(0))
    for trait in ("irregular_margin", "hypoechoic", "taller_than_wide", "posterior_shadow"):
        assert trait in phantom.parameters


def test_no_single_feature_separates_the_classes() -> None:
    """The property that keeps the benchmark from saturating.

    An earlier generator drew each class from disjoint parameter ranges, and a
    single threshold on echo_mean reached 0.994 accuracy. If any feature here
    exceeds 0.85, the benchmark has regressed and no comparison run on it means
    anything.
    """
    phantoms = generate_dataset(200, seed=11)
    x = np.array(
        [[extract_features(p.image, p.mask)[n] for n in FEATURE_NAMES] for p in phantoms]
    )
    y = np.array([p.label for p in phantoms])

    best = 0.0
    for column in range(x.shape[1]):
        for threshold in np.quantile(x[:, column], np.linspace(0.05, 0.95, 25)):
            above = (x[:, column] > threshold).astype(int)
            best = max(best, (above == y).mean(), (1 - above == y).mean())
    assert best < 0.85, f"a single feature reaches {best:.3f}; the benchmark is too easy"


def test_both_classes_are_represented() -> None:
    labels = np.array([p.label for p in generate_dataset(120, seed=5)])
    assert 0.2 < labels.mean() < 0.8


def test_phantom_size_is_configurable() -> None:
    phantom = generate_phantom(np.random.default_rng(0), config=PhantomConfig(size=64))
    assert phantom.image.shape == (64, 64)
