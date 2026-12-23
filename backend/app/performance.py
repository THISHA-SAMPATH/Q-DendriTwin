"""The measured held-out performance of the Module 1 models.

Read from the recorded experiment results rather than typed into a constant, so
a figure on screen and a figure in `experiments/results/` cannot disagree. If
the files are missing the API says so instead of serving a plausible number
(ADR-0011); a hard-coded fallback here would be a fabricated benchmark.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.errors import AdapterUnavailableError

SEGMENTATION_NAME = "m3_segmentation.json"
CLASSIFIER_NAME = "m3_busi_checkpoint.json"


@dataclass(frozen=True, slots=True)
class Cohort:
    """Held-out figures for the segmenter and the classifier together."""

    n_test: int
    accuracy: float
    accuracy_ci_low: float
    accuracy_ci_high: float
    base_rate: float
    roc_auc: float
    dice_mean: float
    dice_median: float
    rule_fidelity_capped: float
    #: Share of held-out lesions the segmenter failed to localise at all.
    empty_mask_rate: float
    #: Mean share of a *normal* scan the segmenter marks as lesion. Not zero.
    normal_false_positive_area: float
    source: str


@lru_cache(maxsize=4)
def load_cohort(results_dir: Path) -> Cohort:
    segmentation_path = results_dir / SEGMENTATION_NAME
    classifier_path = results_dir / CLASSIFIER_NAME

    missing = [p.name for p in (segmentation_path, classifier_path) if not p.exists()]
    if missing:
        msg = (
            f"Module 1's measured performance is not recorded: {', '.join(missing)} "
            f"not found under {results_dir}. Run the Milestone 3 experiments "
            f"(`python experiments/m3_segmentation.py`, then "
            f"`python experiments/m3_busi_checkpoint.py`) in the training "
            f"environment. No figure is substituted."
        )
        raise AdapterUnavailableError(msg)

    segmentation = json.loads(segmentation_path.read_text(encoding="utf-8"))
    classifier = json.loads(classifier_path.read_text(encoding="utf-8"))

    test = segmentation["test"]
    metrics = classifier["metrics"]

    return Cohort(
        n_test=int(metrics["n_test"]),
        accuracy=float(metrics["test_accuracy"]),
        accuracy_ci_low=float(metrics["test_accuracy_ci_low"]),
        accuracy_ci_high=float(metrics["test_accuracy_ci_high"]),
        base_rate=float(metrics["test_base_rate"]),
        roc_auc=float(metrics["test_roc_auc"]),
        dice_mean=float(test["dice_mean"]),
        dice_median=float(test["dice_median"]),
        rule_fidelity_capped=float(metrics["rule_fidelity_capped_4"]),
        empty_mask_rate=float(test["empty_predictions_on_lesions"]) / float(test["n_lesion"]),
        normal_false_positive_area=float(test["normal_false_positive_area_mean"]),
        source=f"recorded:{SEGMENTATION_NAME}+{CLASSIFIER_NAME}",
    )
