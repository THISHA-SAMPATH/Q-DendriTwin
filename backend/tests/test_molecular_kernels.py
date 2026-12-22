"""The quantum kernel, and the claim that its fast path is the same thing.

The fidelity kernel is computed as a dense matrix product rather than one
circuit per pair. That is an optimisation of the definition, so the first thing
these tests check is that it agrees with the definition.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("pennylane")

from modules.molecular.kernels import (
    MAX_QUBITS,
    QuantumKernel,
    rbf_gram,
    tanimoto_gram,
    verify_against_circuits,
)


@pytest.fixture(scope="module")
def features() -> np.ndarray:
    return np.random.default_rng(11).uniform(0.0, np.pi, size=(16, 4))


@pytest.fixture(scope="module")
def kernel() -> QuantumKernel:
    return QuantumKernel(n_qubits=4, reps=2)


class TestTheShortcutMatchesTheDefinition:
    def test_the_matrix_product_agrees_with_pairwise_circuits(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        # The whole justification for not running 1.1 million circuits.
        worst = verify_against_circuits(kernel, features, pairs=20)
        assert worst < 1e-10

    def test_the_statevectors_have_the_right_shape(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        states = kernel.statevectors(features)
        assert states.shape == (len(features), 2**kernel.n_qubits)

    def test_the_statevectors_are_normalised(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        states = kernel.statevectors(features)
        assert np.allclose(np.sum(np.abs(states) ** 2, axis=1), 1.0)


class TestKernelProperties:
    def test_a_molecule_is_identical_to_itself(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        assert np.allclose(np.diag(kernel.gram(features)), 1.0)

    def test_the_matrix_is_symmetric(self, kernel: QuantumKernel, features: np.ndarray) -> None:
        gram = kernel.gram(features)
        assert np.allclose(gram, gram.T)

    def test_every_entry_is_a_probability(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        gram = kernel.gram(features)
        assert gram.min() >= -1e-12
        assert gram.max() <= 1.0 + 1e-12

    def test_the_matrix_is_positive_semidefinite(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        # Required for an SVM to have a convex problem at all. A fidelity
        # matrix is a Gram matrix of unit vectors under the squared modulus,
        # so this should hold by construction -- but an indexing slip in the
        # overlap would break it silently and SVC would still return a number.
        eigenvalues = np.linalg.eigvalsh(kernel.gram(features))
        assert eigenvalues.min() > -1e-8

    def test_a_rectangular_gram_lines_up_with_the_square_one(
        self, kernel: QuantumKernel, features: np.ndarray
    ) -> None:
        full = kernel.gram(features)
        block = kernel.gram(features[:5], features)
        assert np.allclose(block, full[:5])


class TestCircuitShape:
    def test_depth_grows_quadratically_with_qubits(self) -> None:
        # The entangling layer touches every pair, so the honest cost of
        # adding a qubit is not linear.
        depths = [QuantumKernel(n_qubits=n, reps=1).circuit_depth for n in (2, 4, 8)]
        assert depths == [5, 20, 86]

    def test_more_repetitions_deepen_the_circuit_proportionally(self) -> None:
        one = QuantumKernel(n_qubits=4, reps=1).circuit_depth
        three = QuantumKernel(n_qubits=4, reps=3).circuit_depth
        assert three == 3 * one

    def test_the_qubit_budget_keeps_statevectors_small(self) -> None:
        # 8 qubits is 256 amplitudes. The "classically simulable" claim in
        # this module's docstring is only true because of this cap.
        assert 2**MAX_QUBITS <= 256


class TestClassicalControls:
    def test_rbf_is_one_on_the_diagonal(self, features: np.ndarray) -> None:
        assert np.allclose(np.diag(rbf_gram(features, gamma=0.5)), 1.0)

    def test_rbf_decays_with_distance(self) -> None:
        near = rbf_gram(np.array([[0.0]]), np.array([[0.1]]), gamma=1.0)[0, 0]
        far = rbf_gram(np.array([[0.0]]), np.array([[3.0]]), gamma=1.0)[0, 0]
        assert near > far

    def test_tanimoto_of_a_fingerprint_with_itself_is_one(self) -> None:
        fingerprints = (np.random.default_rng(3).random((6, 64)) < 0.1).astype(float)
        assert np.allclose(np.diag(tanimoto_gram(fingerprints)), 1.0)

    def test_tanimoto_of_disjoint_fingerprints_is_zero(self) -> None:
        a = np.array([[1.0, 1.0, 0.0, 0.0]])
        b = np.array([[0.0, 0.0, 1.0, 1.0]])
        assert tanimoto_gram(a, b)[0, 0] == 0.0

    def test_tanimoto_matches_the_hand_computed_value(self) -> None:
        # Two bits shared, four bits in the union.
        a = np.array([[1.0, 1.0, 1.0, 0.0]])
        b = np.array([[1.0, 1.0, 0.0, 1.0]])
        assert tanimoto_gram(a, b)[0, 0] == pytest.approx(2 / 4)

    def test_an_all_zero_fingerprint_does_not_divide_by_zero(self) -> None:
        empty = np.zeros((1, 8))
        assert tanimoto_gram(empty, empty)[0, 0] == 0.0
