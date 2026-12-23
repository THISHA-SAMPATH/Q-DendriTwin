"""The session report.

`GET /session/{run_id}` gathers one pass through the platform from the database
and nothing else. It runs no model, loads no checkpoint and opens no image: if a
fact is not in `scans`, `analyses` or `rules`, it does not appear. That is what
separates a record from a second opinion, and it is only possible because
Milestone 7 made the pipeline write itself down (`app/records.py`).

The report deliberately carries **no figure from Modules 2, 3 or 5**. Their
results are real and are served by their own endpoints; none of them is about
this scan, and placing a compound ranking or a key rate beside a lesion verdict
would imply a relationship that does not exist. What the report carries instead
is `links`: each arrow in the blueprint's diagram, with whether it is real.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import Rule
from app.db.session import get_session
from app.errors import NotFoundError
from app.records import analysis_for_run
from app.routers.meta import DISCLAIMER
from app.runs import create_run, is_run_id
from app.schemas.common import Envelope
from app.schemas.session import (
    DiagnosticsSummary,
    PipelineLink,
    ReportData,
    ScanSummary,
    TwinSummary,
    counted,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/session", tags=["session"])

DIGEST_CHARS = 12

#: Every arrow the blueprint draws, with what is actually true of it.
#:
#: Written here, once, and served -- rather than described in a document and
#: left to drift away from the code, which is exactly what happened to the
#: twin's entry in /api/meta between Milestone 6 and this one.
#: The twin arrow is the only one whose state depends on the scan, so it is
#: the only one that is not in this tuple. See TWIN_LINK_* below.
LINKS: tuple[tuple[str, str, str, str], ...] = (
    (
        "dendritic_edge_ai",
        "federated_qkd",
        "not_connected",
        "No relationship. The BB84 simulation and the federated round are a "
        "study of a protocol under channel parameters and attack models; "
        "neither reads a scan, and the federated result is served from a "
        "recorded run (ADR-0020). Uploading a frame does not cause a key "
        "exchange, and no gradient from this scan has ever been transmitted.",
    ),
    (
        "federated_qkd",
        "molecular_screener",
        "not_connected",
        "No relationship. The screening benchmark is a recorded comparison of "
        "quantum and classical kernels on a fixed compound set; it neither "
        "consumes nor produces anything the federated simulation touches.",
    ),
    (
        "dendritic_edge_ai",
        "molecular_screener",
        "not_connected",
        "No relationship, and the gap is larger than an unimplemented wire. The "
        "screener targets BACE-1, a beta-secretase studied in Alzheimer's "
        "disease; the scans are breast ultrasound. There is no therapeutic "
        "relationship between the two, so no ranking this platform produces is "
        "a candidate treatment for anything a scan shows. Presenting compounds "
        "beside a lesion verdict would assert exactly that, which is why this "
        "report carries no compound at all.",
    ),
)

BLUEPRINT_NOTE = (
    "The blueprint draws the platform as a chain: ultrasound, then dendritic "
    "AI, then federated learning and quantum-secured exchange, then molecular "
    "screening, then the twin. One of those four arrows is real. The modules "
    "are each implemented and each honest about its own results, but they are "
    "not a pipeline, and this report states which arrow is which rather than "
    "letting four panels side by side imply the diagram."
)

TWIN_BUILT = (
    "A reconstruction was built from this scan's mask. Its extruded depth is a "
    "drawing choice, not a measurement (ADR-0029)."
)
TWIN_NOT_BUILT = (
    "No reconstruction has been requested for this scan. The twin is built on "
    "demand, so its absence here says nothing about the scan."
)
TWIN_NO_MASK = (
    "There is no mask to reconstruct from. An empty segmentation is not "
    "evidence that a scan is free of disease: on held-out scans that did "
    "contain a lesion, the segmenter returned an empty mask 3.1% of the time."
)


#: The twin arrow, in each state this analysis can actually be in.
#:
#: Served as a constant before, which made it a claim about the platform rather
#: than about the scan in front of the reader -- and on a scan where the
#: segmenter localised nothing, a false one. The report's whole purpose is to
#: say which of the blueprint's four arrows are real, so the one arrow that IS
#: real is the one that must never overstate itself.
TWIN_LINK_CONNECTED = (
    "Real. The twin is reconstructed from the mask this analysis produced -- "
    "the same file on disk, not a copy or a re-run. This is the only arrow "
    "in the blueprint's diagram where one module's output for a given scan "
    "is genuinely the next module's input."
)
TWIN_LINK_NO_MESH = (
    "Real, and not exercised here. This analysis produced a mask, and the twin "
    "is reconstructed from it on demand; none was requested for this scan, so "
    "nothing has crossed this arrow yet. It remains the only arrow in the "
    "blueprint's diagram that can carry a given scan's data at all."
)
TWIN_LINK_NO_MASK = (
    "Real, and there was nothing to carry. The segmenter localised no lesion "
    "in this scan, so no mask exists for the twin to reconstruct from. That is "
    "a fact about this arrow and not a finding about the scan -- the note "
    "directly above says what an empty segmentation does and does not "
    "establish, and it is not repeated here. This remains the only arrow in "
    "the blueprint's diagram that can carry a given scan's data."
)

#: outcome -> (status, detail) for dendritic_edge_ai -> bio_digital_twin.
TWIN_LINK: dict[str, tuple[str, str]] = {
    "reconstructed": ("connected", TWIN_LINK_CONNECTED),
    "analysed": ("available", TWIN_LINK_NO_MESH),
    "no_lesion_localised": ("available", TWIN_LINK_NO_MASK),
}


def _links(outcome: str) -> list[PipelineLink]:
    """The four arrows, with the twin's resolved against this analysis."""
    status, detail = TWIN_LINK[outcome]
    return [
        PipelineLink(
            source="dendritic_edge_ai",
            target="bio_digital_twin",
            status=status,  # type: ignore[arg-type]
            detail=detail,
        ),
        *(
            PipelineLink(source=source, target=target, status=s, detail=d)  # type: ignore[arg-type]
            for source, target, s, d in LINKS
        ),
    ]


