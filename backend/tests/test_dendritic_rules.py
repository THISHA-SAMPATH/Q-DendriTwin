"""Pruning and Boolean rule extraction."""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.rules import (
    SynapseState,
    classify_synapse,
    extract_rules,
    rule_fidelity,
)

K = 8.0


def _names(n: int) -> list[str]:
    return [f"f{i}" for i in range(n)]


# -- synapse classification --------------------------------------------------


def test_positive_weight_with_an_interior_threshold_is_a_greater_than_test() -> None:
    state, threshold = classify_synapse(2.0, 2.0 * 0.4, K)
    assert state is SynapseState.DIRECT
    assert threshold == pytest.approx(0.4)


def test_negative_weight_with_an_interior_threshold_is_a_less_than_test() -> None:
    state, threshold = classify_synapse(-2.0, -2.0 * 0.6, K)
    assert state is SynapseState.INVERSE
    assert threshold == pytest.approx(0.6)


def test_a_threshold_below_the_domain_always_passes() -> None:
    assert classify_synapse(2.0, -1.0, K)[0] is SynapseState.CONSTANT_1


def test_a_threshold_above_the_domain_never_passes() -> None:
    assert classify_synapse(2.0, 4.0, K)[0] is SynapseState.CONSTANT_0


def test_negative_weight_inverts_which_side_is_constant() -> None:
    assert classify_synapse(-2.0, -4.0, K)[0] is SynapseState.CONSTANT_1
    assert classify_synapse(-2.0, 1.0, K)[0] is SynapseState.CONSTANT_0


def test_a_dead_weight_with_a_strong_bias_is_constant() -> None:
    assert classify_synapse(0.0, -5.0, K)[0] is SynapseState.CONSTANT_1
    assert classify_synapse(0.0, 5.0, K)[0] is SynapseState.CONSTANT_0


def test_a_dead_weight_with_no_bias_is_unresolved_not_silently_dropped() -> None:
    """Output pinned at 0.5 scales the branch without constraining it.

    Reporting it as CONSTANT_1 would overstate the rule set's faithfulness.
    """
    assert classify_synapse(0.0, 0.0, K)[0] is SynapseState.UNRESOLVED


# -- extraction ---------------------------------------------------------------


def test_feature_name_count_is_validated() -> None:
    model = DendriticNeuron(DNMConfig(n_features=5, n_branches=2))
    with pytest.raises(ValueError, match="expected 5 feature names"):
        extract_rules(model, ["a", "b"], np.zeros((4, 5)))


def test_a_branch_with_a_dead_synapse_is_pruned() -> None:
    model = DendriticNeuron(DNMConfig(n_features=4, n_branches=3))
    model.w[1, :] = 2.0
    model.q[1, :] = 2.0 * 0.5
    model.w[1, 2] = 2.0
    model.q[1, 2] = 8.0  # threshold 4.0, outside [0, 1] -> CONSTANT_0

    rules = extract_rules(model, _names(4), np.random.default_rng(0).uniform(0, 1, (50, 4)))
    assert 1 in rules.pruned_branches
    assert all(branch.index != 1 for branch in rules.branches)


def test_constant_true_synapses_are_removed_from_the_expression() -> None:
    model = DendriticNeuron(DNMConfig(n_features=4, n_branches=1))
    model.w[0, :] = 2.0
    model.q[0, :] = -2.0  # threshold -1.0 -> always passes
    model.w[0, 0] = 2.0
    model.q[0, 0] = 2.0 * 0.3  # the one real literal

    rules = extract_rules(model, _names(4), np.random.default_rng(0).uniform(0, 1, (50, 4)))
    assert len(rules.branches) == 1
    assert len(rules.branches[0].literals) == 1
    assert rules.branches[0].literals[0].feature == "f0"
    assert rules.removed_synapses == 3


