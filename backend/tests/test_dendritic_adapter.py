"""The real dendritic adapter.

Checks that a checkpoint round-trips, that the adapter refuses rather than
guessing when it lacks what it needs, and that it never loses track of the fact
that its model was trained on synthetic data.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.adapters.dendritic import DendriticModule, rule_holds
from app.config import get_settings
from app.errors import AdapterUnavailableError
from modules.dendritic.checkpoint import load_checkpoint, save_checkpoint
from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.features import FEATURE_NAMES, N_FEATURES

#: The shipped checkpoint lives outside the repository (ADR-0003), so tests that
#: need it skip on a fresh clone rather than failing it.
#: Taken from settings rather than written out, so that `QDT_MODEL_DIR` can
#: point this at an empty directory and reproduce what a fresh clone sees. With
#: the default settings it resolves to the same `D:\qdt\models` it used to name
#: outright, so nothing changes on this machine -- what changes is that the
#: fresh-clone case becomes reachable from a local run instead of only from CI,
#: which is where two tests that silently needed this drive were finally caught.
MODEL_DIR = get_settings().resolved_model_dir
checkpoint_only = pytest.mark.skipif(
    not (MODEL_DIR / get_settings().classifier_name).exists(),
    reason="dendritic checkpoint not trained",
)


@pytest.fixture
def trained_checkpoint(tmp_path: Path) -> Path:
    rng = np.random.default_rng(0)
    x = rng.uniform(0.0, 1.0, size=(200, N_FEATURES))
    y = ((x[:, 0] > 0.5) & (x[:, 7] < 0.5)).astype(np.float64)
    model = DendriticNeuron(DNMConfig(n_features=N_FEATURES, n_branches=4, epochs=150, seed=1))
    model.fit(x, y)
    return save_checkpoint(
        model,
        tmp_path / get_settings().classifier_name,
        feature_names=FEATURE_NAMES,
        trained_on="synthetic-phantoms",
        metrics={"rule_fidelity": 0.95},
        notes="test fixture",
    )


def _write_scan(directory: Path) -> tuple[Path, Path]:
    size = 96
    rows, cols = np.mgrid[0:size, 0:size]
    mask = ((rows - 48) ** 2 + (cols - 48) ** 2) < 20**2
    image = np.full((size, size), 0.45)
    image[mask] = 0.15

    image_path = directory / "scan.png"
    mask_path = directory / "mask.png"
    Image.fromarray((image * 255).astype(np.uint8)).save(image_path)
    Image.fromarray((mask * 255).astype(np.uint8)).save(mask_path)
    return image_path, mask_path


# -- checkpoints --------------------------------------------------------------


def test_checkpoint_round_trips(trained_checkpoint: Path) -> None:
    model, metadata = load_checkpoint(trained_checkpoint)
    assert metadata["trained_on"] == "synthetic-phantoms"
    assert model.config.n_features == N_FEATURES
    assert model.w.shape == (4, N_FEATURES)


def test_checkpoint_requires_its_data_provenance(tmp_path: Path) -> None:
    """A model file that does not record what it was trained on is how a
    synthetic-trained model ends up serving results that look clinical."""
    model = DendriticNeuron(DNMConfig(n_features=N_FEATURES))
    with pytest.raises(ValueError, match="trained_on is required"):
        save_checkpoint(model, tmp_path / "x.npz", feature_names=FEATURE_NAMES, trained_on="")


def test_checkpoint_rejects_a_mismatched_feature_set(tmp_path: Path) -> None:
    model = DendriticNeuron(DNMConfig(n_features=3, n_branches=2))
    path = save_checkpoint(
        model,
        tmp_path / "small.npz",
        feature_names=["a", "b", "c"],
        trained_on="synthetic-phantoms",
    )
    with pytest.raises(ValueError, match="do not match"):
        load_checkpoint(path)


def test_missing_checkpoint_is_reported_clearly(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no checkpoint"):
        load_checkpoint(tmp_path / "absent.npz")


# -- the adapter ----------------------------------------------------------------


def test_adapter_without_a_checkpoint_refuses_and_explains(tmp_path: Path) -> None:
    module = DendriticModule(tmp_path / "empty")
    with pytest.raises(AdapterUnavailableError) as exc:
        module.extract(dict.fromkeys(FEATURE_NAMES, 0.5))
    assert "QDT_ADAPTERS=fake" in str(exc.value)


def test_adapter_reports_what_it_was_trained_on(trained_checkpoint: Path) -> None:
    module = DendriticModule(trained_checkpoint.parent)
    assert module.trained_on == "synthetic-phantoms"
    assert "synthetic" in module.model_version


def test_classify_refuses_without_a_mask(trained_checkpoint: Path, tmp_path: Path) -> None:
    """Guessing a mask would be inventing data."""
    module = DendriticModule(trained_checkpoint.parent)
    image_path, _ = _write_scan(tmp_path)
    with pytest.raises(AdapterUnavailableError, match="requires a lesion mask"):
        module.classify(image_path, None)


def test_classify_returns_a_real_not_synthetic_result(
    trained_checkpoint: Path, tmp_path: Path
) -> None:
    module = DendriticModule(trained_checkpoint.parent)
    image_path, mask_path = _write_scan(tmp_path)
    result = module.classify(image_path, mask_path)

    assert result.synthetic is False, "a real model's output is not a fixture"
    assert result.label in {"suspicious", "not_suspicious"}
    assert 0.5 <= result.confidence <= 1.0
    assert result.latency_ms > 0.0


def test_extract_rejects_an_incomplete_feature_dictionary(trained_checkpoint: Path) -> None:
    module = DendriticModule(trained_checkpoint.parent)
    with pytest.raises(ValueError, match="missing features"):
        module.extract({"echo_mean": 0.5})


def test_extract_returns_rules_with_readable_expressions(trained_checkpoint: Path) -> None:
    module = DendriticModule(trained_checkpoint.parent)
    rules = module.extract(dict.fromkeys(FEATURE_NAMES, 0.5))
    assert rules
    for rule in rules:
        assert rule.expression
        assert 0.0 <= rule.support <= 1.0


# -- rule evaluation ---------------------------------------------------------------


def test_rule_holds_evaluates_a_conjunction() -> None:
    features = {"a": 0.8, "b": 0.2}
    assert rule_holds("a > 0.500 AND b < 0.500", features)
    assert not rule_holds("a > 0.900 AND b < 0.500", features)
    assert not rule_holds("a > 0.500 AND b < 0.100", features)


def test_rule_holds_is_false_for_an_absent_feature() -> None:
    assert not rule_holds("missing > 0.500", {"a": 1.0})


def test_rule_holds_rejects_a_malformed_clause() -> None:
    with pytest.raises(ValueError, match="unparseable"):
        rule_holds("a >", {"a": 1.0})


def test_rule_holds_rejects_an_unexpected_operator() -> None:
    with pytest.raises(ValueError, match="unexpected operator"):
        rule_holds("a >= 0.5", {"a": 1.0})


# -- the empty-mask seam -------------------------------------------------------


def _write_mask(path, array):
    from PIL import Image

    Image.fromarray(array.astype(np.uint8) * 255).save(path)
    return path


#: These two reach `classify()`, which loads the checkpoint BEFORE it looks at
#: the mask, so they need one present. They originally pointed at MODEL_DIR --
#: the real `D:\qdt\models` -- and so passed here and failed on any machine
#: without that drive, CI included, with the checkpoint-missing error standing
#: in for the refusal they meant to assert. The fixture gives them a checkpoint
#: of their own, which is what the rest of this file already does, and keeps the
#: guard under test everywhere rather than skipping it exactly where nobody is
#: watching. The two `_mask_is_empty` tests below need no checkpoint and so take
#: `tmp_path`: a directory that exists on every machine.
def test_classify_refuses_an_empty_mask(trained_checkpoint: Path, tmp_path: Path) -> None:
    """Found by end-to-end testing, not by unit tests.

    The segmenter returns an empty mask when it finds nothing above threshold
    (4 of 129 held-out lesions). Every feature is then zero or undefined, and
    the classifier turned that vector into 'not_suspicious' at 0.744 confidence
    on a malignant scan -- a silent failure dressed as a negative result.

    Both components were individually correct; the bug lived in the seam.
    """
    from PIL import Image

    scan = tmp_path / "scan.png"
    Image.fromarray(np.full((64, 64), 120, dtype=np.uint8)).save(scan)
    mask = _write_mask(tmp_path / "scan_mask.png", np.zeros((64, 64), dtype=bool))

    module = DendriticModule(trained_checkpoint.parent)
    with pytest.raises(AdapterUnavailableError, match="no lesion pixels"):
        module.classify(scan, mask)


def test_empty_mask_refusal_explains_itself(trained_checkpoint: Path, tmp_path: Path) -> None:
    """The message must say an empty mask is not evidence of benignity --
    otherwise a caller catching it may well default to 'negative'."""
    from PIL import Image

    scan = tmp_path / "scan.png"
    Image.fromarray(np.full((64, 64), 120, dtype=np.uint8)).save(scan)
    mask = _write_mask(tmp_path / "scan_mask.png", np.zeros((64, 64), dtype=bool))

    module = DendriticModule(trained_checkpoint.parent)
    with pytest.raises(AdapterUnavailableError) as caught:
        module.classify(scan, mask)
    assert "not evidence of a benign finding" in str(caught.value)


def test_a_non_empty_mask_is_not_refused(tmp_path):
    """The guard must not reject real work."""
    from PIL import Image

    yy, xx = np.mgrid[0:64, 0:64]
    Image.fromarray(np.full((64, 64), 120, dtype=np.uint8)).save(tmp_path / "scan.png")
    blob = (xx - 32) ** 2 + (yy - 32) ** 2 < 100
    mask = _write_mask(tmp_path / "scan_mask.png", blob)

    module = DendriticModule(tmp_path)
    assert module._mask_is_empty(mask) is False


def test_mask_emptiness_ignores_near_black_noise(tmp_path):
    """Masks are thresholded at 127; a mask of stray dark pixels is empty."""
    from PIL import Image

    noisy = np.full((32, 32), 40, dtype=np.uint8)
    path = tmp_path / "m.png"
    Image.fromarray(noisy).save(path)
    assert DendriticModule(tmp_path)._mask_is_empty(path) is True


@checkpoint_only
def test_checkpoint_records_the_mask_condition_it_was_trained_under(tmp_path):
    """A checkpoint trained on predicted masks and one trained on radiologist
    masks measure different tasks (ADR-0017). The file must say which."""
    module = DendriticModule(MODEL_DIR)
    module._ensure_loaded()
    assert module._metadata["trained_on"] == "busi-predicted-masks"


@checkpoint_only
def test_checkpoint_carries_its_feature_calibration():
    """Rule thresholds describe scaled features; without the ranges that
    produced them the model mis-reads every input."""
    module = DendriticModule(MODEL_DIR)
    module._ensure_loaded()
    calibration = module._metadata.get("calibration")
    assert calibration, "checkpoint has no calibration"
    assert set(calibration) == set(FEATURE_NAMES)
    for name, entry in calibration.items():
        assert entry["high"] > entry["low"], f"{name} has a degenerate range"
