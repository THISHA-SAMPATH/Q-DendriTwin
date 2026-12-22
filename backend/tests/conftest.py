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
segmentation tests need torch. `collect_ignore_glob` is not enough, because
which files to skip depends on what is installed. `pytest_ignore_collect` below
therefore probes for each module's own dependencies and skips the file with a
stated reason, so a plain `pytest` works in **both** environments and reports
what it left out instead of erroring on twelve collection failures.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:  # pragma: no cover
    from app.config import Settings


#: Test file -> the import it cannot run without. Checked at collection time.
_REQUIRED_PACKAGES: dict[str, tuple[str, ...]] = {
    "test_adapters.py": ("fastapi", "pydantic_settings"),
    "test_config.py": ("pydantic_settings",),
    "test_db.py": ("sqlalchemy", "pydantic_settings"),
    "test_dendritic_adapter.py": ("pydantic_settings",),
    "test_errors.py": ("fastapi",),
    "test_federated.py": ("cryptography",),
    "test_frontend_parity.py": ("fastapi",),
    "test_meta_routes.py": ("fastapi", "pydantic_settings"),
    "test_provenance_contract.py": ("fastapi", "pydantic_settings"),
    "test_qkd_adapter.py": ("fastapi", "pydantic_settings"),
    "test_qkd_session.py": ("cryptography",),
    "test_segmenter_adapter.py": ("pydantic_settings",),
    "test_segmentation.py": ("torch",),
}


def _missing(packages: tuple[str, ...]) -> list[str]:
    import importlib.util

    return [name for name in packages if importlib.util.find_spec(name) is None]


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Skip test files whose environment lacks their dependencies.

    Returning True ignores the file. The reason is reported through the
    terminal summary hook below rather than silently, because a test file that
    vanishes without comment is worse than one that fails loudly.
    """
    required = _REQUIRED_PACKAGES.get(collection_path.name)
    if not required:
        return None
    missing = _missing(required)
    if missing:
        _SKIPPED_FILES[collection_path.name] = missing
        return True
    return None


#: Populated during collection, reported at the end of the run.
_SKIPPED_FILES: dict[str, list[str]] = {}


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if not _SKIPPED_FILES:
        return
    terminalreporter.write_sep("=", "test files skipped for missing packages")
    for name, missing in sorted(_SKIPPED_FILES.items()):
        terminalreporter.write_line(f"  {name}: needs {', '.join(missing)}")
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
