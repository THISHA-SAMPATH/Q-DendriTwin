"""Kernels: the blueprint's quantum feature map, and the classical controls.

The quantum kernel is the fidelity between two encoded states:

    K(x, y) = |<phi(y)|phi(x)>|^2,  where |phi(x)> = U_Phi(x)|0>^{\\otimes n}

and `U_Phi` is the ZZFeatureMap of Havlicek et al. (Nature 567, 209 (2019)).

## Why this is computed with a matrix product

The textbook way to evaluate the kernel is one circuit per PAIR: prepare
`U(x)`, apply `U(y)` inverted, measure the all-zeros probability. That is
O(n^2) circuit evaluations -- about 1.1 million for 1,500 compounds, several
hours here.

Because the simulator hands back the full statevector, the same numbers come
from O(n) evaluations: compute `|phi(x)>` once per molecule, stack them into a
matrix `Psi` of shape (n, 2^q), and the whole Gram matrix is `|Psi Psi^dagger|^2`.
Minutes become seconds, and the result is identical -- `verify_against_circuits`
checks that against the pairwise construction.

**This shortcut is itself the honest statement about the method.** It works
because a 6-qubit state is 64 complex numbers that fit comfortably in memory. No
quantum hardware is involved, nothing here is intractable classically, and the
shortcut would be unavailable on a real device only because a real device cannot
hand you its statevector -- not because the computation is hard. Any accuracy
difference this kernel shows against an RBF kernel is a difference between two
similarity functions, nothing more.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pennylane as qml
from numpy.typing import NDArray

Array = NDArray[np.float64]
Complex = NDArray[np.complex128]

#: Blueprint budget. Statevector memory doubles per qubit; 6 qubits is 64
#: amplitudes, 8 is 256. Both are trivial. The cap exists to keep the claim
#: "classically simulable" true by construction.
MAX_QUBITS = 8


def _feature_map(x: Array, wires: range, reps: int) -> None:
    """The 2-local ZZFeatureMap, as published.

    Hadamards to put every qubit in superposition, a single-qubit phase linear
    in each feature, then an entangling phase on every pair carrying the
    product term `(pi - x_i)(pi - x_j)`. Without the pair terms the map
    factorises and the kernel collapses to a product of single-qubit overlaps,
    which is classically trivial in a way that makes the exercise pointless.
    """
    for _ in range(reps):
        for wire in wires:
            qml.Hadamard(wires=wire)
        for wire in wires:
            qml.RZ(2.0 * x[wire], wires=wire)
        for i in wires:
            for j in wires:
                if j <= i:
                    continue
                qml.CNOT(wires=[i, j])
                qml.RZ(2.0 * (np.pi - x[i]) * (np.pi - x[j]), wires=j)
                qml.CNOT(wires=[i, j])


@dataclass(frozen=True, slots=True)
class QuantumKernel:
    """A fitted-free kernel: it has no parameters, only a circuit shape."""

    n_qubits: int
    reps: int

    @property
    def circuit_depth(self) -> int:
        """Gate layers per repetition, times repetitions.

        One Hadamard layer, one RZ layer, then three layers per qubit pair.
        Reported because it is the honest measure of what the "quantum" part
        costs, and it grows quadratically in the qubit count.
        """
        pairs = self.n_qubits * (self.n_qubits - 1) // 2
        return self.reps * (2 + 3 * pairs)

    def statevectors(self, features: Array) -> Complex:
        """One encoded state per row, shape (n, 2**n_qubits)."""
        device = qml.device("lightning.qubit", wires=self.n_qubits)
        wires = range(self.n_qubits)

        @qml.qnode(device)
        def circuit(x: Array) -> Complex:
            _feature_map(x, wires, self.reps)
            return qml.state()

        return np.stack([np.asarray(circuit(row)) for row in features])

    def gram(self, a: Array, b: Array | None = None) -> Array:
        """The kernel matrix between `a` and `b` (or `a` with itself)."""
        psi_a = self.statevectors(a)
        psi_b = psi_a if b is None else self.statevectors(b)
        overlap = psi_a @ psi_b.conj().T
        return np.abs(overlap) ** 2


def verify_against_circuits(
    kernel: QuantumKernel, features: Array, *, pairs: int = 12, seed: int = 20261222
) -> float:
    """Check the matrix-product shortcut against the textbook pairwise circuit.

    Returns the largest absolute disagreement over a random sample of pairs.
    Exists because the shortcut is an optimisation of the definition, and an
    optimisation nobody checks is a bug waiting to be reported as a result.
    """
    device = qml.device("lightning.qubit", wires=kernel.n_qubits)
    wires = range(kernel.n_qubits)

    @qml.qnode(device)
    def overlap(x: Array, y: Array) -> Array:
        _feature_map(x, wires, kernel.reps)
        qml.adjoint(_feature_map)(y, wires, kernel.reps)
        return qml.probs(wires=wires)

    rng = np.random.default_rng(seed)
    fast = kernel.gram(features)
    worst = 0.0
    for _ in range(pairs):
        i, j = rng.integers(0, len(features), size=2)
        direct = float(overlap(features[i], features[j])[0])
        worst = max(worst, abs(direct - fast[i, j]))
    return worst


def rbf_gram(a: Array, b: Array | None = None, *, gamma: float) -> Array:
    """The classical control, on the same compressed features."""
    b = a if b is None else b
    sq = np.sum(a**2, axis=1)[:, None] + np.sum(b**2, axis=1)[None, :] - 2.0 * (a @ b.T)
    return np.exp(-gamma * np.maximum(sq, 0.0))


def tanimoto_gram(a: Array, b: Array | None = None) -> Array:
    """Tanimoto similarity on raw binary fingerprints.

    The baseline the blueprint does not mention and the one that matters most.
    It skips PCA entirely and works on all 2,048 bits, so it measures what the
    six-dimensional compression costs. Reporting a quantum-kernel score without
    this number beside it would be reporting a win over a handicapped opponent.
    """
    b = a if b is None else b
    intersection = a @ b.T
    norm_a = np.sum(a**2, axis=1)[:, None]
    norm_b = np.sum(b**2, axis=1)[None, :]
    union = norm_a + norm_b - intersection
    return np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0)


@dataclass(frozen=True, slots=True)
class Concentration:
    """How far a kernel matrix has collapsed toward the identity.

    The known failure mode of fidelity kernels: as qubits and circuit depth
    grow, encoded states become near-orthogonal, every off-diagonal entry
    shrinks toward a small constant, and the Gram matrix approaches the
    identity. An SVM on an identity-like kernel can memorise its training set
    and generalise to nothing, because no test point resembles any training
    point.

    `off_diagonal_mean` near 0 with a tiny `off_diagonal_sd` is the diseased
    case. What matters is not that the mean is small but that the *spread* is:
    a kernel that assigns nearly the same similarity to every pair carries
    almost no information about which pairs are actually alike.
    """

    off_diagonal_mean: float
    off_diagonal_sd: float
    #: SD divided by mean. Dimensionless, so kernels with different scales are
    #: comparable. Falling toward zero means concentration.
    contrast: float
    #: Share of the Gram matrix's spectrum in its largest eigenvalue. Near
    #: 1/n means the matrix is close to the identity.
    top_eigenvalue_share: float
    n: int


def concentration(gram: Array) -> Concentration:
    """Measure how much usable structure a kernel matrix retains."""
    if gram.ndim != 2 or gram.shape[0] != gram.shape[1]:
        raise ValueError(f"expected a square Gram matrix, got shape {gram.shape}")
    n = gram.shape[0]
    if n < 2:
        raise ValueError("need at least two points to have an off-diagonal")

    off = gram[~np.eye(n, dtype=bool)]
    mean = float(off.mean())
    sd = float(off.std())
    eigenvalues = np.linalg.eigvalsh(gram)
    total = float(eigenvalues.sum())
    return Concentration(
        off_diagonal_mean=mean,
        off_diagonal_sd=sd,
        contrast=float(sd / mean) if mean > 0 else 0.0,
        top_eigenvalue_share=float(eigenvalues[-1] / total) if total > 0 else 0.0,
        n=n,
    )
