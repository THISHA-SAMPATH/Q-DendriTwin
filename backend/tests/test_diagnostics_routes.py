"""Module 1 endpoints.

Two things are under test here that are not ordinary API behaviour:

* the upload path, which is the only place a stranger's bytes reach this
  project's disk, and
* the refusal to turn "found nothing" into "nothing is wrong", which is the
  failure mode this module was built to avoid.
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


def _png(width: int = 64, height: int = 64, colour: int = 0) -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", (width, height), colour).save(buffer, format="PNG")
    return buffer.getvalue()


def _noisy_png(width: int = 512, height: int = 512) -> bytes:
    """A PNG that is actually large. A flat colour compresses to a few hundred
    bytes however big the image is, which is no test of a byte cap."""
    import random

    from PIL import Image

    # Seeded for a reproducible fixture; nothing here is a secret.
    rng = random.Random(0)  # noqa: S311
    image = Image.new("L", (width, height))
    image.putdata([rng.randrange(256) for _ in range(width * height)])
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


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


def _post(client, data: bytes, name: str = "scan.png", content_type: str = "image/png"):
    return client.post(
        "/api/diagnostics/analyse",
        files={"file": (name, io.BytesIO(data), content_type)},
    )


class TestUploadIsNotTrusted:
    def test_a_non_image_is_refused(self, client) -> None:
        response = _post(client, b"#!/bin/sh\nrm -rf /\n", name="scan.png")
        assert response.status_code == 415

    def test_an_empty_body_is_refused(self, client) -> None:
        assert _post(client, b"").status_code == 415

    def test_a_declared_content_type_does_not_make_it_an_image(self, client) -> None:
        # The client sets this header; it is not evidence of anything.
        response = _post(client, b"not an image at all", content_type="image/png")
        assert response.status_code == 415

    def test_an_oversized_upload_is_refused(self, client, monkeypatch) -> None:
        from app.config import get_settings

        monkeypatch.setenv("QDT_MAX_UPLOAD_BYTES", "2048")
        get_settings.cache_clear()
        body = _noisy_png()
        assert len(body) > 2048, "the fixture must exceed the cap to test it"
        assert _post(client, body).status_code == 413

    def test_an_image_too_large_to_decode_is_refused(self, client, monkeypatch) -> None:
        # A byte cap alone does not bound memory: this file is tiny.
        from app.config import get_settings

        monkeypatch.setenv("QDT_MAX_IMAGE_PIXELS", "1024")
        get_settings.cache_clear()
        assert _post(client, _png(256, 256)).status_code == 413

    def test_a_truncated_image_is_refused(self, client) -> None:
        whole = _png(64, 64)
        assert _post(client, whole[: len(whole) // 2]).status_code == 415

    def test_the_client_filename_is_never_used_on_disk(self, client, tmp_path) -> None:
        # A name like this must not decide where anything is written.
        response = _post(client, _png(), name="../../../evil.png")
        assert response.status_code == 200
        assert not (tmp_path.parent / "evil.png").exists()
        stored = list((tmp_path / "runs").rglob("scan-*"))
        assert stored, "the upload should be stored under a generated name"
        assert all("evil" not in path.name for path in stored)


class TestMaskIsNotAFileServer:
    @pytest.mark.parametrize(
        "run_id",
        ["../../../../etc/passwd", "..", "....//....//config.py", "not-a-uuid", ""],
    )
    def test_a_run_id_that_is_not_a_run_id_is_refused(self, client, run_id: str) -> None:
        response = client.get(f"/api/diagnostics/mask/{run_id}")
        assert response.status_code in (404, 307), response.status_code

    def test_an_unknown_run_has_no_mask(self, client) -> None:
        response = client.get(f"/api/diagnostics/mask/{uuid.uuid4()}")
        assert response.status_code == 404

    def test_a_served_mask_refuses_to_be_sniffed(self, client) -> None:
        analysis = _post(client, _png(128, 128, colour=90)).json()["data"]
        url = analysis["segmentation"]["mask_url"]
        if url is None:
            pytest.skip("this fixture produced no mask")
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.headers["x-content-type-options"] == "nosniff"


class TestEveryFigureNamesTheModelThatProducedIt:
    """A run that does not record its model is a run that cannot be traced.

    The diagnostics route created its run row before touching the segmenter --
    the run id is what names the directory it segments into -- and never came
    back to fill the field in. Every analysis the platform ever served recorded
    `model_version: null`, and the top rail reads that field, so a reader who
    had just analysed a scan was shown `MODEL -`.

    The classification was worse: it carried no model version at all, in the
    response or anywhere else, so the platform's most consequential figure --
    the verdict and its confidence -- was the one with nothing attached to it.
    See ADR-0044.
    """

    def test_the_run_records_the_model_that_segmented(self, client) -> None:
        body = _post(client, _noisy_png()).json()
        recorded = body["run"]["model_version"]
        assert recorded is not None
        #: The same model the segmentation payload names, not a second answer.
        assert recorded == body["data"]["segmentation"]["model_version"]

    def test_the_verdict_names_its_own_model(self, client) -> None:
        body = _post(client, _noisy_png()).json()
        classification = body["data"].get("classification")
        if classification is None:
            pytest.skip("this frame localised nothing, so nothing was classified")
        assert classification["model_version"]

    def test_the_verdict_and_the_mask_are_not_claimed_to_share_a_model(self, client) -> None:
        """Two models run, and conflating them would misattribute the verdict.

        The rail can only show one. It shows the run's, which is the
        segmenter's, so the classifier's has to be legible on the figure it
        produced rather than inferred from the rail.
        """
        body = _post(client, _noisy_png()).json()
        classification = body["data"].get("classification")
        if classification is None:
            pytest.skip("this frame localised nothing, so nothing was classified")

        #: Both stubs report "unknown", so the two being distinct is a property
        #: of the real models rather than of the contract. Asserting it under
        #: stubs would be asserting something this run cannot know.
        if body["run"]["adapters"] != "real":
            pytest.skip("stub adapters report no model version to distinguish")

        assert classification["model_version"] != body["run"]["model_version"]


class TestTheResponseCannotBeMisread:
    def test_every_analysis_carries_the_measured_cohort(self, client) -> None:
        # So a per-image confidence is never the only number on screen.
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        cohort = data["cohort"]
        assert cohort["accuracy"]["provenance"] == "measured"
        assert cohort["base_rate"]["value"] > 0

    def test_confidence_is_not_labelled_as_a_probability_of_correctness(self, client) -> None:
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        if data["classification"] is None:
            pytest.skip("no lesion localised for this fixture")
        note = data["classification"]["confidence"]["note"] or ""
        assert "not a probability of being right" in note

    def test_the_cohort_reports_the_normal_scan_false_positive_area(self, client) -> None:
        # The model has no "no lesion" output; a response must not hide that.
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        quantity = data["cohort"]["normal_false_positive_area"]
        assert quantity["value"] > 0
        assert "no 'no lesion' output" in (quantity["note"] or "")

    def test_the_cohort_admits_the_rules_explain_a_minority(self, client) -> None:
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        quantity = data["cohort"]["rule_fidelity_capped"]
        assert quantity["value"] < 0.5
        assert "do not explain most" in (quantity["note"] or "")

    def test_features_are_labelled_once_rather_than_not_at_all(self, client) -> None:
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        assert data["feature_provenance"] == "derived"
        assert "not a physical measurement" in data["feature_scaling"]

    def test_the_note_refuses_a_clinical_reading(self, client) -> None:
        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        assert "not a diagnostic device" in data["note"]

    def test_the_outcome_is_a_closed_set(self, client) -> None:
        from app.schemas.diagnostics import OUTCOMES

        data = _post(client, _png(128, 128, colour=90)).json()["data"]
        assert data["outcome"] in OUTCOMES

    def test_the_response_carries_a_run(self, client) -> None:
        envelope = _post(client, _png(128, 128, colour=90)).json()
        assert envelope["run"]["run_id"]
        assert envelope["run"]["adapters"] == "fake"


class TestAnEmptyMaskIsNotABenignResult:
    """The behaviour this module exists to get right."""

    def test_nothing_found_returns_a_result_not_a_server_error(
        self, client, monkeypatch
    ) -> None:
        # A valid request that localises nothing is an outcome, not a fault.
        # A 5xx here would make a normal-looking scan indistinguishable from a
        # broken server.
        _force_empty_mask(monkeypatch, client)
        response = _post(client, _png(128, 128))
        assert response.status_code == 200
        assert response.json()["data"]["outcome"] == "no_lesion_localised"

    def test_nothing_found_yields_no_classification_at_all(self, client, monkeypatch) -> None:
        _force_empty_mask(monkeypatch, client)
        data = _post(client, _png(128, 128)).json()["data"]
        assert data["classification"] is None
        assert data["rules"] == []
        assert data["features"] is None

    def test_nothing_found_says_it_is_not_evidence_of_a_normal_scan(
        self, client, monkeypatch
    ) -> None:
        _force_empty_mask(monkeypatch, client)
        note = _post(client, _png(128, 128)).json()["data"]["note"]
        assert "not evidence that the scan is normal" in note

    def test_nothing_found_offers_no_mask_to_fetch(self, client, monkeypatch) -> None:
        _force_empty_mask(monkeypatch, client)
        data = _post(client, _png(128, 128)).json()["data"]
        assert data["segmentation"]["mask_url"] is None


def _force_empty_mask(monkeypatch: pytest.MonkeyPatch, client) -> None:
    """Make the segmenter localise nothing, whatever the image contains."""
    from app.adapters.protocols import SegmentationResult

    adapters = client.app.state.adapters
    original = adapters.segmenter.segment

    def empty(image_path: Path, *, out_dir: Path) -> SegmentationResult:
        result = original(image_path, out_dir=out_dir)
        return SegmentationResult(
            mask_path=result.mask_path,
            area_px=0,
            latency_ms=result.latency_ms,
            synthetic=result.synthetic,
        )

    monkeypatch.setattr(adapters.segmenter, "segment", empty)


@pytest.fixture
def real_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """The app wired to the real adapters and the exported models.

    Module-level rather than nested in a class: two test classes need it, and
    inheriting it would re-run the first class's tests under the second.
    """
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    if not BUSI.exists():
        pytest.skip(f"BUSI not present at {BUSI}")
    monkeypatch.setenv("QDT_ADAPTERS", "real")
    monkeypatch.setenv("QDT_DATA_ROOT", str(tmp_path))
    # Runs are written to the temporary root, but the models live where they
    # were exported to.
    models = Path("D:/qdt/models")
    if not models.exists():
        pytest.skip(f"no exported models at {models}")
    monkeypatch.setenv("QDT_MODEL_DIR", str(models))
    get_settings.cache_clear()
    with TestClient(create_app()) as test_client:
        yield test_client
    get_settings.cache_clear()


def _real_scan(kind: str) -> Path:
    found = sorted(
        path for path in (BUSI / kind).glob("*.png") if "mask" not in path.name.lower()
    )
    if not found:
        pytest.skip(f"no {kind} scans found")
    return found[0]


class TestAgainstRealScans:
    """Exercised against BUSI when it is present; skipped when it is not."""

    def test_a_lesion_scan_is_segmented_and_classified(self, real_client) -> None:
        with _real_scan("benign").open("rb") as handle:
            response = real_client.post(
                "/api/diagnostics/analyse", files={"file": ("s.png", handle, "image/png")}
            )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["outcome"] == "classified"
        assert data["segmentation"]["area_px"]["value"] > 0
        assert data["classification"]["label"] in ("suspicious", "not_suspicious")

    def test_a_rule_that_did_not_fire_is_marked_as_context(self, real_client) -> None:
        # The engine falls back to its top rule when none fires. Showing that
        # as the reason for a result would be inventing an explanation.
        with _real_scan("benign").open("rb") as handle:
            data = real_client.post(
                "/api/diagnostics/analyse", files={"file": ("s.png", handle, "image/png")}
            ).json()["data"]
        if data["any_rule_fired"]:
            pytest.skip("every returned rule fired for this scan")
        assert all(not rule["fired"] for rule in data["rules"])
        assert "offered as context rather than as the" in data["note"]

    def test_a_normal_scan_still_produces_a_lesion(self, real_client) -> None:
        # Documents the gap rather than asserting the model is right: BUSI
        # normal scans contain no lesion, and this model has no way to say so.
        # If this ever starts failing, the module gained a no-lesion path and
        # SCIENTIFIC_LIMITATIONS.md needs updating.
        with _real_scan("normal").open("rb") as handle:
            data = real_client.post(
                "/api/diagnostics/analyse", files={"file": ("s.png", handle, "image/png")}
            ).json()["data"]
        assert data["segmentation"]["area_px"]["value"] > 0
        assert data["cohort"]["normal_false_positive_area"]["value"] > 0


class TestTheProbabilityMapIsServedAsItWasDecided:
    """The sweep is only honest if it agrees with the mask beside it.

    The threshold is applied at model resolution and only then upscaled with
    nearest-neighbour. Serving the map at that same resolution is what lets a
    reader reproduce the served mask exactly; an upscaled map would smooth
    values the model never produced.

    Skipped without BUSI and the exported models: there is nothing to check
    unless real probabilities exist.
    """

    def _segmentation(self, real_client) -> dict:
        with _real_scan("benign").open("rb") as handle:
            response = real_client.post(
                "/api/diagnostics/analyse", files={"file": ("s.png", handle, "image/png")}
            )
        assert response.status_code == 200
        return response.json()["data"]["segmentation"]

    def test_a_real_analysis_offers_a_probability_map(self, real_client) -> None:
        data = self._segmentation(real_client)
        assert data["probability_url"] is not None
        assert data["probability_url"].startswith("/api/diagnostics/probability/")

    def test_it_reports_the_threshold_the_mask_was_made_at(self, real_client) -> None:
        data = self._segmentation(real_client)
        assert data["threshold"] is not None
        assert 0.0 < data["threshold"]["value"] < 1.0

    def test_the_threshold_says_it_came_from_training(self, real_client) -> None:
        # A number the interface shows a reader carries where it came from
        # (ADR-0004). This one is a training choice, not a measurement of the
        # scan being analysed, and the note has to say so.
        threshold = self._segmentation(real_client)["threshold"]
        assert threshold["provenance"] == "derived"
        assert "during training" in threshold["note"]

    def test_the_map_is_greyscale_at_model_resolution(self, real_client) -> None:
        from io import BytesIO

        from PIL import Image

        from app.adapters.segmenter import INPUT_SIZE

        data = self._segmentation(real_client)
        response = real_client.get(data["probability_url"])
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"

        with Image.open(BytesIO(response.content)) as handle:
            assert handle.mode == "L"
            assert handle.size == (INPUT_SIZE, INPUT_SIZE)

    def test_thresholding_the_map_reproduces_the_served_mask(self, real_client) -> None:
        """The assertion the whole feature rests on.

        If this drifts, the sweep shows a boundary the model never drew while
        the mask beside it shows another, and a reader has no way to tell
        which one the result came from.
        """
        from io import BytesIO

        import numpy as np
        from PIL import Image

        data = self._segmentation(real_client)
        probability_png = real_client.get(data["probability_url"]).content
        mask_png = real_client.get(data["mask_url"]).content

        with Image.open(BytesIO(mask_png)) as handle:
            served = np.asarray(handle.convert("L")) > 127

        with Image.open(BytesIO(probability_png)) as handle:
            # The map is stored as rounded bytes, so the comparison is made in
            # the units the file actually holds rather than in floats it does not.
            cut = round(data["threshold"]["value"] * 255)
            small = np.asarray(handle) > cut
            upscaled = Image.fromarray((small * 255).astype(np.uint8)).resize(
                (served.shape[1], served.shape[0]), Image.Resampling.NEAREST
            )
            rebuilt = np.asarray(upscaled) > 127

        assert rebuilt.shape == served.shape
        # Exact equality, not a tolerance: the same operation on the same
        # bytes, and anything looser would hide a real divergence.
        assert np.array_equal(rebuilt, served)

    def test_a_bad_run_id_cannot_walk_out_of_the_runs_directory(self, real_client) -> None:
        for attempt in ("..", "not-a-run-id", "%2e%2e"):
            assert real_client.get(f"/api/diagnostics/probability/{attempt}").status_code == 404


class TestTheFakeAdapterOffersNoProbabilities:
    def test_null_rather_than_a_plausible_gradient(self, client) -> None:
        # The fake draws its masks instead of inferring them, so it has no
        # probabilities. Null is the truthful answer; inventing a gradient
        # would be fabricating a model output.
        data = _post(client, _noisy_png()).json()["data"]["segmentation"]
        assert data["probability_url"] is None
        assert data["threshold"] is None
