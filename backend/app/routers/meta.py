"""Health, readiness and system metadata."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.adapters.registry import REAL_AVAILABLE
from app.config import APP_VERSION, AdapterSet, Settings, get_settings, git_sha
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


#: The trained artefact each implemented module needs on disk. Checked by
#: /ready, because the files live outside the repository (ADR-0003) and a fresh
#: checkout has none of them.
def required_artefacts() -> dict[str, str]:
    """Resolved from settings, so /ready checks what is actually served.

    Frozen as a literal, this reported the v1 files as present while the
    application loaded v2 ones -- a readiness check that cannot see what it is
    checking (ADR-0055).
    """
    settings = get_settings()
    return {
        "segmenter": settings.segmenter_name,
        "classifier": settings.classifier_name,
        "rules": settings.classifier_name,
    }


#: Backwards-compatible view for callers that imported the mapping directly.
REQUIRED_ARTEFACTS: dict[str, str] = required_artefacts()

#: Modules that are implemented but load nothing from disk, with the reason. A
#: module must appear in exactly one of these two maps: the contract test checks
#: that, so a genuinely missing artefact cannot be mistaken for a deliberate
#: omission.
ARTEFACT_FREE_MODULES: dict[str, str] = {
    "qkd": (
        "the BB84 simulation computes its statistics from channel parameters; "
        "there is no trained model to load"
    ),
    "strategy": (
        "federated aggregation is recorded by experiments/m4_federated.py, which "
        "lives in the repository rather than the model directory (ADR-0020)"
    ),
    "screener": (
        "the molecular ranking is recorded by experiments/m5_screen.py; the "
        "kernels have no trained weights to store, only a circuit shape"
    ),
}

#: Modules that are implemented but are **not** reached through an adapter,
#: with the reason. The adapter layer exists to isolate heavy or conflicting
#: scientific dependencies (ADR-0002); a module with none has nothing to
#: isolate, and wrapping it anyway would be indirection that hides which
#: figures are real.
#:
#: Kept beside `REAL_AVAILABLE` rather than inside it because that map answers
#: "does a real adapter exist", and for these the honest answer is that there
#: is no adapter at all. A contract test asserts every module named in
#: `_MODULES` appears in exactly one of the two.
NON_ADAPTER_MODULES: dict[str, str] = {
    "mesher": (
        "reconstruction is a pure function of a segmentation mask -- connected "
        "components, boundary tracing, simplification, triangulation -- in pure "
        "NumPy and Pillow, with no heavy dependency to isolate and no weights to "
        "load (ADR-0030). The mask it reads is produced by the segmenter, whose "
        "own artefact is checked by /ready."
    ),
}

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
        "rules",
        3,
        "Dendritic computation operates on radiomic features, not pixels (ADR-0007). "
        "Segmenter, classifier and rule extractor are implemented and trained on "
        "deduplicated BUSI (MEASURED). Figures computed from radiologist masks are "
        "not reportable as platform performance (ADR-0017); segmentation is not "
        "clinically validated.",
    ),
    (
        "federated_qkd",
        "qkd",
        4,
        "Simulated decoy-state BB84 with the GLLP key rate. Measured over 1,400 "
        "sessions: photon-number splitting leaves QBER at the honest value "
        "(0.0150 vs 0.0150) and is caught 0% of the time by a QBER>11% rule but "
        "100% of the time by the decoy-state criterion (ADR-0006). AES-256-GCM "
        "is real; the key bytes are CSPRNG output, not quantum-derived, and the "
        "simulation decides only whether a key may exist. No real cryptographic "
        "security. Federated aggregation is served from a recorded run "
        "(ADR-0020); Flower is not used (ADR-0019). Served at "
        "/api/security/qkd/session, /api/security/qkd/key-rate-curve and "
        "/api/security/federated/round.",
    ),
    (
        "molecular_screener",
        "screener",
        5,
        "A benchmark, not an advantage claim: at 6-8 qubits the circuits are exactly "
        "classically simulable (ADR-0009). Measured on BACE-1, the quantum kernel "
        "lost 0 of 120 paired comparisons against classical controls and is worst "
        "where the blueprint expects it to win. Served at /api/screening/ranking "
        "and /api/screening/benchmark.",
    ),
    (
        "bio_digital_twin",
        "mesher",
        6,
        "Reconstructed from the mask a diagnostics run produced -- the one arrow in "
        "the blueprint's pipeline that is real. A 2D slice does not establish 3D "
        "anatomy (ADR-0010): the extruded depth is a drawing choice (ILLUSTRATIVE) "
        "and the surface differs from the mask by the simplification tolerance the "
        "response reports. No stiffness or biomechanical overlay is served and none "
        "is planned: B-mode ultrasound carries no elastography, so there is nothing "
        "to compute one from, and a plausible-looking field would be fabricated "
        "(ADR-0029). The surface is coloured by boundary curvature instead, which is "
        "DERIVED from the traced mask. Served at /api/twin/{run_id} and "
        "/api/twin/{run_id}/mesh.",
    ),
]


def _is_implemented(probe: str) -> bool:
    """Whether a module is genuinely implemented, adapter-backed or not.

    `REAL_AVAILABLE` answers the question for the adapter layer.
    `NON_ADAPTER_MODULES` answers it for a module that deliberately has no
    adapter. A probe in neither is a programming error, not a missing feature,
    so this raises rather than quietly reporting the module as planned -- which
    is how /api/meta came to describe the twin as unimplemented, with a
    stiffness overlay it does not serve, for the whole of Milestone 6.
    """
    if probe in NON_ADAPTER_MODULES:
        return True
    if probe in REAL_AVAILABLE:
        return REAL_AVAILABLE[probe]
    msg = (
        f"module probe {probe!r} is in neither REAL_AVAILABLE nor "
        f"NON_ADAPTER_MODULES; /api/meta cannot state its status"
    )
    raise KeyError(msg)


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

    # REAL_AVAILABLE is a static claim about what has been implemented. Whether
    # the trained artefacts are actually on this machine is a separate question,
    # and the answer differs between a developer's laptop and a fresh checkout:
    # the checkpoints live outside the repository (ADR-0003). Without this check
    # the service reports itself ready and then fails on the first real request.
    if settings.adapters is not AdapterSet.FAKE:
        model_dir = settings.resolved_model_dir
        # Resolved per request, not at import: the module-level constant is
        # frozen at the value the settings had when this module was first
        # imported, which is not necessarily what is being served.
        artefacts = required_artefacts()
        missing = [
            name
            for name, artefact in artefacts.items()
            if REAL_AVAILABLE.get(name) and not (model_dir / artefact).exists()
        ]
        checks.append(
            ReadinessCheck(
                name="model_artifacts",
                ok=not missing,
                detail=None
                if not missing
                else (
                    f"missing from {model_dir}: "
                    f"{', '.join(artefacts[name] for name in missing)}"
                ),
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
                ClaimStatus.IMPLEMENTED if _is_implemented(probe) else ClaimStatus.PLANNED
            ),
            milestone=milestone,
            real_available=_is_implemented(probe),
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
