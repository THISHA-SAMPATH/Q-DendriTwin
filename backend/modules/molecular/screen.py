"""Ranking compounds against a target.

Turns a trained kernel SVM into the ordered candidate list the dashboard shows.

**What a rank here does and does not mean.** The score is an SVM decision-margin
on a kernel over molecular fingerprints: a statement about structural similarity
to compounds measured active in one assay. It is not a binding affinity, not a
docking score, not a prediction of efficacy, and not a basis for selecting
anything to synthesise. A compound ranked first is one the model finds most
similar to known actives, which is a weak claim and is labelled as one
(docs/SCIENTIFIC_LIMITATIONS.md).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from sklearn.svm import SVC

from .featurize import FeatureSpace, fit_feature_space, morgan_matrix
from .kernels import QuantumKernel, rbf_gram, tanimoto_gram

Array = NDArray[np.float64]

#: The kernels a caller may ask for.
BACKENDS = ("quantum", "rbf", "tanimoto")


@dataclass(frozen=True, slots=True)
class RankedCompound:
    cid: str
    smiles: str
    score: float
    rank: int
    #: The measured label of this compound, when it is a held-out assay record
    #: rather than an unassayed candidate. Lets the UI show that a ranking is
    #: being checked against ground truth rather than asserted.
    known_label: int | None


@dataclass(frozen=True, slots=True)
class ScreenRun:
    backend: str
    ranked: tuple[RankedCompound, ...]
    n_train: int
    n_scored: int
    n_qubits: int | None
    circuit_depth: int | None
    pca_explained_variance: float | None
    wall_clock_s: float


def _gram(
    backend: str,
    train_fp: Array,
    score_fp: Array,
    space: FeatureSpace | None,
    kernel: QuantumKernel | None,
    *,
    gamma: float,
) -> tuple[Array, Array]:
    if backend == "tanimoto":
        return tanimoto_gram(train_fp), tanimoto_gram(score_fp, train_fp)
    if space is None:
        raise ValueError(f"backend {backend!r} needs a fitted feature space")
    x_train, x_score = space.transform(train_fp), space.transform(score_fp)
    if backend == "rbf":
        return rbf_gram(x_train, gamma=gamma), rbf_gram(x_score, x_train, gamma=gamma)
    if backend == "quantum":
        if kernel is None:
            raise ValueError("quantum backend needs a kernel")
        psi_train = kernel.statevectors(x_train)
        psi_score = kernel.statevectors(x_score)
        return (
            np.abs(psi_train @ psi_train.conj().T) ** 2,
            np.abs(psi_score @ psi_train.conj().T) ** 2,
        )
    raise ValueError(f"unknown backend {backend!r}; expected one of {BACKENDS}")


def screen(
    *,
    train_smiles: list[str],
    train_labels: np.ndarray,
    candidate_smiles: list[str],
    candidate_ids: list[str],
    candidate_labels: list[int] | None = None,
    backend: str = "quantum",
    top_k: int = 10,
    n_qubits: int = 6,
    reps: int = 2,
    c: float = 1.0,
    gamma: float = 0.25,
) -> ScreenRun:
    """Train on assayed compounds, then rank the candidates.

    The feature space is fitted on the training fingerprints only, exactly as in
    the experiments: fitting it on the candidates too would let the molecules
    being ranked shape the projection used to rank them.
    """
    if backend not in BACKENDS:
        raise ValueError(f"unknown backend {backend!r}; expected one of {BACKENDS}")
    if len(train_smiles) != len(train_labels):
        raise ValueError(f"{len(train_smiles)} molecules but {len(train_labels)} labels")
    if len(candidate_smiles) != len(candidate_ids):
        raise ValueError("candidate ids and SMILES must line up")
    if len(np.unique(train_labels)) < 2:
        raise ValueError("training labels contain a single class; nothing to learn")

    started = time.perf_counter()
    train_fp = morgan_matrix(train_smiles)
    score_fp = morgan_matrix(candidate_smiles)

    needs_pca = backend in ("quantum", "rbf")
    space = fit_feature_space(train_fp, n_components=n_qubits) if needs_pca else None
    kernel = QuantumKernel(n_qubits=n_qubits, reps=reps) if backend == "quantum" else None

    gram_train, gram_score = _gram(backend, train_fp, score_fp, space, kernel, gamma=gamma)
    model = SVC(C=c, kernel="precomputed").fit(gram_train, train_labels)
    scores = model.decision_function(gram_score)

    order = np.argsort(-scores)[: max(top_k, 0)]
    ranked = tuple(
        RankedCompound(
            cid=candidate_ids[int(i)],
            smiles=candidate_smiles[int(i)],
            score=float(scores[int(i)]),
            rank=position + 1,
            known_label=None if candidate_labels is None else int(candidate_labels[int(i)]),
        )
        for position, i in enumerate(order)
    )

    return ScreenRun(
        backend=backend,
        ranked=ranked,
        n_train=len(train_smiles),
        n_scored=len(candidate_smiles),
        n_qubits=n_qubits if needs_pca else None,
        circuit_depth=kernel.circuit_depth if kernel else None,
        pca_explained_variance=space.explained_variance if space else None,
        wall_clock_s=time.perf_counter() - started,
    )


def enrichment_at_k(ranked: tuple[RankedCompound, ...], base_rate: float) -> float | None:
    """How much better the top-K is than picking at random.

    The number a screening campaign actually cares about: a ROC-AUC of 0.75
    still allows a top-10 list with nothing worth testing in it. Returns None
    when the candidates carry no known labels, because then there is nothing to
    measure and inventing a figure would be worse than showing none.
    """
    labelled = [c for c in ranked if c.known_label is not None]
    if not labelled or base_rate <= 0:
        return None
    hit_rate = sum(c.known_label or 0 for c in labelled) / len(labelled)
    return hit_rate / base_rate
