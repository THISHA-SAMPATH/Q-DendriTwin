"""Module 3 endpoints.

The contract that matters here is not "does it return 200". It is that the
response cannot be read as a claim the data does not support: every number
labelled, the recorded source named, the classical controls present alongside
the quantum arm, and no language implying efficacy.
"""

from __future__ import annotations

import pytest

# These are API tests: without the API stack there is nothing to exercise.
pytest.importorskip("fastapi")
pytest.importorskip("pydantic_settings")

from app.schemas.screening import BACKEND_NAMES, MAX_TOP_K


@pytest.fixture
def real_client(monkeypatch: pytest.MonkeyPatch):
    """A client backed by the real adapters, which serve the recorded run."""
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("QDT_ADAPTERS", "real")
    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        yield client
    get_settings.cache_clear()


class TestRanking:
    @pytest.mark.parametrize("backend", BACKEND_NAMES)
    def test_every_backend_returns_a_ranking(self, real_client, backend: str) -> None:
        response = real_client.get(f"/api/screening/ranking?backend={backend}")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["backend"] == backend
        assert len(data["compounds"]) > 0

    def test_compounds_come_back_best_first(self, real_client) -> None:
        data = real_client.get("/api/screening/ranking?top_k=10").json()["data"]
        ranks = [c["rank"] for c in data["compounds"]]
        assert ranks == sorted(ranks)
        scores = [c["score"]["value"] for c in data["compounds"]]
        assert scores == sorted(scores, reverse=True)

    def test_top_k_is_honoured(self, real_client) -> None:
        data = real_client.get("/api/screening/ranking?top_k=5").json()["data"]
        assert len(data["compounds"]) == 5

    def test_top_k_above_the_cap_is_rejected(self, real_client) -> None:
        response = real_client.get(f"/api/screening/ranking?top_k={MAX_TOP_K + 1}")
        assert response.status_code == 422

    def test_the_response_says_the_figures_are_recorded(self, real_client) -> None:
        # A reader who assumes a recorded ranking was computed live has
        # misunderstood what is on screen (ADR-0020).
        data = real_client.get("/api/screening/ranking").json()["data"]
        assert data["source"].startswith("recorded:")

    def test_accuracy_is_derived_not_simulated(self, real_client) -> None:
        # These come from real measured IC50 values, unlike the QKD figures.
        data = real_client.get("/api/screening/ranking").json()["data"]
        assert data["roc_auc"]["provenance"] == "derived"

    def test_accuracy_carries_an_interval(self, real_client) -> None:
        auc = real_client.get("/api/screening/ranking").json()["data"]["roc_auc"]
        assert auc["ci_low"] < auc["value"] < auc["ci_high"]

    def test_the_circuit_shape_is_labelled_simulated(self, real_client) -> None:
        # It describes a software simulation of a device, not a measurement.
        data = real_client.get("/api/screening/ranking?backend=quantum").json()["data"]
        assert data["n_qubits"]["provenance"] == "simulated"
        assert data["circuit_depth"]["provenance"] == "simulated"

    def test_a_backend_that_does_not_compress_reports_no_qubits(self, real_client) -> None:
        # Rather than a misleading zero or a borrowed figure from another arm.
        data = real_client.get("/api/screening/ranking?backend=tanimoto").json()["data"]
        assert data["n_qubits"] is None
        assert data["circuit_depth"] is None
        assert data["pca_explained_variance"] is None

    def test_the_quantum_backend_reports_what_compression_discarded(self, real_client) -> None:
        data = real_client.get("/api/screening/ranking?backend=quantum").json()["data"]
        variance = data["pca_explained_variance"]
        assert variance is not None
        assert 0.0 < variance["value"] < 1.0

    def test_candidates_carry_their_measured_labels(self, real_client) -> None:
        # So a reader can check the ranking rather than take it on trust.
        data = real_client.get("/api/screening/ranking?top_k=25").json()["data"]
        assert all(c["known_label"] in (0, 1) for c in data["compounds"])

    def test_enrichment_is_reported_against_the_base_rate(self, real_client) -> None:
        data = real_client.get("/api/screening/ranking?top_k=25").json()["data"]
        assert data["enrichment_at_k"] is not None
        assert data["enrichment_at_k"]["value"] > 0

    def test_the_note_refuses_an_efficacy_reading(self, real_client) -> None:
        note = real_client.get("/api/screening/ranking").json()["data"]["note"].lower()
        assert "not a binding affinity" in note
        assert "efficacy" in note

    def test_an_unknown_backend_is_refused(self, real_client) -> None:
        response = real_client.get("/api/screening/ranking?backend=annealer")
        assert response.status_code == 404
        assert "annealer" in response.text

    def test_a_target_without_assay_data_is_refused_not_substituted(self, real_client) -> None:
        # Quietly answering with BACE-1 numbers would be the worst outcome.
        response = real_client.get("/api/screening/ranking?target=EGFR")
        assert response.status_code == 404
        assert "EGFR" in response.text

    def test_the_response_carries_a_run(self, real_client) -> None:
        run = real_client.get("/api/screening/ranking").json()["run"]
        assert run["run_id"]
        assert run["git_sha"]


