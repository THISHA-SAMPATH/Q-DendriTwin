"""Fake adapters: deterministic, and honest about being synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.adapters import fakes
from app.adapters.protocols import (
    ClassifierProtocol,
    QKDProtocol,
    ScreenerProtocol,
    SegmenterProtocol,
)
from app.adapters.registry import REAL_AVAILABLE, Unavailable, build_adapters
from app.config import Settings, get_settings
from app.errors import AdapterUnavailableError


def test_fakes_satisfy_their_protocols() -> None:
    assert isinstance(fakes.FakeSegmenter(1), SegmenterProtocol)
    assert isinstance(fakes.FakeClassifier(1), ClassifierProtocol)
    assert isinstance(fakes.FakeQKD(1), QKDProtocol)
    assert isinstance(fakes.FakeScreener(1), ScreenerProtocol)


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


def test_there_is_no_mesher_adapter() -> None:
    """Module 4 is implemented without one, deliberately (ADR-0030).

    A `FakeMesher` returning a `.glb` path it never wrote and a random triangle
    count outlived the real implementation by a whole milestone, while
    `/api/meta` reported the twin as unimplemented because the adapter slot was
    still empty. Asserted so the slot is not quietly reintroduced: if a mesher
    adapter ever becomes genuinely useful, this test is the place to say why.
    """
    from app.adapters import protocols, registry

    assert not hasattr(protocols, "MesherProtocol")
    assert not hasattr(protocols, "MeshResult")
    assert not hasattr(fakes, "FakeMesher")
    assert "mesher" not in registry.REAL_AVAILABLE
    assert not hasattr(registry.Adapters, "mesher")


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


def test_real_availability_matches_what_is_actually_implemented() -> None:
    """The single source of truth for module status must stay truthful.

    Milestone 3 delivered the dendritic classifier, the rule extractor and the
    U-Net segmenter. If this set is widened, a real implementation had better
    have landed alongside it -- which the next test checks mechanically.
    """
    implemented = {name for name, available in REAL_AVAILABLE.items() if available}
    assert implemented == {"segmenter", "classifier", "rules", "qkd", "strategy", "screener"}


def test_every_module_claimed_real_is_wired_to_a_real_adapter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ties the claim to the wiring instead of to a hard-coded list.

    Flipping a REAL_AVAILABLE flag without implementing the module leaves an
    `Unavailable` stub in the registry, and this fails. That is the check the
    previous hard-coded assertion was standing in for.
    """
    monkeypatch.setenv("QDT_ADAPTERS", "real")
    get_settings.cache_clear()
    adapters = build_adapters(get_settings())

    for name, claimed in REAL_AVAILABLE.items():
        wired = not isinstance(getattr(adapters, name), Unavailable)
        assert wired == claimed, (
            f"REAL_AVAILABLE says {name} is {'implemented' if claimed else 'absent'}, "
            f"but the registry wires {'a stub' if not wired else 'a real adapter'}"
        )


def test_unimplemented_modules_still_refuse_at_call_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A module with no implementation must raise, never return a fixture."""
    monkeypatch.setenv("QDT_ADAPTERS", "real")
    get_settings.cache_clear()
    adapters = build_adapters(get_settings())

    for name, claimed in REAL_AVAILABLE.items():
        if claimed:
            continue
        with pytest.raises(AdapterUnavailableError, match=name):
            getattr(adapters, name)._refuse()


def test_registry_wires_every_module(settings: Settings) -> None:
    adapters = build_adapters(settings)
    assert adapters.is_fake
    for name in REAL_AVAILABLE:
        assert getattr(adapters, name) is not None
