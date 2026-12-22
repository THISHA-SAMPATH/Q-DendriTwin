"""Persistence: constraints, cascades and the pragmas they depend on."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Analysis, Base, Rule, Run, Scan
from app.db.session import init_engine, session_scope


def _scan(**overrides: object) -> Scan:
    defaults = {
        "id": str(uuid.uuid4()),
        "sha256": uuid.uuid4().hex,
        "path": "runs/x/scan.png",
        "media_type": "image/png",
        "width": 512,
        "height": 512,
        "byte_size": 1024,
    }
    return Scan(**{**defaults, **overrides})  # type: ignore[arg-type]


def _run() -> Run:
    return Run(
        id=str(uuid.uuid4()),
        git_sha="unknown",
        seed=1,
        adapters="fake",
        app_version="0.2.0",
    )


@pytest.fixture
def prepared(settings: Settings) -> None:
    Base.metadata.create_all(init_engine(settings))


def test_foreign_keys_are_enforced(prepared: None) -> None:
    """SQLite ignores foreign keys unless the pragma is set, which would make
    the declared cascades silently do nothing."""
    with session_scope() as session:
        result = session.execute(text("PRAGMA foreign_keys")).scalar_one()
    assert result == 1


def test_duplicate_scan_hash_is_rejected(prepared: None) -> None:
    digest = uuid.uuid4().hex
    with session_scope() as session:
        session.add(_scan(sha256=digest))
    with pytest.raises(IntegrityError), session_scope() as session:
        session.add(_scan(sha256=digest))


def test_deleting_a_scan_removes_its_analyses_and_rules(prepared: None) -> None:
    with session_scope() as session:
        scan, run = _scan(), _run()
        session.add_all([scan, run])
        session.flush()
        analysis = Analysis(id=str(uuid.uuid4()), scan_id=scan.id, run_id=run.id)
        session.add(analysis)
        session.flush()
        session.add(
            Rule(id=str(uuid.uuid4()), analysis_id=analysis.id, expression="IF x THEN y")
        )
        scan_id = scan.id

    with session_scope() as session:
        session.delete(session.get(Scan, scan_id))

    with session_scope() as session:
        assert session.execute(select(Analysis)).scalars().all() == []
        assert session.execute(select(Rule)).scalars().all() == []


def test_rule_rank_is_unique_per_analysis(prepared: None) -> None:
    with session_scope() as session:
        scan, run = _scan(), _run()
        session.add_all([scan, run])
        session.flush()
        analysis = Analysis(id=str(uuid.uuid4()), scan_id=scan.id, run_id=run.id)
        session.add(analysis)
        session.flush()
        analysis_id = analysis.id
        session.add(Rule(id=str(uuid.uuid4()), analysis_id=analysis_id, expression="a", rank=0))

    with pytest.raises(IntegrityError), session_scope() as session:
        session.add(Rule(id=str(uuid.uuid4()), analysis_id=analysis_id, expression="b", rank=0))


def test_a_failed_transaction_leaves_nothing_behind(prepared: None) -> None:
    with pytest.raises(RuntimeError), session_scope() as session:
        session.add(_scan())
        session.flush()
        msg = "simulated failure"
        raise RuntimeError(msg)

    with session_scope() as session:
        assert session.execute(select(Scan)).scalars().all() == []


def test_session_requested_before_init_is_an_error(settings: Settings) -> None:
    from app.db.session import dispose_engine, get_sessionmaker

    dispose_engine()
    with pytest.raises(RuntimeError, match="init_engine"):
        get_sessionmaker()


def test_analysis_records_which_adapter_produced_it(prepared: None) -> None:
    """Without this, a fixture result and a model result are indistinguishable."""
    with session_scope() as session:
        scan, run = _scan(), _run()
        session.add_all([scan, run])
        session.flush()
        session.add(Analysis(id=str(uuid.uuid4()), scan_id=scan.id, run_id=run.id))

    with session_scope() as session:
        stored: Analysis = session.execute(select(Analysis)).scalars().one()
        assert stored.adapters == "fake"


def test_session_scope_is_a_session(prepared: None) -> None:
    with session_scope() as session:
        assert isinstance(session, Session)