class TestBenchmark:
    def test_it_returns_the_comparison(self, real_client) -> None:
        response = real_client.get("/api/screening/benchmark")
        assert response.status_code == 200
        assert len(response.json()["data"]["points"]) > 0

    def test_classical_controls_are_present_alongside_the_quantum_arm(
        self, real_client
    ) -> None:
        # The whole point of the endpoint. A quantum score shown alone would
        # be a win over an opponent that was never fielded.
        data = real_client.get("/api/screening/benchmark").json()["data"]
        arms = {a["arm"] for point in data["points"] for a in point["arms"]}
        assert {"quantum", "rbf", "tanimoto", "linear"} <= arms

    def test_it_reports_across_several_training_sizes(self, real_client) -> None:
        data = real_client.get("/api/screening/benchmark").json()["data"]
        assert len({p["train_size"] for p in data["points"]}) > 1

    def test_every_mean_is_averaged_over_several_splits(self, real_client) -> None:
        data = real_client.get("/api/screening/benchmark").json()["data"]
        assert all(a["n_splits"] > 1 for p in data["points"] for a in p["arms"])

    def test_it_discloses_what_pca_discarded(self, real_client) -> None:
        data = real_client.get("/api/screening/benchmark").json()["data"]
        assert 0.0 < data["pca_explained_variance"]["value"] < 1.0

    def test_it_discloses_the_label_noise_in_the_dataset(self, real_client) -> None:
        # Reported rather than silently corrected.
        data = real_client.get("/api/screening/benchmark").json()["data"]
        agreement = data["label_agreement_with_pic50"]
        assert 0.9 < agreement["value"] < 1.0
        assert "disagree" in (agreement["note"] or "")

    def test_the_kernel_shortcut_is_shown_to_be_exact(self, real_client) -> None:
        # The matrix-product kernel is an optimisation of the pairwise-circuit
        # definition; the endpoint publishes the disagreement so the claim is
        # checkable rather than asserted.
        data = real_client.get("/api/screening/benchmark").json()["data"]
        assert data["kernel_shortcut_max_error"]["value"] < 1e-10

    def test_the_note_disclaims_quantum_advantage(self, real_client) -> None:
        note = real_client.get("/api/screening/benchmark").json()["data"]["note"].lower()
        assert "no quantum advantage" in note
        assert "classically simulable" in note

    def test_the_benchmark_names_its_recorded_source(self, real_client) -> None:
        data = real_client.get("/api/screening/benchmark").json()["data"]
        assert data["source"].startswith("recorded:")


class TestRouteRegistration:
    def test_both_routes_are_published_in_the_schema(self, real_client) -> None:
        paths = real_client.get("/api/openapi.json").json()["paths"]
        assert "/api/screening/ranking" in paths
        assert "/api/screening/benchmark" in paths

    def test_the_screener_is_declared_implemented(self, real_client) -> None:
        modules = real_client.get("/api/meta").json()["modules"]
        screener = next(m for m in modules if m["name"] == "molecular_screener")
        assert screener["claim_status"] == "implemented"
        assert screener["real_available"] is True


