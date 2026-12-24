"""Shared schema primitives.

The `Provenance` enum and the `Quantity` wrapper are the mechanism behind
ADR-0004: every quantitative value crossing the API boundary says where it came
from. `tests/test_provenance_contract.py` walks every registered response model
and fails the build if a bare numeric field slips through.

The frontend mirrors these five values exactly in `src/types/provenance.ts`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Provenance(StrEnum):
    """Where a value came from. Required on every quantity."""

    MEASURED = "measured"
    """Measured directly from a real source."""

    DERIVED = "derived"
    """Computed from measured or provided data."""

    SIMULATED = "simulated"
    """Produced by a software simulation of a physical process."""

    SYNTHETIC = "synthetic"
    """Artificially generated. No real-world counterpart."""

    ILLUSTRATIVE = "illustrative"
    """A visual or explanatory representation, not a quantitative result."""


class ClaimStatus(StrEnum):
    """Maturity of a research claim, per CLAUDE.md section 4.

    Distinct from `Provenance`: provenance describes a *value*, claim status
    describes an *assertion about the work*.
    """

    IMPLEMENTED = "implemented"
    SIMULATED = "simulated"
    EXPERIMENTALLY_EVALUATED = "experimentally_evaluated"
    INDEPENDENTLY_VALIDATED = "independently_validated"
    PLANNED = "planned"


class QDTModel(BaseModel):
    """Base for every schema in this application."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        ser_json_inf_nan="null",
    )


class Quantity(QDTModel):
    """A number that knows where it came from.

    Any numeric value in a response body is wrapped in one of these. A bare
    `float` or `int` in a response model is a contract violation and fails
    the test suite.
    """

    #: `None` means the quantity was not measured for this artefact.
    #:
    #: This is not the same as zero, and the distinction is the whole point. The
    #: rules shipped with the dendritic checkpoint carry a support of 0.0
    #: because no evaluation set was saved with it -- "not measured here",
    #: which read as a number says "covers no cases at all". Emitting a figure
    #: for something nobody measured is the failure this type exists to stop,
    #: so an unmeasured quantity says so and carries a note explaining why.
    #:
    #: The model already serialises NaN to null (`ser_json_inf_nan`), so a
    #: consumer could always receive null here. Declaring it makes that honest
    #: rather than a surprise, and lets the renderer handle it deliberately.
    value: float | None
    unit: str | None = None
    provenance: Provenance
    ci_low: float | None = Field(
        default=None, description="Lower bound of a confidence interval."
    )
    ci_high: float | None = Field(default=None, description="Upper bound.")
    note: str | None = Field(
        default=None,
        description="Short clarification, e.g. how a synthetic value was produced.",
    )

    @model_validator(mode="after")
    def _unmeasured_says_why(self) -> Quantity:
        """An unmeasured quantity must explain itself.

        Without this a `None` is indistinguishable from a bug, and a reader
        has no way to tell "we did not measure this" from "this is broken".
        """
        if self.value is None and not self.note:
            msg = "a quantity with no value must carry a note saying why"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _check_interval(self) -> Quantity:
        if (self.ci_low is None) != (self.ci_high is None):
            msg = "ci_low and ci_high must be provided together or not at all"
            raise ValueError(msg)
        if self.ci_low is not None and self.ci_high is not None and self.ci_low > self.ci_high:
            msg = f"ci_low ({self.ci_low}) must not exceed ci_high ({self.ci_high})"
            raise ValueError(msg)
        return self

    @classmethod
    def unmeasured(cls, why: str, unit: str | None = None, **kw: object) -> Quantity:
        """A quantity nobody measured. `why` is required and is shown to the user."""
        return cls(value=None, unit=unit, provenance=Provenance.DERIVED, note=why, **kw)  # type: ignore[arg-type]

    @classmethod
    def measured(cls, value: float, unit: str | None = None, **kw: object) -> Quantity:
        return cls(value=value, unit=unit, provenance=Provenance.MEASURED, **kw)  # type: ignore[arg-type]

    @classmethod
    def derived(cls, value: float, unit: str | None = None, **kw: object) -> Quantity:
        return cls(value=value, unit=unit, provenance=Provenance.DERIVED, **kw)  # type: ignore[arg-type]

    @classmethod
    def simulated(cls, value: float, unit: str | None = None, **kw: object) -> Quantity:
        return cls(value=value, unit=unit, provenance=Provenance.SIMULATED, **kw)  # type: ignore[arg-type]

    @classmethod
    def synthetic(cls, value: float, unit: str | None = None, **kw: object) -> Quantity:
        return cls(value=value, unit=unit, provenance=Provenance.SYNTHETIC, **kw)  # type: ignore[arg-type]

    @classmethod
    def illustrative(cls, value: float, unit: str | None = None, **kw: object) -> Quantity:
        return cls(value=value, unit=unit, provenance=Provenance.ILLUSTRATIVE, **kw)  # type: ignore[arg-type]


