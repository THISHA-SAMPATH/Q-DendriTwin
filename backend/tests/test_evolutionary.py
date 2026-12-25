"""The evolutionary trainer has to be shown to optimise before it is believed.

E21 compares gradient training against this trainer and reads the difference as
evidence about gradients. That reading only holds if this trainer works. An
under-implemented metaheuristic would produce exactly the result the hypothesis
predicts, for the wrong reason, which is the most dangerous kind of pass.
"""

from __future__ import annotations

import numpy as np
import pytest

from modules.dendritic.dnm import DendriticNeuron, DNMConfig

scipy = pytest.importorskip("scipy", reason="needs scipy")

from modules.dendritic.evolutionary import (  # noqa: E402
    DEConfig,
    fit_differential_evolution,
    pack,
    unpack,
)


def conjunction(n: int, n_features: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """y = (x0 > 0.5) AND (x1 > 0.5); every other feature is noise.

    A conjunction is what a dendritic branch is supposed to be good at, so a
    trainer that cannot find this one is not working.
    """
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, n_features))
    y = ((x[:, 0] > 0.5) & (x[:, 1] > 0.5)).astype(float)
    return x, y


class TestPacking:
    def test_round_trips(self) -> None:
        neuron = DendriticNeuron(DNMConfig(n_features=5, n_branches=3))
        before = pack(neuron).copy()
        unpack(neuron, before)
        assert np.allclose(pack(neuron), before)

    def test_the_vector_is_every_learnable_parameter(self) -> None:
        #: If these disagree, the trainer is optimising a subset of the model
        #: and the comparison against `fit` is not like for like.
        neuron = DendriticNeuron(DNMConfig(n_features=5, n_branches=3))
        assert pack(neuron).size == neuron.n_parameters

    def test_writing_a_vector_changes_the_prediction(self) -> None:
        neuron = DendriticNeuron(DNMConfig(n_features=4, n_branches=2))
        x, _ = conjunction(32, 4, seed=0)
        before = neuron.predict_proba(x).copy()
        vector = pack(neuron)
        unpack(neuron, vector + 1.0)
        assert not np.allclose(neuron.predict_proba(x), before)


class TestItActuallyOptimises:
    def test_the_objective_falls(self) -> None:
        x, y = conjunction(200, 4, seed=1)
        neuron = DendriticNeuron(DNMConfig(n_features=4, n_branches=4, seed=1))
        start = float(
            -np.mean(
                y * np.log(np.clip(neuron.predict_proba(x), 1e-12, 1))
                + (1 - y) * np.log(np.clip(1 - neuron.predict_proba(x), 1e-12, 1))
            )
        )
        report = fit_differential_evolution(
            neuron, x, y, DEConfig(maxiter=40, popsize=8, seed=1)
        )
        assert report["objective"] < start, "the trainer did not improve on its start"

    def test_it_learns_a_conjunction(self) -> None:
        #: The substantive check. Below 0.9 accuracy on a two-literal AND the
        #: trainer is not solving the problem the model exists for.
        x, y = conjunction(300, 4, seed=2)
        neuron = DendriticNeuron(DNMConfig(n_features=4, n_branches=4, seed=2))
        fit_differential_evolution(neuron, x, y, DEConfig(maxiter=120, popsize=12, seed=2))
        accuracy = float(np.mean(neuron.predict(x) == y))
        assert accuracy > 0.9, f"only reached {accuracy:.3f} on a two-literal AND"

    def test_it_spends_the_budget_it_reports(self) -> None:
        x, y = conjunction(100, 4, seed=3)
        neuron = DendriticNeuron(DNMConfig(n_features=4, n_branches=2, seed=3))
        report = fit_differential_evolution(
            neuron, x, y, DEConfig(maxiter=20, popsize=6, seed=3)
        )
        assert report["evaluations"] > 0
        assert report["iterations"] <= 20
        assert report["converged"] in (0.0, 1.0)

    def test_the_same_seed_gives_the_same_answer(self) -> None:
        x, y = conjunction(150, 4, seed=4)
        results = []
        for _ in range(2):
            neuron = DendriticNeuron(DNMConfig(n_features=4, n_branches=3, seed=4))
            report = fit_differential_evolution(
                neuron, x, y, DEConfig(maxiter=30, popsize=8, seed=4)
            )
            results.append(report["objective"])
        assert results[0] == pytest.approx(results[1]), "the trainer is not reproducible"