class TestAStructureIsDrawnFromRecordedData:
    """The structure endpoint.

    A rendered molecule is the most persuasive thing this module produces and
    the least evidential, so the tests here are mostly about what the response
    refuses to imply.
    """

    def test_a_ranked_compound_has_a_structure(self, real_client) -> None:
        ranking = real_client.get("/api/screening/ranking?backend=quantum").json()
        cid = ranking["data"]["compounds"][0]["source_id"]

        response = real_client.get(f"/api/screening/molecule/{cid}")
        assert response.status_code == 200
        assert response.json()["data"]["cid"] == cid

    def test_every_ranked_compound_can_be_drawn(self, real_client) -> None:
        #: The UI offers a structure for anything in the list, so a gap is a
        #: dead control rather than a missing nicety.
        for backend in BACKEND_NAMES:
            ranking = real_client.get(f"/api/screening/ranking?backend={backend}").json()
            for compound in ranking["data"]["compounds"]:
                cid = compound["source_id"]
                assert real_client.get(f"/api/screening/molecule/{cid}").status_code == 200, cid

    def test_atom_count_matches_coordinate_count(self, real_client) -> None:
        #: A mismatch would draw a molecule with atoms at the origin, which
        #: looks like a structure rather than like an error.
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        assert len(data["elements"]) == len(data["positions"])
        assert all(len(p) == 3 for p in data["positions"])

    def test_every_bond_points_at_real_atoms(self, real_client) -> None:
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        n = len(data["elements"])
        for first, second, order in data["bonds"]:
            assert 0 <= first < n
            assert 0 <= second < n
            assert first != second
            assert order in {1, 2, 3, 4}

    def test_the_structure_is_not_flat(self, real_client) -> None:
        #: An embedding that silently failed would leave every atom in a plane,
        #: and a flat drawing of a drug-like molecule is a wrong picture, not a
        #: stylistic one.
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        depths = {round(p[2], 1) for p in data["positions"]}
        assert len(depths) > 3

    def test_coordinates_are_labelled_as_computed_not_measured(self, real_client) -> None:
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        note = data["note"].lower()
        assert "computed" in note
        assert "not a measured geometry" in note
        assert "conformer" in note

    def test_it_says_nothing_was_docked(self, real_client) -> None:
        #: A 3D molecule beside a protein target invites exactly this reading,
        #: and nothing in this project docked anything.
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        assert "docked" in data["note"].lower()

    def test_it_refuses_to_imply_efficacy(self, real_client) -> None:
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        note = data["note"].lower()
        assert "not evidence" in note
        for word in ("effective", "potent", "promising", "candidate drug"):
            assert word not in note

    def test_descriptors_are_derived_and_never_measured(self, real_client) -> None:
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        assert data["descriptors"]
        for name, quantity in data["descriptors"].items():
            assert quantity["provenance"] == "derived", name

    def test_a_unitless_descriptor_carries_no_invented_unit(self, real_client) -> None:
        #: clogp is a log ratio and the counts are counts. Printing "units" for
        #: them would be the same error this project refuses in Module 4.
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        assert data["descriptors"]["clogp"]["unit"] is None
        assert data["descriptors"]["h_donors"]["unit"] is None
        assert data["descriptors"]["molecular_weight"]["unit"] == "g/mol"

    def test_the_toolkit_version_is_named(self, real_client) -> None:
        #: The coordinates are reproducible only against a stated version.
        data = real_client.get("/api/screening/molecule/BACE_45").json()["data"]
        assert data["rdkit_version"]
        assert "ETKDG" in data["method"]

    def test_an_unknown_compound_is_a_404_that_says_what_exists(self, real_client) -> None:
        response = real_client.get("/api/screening/molecule/NOT_A_COMPOUND")
        assert response.status_code == 404
        assert "embedded" in response.json()["error"]
