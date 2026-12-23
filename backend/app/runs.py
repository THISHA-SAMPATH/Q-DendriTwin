"""Creating and recording a reproducible run.

`RunMeta` is carried on every result response and its docstring claims that any
screenshot can be traced back to the exact code, seed and adapter set that
produced it. That claim is only true if the run is actually written down, so
this module inserts the row rather than fabricating the envelope.

Kept out of the routers deliberately: a route should ask for a run, not know how
one is stored (CLAUDE.md §7).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.config import APP_VERSION, Settings, git_sha
from app.db.models import Run
from app.schemas.common import RunMeta


def is_run_id(value: str) -> bool:
    """Whether `value` is a run id: a UUID4 in canonical hyphenated form.

    Run ids reach the filesystem -- every router that serves an artefact from
    a run directory joins one onto a path -- so they are checked against the
    shape a run id actually has rather than trusted. Without this, "../.."
    walks out of the runs directory.
    """
    try:
        return str(uuid.UUID(value)) == value
    except (ValueError, AttributeError, TypeError):
        return False


def record_model_version(session: Session, run: RunMeta, model_version: str) -> RunMeta:
    """Attach the model that produced this run's result, once it is known.

    Some routes cannot name their model before they have used it. The
    diagnostics route needs a run id to build the directory it segments into,
    so the row exists before the segmenter is touched, and it recorded
    `model_version=None` for every analysis the platform has ever served. The
    top rail reads that field, so a reader who had just analysed a scan was
    shown `MODEL -` -- the one question a provenance rail exists to answer,
    unanswered in the state where it was asked.

    Returns an updated `RunMeta`; the caller must use the return value, because
    the envelope is a value object and is not mutated in place.
    """
    row = session.get(Run, run.run_id)
    if row is not None:
        row.model_version = model_version
        session.flush()
    return run.model_copy(update={"model_version": model_version})


def create_run(
    session: Session,
    settings: Settings,
    *,
    model_version: str | None = None,
    note: str | None = None,
) -> RunMeta:
    """Record a run and return the envelope describing it.

    The row is flushed but not committed: the request's own session scope owns
    the transaction, so a handler that fails after this point leaves no run
    claiming to have produced a result that was never returned.
    """
    run = Run(
        id=str(uuid.uuid4()),
        git_sha=git_sha(),
        seed=settings.seed,
        adapters=settings.adapters.value,
        app_version=APP_VERSION,
        model_version=model_version,
        note=note,
    )
    session.add(run)
    session.flush()

    return RunMeta(
        run_id=run.id,
        git_sha=run.git_sha,
        seed=run.seed,
        model_version=run.model_version,
        adapters=run.adapters,
        created_at=run.created_at,
    )
