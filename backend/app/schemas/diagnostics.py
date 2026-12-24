"""Response shapes for Module 1.

The hard part of this module is not the numbers; it is making sure a reader
cannot mistake what they mean. Three traps are designed against:

1. **A per-image confidence is not an accuracy.** The model emits a number for
   one scan with no ground truth attached. Shown alone it reads as reliability.
   Every analysis therefore carries `cohort`, the measured held-out performance,
   so the per-case figure is never the only number present.
2. **An empty mask is not a benign result.** When the segmenter localises
   nothing, `classification` is null and `outcome` says so. There is no code
   path that turns "found nothing" into "nothing to worry about".
3. **A rule that did not fire is not an explanation.** Each rule says whether it
   actually holds for this case, because the engine falls back to its
   highest-ranked rule when none does.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import Provenance, Quantity

#: What the analysis concluded, as a closed set rather than free text.
OUTCOMES = ("classified", "no_lesion_localised")


class DecisionRuleData(BaseModel):
    """One Boolean rule from the trained dendritic model."""

    expression: str
    rank: int
    support: Quantity
    fidelity: Quantity
    fired: bool = Field(
        description=(
            "Whether this rule actually holds for this case. False means it is "
            "shown as context because no rule fired, not as the reason for the "
            "result."
        )
    )


class SegmentationData(BaseModel):
    area_px: Quantity
    area_fraction: Quantity
    latency_ms: Quantity
    width: Quantity
    height: Quantity
    mask_url: str | None = Field(
        default=None,
        description="Where the mask PNG can be fetched. Null when nothing was found.",
    )
    probability_url: str | None = Field(
        default=None,
        description=(
            "Where the sigmoid output before thresholding can be fetched, as an "
            "8-bit greyscale PNG at model resolution. Null when the adapter has "
            "no probabilities, or when nothing was localised."
        ),
    )
    threshold: Quantity | None = Field(
        default=None,
        description=(
            "The threshold the served mask was made at, read from the model's "
            "sidecar. Thresholding `probability_url` at this value and scaling "
            "the result up with nearest-neighbour reproduces the served mask. "
            "A Quantity rather than a bare float because the interface shows "
            "it to a reader, and under ADR-0004 a number on screen carries "
            "where it came from: this one was chosen during training, not "
            "measured from the scan being analysed."
        ),
    )
    model_version: str
    synthetic: bool


class ClassificationData(BaseModel):
    label: str
    confidence: Quantity
    latency_ms: Quantity
    #: Which model produced this verdict. The segmentation beside it has always
    #: named its model; this one did not, so the single most consequential
    #: number the platform renders -- the label and its confidence -- was the
    #: one figure with no model attached to it anywhere in the response.
    model_version: str
    synthetic: bool


class CohortData(BaseModel):
    """Measured held-out performance of the models that produced this result.

    Served with every analysis rather than behind a separate call, so the
    per-case figures above can never appear on a screen without the cohort
    figures that give them a scale.
    """

    n_test: Quantity
    accuracy: Quantity
    base_rate: Quantity
    roc_auc: Quantity
    dice_mean: Quantity
    dice_median: Quantity
    rule_fidelity_capped: Quantity
    empty_mask_rate: Quantity
    normal_false_positive_area: Quantity
    source: str


class AnalysisData(BaseModel):
    outcome: str
    segmentation: SegmentationData
    classification: ClassificationData | None
    rules: list[DecisionRuleData]
    any_rule_fired: bool
    features: dict[str, float] | None = Field(
        description=(
            "The radiomic values the rules are written over, so a reader can "
            "check a rule rather than take it on trust. Labelled once by the two "
            "fields below rather than per value."
        )
    )
    feature_provenance: Provenance
    feature_scaling: str
    cohort: CohortData
    note: str