@router.get(
    "/{run_id}",
    response_model=Envelope[ReportData],
    summary="What one pass through the platform produced",
)
def report(
    run_id: str,
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[ReportData]:
    """Assemble the session report for a diagnostics run.

    404 when the run id is not a run id, or when no analysis was recorded
    against it -- including for a run made before Milestone 7, which wrote
    nothing down.
    """
    if not is_run_id(run_id):
        msg = "that is not a run id."
        raise NotFoundError(msg)

    analysis = analysis_for_run(session, run_id)
    if analysis is None:
        msg = "no analysis was recorded for that run."
        raise NotFoundError(msg)

    scan = analysis.scan
    rules_recorded = session.scalar(
        select(func.count()).select_from(Rule).where(Rule.analysis_id == analysis.id)
    )

    mask_available = analysis.mask_path is not None
    mesh_available = analysis.mesh_path is not None

    if not mask_available:
        outcome = "no_lesion_localised"
        twin_note = TWIN_NO_MASK
    elif mesh_available:
        outcome = "reconstructed"
        twin_note = TWIN_BUILT
    else:
        outcome = "analysed"
        twin_note = TWIN_NOT_BUILT

    run = create_run(session, settings, note=f"session/report for {run_id}")

    log.info(
        "assembled a session report",
        extra={"run_id": run.run_id, "source_run_id": run_id, "outcome": outcome},
    )

    return Envelope(
        data=ReportData(
            outcome=outcome,  # type: ignore[arg-type]
            scan=ScanSummary(
                digest=scan.sha256[:DIGEST_CHARS],
                media_type=scan.media_type,
                width=counted(scan.width, "px"),
                height=counted(scan.height, "px"),
                source_dataset=scan.source_dataset,
                uploaded_at=scan.created_at.isoformat(),
            ),
            diagnostics=DiagnosticsSummary(
                label=analysis.label,
                confidence=counted(
                    analysis.confidence,
                    note="not recorded: no lesion was localised, so nothing was classified"
                    if analysis.confidence is None
                    else None,
                ),
                latency_ms=counted(analysis.latency_ms, "ms"),
                mask_available=mask_available,
                rules_recorded=counted(rules_recorded, "rules"),
                adapters=analysis.adapters,
            ),
            twin=TwinSummary(
                built=mesh_available,
                mesh_available=mesh_available,
                note=twin_note,
            ),
            links=_links(outcome),
            blueprint_note=BLUEPRINT_NOTE,
            disclaimer=DISCLAIMER,
        ),
        run=run,
    )
