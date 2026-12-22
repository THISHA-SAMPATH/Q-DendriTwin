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


def test_real_adapters_refuse_rather_than_fall_back(tmp_path: Path) -> None:
    """No silent substitution: a caller must be able to tell what it is talking to."""
    from app.adapters.registry import build_adapters

    config = Settings(_env_file=None, data_root=tmp_path, adapters=AdapterSet.REAL)
    with pytest.raises(AdapterUnavailableError) as exc:
        build_adapters(config)

    assert "no real implementation exists yet" in str(exc.value)
    assert exc.value.status_code == 503
