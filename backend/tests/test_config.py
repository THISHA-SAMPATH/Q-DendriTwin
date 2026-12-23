"""Configuration, including the deliberate refusal to fall back silently."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import AdapterSet, Settings, get_settings
from app.errors import AdapterUnavailableError


def test_defaults_to_fake_adapters(settings: Settings) -> None:
    assert settings.adapters is AdapterSet.FAKE


def test_render_budget_is_lowered_for_this_hardware() -> None:
    """ADR-0001: 8,000 triangles, not the blueprint's 15,000."""
    assert Settings(_env_file=None).max_triangles == 8_000


def test_db_url_falls_back_into_data_root(tmp_path: Path) -> None:
    config = Settings(_env_file=None, data_root=tmp_path, db_url=None)
    assert config.resolved_db_url.endswith("qdt.sqlite")
    assert tmp_path.as_posix() in config.resolved_db_url


def test_log_level_is_validated() -> None:
    with pytest.raises(ValueError, match="log_level must be one of"):
        Settings(_env_file=None, log_level="chatty")


def test_log_level_is_normalised() -> None:
    assert Settings(_env_file=None, log_level="debug").log_level == "DEBUG"


def test_cors_origins_split_on_commas() -> None:
    config = Settings(_env_file=None, cors_origins="http://a, http://b ,")
    assert config.cors_origin_list == ["http://a", "http://b"]


def test_settings_are_cached(settings: Settings) -> None:
    assert get_settings() is settings


def test_real_adapters_refuse_at_call_time_not_build_time(tmp_path: Path) -> None:
    """Building succeeds so implemented modules are reachable; calling an
    unimplemented one raises. No silent substitution either way (ADR-0011).

    Every adapter-backed module is now implemented, so the refusal is exercised
    against the `Unavailable` stub directly. The alternative -- dropping the
    test once the last real adapter landed -- would retire the guarantee at
    exactly the moment a future unimplemented module starts relying on it.
    """
    from app.adapters.registry import Unavailable, build_adapters

    config = Settings(_env_file=None, data_root=tmp_path, adapters=AdapterSet.REAL)
    adapters = build_adapters(config)

    assert not isinstance(adapters.screener, Unavailable)
    assert not isinstance(adapters.segmenter, Unavailable)

    stub = Unavailable("future_module")
    with pytest.raises(AdapterUnavailableError) as exc:
        stub.build(tmp_path / "m.png", out_dir=tmp_path, max_triangles=10)

    assert "no real implementation of 'future_module'" in str(exc.value)
    assert exc.value.status_code == 503


def test_unavailable_never_returns_a_fixture(tmp_path: Path) -> None:
    """Every protocol method on the stub refuses; none returns data."""
    from app.adapters.registry import Unavailable

    stub = Unavailable("screener")
    for call in (
        lambda: stub.segment(Path("a.png"), out_dir=tmp_path),
        lambda: stub.screen(target="t", backend="rbf", top_k=3),
        lambda: stub.build(Path("m.png"), out_dir=tmp_path, max_triangles=10),
        lambda: stub.aggregate(round_id="r", eve=False),
    ):
        with pytest.raises(AdapterUnavailableError):
            call()