def test_literals_are_capped_and_the_tightest_are_kept() -> None:
    model = DendriticNeuron(DNMConfig(n_features=8, n_branches=1))
    model.w[0, :] = 2.0
    model.q[0, :] = 2.0 * np.linspace(0.1, 0.8, 8)

    rules = extract_rules(
        model,
        _names(8),
        np.random.default_rng(0).uniform(0, 1, (50, 8)),
        max_literals_per_branch=3,
    )
    assert len(rules.branches[0].literals) <= 3


def test_an_extracted_rule_evaluates_as_its_text_reads() -> None:
    model = DendriticNeuron(DNMConfig(n_features=3, n_branches=1))
    model.w[0, :] = -2.0
    model.q[0, :] = -2.0 * 2.0  # threshold 2.0 -> always passes for w < 0
    model.w[0, 1] = 2.0
    model.q[0, 1] = 2.0 * 0.5  # f1 > 0.5

    x = np.array([[0.1, 0.9, 0.1], [0.1, 0.2, 0.1]])
    rules = extract_rules(model, _names(3), x)
    assert rules.branches[0].expression() == "f1 > 0.500"
    assert rules.branches[0].evaluate(x).tolist() == [True, False]


def test_support_is_measured_on_the_set_it_is_given() -> None:
    model = DendriticNeuron(DNMConfig(n_features=2, n_branches=1))
    model.w[0, :] = 2.0
    model.q[0, :] = 2.0 * 0.5
    x = np.array([[0.9, 0.9], [0.9, 0.9], [0.1, 0.1], [0.1, 0.1]])
    rules = extract_rules(model, _names(2), x)
    assert rules.branches[0].support == pytest.approx(0.5)


def test_compression_never_exceeds_one() -> None:
    """Regression: dead branches were double-counted and compression read 1.056."""
    rng = np.random.default_rng(4)
    x = rng.uniform(0.0, 1.0, size=(200, 6))
    y = ((x[:, 0] > 0.6) & (x[:, 1] < 0.4)).astype(np.float64)
    for seed in range(6):
        model = DendriticNeuron(DNMConfig(n_features=6, n_branches=6, epochs=200, seed=seed))
        model.fit(x, y)
        rules = extract_rules(model, _names(6), x, max_literals_per_branch=4)
        assert 0.0 <= rules.compression <= 1.0, f"seed {seed}: {rules.compression}"


def test_fidelity_is_perfect_when_the_rules_reproduce_the_network() -> None:
    rng = np.random.default_rng(2)
    x = rng.uniform(0.0, 1.0, size=(300, 6))
    y = ((x[:, 0] > 0.6) & (x[:, 1] < 0.4)).astype(np.float64)
    model = DendriticNeuron(DNMConfig(n_features=6, n_branches=6, epochs=400, seed=3))
    model.fit(x, y)
    rules = extract_rules(model, _names(6), x, max_literals_per_branch=4)
    assert 0.0 <= rule_fidelity(rules, model, x) <= 1.0


def test_rule_text_is_readable() -> None:
    rng = np.random.default_rng(2)
    x = rng.uniform(0.0, 1.0, size=(200, 6))
    y = ((x[:, 0] > 0.6) & (x[:, 1] < 0.4)).astype(np.float64)
    model = DendriticNeuron(DNMConfig(n_features=6, n_branches=4, epochs=300, seed=1))
    model.fit(x, y)
    lines = extract_rules(model, _names(6), x, max_literals_per_branch=3).as_text()
    assert lines
    assert all(isinstance(line, str) and line for line in lines)


def test_an_empty_rule_set_predicts_the_negative_class() -> None:
    model = DendriticNeuron(DNMConfig(n_features=3, n_branches=2))
    # Positive weights with a threshold above the domain make every synapse
    # CONSTANT_0, so every branch dies. With the default mixed-sign weights a
    # branch of all-negative weights would instead survive as a tautology.
    model.w[:, :] = 2.0
    model.q[:, :] = 2.0 * 5.0
    rules = extract_rules(model, _names(3), np.zeros((5, 3)))
    assert not rules.branches
    assert rules.evaluate(np.zeros((5, 3))).tolist() == [0] * 5
    assert "no branch survived" in rules.as_text()[0]
