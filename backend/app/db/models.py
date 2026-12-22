"""Experiment metadata tables.

Only the tables the application needs today exist. The QKD, federated and
screening tables arrive with their own milestones rather than being speculated
about now; `docs/ARCHITECTURE.md` records the intended shape.

Large artefacts — masks, meshes, weights — live on disk under
`{data_root}/runs/{id}/`. This database stores paths and hashes, never blobs.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Run(Base):
    """One reproducible execution.

    Every result response carries this row's fields, so any screenshot can be
    traced back to the exact code, seed and adapter set that produced it.
    """

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    git_sha: Mapped[str] = mapped_column(String(64))
    seed: Mapped[int]
    adapters: Mapped[str] = mapped_column(String(16))
    app_version: Mapped[str] = mapped_column(String(32))
    model_version: Mapped[str | None] = mapped_column(String(64), default=None)
    note: Mapped[str | None] = mapped_column(String(512), default=None)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)

    analyses: Mapped[list[Analysis]] = relationship(back_populates="run")


class Scan(Base):
    """An uploaded image.

    `sha256` is unique: re-uploading the same bytes returns the existing scan
    rather than creating a duplicate, which keeps the dataset-leakage story
    honest and keeps disk use down.
    """

    __tablename__ = "scans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    path: Mapped[str] = mapped_column(String(512))
    media_type: Mapped[str] = mapped_column(String(64))
    width: Mapped[int]
    height: Mapped[int]
    byte_size: Mapped[int]
    source_dataset: Mapped[str | None] = mapped_column(String(64), default=None)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)

    analyses: Mapped[list[Analysis]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )


class Analysis(Base):
    """One pass of the diagnostic pipeline over one scan."""

    __tablename__ = "analyses"
    __table_args__ = (Index("ix_analyses_scan_created", "scan_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scan_id: Mapped[str] = mapped_column(ForeignKey("scans.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)

    label: Mapped[str | None] = mapped_column(String(32), default=None)
    confidence: Mapped[float | None] = mapped_column(default=None)
    dice: Mapped[float | None] = mapped_column(default=None)
    latency_ms: Mapped[float | None] = mapped_column(default=None)

    mask_path: Mapped[str | None] = mapped_column(String(512), default=None)
    mesh_path: Mapped[str | None] = mapped_column(String(512), default=None)

    #: Which adapter produced this. 'fake' results are SYNTHETIC and are
    #: labelled as such everywhere they surface.
    adapters: Mapped[str] = mapped_column(String(16), default="fake")
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)

    scan: Mapped[Scan] = relationship(back_populates="analyses")
    run: Mapped[Run] = relationship(back_populates="analyses")
    rules: Mapped[list[Rule]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class Rule(Base):
    """One extracted Boolean decision rule.

    `fidelity` is the agreement rate between the pruned rule set and the
    unpruned network on held-out data. It is not evidence that a rule is
    clinically correct.
    """

    __tablename__ = "rules"
    __table_args__ = (UniqueConstraint("analysis_id", "rank", name="uq_rules_analysis_rank"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("analyses.id", ondelete="CASCADE"), index=True
    )
    expression: Mapped[str] = mapped_column(String(512))
    support: Mapped[float | None] = mapped_column(default=None)
    fidelity: Mapped[float | None] = mapped_column(default=None)
    rank: Mapped[int] = mapped_column(default=0)

    analysis: Mapped[Analysis] = relationship(back_populates="rules")
