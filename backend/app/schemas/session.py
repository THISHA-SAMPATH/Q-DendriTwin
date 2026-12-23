"""The session report: what one pass through the platform actually produced.

This is the end-to-end artefact Milestone 7 exists to deliver, and the first
response in the project assembled entirely from the database rather than by
running a model. Nothing here is recomputed -- if a figure is not in `scans`,
`analyses` or `rules`, it is not in the report, which is what makes the report
a record rather than a second opinion.

The part that matters most is `links`. The blueprint draws the platform as a
chain:

    Ultrasound -> Dendritic AI -> Federated/QKD -> Molecular screening -> Twin

Three of those four arrows do not exist, and a report that silently rendered
all four modules side by side would imply them. So each arrow is stated, with
its real status and the reason, as data -- not as a paragraph in a document
nobody opens.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from app.schemas.common import Provenance, QDTModel, Quantity

#: Whether the chain was followed to the end for this scan.
OUTCOMES = ("reconstructed", "analysed", "no_lesion_localised")

#: Whether one module's output is actually the next module's input.
LINK_STATES = ("connected", "not_connected")


class ScanSummary(QDTModel):
    """The frame this report is about.

    `digest` is the leading 12 characters of the SHA-256 of the uploaded bytes.
    Enough to match two reports against each other or against a dataset index;
    not the full hash, which invites being treated as an identifier for a
    person rather than for a file.
    """

    digest: str = Field(description="First 12 hex characters of the upload's SHA-256.")
    media_type: str
    width: Quantity
    height: Quantity
    source_dataset: str | None = Field(
        default=None,
        description="Recorded only when the upload is known to come from a named dataset.",
    )
    uploaded_at: str


class DiagnosticsSummary(QDTModel):
    """What Module 1 recorded for this scan."""

    label: str | None = Field(description="None when no lesion was localised.")
    confidence: Quantity
    latency_ms: Quantity
    mask_available: bool
    rules_recorded: Quantity
    adapters: str = Field(description="'real' or 'fake'; fake output is SYNTHETIC throughout.")


class TwinSummary(QDTModel):
    """Whether a reconstruction was built from this scan's mask."""

    built: bool
    mesh_available: bool
    note: str


class PipelineLink(QDTModel):
    """One arrow in the blueprint's diagram, and whether it is real.

    Three states, because two conflated them and produced a false claim. An
    arrow can exist and carry this scan's data; it can exist and carry nothing,
    because this particular scan gave it nothing to carry; or it can not exist.

    * `connected` -- the source module's output for *this scan* is genuinely
      the input to the target, right now, in this report.
    * `available` -- the arrow is implemented, and nothing crossed it in this
      session. `detail` says why not.
    * `not_connected` -- there is no such relationship, and `detail` says what
      the relationship actually is, which is usually "none" and in one case is
      stronger than that.

    The distinction between the first two matters more than it looks. The
    report previously served `connected` unconditionally, so a scan in which
    the segmenter localised nothing still read "The twin is reconstructed from
    the mask this analysis produced" above a panel correctly reporting that no
    mask existed. See ADR-0043.
    """

    source: str
    target: str
    status: Literal["connected", "available", "not_connected"]
    detail: str


class ReportData(QDTModel):
    """One session, assembled from what was written down."""

    outcome: Literal["reconstructed", "analysed", "no_lesion_localised"]
    scan: ScanSummary
    diagnostics: DiagnosticsSummary
    twin: TwinSummary
    links: list[PipelineLink]
    blueprint_note: str
    disclaimer: str


def counted(
    value: float | int | None,
    unit: str | None = None,
    note: str | None = None,
) -> Quantity:
    """A figure read back out of the database.

    DERIVED rather than MEASURED: these are counts and timings the platform
    computed about its own execution, not measurements of a patient.
    """
    if value is None:
        return Quantity.unmeasured(note or "not recorded for this analysis", unit)
    return Quantity(value=float(value), unit=unit, provenance=Provenance.DERIVED, note=note)
