"""Shared test fixtures.

Every test runs against a throwaway SQLite file in a temporary directory, so
nothing touches the real database under `data_root`.

The API imports (FastAPI, the app package) are deliberately deferred into the
fixtures that need them. The scientific modules under `modules/` are tested in
the training environment too, which has torch and scipy but not FastAPI
(ADR-0002); a module-level import here would make every such test fail at
collection with an unrelated error.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:  # pragma: no cover
    from app.config import Settings


@pytest.fixture(autouse=True)
def _isolated_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Point every setting at a temporary directory and clear the caches."""
    try:
        from app.config import get_settings
        from app.db.session import dispose_engine
    except ModuleNotFoundError:
        # Training environment: no API stack, and nothing to isolate.
        yield
        return

    monkeypatch.setenv("QDT_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("QDT_DB_URL", f"sqlite:///{(tmp_path / 'test.sqlite').as_posix()}")
    monkeypatch.setenv("QDT_ADAPTERS", "fake")
    monkeypatch.setenv("QDT_LOG_LEVEL", "WARNING")
    get_settings.cache_clear()
    dispose_engine()
    yield
    dispose_engine()
    get_settings.cache_clear()


@pytest.fixture
def settings() -> Settings:
    from app.config import get_settings

    return get_settings()


@pytest.fixture
def client() -> Iterator[Any]:
    """A client with the application's lifespan actually run.

    `TestClient` as a context manager is what triggers startup; without it the
    engine is never initialised and every database-backed route fails.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def db_session(settings: Settings) -> Iterator[object]:
    from app.db.models import Base
    from app.db.session import init_engine, session_scope

    engine = init_engine(settings)
    Base.metadata.create_all(engine)
    with session_scope() as session:
        yield session
