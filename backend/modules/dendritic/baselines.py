"""Parameter-matched baselines (ADR-0008).

The blueprint claims a parameter reduction against ResNet-18. That comparison
is unfalsifiable: ResNet-18 operates on pixels and the dendritic model operates
on eighteen features, so the two are not solving the same problem and any ratio
between their parameter counts is arithmetic rather than evidence.

These baselines take the **same eighteen features** and are sized to the **same
parameter budget**, so a difference in accuracy is attributable to the model
rather than to capacity.

The decision tree is the one that matters most. It also produces readable
`IF ... THEN ...` rules, so it is the honest competitor to the dendritic model's
central selling point. If a depth-3 tree matches the extracted rule set, the
dendritic machinery has earned nothing, and the project should say so.

All three are plain NumPy. scikit-learn would be better tested and is not
installed (ADR-0002); for models this small the implementations are short enough
to verify directly, and `tests/test_baselines.py` checks them against closed-form
or brute-force answers.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


def _sigmoid(x: Array) -> Array:
    out = np.empty_like(x)
    positive = x >= 0
    out[positive] = 1.0 / (1.0 + np.exp(-x[positive]))
    exp_x = np.exp(x[~positive])
    out[~positive] = exp_x / (1.0 + exp_x)
    return out


class LogisticRegression:
    """Full-batch gradient descent with L2. 19 parameters at 18 features."""

    def __init__(
        self,
        n_features: int,
        *,
        learning_rate: float = 0.5,
        epochs: int = 800,
        l2: float = 1e-4,
        seed: int = 20261222,
    ) -> None:
        rng = np.random.default_rng(seed)
        self.w: Array = rng.normal(0.0, 0.01, size=n_features)
        self.b: float = 0.0
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.l2 = l2

    @property
    def n_parameters(self) -> int:
        return self.w.size + 1

    def fit(self, x: Array, y: Array) -> LogisticRegression:
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        n = y.size
        for _ in range(self.epochs):
            p = _sigmoid(x @ self.w + self.b)
            error = p - y
            self.w -= self.learning_rate * ((x.T @ error) / n + self.l2 * self.w)
            self.b -= self.learning_rate * float(error.mean())
        return self

    def predict_proba(self, x: Array) -> Array:
        return _sigmoid(np.asarray(x, dtype=np.float64) @ self.w + self.b)

    def predict(self, x: Array) -> NDArray[np.int_]:
        return (self.predict_proba(x) >= 0.5).astype(np.int_)


class MLP:
    """One hidden layer, tanh activation, sized to a parameter budget."""

    def __init__(
        self,
        n_features: int,
        hidden: int,
        *,
        learning_rate: float = 0.5,
        epochs: int = 800,
        seed: int = 20261222,
    ) -> None:
        rng = np.random.default_rng(seed)
        scale = np.sqrt(1.0 / n_features)
        self.w1: Array = rng.normal(0.0, scale, size=(n_features, hidden))
        self.b1: Array = np.zeros(hidden)
        self.w2: Array = rng.normal(0.0, np.sqrt(1.0 / hidden), size=hidden)
        self.b2: float = 0.0
        self.learning_rate = learning_rate
        self.epochs = epochs

    @staticmethod
    def hidden_for_budget(n_features: int, budget: int) -> int:
        """Largest hidden width whose parameter count fits `budget`.

        Count is n_features*h + h (layer 1) + h + 1 (layer 2).
        """
        return max(1, (budget - 1) // (n_features + 2))

    @property
    def n_parameters(self) -> int:
        return self.w1.size + self.b1.size + self.w2.size + 1

    def fit(self, x: Array, y: Array) -> MLP:
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        n = y.size
        for _ in range(self.epochs):
            pre = x @ self.w1 + self.b1
            hidden = np.tanh(pre)
            output = _sigmoid(hidden @ self.w2 + self.b2)

            d_out = (output - y) / n
            grad_w2 = hidden.T @ d_out
            grad_b2 = float(d_out.sum())
            d_hidden = np.outer(d_out, self.w2) * (1.0 - hidden**2)
            grad_w1 = x.T @ d_hidden
            grad_b1 = d_hidden.sum(axis=0)

            self.w2 -= self.learning_rate * grad_w2
            self.b2 -= self.learning_rate * grad_b2
            self.w1 -= self.learning_rate * grad_w1
            self.b1 -= self.learning_rate * grad_b1
        return self

    def predict_proba(self, x: Array) -> Array:
        hidden = np.tanh(np.asarray(x, dtype=np.float64) @ self.w1 + self.b1)
        return _sigmoid(hidden @ self.w2 + self.b2)

    def predict(self, x: Array) -> NDArray[np.int_]:
        return (self.predict_proba(x) >= 0.5).astype(np.int_)


@dataclass
class TreeNode:
    feature: int | None = None
    threshold: float = 0.0
    value: float = 0.0
    left: TreeNode | None = None
    right: TreeNode | None = None

    @property
    def is_leaf(self) -> bool:
        return self.feature is None


class DecisionTree:
    """CART with Gini impurity. The explainability competitor.

    Depth is capped low on purpose: a depth-3 tree yields at most 8 rules of at
    most 3 conditions each, which is the same order of readability as the
    dendritic model's extracted rule set. A deep tree would win on accuracy and
    lose the comparison's point.
    """

    def __init__(
        self, max_depth: int = 3, min_samples_leaf: int = 8, n_thresholds: int = 24
    ) -> None:
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.n_thresholds = n_thresholds
        self.root: TreeNode | None = None
        self.feature_names: list[str] = []

    @staticmethod
    def _gini(y: Array) -> float:
        if y.size == 0:
            return 0.0
        p = float(y.mean())
        return 2.0 * p * (1.0 - p)

    def _build(self, x: Array, y: Array, depth: int) -> TreeNode:
        node = TreeNode(value=float(y.mean()) if y.size else 0.0)

        if (
            depth >= self.max_depth
            or y.size < 2 * self.min_samples_leaf
            or len(set(y.tolist())) == 1
        ):
            return node

        parent_impurity = self._gini(y)
        best_gain, best_feature, best_threshold = 0.0, None, 0.0

        for feature in range(x.shape[1]):
            column = x[:, feature]
            candidates = np.unique(
                np.quantile(column, np.linspace(0.05, 0.95, self.n_thresholds))
            )
            for threshold in candidates:
                left_mask = column <= threshold
                n_left = int(left_mask.sum())
                n_right = y.size - n_left
                if n_left < self.min_samples_leaf or n_right < self.min_samples_leaf:
                    continue
                impurity = (
                    n_left * self._gini(y[left_mask]) + n_right * self._gini(y[~left_mask])
                ) / y.size
                gain = parent_impurity - impurity
                if gain > best_gain:
                    best_gain, best_feature, best_threshold = gain, feature, float(threshold)

        if best_feature is None or best_gain <= 1e-9:
            return node

        left_mask = x[:, best_feature] <= best_threshold
        node.feature = best_feature
        node.threshold = best_threshold
        node.left = self._build(x[left_mask], y[left_mask], depth + 1)
        node.right = self._build(x[~left_mask], y[~left_mask], depth + 1)
        return node

    @property
    def n_parameters(self) -> int:
        """Two numbers per split (feature index and threshold), one per leaf."""

        def count(node: TreeNode | None) -> int:
            if node is None:
                return 0
            if node.is_leaf:
                return 1
            return 2 + count(node.left) + count(node.right)

        return count(self.root)

    def fit(self, x: Array, y: Array, feature_names: list[str] | None = None) -> DecisionTree:
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        self.feature_names = feature_names or [f"f{i}" for i in range(x.shape[1])]
        self.root = self._build(x, y, 0)
        return self

    def predict_proba(self, x: Array) -> Array:
        x = np.asarray(x, dtype=np.float64)
        out = np.empty(x.shape[0], dtype=np.float64)
        for index, row in enumerate(x):
            node = self.root
            while node is not None and not node.is_leaf:
                node = node.left if row[node.feature] <= node.threshold else node.right
            out[index] = node.value if node is not None else 0.0
        return out

    def predict(self, x: Array) -> NDArray[np.int_]:
        return (self.predict_proba(x) >= 0.5).astype(np.int_)

    def as_rules(self, positive_class: str = "malignant") -> list[str]:
        """The tree as readable rules, for comparison with the dendritic set."""
        rules: list[str] = []

        def walk(node: TreeNode | None, conditions: list[str]) -> None:
            if node is None:
                return
            if node.is_leaf:
                if node.value >= 0.5 and conditions:
                    rules.append(f"IF {' AND '.join(conditions)} THEN {positive_class}")
                return
            name = self.feature_names[node.feature]  # type: ignore[index]
            walk(node.left, [*conditions, f"{name} <= {node.threshold:.3f}"])
            walk(node.right, [*conditions, f"{name} > {node.threshold:.3f}"])

        walk(self.root, [])
        return rules
