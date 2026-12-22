"""Fake adapters: deterministic, and honest about being synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.adapters import fakes
from app.adapters.protocols import (
    ClassifierProtocol,
    MesherProtocol,
    QKDProtocol,
    ScreenerProtocol,
    SegmenterProtocol,
)
from app.adapters.registry import REAL_AVAILABLE, build_adapters
from app.config import Settings


def test_fakes_satisfy_their_protocols() -> None:
    assert isinstance(fakes.FakeSegmenter(1), SegmenterProtocol)
    assert isinstance(fakes.FakeClassifier(1), ClassifierProtocol)
    assert isinstance(fakes.FakeQKD(1), QKDProtocol)
    assert isinstance(fakes.FakeScreener(1), ScreenerProtocol)
    assert isinstance(fakes.FakeMesher(1), MesherProtocol)


def test_output_is_deterministic_for_a_seed(tmp_path: Path) -> None:
    first = fakes.FakeSegmenter(42).segment(Path("a.png"), out_dir=tmp_path)
    second = fakes.FakeSegmenter(42).segment(Path("a.png"), out_dir=tmp_path)
    assert first == second


def test_a_different_seed_gives_different_output(tmp_path: Path) -> None:
    a = fakes.FakeSegmenter(1).segment(Path("a.png"), out_dir=tmp_path)
    b = fakes.FakeSegmenter(2).segment(Path("a.png"), out_dir=tmp_path)
    assert a.area_px != b.area_px


def test_everything_a_fake_produces_is_marked_synthetic(tmp_path: Path) -> None:
    assert fakes.FakeSegmenter(1).segment(Path("a.png"), out_dir=tmp_path).synthetic
    assert fakes.FakeClassifier(1).classify(Path("a.png"), None).synthetic
    assert fakes.FakeScreener(1).screen(target="t", backend="rbf", top_k=3).synthetic


def test_mesh_is_always_pseudo_volume(tmp_path: Path) -> None:
    """ADR-0010: a 2D slice does not establish 3D anatomy."""
    result = fakes.FakeMesher(1).build(Path("m.png"), out_dir=tmp_path, max_triangles=8000)
    assert result.pseudo_volume is True
    assert result.triangles <= 8000


def test_intercept_resend_raises_qber() -> None:
    result = fakes.FakeQKD(1).exchange(
        distance_km=10.0, pulses=100_000, attack="intercept_resend"
    )
    assert result.qber > 0.2
    assert result.aborted


@pytest.mark.parametrize("seed", [1, 7, 99, 20261222])
def test_pns_is_flagged_without_raising_qber(seed: int) -> None:
    """ADR-0006, the blueprint's central scientific error.

    A photon-number-splitting attacker forwards untouched photons and adds no
    error. Detecting it by QBER inverts the physics. The fake reproduces the
    correct behaviour so the UI and tests exercise the right branch.
    """
    result = fakes.FakeQKD(seed).exchange(distance_km=10.0, pulses=100_000, attack="pns")
    assert result.pns_flagged is True
    assert result.qber < 0.11, "PNS must NOT raise QBER"
    assert result.aborted is True
    assert result.abort_reason is not None
    assert "yield" in result.abort_reason


def test_benign_exchange_is_not_aborted() -> None:
    result = fakes.FakeQKD(1).exchange(distance_km=10.0, pulses=100_000, attack=None)
    assert result.aborted is False
    assert result.abort_reason is None
    assert result.key_rate > 0


def test_eavesdropper_round_accepts_no_clients() -> None:
    result = fakes.FakeStrategy(1).aggregate(round_id="r1", eve=True)
    assert result.accepted_clients == 0
    assert result.global_metric is None


def test_screener_ranks_descending_by_score() -> None:
    result = fakes.FakeScreener(1).screen(target="ESR1", backend="qkernel", top_k=8)
    scores = [c.score for c in result.compounds]
    assert scores == sorted(scores, reverse=True)
    assert [c.rank for c in result.compounds] == list(range(8))


def test_quantum_backend_reports_its_qubit_count() -> None:
    result = fakes.FakeScreener(1).screen(target="ESR1", backend="qkernel", top_k=4)
    assert result.n_qubits == 6
    assert result.ci_low <= result.roc_auc <= result.ci_high


def test_no_module_claims_a_real_implementation_yet() -> None:
    """Milestone 2 implements no science. This guards against an overclaim."""
    assert not any(REAL_AVAILABLE.values())


def test_registry_wires_every_module(settings: Settings) -> None:
    adapters = build_adapters(settings)
    assert adapters.is_fake
    for name in REAL_AVAILABLE:
        assert getattr(adapters, name) is not None
