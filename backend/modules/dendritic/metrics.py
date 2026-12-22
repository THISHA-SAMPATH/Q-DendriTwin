"""Evaluation metrics with uncertainty.

A single accuracy number on a few hundred samples says very little. Every
figure this project reports carries a bootstrap confidence interval, and
comparisons between models are judged on whether those intervals overlap.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Interval:
    point: float
    low: float
    high: float

    def __str__(self) -> str:
        return f"{self.point:.3f} [{self.low:.3f}, {self.high:.3f}]"

    def overlaps(self, other: Interval) -> bool:
        return not (self.high < other.low or other.high < self.low)


def roc_auc(y_true: Array, score: Array) -> float:
    """AUC via the rank-sum identity. Ties share their average rank."""
    y_true = np.asarray(y_true, dtype=np.float64)
    score = np.asarray(score, dtype=np.float64)
    n_positive = float((y_true == 1).sum())
    n_negative = float((y_true == 0).sum())
    if n_positive == 0 or n_negative == 0:
        return float("nan")

    order = np.argsort(score, kind="mergesort")
    ranks = np.empty_like(order, dtype=np.float64)
    ranks[order] = np.arange(1, score.size + 1, dtype=np.float64)

    # Average the ranks within each tied group.
    sorted_scores = score[order]
    start = 0
    for index in range(1, score.size + 1):
        if index == score.size or sorted_scores[index] != sorted_scores[start]:
            if index - start > 1:
                ranks[order[start:index]] = ranks[order[start:index]].mean()
            start = index

    rank_sum = ranks[y_true == 1].sum()
    return float((rank_sum - n_positive * (n_positive + 1) / 2.0) / (n_positive * n_negative))


def accuracy(y_true: Array, y_pred: Array) -> float:
    return float((np.asarray(y_true) == np.asarray(y_pred)).mean())


def balanced_accuracy(y_true: Array, y_pred: Array) -> float:
    """Mean of sensitivity and specificity.

    Reported alongside accuracy because the classes are not balanced, and plain
    accuracy on a 60/40 split rewards a model that ignores the minority class.
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    sensitivity = float((y_pred[y_true == 1] == 1).mean()) if (y_true == 1).any() else 0.0
    specificity = float((y_pred[y_true == 0] == 0).mean()) if (y_true == 0).any() else 0.0
    return 0.5 * (sensitivity + specificity)


def sensitivity_specificity(y_true: Array, y_pred: Array) -> tuple[float, float]:
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    sensitivity = (
        float((y_pred[y_true == 1] == 1).mean()) if (y_true == 1).any() else float("nan")
    )
    specificity = (
        float((y_pred[y_true == 0] == 0).mean()) if (y_true == 0).any() else float("nan")
    )
    return sensitivity, specificity


def bootstrap_interval(
    y_true: Array,
    prediction: Array,
    metric: str = "accuracy",
    *,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20261222,
) -> Interval:
    """Percentile bootstrap over the test set.

    Resamples the test set, not the training set, so the interval describes
    uncertainty in the estimate of performance, not variance across retraining.
    Run-to-run training variance is reported separately by averaging over seeds.
    """
    y_true = np.asarray(y_true, dtype=np.float64)
    prediction = np.asarray(prediction, dtype=np.float64)

    functions = {
        "accuracy": lambda t, p: accuracy(t, (p >= 0.5).astype(float)),
        "balanced_accuracy": lambda t, p: balanced_accuracy(t, (p >= 0.5).astype(float)),
        "roc_auc": roc_auc,
    }
    if metric not in functions:
        msg = f"unknown metric {metric!r}; expected one of {sorted(functions)}"
        raise ValueError(msg)
    function = functions[metric]

    point = float(function(y_true, prediction))

    rng = np.random.default_rng(seed)
    n = y_true.size
    samples = np.empty(n_resamples, dtype=np.float64)
    for index in range(n_resamples):
        picked = rng.integers(0, n, size=n)
        value = function(y_true[picked], prediction[picked])
        samples[index] = value if np.isfinite(value) else np.nan

    finite = samples[np.isfinite(samples)]
    if finite.size == 0:
        return Interval(point, float("nan"), float("nan"))

    alpha = (1.0 - confidence) / 2.0
    low, high = np.percentile(finite, [100 * alpha, 100 * (1 - alpha)])
    return Interval(point, float(low), float(high))


def bootstrap_mean_interval(
    values: Array,
    *,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20261222,
) -> Interval:
    """Percentile bootstrap over the mean of a vector of per-case scores.

    `bootstrap_interval` resamples (truth, prediction) pairs and recomputes a
    classification metric. That does not fit a per-case score such as Dice,
    where the metric is already computed per image and the quantity of interest
    is the mean over cases. Passing such a vector to `bootstrap_interval` is a
    type error, not a silent approximation.

    NaNs are dropped before resampling, and the count that remains is the
    caller's responsibility to report -- HD95 is undefined on empty masks, so a
    silently shrinking denominator would flatter the result.
    """
    values = np.asarray(values, dtype=np.float64)
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return Interval(float("nan"), float("nan"), float("nan"))

    point = float(finite.mean())
    rng = np.random.default_rng(seed)
    samples = np.empty(n_resamples, dtype=np.float64)
    for index in range(n_resamples):
        samples[index] = finite[rng.integers(0, finite.size, size=finite.size)].mean()

    alpha = (1.0 - confidence) / 2.0
    return Interval(
        point=point,
        low=float(np.percentile(samples, alpha * 100)),
        high=float(np.percentile(samples, (1.0 - alpha) * 100)),
    )
