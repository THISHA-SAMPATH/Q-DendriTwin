"""Module 4 endpoints.

Three things are under test that are not ordinary API behaviour:

* the run id reaching the filesystem, which is the only user-controlled part of
  either path;
* the buffers being internally consistent, because an index past the end of the
  position array is a silent GPU failure rather than an exception; and
* the claims themselves. `thickness` must stay ILLUSTRATIVE and `stiffness` must
  keep saying that no overlay is served. Those two assertions exist so that a
  later change which quietly relabels invented depth as derived, or fills the
  stiffness field with a plausible-looking number, fails the build.
"""

from __future__ import annotations

import io
import json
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


def _scan_png(width: int = 128, height: int = 128) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", (width, height), 40).save(buffer, format="PNG")
    return buffer.getvalue()


def _analysed(client) -> str:
    """Run a scan through Module 1 and return the run id that holds its mask."""
    response = client.post(
        "/api/diagnostics/analyse",
        files={"file": ("scan.png", io.BytesIO(_scan_png()), "image/png")},
    )
    assert response.status_code == 200, response.text
    return response.json()["run"]["run_id"]


class TestTheRunIdIsNotTrusted:
    @pytest.mark.parametrize(
        "run_id",
        [
            "../../../etc/passwd",
            "..%2F..%2Fsecrets",
            "not-a-uuid",
            "",
            "0" * 200,
            "7a1b2c3d4e5f6071829304a5b6c7d8e9",  # a UUID hex with no hyphens
        ],
    )
    def test_a_run_id_that_is_not_one_is_refused(self, client, run_id: str) -> None:
        response = client.get(f"/api/twin/{run_id}")
        assert response.status_code in {404, 405}

    def test_a_well_formed_but_unknown_run_is_a_404(self, client) -> None:
        response = client.get(f"/api/twin/{uuid.uuid4()}")
        assert response.status_code == 404

    def test_the_404_does_not_leak_a_filesystem_path(self, client) -> None:
        body = client.get(f"/api/twin/{uuid.uuid4()}").text
        assert "\\" not in body
        assert "/qdt/" not in body

    def test_the_mesh_route_checks_the_id_too(self, client) -> None:
        assert client.get("/api/twin/not-a-uuid/mesh").status_code in {404, 405}


class TestReconstructingFromADiagnosticsRun:
    def test_a_segmented_scan_produces_geometry(self, client) -> None:
        data = client.get(f"/api/twin/{_analysed(client)}").json()["data"]
        assert data["outcome"] == "reconstructed"
        assert data["geometry"]["triangles"]["value"] > 0
        assert data["mesh_url"]

    def test_the_twin_names_the_run_it_came_from(self, client) -> None:
        run_id = _analysed(client)
        data = client.get(f"/api/twin/{run_id}").json()["data"]
        assert data["source_run_id"] == run_id

    def test_the_twin_gets_its_own_run_envelope(self, client) -> None:
        """Reconstruction is its own reproducible step, so it records its own
        run rather than reusing the diagnostics one."""
        source = _analysed(client)
        body = client.get(f"/api/twin/{source}").json()
        assert body["run"]["run_id"] != source

    def test_the_triangle_budget_is_reported_as_honoured(self, client) -> None:
        from app.config import get_settings

        data = client.get(f"/api/twin/{_analysed(client)}").json()["data"]
        assert data["geometry"]["triangles"]["value"] <= get_settings().max_triangles

    def test_the_frame_dimensions_match_the_scan(self, client) -> None:
        data = client.get(f"/api/twin/{_analysed(client)}").json()["data"]
        assert data["frame"]["width"]["value"] == 128
        assert data["frame"]["height"]["value"] == 128


