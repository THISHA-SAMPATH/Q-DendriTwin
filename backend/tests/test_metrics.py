"""Evaluation metrics."""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.metrics import (
    Interval,
    accuracy,
    balanced_accuracy,
    bootstrap_interval,
    roc_auc,
    sensitivity_specificity,
)


def test_auc_of_a_perfect_ranking_is_one() -> None:
    assert roc_auc(np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9])) == pytest.approx(1.0)


def test_auc_of_a_reversed_ranking_is_zero() -> None:
    assert roc_auc(np.array([0, 0, 1, 1]), np.array([0.9, 0.8, 0.2, 0.1])) == pytest.approx(0.0)


def test_auc_of_constant_scores_is_one_half() -> None:
    """Every pair is tied, so the ranking carries no information."""
    assert roc_auc(np.array([0, 1, 0, 1]), np.array([0.5] * 4)) == pytest.approx(0.5)


def test_auc_matches_a_brute_force_pair_count() -> None:
    rng = np.random.default_rng(0)
    y = (rng.random(60) > 0.5).astype(np.float64)
    score = rng.random(60)
    positives = score[y == 1]
    negatives = score[y == 0]
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in positives for n in negatives)
    expected = wins / (positives.size * negatives.size)
    assert roc_auc(y, score) == pytest.approx(expected)


def test_auc_is_undefined_with_one_class() -> None:
    assert np.isnan(roc_auc(np.ones(5), np.random.default_rng(0).random(5)))


def test_balanced_accuracy_penalises_a_majority_only_predictor() -> None:
    y = np.array([0] * 90 + [1] * 10, dtype=np.float64)
    predicted = np.zeros(100)
    assert accuracy(y, predicted) == pytest.approx(0.90)
    assert balanced_accuracy(y, predicted) == pytest.approx(0.50)


def test_sensitivity_and_specificity() -> None:
    y = np.array([1, 1, 0, 0], dtype=np.float64)
    predicted = np.array([1, 0, 0, 0], dtype=np.float64)
    sensitivity, specificity = sensitivity_specificity(y, predicted)
    assert sensitivity == pytest.approx(0.5)
    assert specificity == pytest.approx(1.0)


def test_bootstrap_brackets_its_point_estimate() -> None:
    rng = np.random.default_rng(1)
    y = (rng.random(200) > 0.5).astype(np.float64)
    proba = np.clip(y * 0.7 + rng.normal(0, 0.25, 200), 0, 1)
    interval = bootstrap_interval(y, proba, "accuracy", n_resamples=400)
    assert interval.low <= interval.point <= interval.high


def test_bootstrap_is_reproducible() -> None:
    rng = np.random.default_rng(2)
    y = (rng.random(100) > 0.5).astype(np.float64)
    proba = rng.random(100)
    first = bootstrap_interval(y, proba, "roc_auc", n_resamples=200)
    second = bootstrap_interval(y, proba, "roc_auc", n_resamples=200)
    assert (first.low, first.high) == (second.low, second.high)


def test_bootstrap_rejects_an_unknown_metric() -> None:
    with pytest.raises(ValueError, match="unknown metric"):
        bootstrap_interval(np.ones(4), np.ones(4), "f1")


def test_interval_overlap() -> None:
    assert Interval(0.7, 0.6, 0.8).overlaps(Interval(0.75, 0.7, 0.9))
    assert not Interval(0.7, 0.6, 0.8).overlaps(Interval(0.95, 0.9, 1.0))


def test_a_wider_interval_comes_from_less_data() -> None:
    """The point of reporting intervals: small samples must look uncertain."""
    rng = np.random.default_rng(3)
    y_small = (rng.random(30) > 0.5).astype(np.float64)
    y_large = (rng.random(600) > 0.5).astype(np.float64)
    small = bootstrap_interval(y_small, rng.random(30), "accuracy", n_resamples=400)
    large = bootstrap_interval(y_large, rng.random(600), "accuracy", n_resamples=400)
    assert (small.high - small.low) > (large.high - large.low)


# -- bootstrap over a vector of per-case scores ---------------------------------


def test_mean_interval_brackets_the_mean():
    from modules.dendritic.metrics import bootstrap_mean_interval

    values = np.array([0.5, 0.6, 0.7, 0.8, 0.9])
    interval = bootstrap_mean_interval(values, n_resamples=500, seed=1)
    assert interval.low <= interval.point <= interval.high
    assert interval.point == pytest.approx(0.7)


def test_mean_interval_is_tight_on_constant_values():
    from modules.dendritic.metrics import bootstrap_mean_interval

    interval = bootstrap_mean_interval(np.full(20, 0.42), n_resamples=400, seed=2)
    assert interval.low == pytest.approx(0.42)
    assert interval.high == pytest.approx(0.42)


def test_mean_interval_drops_nans():
    """HD95 is NaN on empty masks; those cases must not poison the mean."""
    from modules.dendritic.metrics import bootstrap_mean_interval

    values = np.array([1.0, 2.0, np.nan, 3.0, np.nan])
    interval = bootstrap_mean_interval(values, n_resamples=400, seed=3)
    assert interval.point == pytest.approx(2.0)


def test_mean_interval_on_all_nan_is_nan_not_an_exception():
    from modules.dendritic.metrics import bootstrap_mean_interval

    interval = bootstrap_mean_interval(np.array([np.nan, np.nan]), n_resamples=10)
    assert np.isnan(interval.point)


def test_mean_interval_widens_with_spread():
    from modules.dendritic.metrics import bootstrap_mean_interval

    tight = bootstrap_mean_interval(np.array([0.5] * 10 + [0.52] * 10), seed=4)
    wide = bootstrap_mean_interval(np.array([0.1] * 10 + [0.9] * 10), seed=4)
    assert (wide.high - wide.low) > (tight.high - tight.low)


def test_mean_interval_is_reproducible():
    from modules.dendritic.metrics import bootstrap_mean_interval

    values = np.linspace(0, 1, 30)
    a = bootstrap_mean_interval(values, seed=11)
    b = bootstrap_mean_interval(values, seed=11)
    assert (a.point, a.low, a.high) == (b.point, b.low, b.high)
