"""The three artefacts the deployed API serves.

These are committed (`backend/models/`, 496 KB) because the deployment runs
`QDT_ADAPTERS=real` and the image copies them to `/models`. Nothing else in the
suite looks at them: the adapter tests read `QDT_MODEL_DIR`, which on this
machine points at `D:/qdt/models`, so a committed artefact that went missing,
got truncated by a bad merge or was replaced by a Git LFS pointer would reach
production untested. These tests fail in CI instead.

They deliberately assert on the *committed* copies by path, not on settings.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.config import REPO_ROOT

MODELS_DIR = REPO_ROOT / "backend" / "models"

SEGMENTER = MODELS_DIR / "unet_busi_v1.onnx"
SIDECAR = MODELS_DIR / "unet_busi_v1.json"
CLASSIFIER = MODELS_DIR / "dendritic_rules_v1.npz"


@pytest.mark.parametrize(
    ("artefact", "least_bytes"),
    [(SEGMENTER, 400_000), (SIDECAR, 100), (CLASSIFIER, 2_000)],
    ids=["segmenter", "sidecar", "classifier"],
)
def test_the_artefact_is_present_and_whole(artefact: Path, least_bytes: int) -> None:
    """Present, and large enough not to be a stub or an LFS pointer.

    A Git LFS pointer is about 130 bytes of text where a model should be, and
    it reads as a perfectly valid file until something tries to parse it.
    """
    assert artefact.is_file(), f"{artefact.name} is missing from backend/models/"
    assert artefact.stat().st_size >= least_bytes, (
        f"{artefact.name} is {artefact.stat().st_size} bytes, too small to be real"
    )
    assert not artefact.read_bytes().startswith(b"version https://git-lfs"), (
        f"{artefact.name} is an LFS pointer, not the artefact"
    )


def test_the_segmenter_loads_in_onnxruntime() -> None:
    """Existing is not the same as loadable."""
    import onnxruntime as ort

    session = ort.InferenceSession(str(SEGMENTER), providers=["CPUExecutionProvider"])
    assert len(session.get_inputs()) == 1
    assert len(session.get_outputs()) == 1


def test_the_segmenter_accepts_a_frame_and_returns_a_map() -> None:
    """One forward pass, so a corrupt graph fails here and not in production."""
    import onnxruntime as ort

    session = ort.InferenceSession(str(SEGMENTER), providers=["CPUExecutionProvider"])
    spec = session.get_inputs()[0]
    shape = [1 if not isinstance(d, int) else d for d in spec.shape]
    frame = np.zeros(shape, dtype=np.float32)

    (output,) = session.run(None, {spec.name: frame})

    assert output.ndim >= 3
    assert np.isfinite(output).all(), "the segmenter returned NaN or infinity"


def test_the_sidecar_is_json_and_names_its_threshold() -> None:
    """`app/adapters/segmenter.py` finds it by suffix and reads the threshold."""
    meta = json.loads(SIDECAR.read_text(encoding="utf-8"))
    assert isinstance(meta, dict)
    threshold = meta.get("threshold")
    assert isinstance(threshold, (int, float)), "no numeric threshold in the sidecar"
    assert 0.0 < float(threshold) < 1.0


def test_the_sidecar_stem_matches_the_segmenter() -> None:
    """The adapter resolves it with `.with_suffix('.json')`, so renaming one breaks it."""
    assert SEGMENTER.with_suffix(".json") == SIDECAR


def test_the_classifier_loads_and_holds_arrays() -> None:
    with np.load(CLASSIFIER, allow_pickle=False) as bundle:
        names = list(bundle.files)
        assert names, "the classifier bundle is empty"
        for name in names:
            array = bundle[name]
            if array.dtype.kind == "f":
                assert np.isfinite(array).all(), f"{name} holds NaN or infinity"
