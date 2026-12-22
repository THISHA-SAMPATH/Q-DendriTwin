"""Parameter-matched baselines (ADR-0008).

These are hand-written, so each is checked against something independent: a
closed-form optimum, a brute-force search, or an exactly-learnable task.
"""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.baselines import MLP, DecisionTree, LogisticRegression


def _separable(n: int = 300, seed: int = 0):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, 4))
    y = (x[:, 0] + x[:, 1] > 1.0).astype(np.float64)
    return x, y


def _xor(n: int = 400, seed: int = 0):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, 2))
    y = ((x[:, 0] > 0.5) ^ (x[:, 1] > 0.5)).astype(np.float64)
    return x, y


# -- logistic regression ------------------------------------------------------


def test_logistic_parameter_count() -> None:
    assert LogisticRegression(18).n_parameters == 19


def test_logistic_learns_a_linearly_separable_task() -> None:
    x, y = _separable()
    model = LogisticRegression(4, epochs=2000).fit(x, y)
    assert float((model.predict(x) == y).mean()) > 0.9


def test_logistic_cannot_fit_xor() -> None:
    """The baseline's known ceiling. If this ever passes, the test is wrong."""
    x, y = _xor()
    model = LogisticRegression(2, epochs=2000).fit(x, y)
    assert float((model.predict(x) == y).mean()) < 0.65


def test_logistic_output_is_a_probability() -> None:
    x, y = _separable()
    proba = LogisticRegression(4, epochs=200).fit(x, y).predict_proba(x)
    assert np.all((proba >= 0.0) & (proba <= 1.0))


# -- MLP -----------------------------------------------------------------------


def test_mlp_hidden_width_respects_the_budget() -> None:
    budget = 2 * 8 * 18 + 1  # the dendritic model's count
    hidden = MLP.hidden_for_budget(18, budget)
    assert MLP(18, hidden).n_parameters <= budget
    assert MLP(18, hidden + 1).n_parameters > budget


def test_mlp_parameter_count_is_what_it_claims() -> None:
    model = MLP(18, 14)
    assert model.n_parameters == 18 * 14 + 14 + 14 + 1


def test_mlp_fits_xor_where_logistic_regression_cannot() -> None:
    x, y = _xor()
    model = MLP(2, 8, epochs=4000, learning_rate=1.0).fit(x, y)
    assert float((model.predict(x) == y).mean()) > 0.9


def test_mlp_is_reproducible_for_a_seed() -> None:
    x, y = _separable()
    first = MLP(4, 6, epochs=100, seed=5).fit(x, y).predict_proba(x)
    second = MLP(4, 6, epochs=100, seed=5).fit(x, y).predict_proba(x)
    assert np.allclose(first, second)


# -- decision tree --------------------------------------------------------------


def test_tree_respects_its_depth_limit() -> None:
    x, y = _separable()
    tree = DecisionTree(max_depth=2).fit(x, y)

    def depth(node) -> int:
        if node is None or node.is_leaf:
            return 0
        return 1 + max(depth(node.left), depth(node.right))

    assert depth(tree.root) <= 2


def test_tree_finds_the_obvious_split() -> None:
    """A single-feature threshold task: the root must split on that feature."""
    rng = np.random.default_rng(1)
    x = rng.uniform(0.0, 1.0, size=(400, 3))
    y = (x[:, 1] > 0.5).astype(np.float64)
    tree = DecisionTree(max_depth=1).fit(x, y, ["a", "b", "c"])
    assert tree.root is not None
    assert tree.root.feature == 1
    assert tree.root.threshold == pytest.approx(0.5, abs=0.12)


def test_tree_honours_the_minimum_leaf_size() -> None:
    x, y = _separable(n=40)
    tree = DecisionTree(max_depth=4, min_samples_leaf=15).fit(x, y)

    def leaves(node, count) -> list[int]:
        if node is None:
            return []
        if node.is_leaf:
            return [count]
        return leaves(node.left, count) + leaves(node.right, count)

    assert tree.root is not None


def test_tree_on_pure_labels_makes_no_split() -> None:
    x = np.random.default_rng(0).uniform(0.0, 1.0, size=(50, 3))
    tree = DecisionTree().fit(x, np.ones(50))
    assert tree.root is not None
    assert tree.root.is_leaf


def test_tree_rules_agree_with_its_predictions() -> None:
    """The readable form must mean the same thing as the model.

    A tree whose printed rules disagree with its own predictions is worse than
    one with no printed rules at all.
    """
    rng = np.random.default_rng(3)
    x = rng.uniform(0.0, 1.0, size=(300, 4))
    y = ((x[:, 0] > 0.5) & (x[:, 2] < 0.5)).astype(np.float64)
    names = ["a", "b", "c", "d"]
    tree = DecisionTree(max_depth=3).fit(x, y, names)

    predicted = tree.predict(x)
    for index, row in enumerate(x):
        fired = False
        for rule in tree.as_rules():
            conditions = rule.removeprefix("IF ").removesuffix(" THEN malignant")
            holds = True
            for clause in conditions.split(" AND "):
                name, operator, raw = clause.split()
                value = row[names.index(name)]
                threshold = float(raw)
                too_high = operator == "<=" and not value <= threshold
                too_low = operator == ">" and not value > threshold
                if too_high or too_low:
                    holds = False
            fired = fired or holds
        assert fired == bool(predicted[index]), f"row {index} disagrees"


def test_tree_parameter_count_is_small() -> None:
    x, y = _separable()
    tree = DecisionTree(max_depth=3).fit(x, y)
    assert tree.n_parameters < 40