class RunMeta(QDTModel):
    """Traceability envelope.

    Carried on every result response so any screenshot can be traced back to a
    reproducible run. The top rail in the frontend renders exactly these fields.
    """

    run_id: str
    git_sha: str
    seed: int
    model_version: str | None = None
    adapters: str = Field(description="Which adapter set produced this: 'fake' or 'real'.")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


T = TypeVar("T")


class Envelope(QDTModel, Generic[T]):
    """Standard result wrapper: payload plus the run that produced it."""

    data: T
    run: RunMeta


class ErrorDetail(QDTModel):
    """A single problem, shaped for display rather than for a stack trace."""

    code: str
    message: str
    field: str | None = None


class ErrorResponse(QDTModel):
    """What a client receives when something fails.

    Deliberately carries no stack trace, no filesystem path and no internal
    identifier beyond the correlation id, which is also written to the log.
    """

    error: str
    detail: list[ErrorDetail] = Field(default_factory=list)
    correlation_id: str


# Fields that may legitimately be bare integers in a response: they are
# interface state or identifiers, not measurements. The contract test consults
# this allowlist, so every addition is a deliberate, reviewable decision.
BARE_NUMERIC_ALLOWLIST: frozenset[str] = frozenset(
    {
        "seed",  # RunMeta: an identifier for reproducibility, not a measurement
        "value",  # Quantity's own field
        "ci_low",
        "ci_high",
        "count",  # collection sizes
        "total",
        "page",
        "page_size",
        "rank",  # ordinal position in a ranked list
        # RoundPointData.index: which round this is, counting from zero. An
        # ordinal like `rank`, not a measurement: it has no unit and no
        # interval, and wrapping it would claim both.
        "index",
        "milestone",  # which milestone a module belongs to; a label, not a measurement
        "status_code",
        # A categorical outcome (active / inactive), not a measured magnitude.
        # Wrapping a class label in Quantity would claim it has a unit and an
        # interval, which it does not; the measurement it came from is the
        # pIC50 behind it, and the response's note says so.
        "known_label",
        # MoleculeData.positions: ~2,000 coordinates that share one
        # provenance, one unit (angstroms) and one note. A Quantity per number
        # would be forty times the payload to repeat the same label forty
        # times, and would still not be read per-atom -- the label belongs to
        # the structure, which carries it in `note` and in the field's own
        # description. The viewer is the consumer, and it reads them as a
        # buffer.
        "positions",
        # MoleculeData.bonds: atom indices and a bond order. Indices into a
        # list are not measurements, and a bond order is a structural fact
        # from the source dataset, not a quantity with an interval.
        "bonds",
        "n_train",  # how many rows a model saw; a count, like `count`
        "n_splits",  # how many repetitions a mean was taken over
        "seeds",  # plural of `seed`: reproducibility identifiers
        # AnalysisData.features: eighteen radiomic values that share one
        # provenance, one scaling and one unit (none). Wrapping each in a
        # Quantity would repeat the same three labels eighteen times and make
        # the response an order of magnitude larger to say nothing extra. The
        # labels are carried once, explicitly, by the sibling
        # `feature_provenance` and `feature_scaling` fields -- so this is the
        # contract being met differently, not waived.
        "features",
    }
)

NonNegativeInt = Annotated[int, Field(ge=0)]
