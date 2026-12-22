"""Health and metadata schemas."""

from __future__ import annotations

from app.schemas.common import ClaimStatus, Provenance, QDTModel, Quantity


class HealthResponse(QDTModel):
    """Liveness and basic identity. Deliberately cheap: no database round trip."""

    status: str
    version: str
    git_sha: str
    adapters: str


class ReadinessCheck(QDTModel):
    name: str
    ok: bool
    detail: str | None = None


class ReadinessResponse(QDTModel):
    """Whether the application can actually serve requests."""

    ready: bool
    checks: list[ReadinessCheck]


class ProvenanceTerm(QDTModel):
    value: Provenance
    label: str
    description: str
    requires_badge: bool


class ModuleStatus(QDTModel):
    """What is genuinely implemented, module by module.

    Served so the interface states the truth from one source rather than from
    hard-coded strings that drift.
    """

    name: str
    claim_status: ClaimStatus
    milestone: int
    real_available: bool
    note: str


class MetaResponse(QDTModel):
    """The vocabulary and the honest state of the system."""

    version: str
    git_sha: str
    adapters: str
    seed: int
    provenance_terms: list[ProvenanceTerm]
    modules: list[ModuleStatus]
    render_budget: Quantity
    disclaimer: str