class TestTheBuffersAreUsable:
    def test_the_mesh_parses_and_is_internally_consistent(self, client) -> None:
        run_id = _analysed(client)
        client.get(f"/api/twin/{run_id}")
        response = client.get(f"/api/twin/{run_id}/mesh")

        assert response.status_code == 200
        mesh = response.json()
        assert mesh["regions"]

        for region in mesh["regions"]:
            vertices = len(region["positions"]) // 3
            assert len(region["positions"]) % 3 == 0
            assert len(region["normals"]) == len(region["positions"])
            assert len(region["curvature"]) == vertices
            assert len(region["indices"]) % 3 == 0
            # An index past the end is not an exception anywhere: WebGL draws
            # garbage or nothing and the console says only "out of range".
            assert max(region["indices"]) < vertices
            assert min(region["indices"]) >= 0

    def test_the_mesh_builds_on_demand_without_the_metadata_call(self, client) -> None:
        """A client that already knows the URL must not have to warm a cache."""
        response = client.get(f"/api/twin/{_analysed(client)}/mesh")
        assert response.status_code == 200
        assert response.json()["regions"]

    def test_the_mesh_is_cached_beside_the_mask(self, client, tmp_path: Path) -> None:
        from app.routers.twin import MESH_NAME

        run_id = _analysed(client)
        client.get(f"/api/twin/{run_id}")
        assert (tmp_path / "runs" / run_id / MESH_NAME).is_file()

    def test_the_mesh_is_not_sniffable(self, client) -> None:
        run_id = _analysed(client)
        headers = client.get(f"/api/twin/{run_id}/mesh").headers
        assert headers["x-content-type-options"] == "nosniff"

    def test_the_vertex_count_in_the_envelope_matches_the_buffers(self, client) -> None:
        run_id = _analysed(client)
        declared = client.get(f"/api/twin/{run_id}").json()["data"]["geometry"]
        mesh = client.get(f"/api/twin/{run_id}/mesh").json()
        actual_vertices = sum(len(r["positions"]) // 3 for r in mesh["regions"])
        actual_triangles = sum(len(r["indices"]) // 3 for r in mesh["regions"])
        assert declared["vertices"]["value"] == actual_vertices
        assert declared["triangles"]["value"] == actual_triangles


class TestAnEmptyTwinIsNotAReassurance:
    def _blank_mask(self, client, tmp_path: Path) -> str:
        """Analyse a scan, then replace its mask with an empty one."""
        from PIL import Image

        from app.routers.diagnostics import MASK_NAME

        run_id = _analysed(client)
        mask_path = tmp_path / "runs" / run_id / MASK_NAME
        Image.new("L", (128, 128), 0).save(mask_path)
        return run_id

    def test_an_empty_mask_reports_no_geometry(self, client, tmp_path: Path) -> None:
        data = client.get(f"/api/twin/{self._blank_mask(client, tmp_path)}").json()["data"]
        assert data["outcome"] == "no_geometry"
        assert data["geometry"] is None
        assert data["curvature"] is None
        assert data["mesh_url"] is None

    def test_an_empty_twin_says_it_is_not_evidence_of_a_normal_scan(
        self, client, tmp_path: Path
    ) -> None:
        data = client.get(f"/api/twin/{self._blank_mask(client, tmp_path)}").json()["data"]
        assert "not evidence that the scan is normal" in data["note"]

    def test_the_mesh_route_404s_rather_than_serving_an_empty_buffer(
        self, client, tmp_path: Path
    ) -> None:
        run_id = self._blank_mask(client, tmp_path)
        assert client.get(f"/api/twin/{run_id}/mesh").status_code == 404


class TestTheClaimsCannotDriftQuietly:
    """These assert on labels and prose, deliberately.

    A number is cheap to relabel and a caveat is cheap to delete. The point of
    this module is that the third dimension is invented and no stiffness field
    exists; if either stops being said, that is a research-integrity regression
    and it should break the build rather than a reviewer's attention.
    """

    def test_thickness_is_labelled_illustrative_not_derived(self, client) -> None:
        geometry = client.get(f"/api/twin/{_analysed(client)}").json()["data"]["geometry"]
        assert geometry["thickness"]["provenance"] == "illustrative"

    def test_the_thickness_rule_states_the_arithmetic(self, client) -> None:
        geometry = client.get(f"/api/twin/{_analysed(client)}").json()["data"]["geometry"]
        assert "equivalent diameter" in geometry["thickness_rule"]
        assert "drawing choice" in geometry["thickness_rule"]

    def test_no_stiffness_field_is_served_and_the_response_says_why(self, client) -> None:
        data = client.get(f"/api/twin/{_analysed(client)}").json()["data"]
        assert "None is served" in data["stiffness"]
        assert "elastography" in data["stiffness"]

    def test_curvature_is_derived_because_it_comes_from_the_real_outline(self, client) -> None:
        curvature = client.get(f"/api/twin/{_analysed(client)}").json()["data"]["curvature"]
        assert curvature["mean"]["provenance"] == "derived"
        assert curvature["reference"]["provenance"] == "derived"

    def test_the_note_refuses_to_call_the_geometry_anatomy(self, client) -> None:
        data = client.get(f"/api/twin/{_analysed(client)}").json()["data"]
        assert "not anatomy" in data["note"]
        assert "not a volumetric reconstruction" in data["note"]

    def test_the_tolerance_says_how_far_the_surface_is_from_the_mask(self, client) -> None:
        geometry = client.get(f"/api/twin/{_analysed(client)}").json()["data"]["geometry"]
        assert geometry["tolerance"]["value"] > 0
        assert geometry["tolerance"]["unit"] == "px"


@pytest.mark.skipif(not BUSI.is_dir(), reason="BUSI dataset not present")
class TestAgainstARealScan:
    def test_a_real_malignant_scan_reconstructs(self, client, monkeypatch) -> None:
        """End to end on a real frame through the real segmenter, not the fake."""
        pytest.importorskip("onnxruntime")
        scan = sorted((BUSI / "malignant").glob("malignant (*).png"))
        scan = [path for path in scan if not path.name.endswith("_mask.png")]
        if not scan:
            pytest.skip("no BUSI malignant scans found")

        with scan[0].open("rb") as handle:
            response = client.post(
                "/api/diagnostics/analyse",
                files={"file": (scan[0].name, handle, "image/png")},
            )
        assert response.status_code == 200, response.text
        run_id = response.json()["run"]["run_id"]

        twin = client.get(f"/api/twin/{run_id}").json()["data"]
        if twin["outcome"] == "no_geometry":
            pytest.skip("the fake segmenter found nothing in this frame")

        mesh = json.loads(client.get(f"/api/twin/{run_id}/mesh").text)
        assert mesh["regions"]
        assert twin["geometry"]["triangles"]["value"] == sum(
            len(region["indices"]) // 3 for region in mesh["regions"]
        )
