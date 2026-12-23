"""Writing the pipeline down.

`scans`, `analyses` and `rules` were designed in Milestone 2, documented in
`ARCHITECTURE.md` section 6, unit-tested in `test_db.py` -- and never written to
by the application. Every endpoint created a `runs` row and then put its real
output on disk, so the database recorded that something had happened and
nothing about what. That is the gap Milestone 7 closes: a platform whose four
modules share a database none of them writes to is four demonstrations with a
schema attached.

Kept out of the routers for the same reason `runs.py` is (CLAUDE.md section 7):
a route should record an analysis, not know how one is stored.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Analysis, Rule, Scan
from app.uploads import StoredImage

log = logging.getLogger(__name__)


def record_scan(
    session: Session,
    stored: StoredImage,
    *,
    source_dataset: str | None = None,
) -> Scan:
    """Insert the scan, or return the existing row with the same bytes.

    `scans.sha256` is unique and the model's docstring has always claimed that
    re-uploading the same bytes returns the existing scan. Nothing implemented
    it. It matters beyond disk use: the same BUSI frame uploaded twice under
    different names must not read as two independent cases, which is exactly
    the kind of accidental duplication that inflates a result.

    The freshly written file is removed when an identical scan is already on
    record, so the bytes exist once.
    """
    existing = session.scalar(select(Scan).where(Scan.sha256 == stored.sha256))
    if existing is not None:
        if Path(existing.path) != stored.path and stored.path.is_file():
            stored.path.unlink()
        log.info("upload matches an existing scan", extra={"scan_id": existing.id})
        return existing

    scan = Scan(
        id=str(uuid.uuid4()),
        sha256=stored.sha256,
        path=str(stored.path),
        media_type=stored.media_type,
        width=stored.width,
        height=stored.height,
        byte_size=stored.byte_size,
        source_dataset=source_dataset,
    )
    session.add(scan)
    session.flush()
    return scan


def record_analysis(
    session: Session,
    *,
    scan: Scan,
    run_id: str,
    adapters: str,
    label: str | None = None,
    confidence: float | None = None,
    latency_ms: float | None = None,
    mask_path: Path | None = None,
) -> Analysis:
    """Record one pass of the diagnostic pipeline over one scan.

    `dice` is deliberately left null. It is an agreement score against a
    reference mask, and an uploaded frame has none -- the held-out figure the
    API reports belongs to the checkpoint, not to this case, and writing it
    here would turn a cohort statistic into a per-scan measurement.
    """
    analysis = Analysis(
        id=str(uuid.uuid4()),
        scan_id=scan.id,
        run_id=run_id,
        label=label,
        confidence=confidence,
        latency_ms=latency_ms,
        mask_path=str(mask_path) if mask_path else None,
        adapters=adapters,
    )
    session.add(analysis)
    session.flush()
    return analysis


def record_rules(
    session: Session,
    analysis: Analysis,
    rules: list[tuple[str, float | None, float | None, int]],
) -> None:
    """Record the extracted rules for an analysis.

    Support and fidelity are nullable here and arrive as `None` for this
    checkpoint, which carries neither per rule (ADR-0026). A row of zeros would
    say the rule covers no cases, which is the opposite of "nobody counted".
    """
    for expression, support, fidelity, rank in rules:
        session.add(
            Rule(
                id=str(uuid.uuid4()),
                analysis_id=analysis.id,
                expression=expression,
                support=support,
                fidelity=fidelity,
                rank=rank,
            )
        )
    session.flush()


def analysis_for_run(session: Session, run_id: str) -> Analysis | None:
    """The analysis a given diagnostics run produced, if it was recorded."""
    return session.scalar(select(Analysis).where(Analysis.run_id == run_id))


def attach_mesh(session: Session, analysis: Analysis, mesh_path: Path) -> None:
    """Record that a twin was built from this analysis's mask.

    `analyses.mesh_path` has existed since Milestone 2 and was never set. Until
    it is, nothing in the database connects a reconstruction to the scan it came
    from, and the session report has no chain to follow.
    """
    analysis.mesh_path = str(mesh_path)
    session.flush()
