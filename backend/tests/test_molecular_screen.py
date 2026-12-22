"""Ranking, and the data loader's honesty about its own labels."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("rdkit")
pytest.importorskip("pennylane")
pytest.importorskip("sklearn")

from modules.molecular.data import (
    PIC50_THRESHOLD,
    Compound,
    audit_labels,
    load_bace,
)
from modules.molecular.screen import (
    BACKENDS,
    enrichment_at_k,
    screen,
)

# Nine real drugs with distinct scaffolds. Labels here are arbitrary -- these
# tests check the machinery, not chemistry.
MOLECULES = [
    "CC(=O)Oc1ccccc1C(=O)O",
    "Cn1cnc2c1c(=O)n(C)c(=O)n2C",
    "CC(=O)Nc1ccc(O)cc1",
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
    "COc1ccc2cc(ccc2c1)C(C)C(=O)O",
    "CN1CCC[C@H]1c1cccnc1",
    "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O",
    "CCN(CC)CCNC(=O)c1ccc(N)cc1",
    "Clc1ccccc1C1=NCc2nncn2-c2ccc(Cl)cc21",
]
LABELS = np.array([1, 0, 1, 0, 1, 0, 1, 0, 1])


def _run(backend: str, top_k: int = 3, **kwargs: object):
    return screen(
        train_smiles=MOLECULES,
        train_labels=LABELS,
        candidate_smiles=MOLECULES[:5],
        candidate_ids=[f"C{i}" for i in range(5)],
        backend=backend,
        top_k=top_k,
        n_qubits=4,
        **kwargs,
    )


class TestScreening:
    @pytest.mark.parametrize("backend", BACKENDS)
    def test_every_backend_produces_a_ranking(self, backend: str) -> None:
        run = _run(backend)
        assert len(run.ranked) == 3
        assert [c.rank for c in run.ranked] == [1, 2, 3]

    @pytest.mark.parametrize("backend", BACKENDS)
    def test_scores_are_ordered_best_first(self, backend: str) -> None:
        scores = [c.score for c in _run(backend).ranked]
        assert scores == sorted(scores, reverse=True)

    def test_the_quantum_backend_reports_its_circuit(self) -> None:
        run = _run("quantum")
        assert run.n_qubits == 4
        assert run.circuit_depth is not None and run.circuit_depth > 0

    def test_the_tanimoto_backend_reports_no_circuit_and_no_pca(self) -> None:
        # It never compresses anything, so claiming a qubit count or an
        # explained-variance figure would be inventing provenance.
        run = _run("tanimoto")
        assert run.n_qubits is None
        assert run.circuit_depth is None
        assert run.pca_explained_variance is None

    def test_the_quantum_backend_reports_what_pca_discarded(self) -> None:
        run = _run("quantum")
        assert run.pca_explained_variance is not None
        assert 0.0 < run.pca_explained_variance <= 1.0

    def test_top_k_larger_than_the_candidate_set_returns_everything(self) -> None:
        assert len(_run("tanimoto", top_k=99).ranked) == 5

    def test_the_run_counts_what_it_actually_saw(self) -> None:
        run = _run("rbf")
        assert run.n_train == len(MOLECULES)
        assert run.n_scored == 5

    def test_an_unknown_backend_is_refused(self) -> None:
        with pytest.raises(ValueError, match="unknown backend"):
            _run("quantum-annealing")

    def test_a_single_class_training_set_is_refused(self) -> None:
        # SVC would otherwise raise something far less informative.
        with pytest.raises(ValueError, match="single class"):
            screen(
                train_smiles=MOLECULES,
                train_labels=np.ones(len(MOLECULES)),
                candidate_smiles=MOLECULES[:2],
                candidate_ids=["a", "b"],
                backend="tanimoto",
            )

    def test_mismatched_candidate_ids_are_refused(self) -> None:
        with pytest.raises(ValueError, match="line up"):
            screen(
                train_smiles=MOLECULES,
                train_labels=LABELS,
                candidate_smiles=MOLECULES[:3],
                candidate_ids=["only-one"],
                backend="tanimoto",
            )

    def test_known_labels_are_carried_through_when_given(self) -> None:
        run = screen(
            train_smiles=MOLECULES,
            train_labels=LABELS,
            candidate_smiles=MOLECULES[:5],
            candidate_ids=[f"C{i}" for i in range(5)],
            candidate_labels=[1, 0, 1, 0, 1],
            backend="tanimoto",
            top_k=5,
        )
        assert all(c.known_label in (0, 1) for c in run.ranked)


class TestEnrichment:
    def test_it_is_none_without_known_labels(self) -> None:
        # Rather than a fabricated number. There is nothing to measure.
        assert enrichment_at_k(_run("tanimoto").ranked, base_rate=0.5) is None

    def test_a_perfect_top_k_beats_the_base_rate(self) -> None:
        run = screen(
            train_smiles=MOLECULES,
            train_labels=LABELS,
            candidate_smiles=MOLECULES[:5],
            candidate_ids=[f"C{i}" for i in range(5)],
            candidate_labels=[1, 1, 1, 1, 1],
            backend="tanimoto",
            top_k=3,
        )
        assert enrichment_at_k(run.ranked, base_rate=0.25) == pytest.approx(4.0)

    def test_a_zero_base_rate_returns_none_rather_than_dividing(self) -> None:
        run = screen(
            train_smiles=MOLECULES,
            train_labels=LABELS,
            candidate_smiles=MOLECULES[:3],
            candidate_ids=["a", "b", "c"],
            candidate_labels=[0, 0, 0],
            backend="tanimoto",
            top_k=3,
        )
        assert enrichment_at_k(run.ranked, base_rate=0.0) is None


class TestLabelAudit:
    @staticmethod
    def _compounds() -> list[Compound]:
        return [
            Compound("a", MOLECULES[0], 1, 8.0),  # consistent
            Compound("b", MOLECULES[1], 0, 5.0),  # consistent
            Compound("c", MOLECULES[2], 1, 3.0),  # active, but weak pIC50
        ]

    def test_it_counts_disagreements_rather_than_hiding_them(self) -> None:
        audit = audit_labels(self._compounds())
        assert audit.disagreements == 1
        assert audit.active_below_threshold == (3.0,)

    def test_agreement_is_a_fraction_of_the_whole(self) -> None:
        assert audit_labels(self._compounds()).agreement == pytest.approx(2 / 3)

    def test_the_pic50_derived_label_is_available_for_sensitivity_checks(self) -> None:
        inconsistent = self._compounds()[2]
        assert inconsistent.label == 1
        assert inconsistent.label_from_pic50 == 0

    def test_the_threshold_matches_the_published_definition(self) -> None:
        assert PIC50_THRESHOLD == 7.0


class TestLoading:
    def test_a_missing_file_says_where_to_get_it(self) -> None:
        with pytest.raises(FileNotFoundError, match="DEVELOPMENT_SETUP"):
            load_bace(Path("D:/qdt/datasets/bace_raw/not-here.csv"))
