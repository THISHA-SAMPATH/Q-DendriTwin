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


class TestGitSha:
    """The commit a result came from, which has to survive into a container.

    `.dockerignore` excludes `.git`, so inside the image Git cannot answer and
    the environment has to. This matters beyond `/api/health`: `app/runs.py`
    stamps the SHA onto every run record, so a container that cannot name its
    commit records results that cannot be traced back to the code that made
    them.
    """

    @staticmethod
    def _sha(monkeypatch: pytest.MonkeyPatch, **env: str | None) -> str:
        from app.config import git_sha

        for name in ("QDT_GIT_SHA", "RENDER_GIT_COMMIT"):
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            if value is not None:
                monkeypatch.setenv(name, value)
        git_sha.cache_clear()
        try:
            return git_sha()
        finally:
            git_sha.cache_clear()

    def test_an_explicit_sha_is_used(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """What `docker build --build-arg GIT_SHA=...` puts in the image."""
        assert self._sha(monkeypatch, QDT_GIT_SHA="a" * 40) == "a" * 40

    def test_render_supplies_the_sha_when_we_do_not(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Render sets this itself, so its deploy needs no build argument."""
        assert self._sha(monkeypatch, RENDER_GIT_COMMIT="b" * 40) == "b" * 40

    def test_our_own_variable_wins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        sha = self._sha(monkeypatch, QDT_GIT_SHA="c" * 40, RENDER_GIT_COMMIT="d" * 40)
        assert sha == "c" * 40

    def test_an_abbreviated_sha_is_accepted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self._sha(monkeypatch, QDT_GIT_SHA="9cafe1f") == "9cafe1f"

    def test_the_case_is_normalised(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Render reports uppercase; two spellings of one commit would read as two."""
        assert self._sha(monkeypatch, QDT_GIT_SHA="ABCDEF1") == "abcdef1"

    @pytest.mark.parametrize(
        "value",
        [
            "",
            "   ",
            "not-a-sha",
            "unknown",
            "main",
            "zzzzzzz",
            "abcdef",  # six characters: shorter than Git ever abbreviates
            "a" * 41,
            "$GIT_SHA",  # an unexpanded build argument
        ],
    )
    def test_a_malformed_value_is_refused(
        self, monkeypatch: pytest.MonkeyPatch, value: str
    ) -> None:
        """It is stamped onto run records, so a wrong one travels with results.

        Falling through to Git or to 'unknown' is the honest outcome; echoing
        the string back would make `/api/health` assert a commit that does not
        exist.
        """
        assert self._sha(monkeypatch, QDT_GIT_SHA=value) != value

    def test_unknown_is_the_floor_not_a_guess(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """With no environment and no repository, it admits the gap."""
        import app.config as config_module
        from app.config import git_sha

        for name in ("QDT_GIT_SHA", "RENDER_GIT_COMMIT"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(config_module, "REPO_ROOT", tmp_path)
        git_sha.cache_clear()
        try:
            assert git_sha() == "unknown"
        finally:
            git_sha.cache_clear()
