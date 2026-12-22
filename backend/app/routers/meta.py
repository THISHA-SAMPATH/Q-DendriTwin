"""Health, readiness and system metadata."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.adapters.registry import REAL_AVAILABLE
from app.config import APP_VERSION, Settings, get_settings, git_sha
from app.db.session import get_session
from app.schemas.common import ClaimStatus, Provenance, Quantity
from app.schemas.meta import (
    HealthResponse,
    MetaResponse,
    ModuleStatus,
    ProvenanceTerm,
    ReadinessCheck,
    ReadinessResponse,
)

log = logging.getLogger(__name__)

router = APIRouter(tags=["meta"])

DISCLAIMER = (
    "Q-DendriTwin is a research demonstration. It is not a medical device, "
    "nothing in it is clinically validated, and no output is a diagnosis. The "
    "quantum key distribution is a software simulation and provides no real "
    "cryptographic security."
)

_PROVENANCE_DESCRIPTIONS: dict[Provenance, tuple[str, str, bool]] = {
    Provenance.MEASURED: ("Measured", "Measured directly from a real source.", False),
    Provenance.DERIVED: ("Derived", "Computed from measured or provided data.", True),
    Provenance.SIMULATED: (
        "Simulated",
        "Produced by a software simulation of a physical process. Not a measurement.",
        True,
    ),
    Provenance.SYNTHETIC: (
        "Synthetic",
        "Artificially generated. Has no real-world counterpart.",
        True,
    ),
    Provenance.ILLUSTRATIVE: (
        "Illustrative",
        "A visual or explanatory representation, not a quantitative result.",
        True,
    ),
}

_MODULES: list[tuple[str, str, int, str]] = [
    (
        "dendritic_edge_ai",
        "segmenter",
        3,
        "Dendritic computation operates on radiomic features, not pixels (ADR-0007).",
    ),
    (
        "federated_qkd",
        "qkd",
        4,
        "Simulated decoy-state BB84. PNS is detected by yield consistency, not QBER "
        "(ADR-0006). No real cryptographic security.",
    ),
    (
        "molecular_screener",
        "screener",
        5,
        "A benchmark, not an advantage claim: at 6-8 qubits the circuits are exactly "
        "classically simulable (ADR-0009).",
    ),
    (
        "bio_digital_twin",
        "mesher",
        6,
        "Pseudo-volume geometry and synthetic stiffness. A 2D slice does not establish "
        "3D anatomy (ADR-0010).",
    ),
]


@router.get("/health", response_model=HealthResponse, summary="Liveness")
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Cheap liveness probe. Does not touch the database."""
    return HealthResponse(
        status="ok",
        version=APP_VERSION,
        git_sha=git_sha(),
        adapters=settings.adapters.value,
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness")
def ready(
    response: Response,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> ReadinessResponse:
    """Whether the application can actually serve requests."""
    checks: list[ReadinessCheck] = []

    try:
        session.execute(text("SELECT 1"))
        checks.append(ReadinessCheck(name="database", ok=True))
    except Exception as exc:  # noqa: BLE001 — reported, not raised
        log.warning("readiness: database check failed")
        checks.append(ReadinessCheck(name="database", ok=False, detail=type(exc).__name__))

    data_root_ok = settings.data_root.exists()
    checks.append(
        ReadinessCheck(
            name="data_root",
            ok=data_root_ok,
            detail=None if data_root_ok else f"{settings.data_root} does not exist",
        )
    )

    checks.append(
        ReadinessCheck(
            name="adapters",
            ok=True,
            detail=f"{settings.adapters.value}; fixture output is labelled SYNTHETIC"
            if settings.adapters.value == "fake"
            else settings.adapters.value,
        )
    )

    all_ok = all(check.ok for check in checks)
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(ready=all_ok, checks=checks)


@router.get("/meta", response_model=MetaResponse, summary="Vocabulary and system state")
def meta(settings: Settings = Depends(get_settings)) -> MetaResponse:
    """The provenance vocabulary and an honest module-by-module status.

    Served from one place so the interface never hard-codes claims that drift
    away from what is actually implemented.
    """
    terms = [
        ProvenanceTerm(
            value=value,
            label=label,
            description=description,
            requires_badge=badge,
        )
        for value, (label, description, badge) in _PROVENANCE_DESCRIPTIONS.items()
    ]

    modules = [
        ModuleStatus(
            name=name,
            claim_status=(
                ClaimStatus.IMPLEMENTED if REAL_AVAILABLE[probe] else ClaimStatus.PLANNED
            ),
            milestone=milestone,
            real_available=REAL_AVAILABLE[probe],
            note=note,
        )
        for name, probe, milestone, note in _MODULES
    ]

    return MetaResponse(
        version=APP_VERSION,
        git_sha=git_sha(),
        adapters=settings.adapters.value,
        seed=settings.seed,
        provenance_terms=terms,
        modules=modules,
        render_budget=Quantity(
            value=float(settings.max_triangles),
            unit="triangles",
            provenance=Provenance.MEASURED,
            note="Configured ceiling for the 3D viewport, lowered for Intel HD 4600.",
        ),
        disclaimer=DISCLAIMER,
    )
