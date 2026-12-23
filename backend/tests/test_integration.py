"""Milestone 7: the modules as one platform rather than four demonstrations.

What is under test here is not any single endpoint -- each has its own file --
but the seams between them, and the claims the platform makes about those seams:

* the pipeline writes itself down, so a result can be traced back to a frame;
* the chain scan -> mask -> mesh is connected in the database, not just on disk;
* the same bytes uploaded twice are one scan, not two independent cases;
* the report states which of the blueprint's arrows are real, and keeps saying
  the screener's compounds have nothing to do with a breast ultrasound; and
* the system's own self-description matches what it actually does, which is the
  specific thing that drifted during Milestone 6.
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("pydantic_settings")
pytest.importorskip("PIL")

BUSI = Path("D:/qdt/datasets/busi_raw")


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("QDT_ADAPTERS", "fake")
    monkeypatch.setenv("QDT_DATA_ROOT", str(tmp_path))
    get_settings.cache_clear()
    with TestClient(create_app()) as test_client:
        yield test_client
    get_settings.cache_clear()


def _png(width: int = 128, height: int = 128, shade: int = 40) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", (width, height), shade).save(buffer, format="PNG")
    return buffer.getvalue()


def _analyse(client, payload: bytes | None = None, name: str = "scan.png") -> dict:
    response = client.post(
        "/api/diagnostics/analyse",
        files={"file": (name, io.BytesIO(payload or _png()), "image/png")},
    )
    assert response.status_code == 200, response.text
    return response.json()


class TestThePipelineWritesItselfDown:
    """Every endpoint created a `runs` row and then put its real output on disk.

    `scans`, `analyses` and `rules` were designed in Milestone 2, documented,
    unit-tested -- and never written to by the application, so the database
    recorded that something had happened and nothing about what.
    """

    def test_analysing_a_scan_records_the_scan(self, client) -> None:
        from sqlalchemy import func, select

        from app.db.models import Scan
        from app.db.session import session_scope

        _analyse(client)

        with session_scope() as session:
            assert session.scalar(select(func.count()).select_from(Scan)) == 1

    def test_the_analysis_is_linked_to_the_scan_and_the_run(self, client) -> None:
        from app.db.session import session_scope
        from app.records import analysis_for_run

        body = _analyse(client)
        run_id = body["run"]["run_id"]

        with session_scope() as session:
            analysis = analysis_for_run(session, run_id)
            assert analysis is not None
            assert analysis.run_id == run_id
            assert analysis.scan is not None
            assert analysis.adapters == "fake"

    def test_the_recorded_digest_is_of_the_bytes_that_were_sent(self, client) -> None:
        import hashlib

        from app.db.session import session_scope
        from app.records import analysis_for_run

        payload = _png(shade=77)
        body = _analyse(client, payload)

        with session_scope() as session:
            analysis = analysis_for_run(session, body["run"]["run_id"])
            assert analysis is not None
            assert analysis.scan.sha256 == hashlib.sha256(payload).hexdigest()

    def test_rules_are_recorded_against_the_analysis(self, client) -> None:
        from sqlalchemy import func, select

        from app.db.models import Rule
        from app.db.session import session_scope
        from app.records import analysis_for_run

        body = _analyse(client)
        if body["data"]["outcome"] != "classified":
            pytest.skip("this frame localised nothing, so no rules were extracted")

        with session_scope() as session:
            analysis = analysis_for_run(session, body["run"]["run_id"])
            assert analysis is not None
            count = session.scalar(
                select(func.count()).select_from(Rule).where(Rule.analysis_id == analysis.id)
            )
            assert count == len(body["data"]["rules"])

    def test_an_unmeasured_rule_figure_is_stored_as_null_not_zero(self, client) -> None:
        """ADR-0026. A stored 0.0 says the rule covers no cases at all."""
        from sqlalchemy import select

        from app.db.models import Rule
        from app.db.session import session_scope

        body = _analyse(client)
        if body["data"]["outcome"] != "classified":
            pytest.skip("this frame localised nothing, so no rules were extracted")

        served = body["data"]["rules"][0]
        with session_scope() as session:
            stored = session.scalars(select(Rule)).first()
            assert stored is not None
            if served["support"]["value"] is None:
                assert stored.support is None

    def test_dice_is_not_recorded_for_an_uploaded_frame(self, client) -> None:
        """There is no reference mask for an upload, so there is no agreement
        score. The held-out figure the API reports belongs to the checkpoint;
        writing it here would turn a cohort statistic into a per-scan result."""
        from app.db.session import session_scope
        from app.records import analysis_for_run

        body = _analyse(client)

        with session_scope() as session:
            analysis = analysis_for_run(session, body["run"]["run_id"])
            assert analysis is not None
            assert analysis.dice is None


class TestTheSameBytesAreOneScan:
    def test_re_uploading_the_same_frame_reuses_the_scan(self, client) -> None:
        """`scans.sha256` is unique and the model has always claimed this.

        It matters beyond disk use: the same BUSI frame uploaded twice under
        different names must not read as two independent cases.
        """
        from sqlalchemy import func, select

        from app.db.models import Analysis, Scan
        from app.db.session import session_scope

        payload = _png(shade=91)
        _analyse(client, payload, name="first.png")
        _analyse(client, payload, name="second.png")

        with session_scope() as session:
            assert session.scalar(select(func.count()).select_from(Scan)) == 1
            # Re-analysing is legitimate -- a different seed or adapter set is a
            # different result -- so the analyses are not deduplicated.
            assert session.scalar(select(func.count()).select_from(Analysis)) == 2

    def test_a_different_frame_is_a_different_scan(self, client) -> None:
        from sqlalchemy import func, select

        from app.db.models import Scan
        from app.db.session import session_scope

        _analyse(client, _png(shade=10))
        _analyse(client, _png(shade=200))

        with session_scope() as session:
            assert session.scalar(select(func.count()).select_from(Scan)) == 2

    def test_the_duplicate_upload_is_not_left_on_disk(self, client, tmp_path: Path) -> None:
        payload = _png(shade=123)
        _analyse(client, payload)
        _analyse(client, payload)

        stored = list(tmp_path.rglob("scan-*.png"))
        assert len(stored) == 1


class TestTheChainReachesTheTwin:
    def test_reconstructing_records_the_mesh_against_the_analysis(self, client) -> None:
        """`analyses.mesh_path` existed from Milestone 2 and nothing set it, so
        no row in the database connected a reconstruction to its scan."""
        from app.db.session import session_scope
        from app.records import analysis_for_run

        body = _analyse(client)
        run_id = body["run"]["run_id"]
        if not body["data"]["segmentation"]["mask_url"]:
            pytest.skip("nothing was localised, so there is no mask to reconstruct")

        twin = client.get(f"/api/twin/{run_id}")
        assert twin.status_code == 200, twin.text

        with session_scope() as session:
            analysis = analysis_for_run(session, run_id)
            assert analysis is not None
            assert analysis.mask_path is not None
            if twin.json()["data"]["outcome"] == "reconstructed":
                assert analysis.mesh_path is not None

    def test_the_twin_names_the_run_it_was_built_from(self, client) -> None:
        body = _analyse(client)
        run_id = body["run"]["run_id"]
        if not body["data"]["segmentation"]["mask_url"]:
            pytest.skip("nothing was localised")

        twin = client.get(f"/api/twin/{run_id}").json()
        assert twin["data"]["source_run_id"] == run_id
        # The reconstruction is its own reproducible step, so it has its own run.
        assert twin["run"]["run_id"] != run_id


class TestTheSessionReport:
    def test_a_report_needs_a_recorded_analysis(self, client) -> None:
        missing = client.get(f"/api/session/{uuid.uuid4()}")
        assert missing.status_code == 404

    def test_a_run_id_that_is_not_one_is_refused(self, client) -> None:
        for candidate in ("../../etc/passwd", "not-a-uuid", "..", "%2e%2e"):
            response = client.get(f"/api/session/{candidate}")
            assert response.status_code in {404, 400}, candidate

    def test_the_report_describes_the_scan_that_was_analysed(self, client) -> None:
        body = _analyse(client)
        run_id = body["run"]["run_id"]

        report = client.get(f"/api/session/{run_id}")
        assert report.status_code == 200, report.text
        data = report.json()["data"]

        assert data["scan"]["width"]["value"] == 128
        assert data["scan"]["height"]["value"] == 128
        assert len(data["scan"]["digest"]) == 12
        assert data["diagnostics"]["adapters"] == "fake"

    def test_the_digest_is_truncated(self, client) -> None:
        """A full hash invites being treated as an identifier for a person
        rather than for a file. Twelve characters still match two reports."""
        import hashlib

        payload = _png(shade=55)
        body = _analyse(client, payload)
        data = client.get(f"/api/session/{body['run']['run_id']}").json()["data"]

        full = hashlib.sha256(payload).hexdigest()
        assert data["scan"]["digest"] == full[:12]
        assert full not in report_text(data)

    def test_the_outcome_follows_the_chain(self, client) -> None:
        body = _analyse(client)
        run_id = body["run"]["run_id"]
        has_mask = bool(body["data"]["segmentation"]["mask_url"])

        before = client.get(f"/api/session/{run_id}").json()["data"]
        if not has_mask:
            assert before["outcome"] == "no_lesion_localised"
            assert before["twin"]["built"] is False
            return

        assert before["outcome"] == "analysed"
        assert before["twin"]["built"] is False

        twin = client.get(f"/api/twin/{run_id}").json()
        after = client.get(f"/api/session/{run_id}").json()["data"]
        if twin["data"]["outcome"] == "reconstructed":
            assert after["outcome"] == "reconstructed"
            assert after["twin"]["built"] is True

    def test_an_empty_mask_is_not_called_a_normal_scan(self, client) -> None:
        body = _analyse(client)
        if body["data"]["segmentation"]["mask_url"]:
            pytest.skip("this frame localised something")

        data = client.get(f"/api/session/{body['run']['run_id']}").json()["data"]
        note = data["twin"]["note"].lower()
        assert "not evidence" in note
        assert "3.1%" in data["twin"]["note"]

    def test_the_report_runs_no_model(self, client, monkeypatch) -> None:
        """It is assembled from rows. If a figure is not in the database it is
        not in the report, which is what makes it a record and not a re-run."""
        body = _analyse(client)
        run_id = body["run"]["run_id"]

        import app.mesh as mesh_module

        def explode(*_args: object, **_kwargs: object) -> None:  # pragma: no cover
            raise AssertionError("the report rebuilt geometry instead of reading it")

        monkeypatch.setattr(mesh_module, "build_twin", explode)
        assert client.get(f"/api/session/{run_id}").status_code == 200


class TestTheTwinArrowResolvesAgainstTheOutcome:
    """The mapping itself, with no scan involved.

    The integration tests above can only exercise whichever outcome the stub
    frame happens to produce, and the outcome that carried the bug -- a scan
    where the segmenter localised nothing -- is the one they skip. This covers
    all three directly, so the regression cannot hide behind a fixture.
    """

    def test_every_outcome_has_a_link_state(self) -> None:
        import typing

        from app.routers.session import TWIN_LINK
        from app.schemas.session import ReportData

        outcomes = set(typing.get_args(ReportData.model_fields["outcome"].annotation))
        assert set(TWIN_LINK) == outcomes

    def test_only_a_built_reconstruction_is_connected(self) -> None:
        from app.routers.session import _links

        for outcome in ("analysed", "no_lesion_localised"):
            twin = _links(outcome)[0]
            assert twin.target == "bio_digital_twin"
            assert twin.status == "available", outcome
            #: The present tense is the whole defect. It may only be used when
            #: a reconstruction actually exists.
            assert "is reconstructed from the mask" not in twin.detail

        twin = _links("reconstructed")[0]
        assert twin.status == "connected"
        assert "is reconstructed from the mask" in twin.detail

    def test_the_other_three_arrows_never_change(self) -> None:
        from app.routers.session import _links

        for outcome in ("reconstructed", "analysed", "no_lesion_localised"):
            others = _links(outcome)[1:]
            assert len(others) == 3
            assert all(link.status == "not_connected" for link in others)


class TestTheReportStatesWhichArrowsAreReal:
    """The blueprint draws a four-arrow chain. One of them exists.

    A report that rendered all four modules side by side would imply the other
    three, so each is stated as data with its real status.
    """

    def _links(self, client) -> dict[tuple[str, str], dict]:
        body = _analyse(client)
        data = client.get(f"/api/session/{body['run']['run_id']}").json()["data"]
        return {(link["source"], link["target"]): link for link in data["links"]}

    def test_every_arrow_in_the_blueprint_is_accounted_for(self, client) -> None:
        links = self._links(client)
        assert ("dendritic_edge_ai", "bio_digital_twin") in links
        assert ("dendritic_edge_ai", "federated_qkd") in links
        assert ("federated_qkd", "molecular_screener") in links
        assert ("dendritic_edge_ai", "molecular_screener") in links

    def test_the_twin_arrow_is_the_only_one_that_can_ever_be_real(self, client) -> None:
        """Three of the four arrows are `not_connected` whatever the scan did."""
        links = self._links(client)
        real = [key for key, link in links.items() if link["status"] != "not_connected"]
        assert real == [("dendritic_edge_ai", "bio_digital_twin")]

    def test_the_twin_arrow_describes_this_scan_not_the_platform(self, client) -> None:
        """The status is a claim about the report in front of the reader.

        It was served as a constant, so a scan in which the segmenter localised
        nothing still read "The twin is reconstructed from the mask this
        analysis produced" -- the report's one true claim, made false by the
        only state in which it could be. See ADR-0043.
        """
        body = _analyse(client)
        run_id = body["run"]["run_id"]
        data = client.get(f"/api/session/{run_id}").json()["data"]
        link = next(link for link in data["links"] if link["target"] == "bio_digital_twin")

        expected = {
            "reconstructed": "connected",
            "analysed": "available",
            "no_lesion_localised": "available",
        }[data["outcome"]]
        assert link["status"] == expected

        #: Only a built reconstruction may be spoken of in the present tense.
        if data["outcome"] != "reconstructed":
            assert "is reconstructed from the mask" not in link["detail"]

    def test_a_scan_with_no_lesion_claims_no_reconstruction(self, client) -> None:
        body = _analyse(client)
        if body["data"]["segmentation"]["mask_url"]:
            pytest.skip("this frame localised something")

        data = client.get(f"/api/session/{body['run']['run_id']}").json()["data"]
        link = next(link for link in data["links"] if link["target"] == "bio_digital_twin")
        assert link["status"] == "available"
        detail = link["detail"].lower()
        assert "nothing to carry" in detail

        #: The empty-mask caveat belongs to the twin note, which sits directly
        #: above this section in the report. Stating it twice in one view is
        #: the repetition this interface is already too fond of, so the link
        #: points at it instead of restating it.
        assert "3.1%" not in detail
        assert "3.1%" in data["twin"]["note"]

    def test_building_the_twin_connects_the_arrow(self, client) -> None:
        body = _analyse(client)
        if not body["data"]["segmentation"]["mask_url"]:
            pytest.skip("this frame localised nothing, so there is nothing to build")
        run_id = body["run"]["run_id"]

        before = client.get(f"/api/session/{run_id}").json()["data"]
        assert before["outcome"] == "analysed"
        before_link = next(
            link for link in before["links"] if link["target"] == "bio_digital_twin"
        )
        assert before_link["status"] == "available"

        twin = client.get(f"/api/twin/{run_id}").json()
        if twin["data"]["outcome"] != "reconstructed":
            pytest.skip("the mesh could not be built for this frame")

        after = client.get(f"/api/session/{run_id}").json()["data"]
        after_link = next(
            link for link in after["links"] if link["target"] == "bio_digital_twin"
        )
        assert after_link["status"] == "connected"
        assert "is reconstructed from the mask" in after_link["detail"]

    def test_the_qkd_link_says_no_scan_is_transmitted(self, client) -> None:
        detail = self._links(client)[("dendritic_edge_ai", "federated_qkd")]["detail"]
        assert "no gradient from this scan" in detail.lower()

    def test_the_screener_link_names_the_mismatch(self, client) -> None:
        """BACE-1 is studied in Alzheimer's disease; the scans are breast
        ultrasound. Presenting compounds beside a lesion verdict would assert a
        therapeutic relationship that does not exist."""
        detail = self._links(client)[("dendritic_edge_ai", "molecular_screener")]["detail"]
        assert "bace-1" in detail.lower()
        assert "breast ultrasound" in detail.lower()

    def test_no_compound_appears_in_a_session_report(self, client) -> None:
        """The strongest form of the claim above: the report carries no
        compound at all, so none can be read as a candidate treatment."""
        body = _analyse(client)
        text = client.get(f"/api/session/{body['run']['run_id']}").text.lower()

        screening = client.get("/api/screening/ranking?target=bace1&backend=rbf&top_k=5")
        if screening.status_code == 200:
            for compound in screening.json()["data"]["compounds"]:
                assert compound["smiles"].lower() not in text

    def test_the_blueprint_note_does_not_claim_a_pipeline(self, client) -> None:
        body = _analyse(client)
        data = client.get(f"/api/session/{body['run']['run_id']}").json()["data"]
        assert "not a pipeline" in data["blueprint_note"].lower()


class TestTheSystemDescribesItselfCorrectly:
    """The drift this milestone found: /api/meta reported the twin as
    unimplemented, with a synthetic stiffness overlay, for all of Milestone 6.
    """

    def test_the_twin_is_reported_as_implemented(self, client) -> None:
        modules = {m["name"]: m for m in client.get("/api/meta").json()["modules"]}
        twin = modules["bio_digital_twin"]
        assert twin["claim_status"] == "implemented"
        assert twin["real_available"] is True

    def test_meta_does_not_claim_a_stiffness_overlay(self, client) -> None:
        modules = {m["name"]: m for m in client.get("/api/meta").json()["modules"]}
        note = modules["bio_digital_twin"]["note"].lower()
        assert "no stiffness" in note
        assert "synthetic stiffness" not in note

    def test_every_module_meta_describes_has_a_known_status(self, client) -> None:
        from app.routers.meta import _MODULES, _is_implemented

        for _name, probe, _milestone, _note in _MODULES:
            assert isinstance(_is_implemented(probe), bool)

    def test_an_unknown_probe_raises_rather_than_reading_as_planned(self) -> None:
        """Silently reporting PLANNED is how the twin came to be described as
        unimplemented while it was serving requests."""
        from app.routers.meta import _is_implemented

        with pytest.raises(KeyError):
            _is_implemented("no_such_module")


class TestAgainstARealScan:
    @pytest.mark.skipif(not BUSI.exists(), reason="BUSI is not on this machine")
    def test_a_real_frame_goes_from_upload_to_report(self, client) -> None:
        frame = BUSI / "malignant" / "malignant (1).png"
        if not frame.is_file():
            pytest.skip("that BUSI frame is not present")

        body = _analyse(client, frame.read_bytes(), name=frame.name)
        run_id = body["run"]["run_id"]

        if body["data"]["segmentation"]["mask_url"]:
            client.get(f"/api/twin/{run_id}")

        report = client.get(f"/api/session/{run_id}")
        assert report.status_code == 200, report.text
        data = report.json()["data"]
        assert data["scan"]["width"]["value"] > 0
        assert len(data["links"]) == 4


def report_text(data: dict) -> str:
    import json

    return json.dumps(data)
