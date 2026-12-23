"""Shared test fixtures.

Every test runs against a throwaway SQLite file in a temporary directory, so
nothing touches the real database under `data_root`.

The API imports (FastAPI, the app package) are deliberately deferred into the
fixtures that need them. The scientific modules under `modules/` are tested in
the training environment too, which has torch and scipy but not FastAPI
(ADR-0002); a module-level import here would make every such test fail at
collection with an unrelated error.

Some test modules nevertheless need a package that only one environment has:
the API tests need FastAPI, the crypto tests need `cryptography`, and the
segmentation tests need torch. `pytest_ignore_collect` below probes each test
module by importing it and skips the ones whose dependencies are absent, so a
plain `pytest` works in **both** environments and reports what it left out
instead of erroring on every such file.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from _pytest.outcomes import Skipped

if TYPE_CHECKING:  # pragma: no cover
    from app.config import Settings


def _missing_dependency(path: Path) -> str | None:
    """Return the missing top-level package a test file needs, if any.

    Probes by importing the module and catching `ModuleNotFoundError`, rather
    than consulting a hand-written table of file -> dependency. A table has to
    be updated every time a test file is added and silently goes stale when it
    is not -- which it promptly did, leaving 39 collection errors in the
    training environment the first time a new route test landed.

    Two outcomes count as "missing": a `ModuleNotFoundError` for a package that
    is genuinely absent, and a module-level `pytest.importorskip` raising
    `Skipped` -- which this probe triggers by executing the module, and which
    would otherwise escape this hook and abort collection for the whole run.

    Any other import-time failure propagates, so a real bug in a test module
    still fails loudly instead of being mistaken for a missing dependency.
    """
    import importlib.util

    specification = importlib.util.spec_from_file_location(f"_probe_{path.stem}", path)
    if specification is None or specification.loader is None:  # pragma: no cover
        return None
    module = importlib.util.module_from_spec(specification)
    try:
        specification.loader.exec_module(module)
    except ModuleNotFoundError as error:
        name = (error.name or "").split(".")[0]
        if name and importlib.util.find_spec(name) is None:
            return name
        raise
    except Skipped as skip:
        # A module-level importorskip. Its message reads "could not import 'x':
        # No module named 'x'", so pull the package name back out rather than
        # pasting the whole sentence after the word "needs".
        match = re.search(r"could not import '([^']+)'", str(skip))
        return match.group(1) if match else "a package named by pytest.importorskip"
    return None


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Skip test files whose environment lacks their dependencies.

    Returning True ignores the file. What was skipped and why is reported by the
    terminal summary hook below, because a test file that vanishes without
    comment is worse than one that fails loudly.
    """
    if collection_path.suffix != ".py" or not collection_path.name.startswith("test_"):
        return None
    missing = _missing_dependency(collection_path)
    if missing:
        _SKIPPED_FILES[collection_path.name] = missing
        return True
    return None


#: Populated during collection, reported at the end of the run.
_SKIPPED_FILES: dict[str, str] = {}


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if not _SKIPPED_FILES:
        return
    terminalreporter.write_sep("=", "test files skipped for missing packages")
    for name, missing in sorted(_SKIPPED_FILES.items()):
        terminalreporter.write_line(f"  {name}: needs {missing}")
    terminalreporter.write_line(
        "  This is expected: the two environments are deliberately split "
        "(ADR-0002). qdt-serve has the API stack but not torch; qdt-train has "
        "torch and scipy but not FastAPI or cryptography. Run both to cover "
        "every test."
    )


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
