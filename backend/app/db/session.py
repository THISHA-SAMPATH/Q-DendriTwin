"""Database engine and session management."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings

log = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionFactory: sessionmaker[Session] | None = None


def _configure_sqlite(engine: Engine) -> None:
    """WAL mode and foreign keys.

    SQLite does not enforce foreign keys unless asked, and the cascade
    behaviour declared in the models silently does nothing without this.
    """

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


def init_engine(settings: Settings) -> Engine:
    """Create the engine. Idempotent within a process."""
    global _engine, _SessionFactory  # noqa: PLW0603

    if _engine is not None:
        return _engine

    url = settings.resolved_db_url

    if url.startswith("sqlite:///") and ":memory:" not in url:
        db_path = Path(url.removeprefix("sqlite:///"))
        db_path.parent.mkdir(parents=True, exist_ok=True)

    _engine = create_engine(
        url,
        echo=False,
        future=True,
        # One worker, one thread pool; SQLite is happiest with a modest pool.
        pool_pre_ping=True,
        connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
    )

    if url.startswith("sqlite"):
        _configure_sqlite(_engine)

    _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    log.info("database engine ready", extra={"dialect": _engine.dialect.name})
    return _engine


def dispose_engine() -> None:
    """Release connections. Called on shutdown and between tests."""
    global _engine, _SessionFactory  # noqa: PLW0603
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionFactory = None


def get_sessionmaker() -> sessionmaker[Session]:
    if _SessionFactory is None:
        msg = "init_engine() must be called before a session is requested"
        raise RuntimeError(msg)
    return _SessionFactory


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transaction boundary: commit on success, roll back on failure."""
    session = get_sessionmaker()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_scope() as session:
        yield session
