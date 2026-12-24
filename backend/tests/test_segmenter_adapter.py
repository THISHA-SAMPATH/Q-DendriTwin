"""Tests for the ONNX-backed segmentation adapter.

Tests needing the exported model skip when it is absent, so a fresh clone with
no `D:\\qdt\\models` still runs green.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.adapters.protocols import SegmentationResult, SegmenterProtocol
from app.adapters.segmenter import DEFAULT_THRESHOLD, ONNX_NAME, UNetSegmenter
from app.config import get_settings
from app.errors import AdapterUnavailableError, UnsupportedMediaError

MODEL_DIR = Path(r"D:\qdt\models")
exported_only = pytest.mark.skipif(
    not (MODEL_DIR / ONNX_NAME).exists(), reason="U-Net not exported"
)


@pytest.fixture
def scan(tmp_path: Path) -> Path:
    """A small greyscale PNG with a dark blob, shaped like a scan."""
    yy, xx = np.mgrid[0:200, 0:160]
    image = np.full((200, 160), 110, dtype=np.uint8)
    image[(xx - 80) ** 2 + (yy - 100) ** 2 < 900] = 40
    path = tmp_path / "scan.png"
    Image.fromarray(image).save(path)
    return path


def test_adapter_satisfies_the_protocol():
    assert isinstance(UNetSegmenter(MODEL_DIR), SegmenterProtocol)


def test_missing_model_refuses_rather_than_returning_an_empty_mask(tmp_path, scan):
    """ADR-0011: no silent fallback. An absent model is an error, not a blank
    mask that downstream code would treat as 'no lesion found'."""
    segmenter = UNetSegmenter(tmp_path / "nothing-here")
    with pytest.raises(AdapterUnavailableError, match="segmentation model not found"):
        segmenter.segment(scan, out_dir=tmp_path / "out")


def test_paths_are_derived_from_the_model_directory(tmp_path):
    segmenter = UNetSegmenter(tmp_path)
    # The served name comes from settings; ONNX_NAME is only the fallback.
    served = get_settings().segmenter_name
    assert segmenter.onnx_path == tmp_path / served
    assert segmenter.sidecar_path == tmp_path / Path(served).with_suffix(".json").name


def test_default_threshold_is_the_documented_fallback():
    assert DEFAULT_THRESHOLD == 0.5


@exported_only
def test_segment_writes_a_mask_and_reports_its_area(tmp_path, scan):
    segmenter = UNetSegmenter(MODEL_DIR)
    result = segmenter.segment(scan, out_dir=tmp_path / "out")

    assert isinstance(result, SegmentationResult)
    assert result.mask_path.exists()
    assert result.synthetic is False
    assert result.latency_ms > 0
    assert result.area_px >= 0


@exported_only
def test_mask_matches_the_input_resolution(tmp_path, scan):
    """The network runs at 128x128; the mask must come back at the scan's own
    size or every downstream area measurement is wrong by the scale factor."""
    segmenter = UNetSegmenter(MODEL_DIR)
    result = segmenter.segment(scan, out_dir=tmp_path / "out")
    with Image.open(result.mask_path) as mask:
        assert mask.size == (160, 200)


@exported_only
def test_mask_is_strictly_binary(tmp_path, scan):
    segmenter = UNetSegmenter(MODEL_DIR)
    result = segmenter.segment(scan, out_dir=tmp_path / "out")
    with Image.open(result.mask_path) as mask:
        values = set(np.unique(np.asarray(mask)).tolist())
    assert values <= {0, 255}, f"mask is not binary: {sorted(values)}"


@exported_only
def test_reported_area_matches_the_written_mask(tmp_path, scan):
    segmenter = UNetSegmenter(MODEL_DIR)
    result = segmenter.segment(scan, out_dir=tmp_path / "out")
    with Image.open(result.mask_path) as mask:
        counted = int((np.asarray(mask) > 127).sum())
    assert result.area_px == counted


@exported_only
def test_model_version_names_the_training_data(tmp_path, scan):
    """A version string that does not say what the model was trained on makes a
    result untraceable."""
    segmenter = UNetSegmenter(MODEL_DIR)
    segmenter.segment(scan, out_dir=tmp_path / "out")
    assert "busi" in segmenter.model_version.lower()


@exported_only
def test_threshold_comes_from_the_sidecar_not_a_constant(tmp_path, scan):
    sidecar_name = Path(get_settings().segmenter_name).with_suffix(".json").name
    sidecar = json.loads((MODEL_DIR / sidecar_name).read_text(encoding="utf-8"))
    segmenter = UNetSegmenter(MODEL_DIR)
    segmenter.segment(scan, out_dir=tmp_path / "out")
    assert segmenter._threshold == pytest.approx(float(sidecar["threshold"]))


@exported_only
def test_a_non_image_file_is_rejected_as_unsupported_media(tmp_path):
    bad = tmp_path / "not-a-scan.png"
    bad.write_text("this is not a PNG", encoding="utf-8")
    segmenter = UNetSegmenter(MODEL_DIR)
    with pytest.raises(UnsupportedMediaError):
        segmenter.segment(bad, out_dir=tmp_path / "out")


@exported_only
def test_session_is_loaded_once_and_reused(tmp_path, scan):
    segmenter = UNetSegmenter(MODEL_DIR)
    segmenter.segment(scan, out_dir=tmp_path / "out")
    first = segmenter._session
    segmenter.segment(scan, out_dir=tmp_path / "out")
    assert segmenter._session is first


@exported_only
def test_segmentation_is_deterministic(tmp_path, scan):
    """Two runs on one image must agree exactly, or no measured figure in the
    experiment log is reproducible."""
    segmenter = UNetSegmenter(MODEL_DIR)
    a = segmenter.segment(scan, out_dir=tmp_path / "a")
    b = segmenter.segment(scan, out_dir=tmp_path / "b")
    assert a.area_px == b.area_px
    with Image.open(a.mask_path) as first, Image.open(b.mask_path) as second:
        assert np.array_equal(np.asarray(first), np.asarray(second))
