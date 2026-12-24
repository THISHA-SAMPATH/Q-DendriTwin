"""Module 1 endpoints — segmentation, classification and Boolean rules.

**This is not a diagnostic device.** The models were trained on 389 images from
one public dataset collected at one centre, and `docs/SCIENTIFIC_LIMITATIONS.md`
§2 records what that does and does not support. Every response carries the
measured held-out performance alongside the per-case figures so the two cannot
be separated on screen.

The upload path treats the request body as hostile; `app/uploads.py` states the
rules and applies them.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.adapters.registry import Adapters
from app.config import Settings, get_settings
from app.db.session import get_session
from app.dependencies import get_adapters
from app.errors import NotFoundError
from app.performance import Cohort, load_cohort
from app.records import record_analysis, record_rules, record_scan
from app.runs import create_run, is_run_id, record_model_version
from app.schemas.common import Envelope, Provenance, Quantity
from app.schemas.diagnostics import (
    AnalysisData,
    ClassificationData,
    CohortData,
    DecisionRuleData,
    SegmentationData,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])

#: The one name a run's mask is served under, whatever the adapter called it.
MASK_NAME = "mask.png"
#: Likewise for the probability map, when the adapter produced one.
PROBABILITY_NAME = "probability.png"

NOTE = (
    "Research demonstration, not a diagnostic device. The segmenter and classifier "
    "were trained on 389 images from one public dataset (BUSI) collected at a "
    "single centre, on a dataset whose defects were published in 2023 -- 155 "
    "duplicates, 70 frames of axilla rather than breast, 19 questionable class "
    "labels -- none of which are excluded from this model's training data. "
    "Held-out accuracy was 0.806 [0.736, 0.876] on 129 scans, and that figure "
    "is flattered: 3 duplicate groups straddle this split, so 1.9% of the test "
    "set has a near-copy in training. EXTERNALLY VALIDATED AND IT DID NOT HOLD: "
    "on 1,875 scans from BUS-BRA (different country, four scanners) mean Dice "
    "fell from 0.718 to 0.578 and the lesion was missed entirely on 11.3% of "
    "them. A model trained on the cleaned subset was tried in place of this one "
    "and withdrawn -- it scored higher on held-out BUSI and lower on BUS-BRA "
    "(0.5145), so the cleaner model generalised worse, not better. Treat every "
    "figure above as single-centre and provisional. A per-image confidence is "
    "the model's output for one scan, not a probability that the finding is "
    "correct."
)

FEATURE_SCALING = (
    "min-max scaled to [0, 1] using this checkpoint's training statistics, so a "
    "value is a position within the training range, not a physical measurement"
)

EMPTY_MASK_NOTE = (
    "The segmenter localised no lesion. The classifier was NOT run: its features are "
    "shape, margin and acoustic measurements of a region, and an empty mask makes all "
    "of them zero or undefined. An all-zero feature vector classifies as a confident "
    "negative, which would be a silent failure presented as a reassuring result. "
    "This is not evidence that the scan is normal — on held-out data the segmenter "
    "returned an empty mask for 3.1% of scans that did contain a lesion."
)


def _derived(value: float, unit: str | None = None, note: str | None = None) -> Quantity:
    return Quantity(value=value, unit=unit, provenance=Provenance.DERIVED, note=note)


def _measured(
    value: float,
    unit: str | None = None,
    note: str | None = None,
    ci: tuple[float, float] | None = None,
) -> Quantity:
    return Quantity(
        value=value,
        unit=unit,
        provenance=Provenance.MEASURED,
        ci_low=ci[0] if ci else None,
        ci_high=ci[1] if ci else None,
        note=note,
    )


def _rule_support(support: float) -> Quantity:
    """Per-rule support, which this checkpoint does not carry.

    `extract_rules` is called with an empty evaluation set, because none was
    saved alongside the weights, so every branch comes back with a support of
    0.0. Reporting that as "covers 0% of training cases" would state the
    opposite of the truth, which is that it was never counted.
    """
    if support <= 0.0:
        return Quantity.unmeasured(
            "no evaluation set was saved with this checkpoint, so per-rule "
            "support was never counted for it"
        )
    return _derived(support, note="share of training cases the rule covers")


def _rule_fidelity(fidelity: float) -> Quantity:
    """Per-rule fidelity, likewise absent from the checkpoint metadata.

    The cohort block carries the figure that *was* measured -- the fidelity of
    the whole four-literal rule set -- so the honest thing here is to say
    nothing per rule and point at it.
    """
    if math.isnan(fidelity):
        return Quantity.unmeasured(
            "this checkpoint records fidelity for the rule set as a whole, "
            "not per rule; see the measured figure below"
        )
    return _derived(fidelity, note="how often the rule agrees with the network")


def _cohort_data(cohort: Cohort) -> CohortData:
    return CohortData(
        n_test=_measured(cohort.n_test, "scans"),
        accuracy=_measured(
            cohort.accuracy,
            note="held-out accuracy of this checkpoint, not of this scan",
            ci=(cohort.accuracy_ci_low, cohort.accuracy_ci_high),
        ),
        base_rate=_measured(
            cohort.base_rate,
            note=(
                "share of held-out scans in the majority class; always calling "
                "that class scores this"
            ),
        ),
        roc_auc=_measured(cohort.roc_auc, "ROC AUC"),
        dice_mean=_measured(
            cohort.dice_mean,
            "Dice",
            note="mean over held-out lesions; the blueprint's 0.75 target was not met",
        ),
        dice_median=_measured(cohort.dice_median, "Dice", note="median over held-out lesions"),
        rule_fidelity_capped=_measured(
            cohort.rule_fidelity_capped,
            note=(
                "share of the model's decisions the 4-literal rules reproduce. The "
                "readable rules do not explain most of what the network does"
            ),
        ),
        empty_mask_rate=_measured(
            cohort.empty_mask_rate,
            note="held-out scans containing a lesion for which the segmenter found nothing",
        ),
        normal_false_positive_area=_measured(
            cohort.normal_false_positive_area,
            note=(
                "mean share of a normal scan marked as lesion; the model has no "
                "'no lesion' output"
            ),
        ),
        source=cohort.source,
    )


@router.post("/analyse", response_model=Envelope[AnalysisData])
def analyse(
    file: UploadFile = File(..., description="An ultrasound frame: PNG, JPEG, BMP or TIFF."),
    adapters: Adapters = Depends(get_adapters),
    settings: Settings = Depends(get_settings),
    session: Session = Depends(get_session),
) -> Envelope[AnalysisData]:
    """Segment a scan, then classify and explain it if a lesion was localised."""
    from app.uploads import store_image

    cohort = load_cohort(settings.results_dir)
    run = create_run(session, settings, note="diagnostics/analyse")

    run_dir = settings.runs_dir / run.run_id
    stored = store_image(
        file.file,
        out_dir=run_dir,
        max_bytes=settings.max_upload_bytes,
        max_pixels=settings.max_image_pixels,
    )
    # Written down before any model runs. If inference fails, the scan is still
    # on record and the failure is attributable to a frame rather than to
    # nothing at all.
    scan = record_scan(session, stored)

    # `record_scan` deduplicates by digest, so an identical upload reuses the
    # earlier file and this run's copy is gone. Segment what is actually there.
    image_path = Path(scan.path)
    segmentation = adapters.segmenter.segment(image_path, out_dir=run_dir)

    width, height = scan.width, scan.height
    pixels = float(width * height)
    area_fraction = segmentation.area_px / pixels if pixels > 0 else 0.0

    # The adapter chooses its own filename -- the real segmenter writes
    # "<stem>_mask.png", the fake writes "mask.png" -- so the route does not
    # guess it. It moves the mask to one canonical name per run, which is what
    # the URL below promises, and the promise then holds for any adapter.
    served_mask = run_dir / MASK_NAME
    if segmentation.mask_path.is_file() and segmentation.mask_path != served_mask:
        segmentation.mask_path.replace(served_mask)

    # A mask that was never written is not a mask. The fake adapter returns a
    # path without creating the file, and advertising a URL that 404s would be
    # worse than offering none.
    found = segmentation.area_px > 0 and served_mask.is_file()

    # Same treatment as the mask: one canonical name per run, and a URL only
    # once the file is actually there. The fake adapter infers nothing and so
    # has no probabilities to show; that is a real difference between the two
    # and is reported as null rather than faked.
    served_probability = run_dir / PROBABILITY_NAME
    source_probability = segmentation.probability_path
    if (
        source_probability is not None
        and source_probability.is_file()
        and source_probability != served_probability
    ):
        source_probability.replace(served_probability)
    has_probability = found and served_probability.is_file()

    # The run row was created before the segmenter was touched, because the run
    # id is what names the directory segmented into. Name the model now that it
    # has actually run, so the rail can say what produced this.
    segmenter_version = getattr(adapters.segmenter, "model_version", "unknown")
    run = record_model_version(session, run, segmenter_version)

    segmentation_data = SegmentationData(
        area_px=_derived(segmentation.area_px, "px"),
        area_fraction=_derived(area_fraction, note="share of the frame marked as lesion"),
        latency_ms=_derived(segmentation.latency_ms, "ms"),
        width=_derived(width, "px"),
        height=_derived(height, "px"),
        mask_url=f"/api/diagnostics/mask/{run.run_id}" if found else None,
        probability_url=(
            f"/api/diagnostics/probability/{run.run_id}" if has_probability else None
        ),
        threshold=(
            _derived(
                segmentation.threshold,
                note=(
                    "the probability above which a pixel is called lesion, "
                    "selected during training and fixed for every scan"
                ),
            )
            if has_probability and segmentation.threshold is not None
            else None
        ),
        model_version=segmenter_version,
        synthetic=segmentation.synthetic,
    )

    if not found:
        # Deliberately a 200 with no classification rather than an error. The
        # request was valid and the system behaved correctly; refusing to
        # classify is the result, not a fault. Returning 5xx here would make a
        # normal-looking scan indistinguishable from a broken server.
        log.info("no lesion localised", extra={"run_id": run.run_id})
        record_analysis(
            session,
            scan=scan,
            run_id=run.run_id,
            adapters=settings.adapters.value,
            label=None,
            latency_ms=segmentation.latency_ms,
        )
        return Envelope(
            data=AnalysisData(
                outcome="no_lesion_localised",
                segmentation=segmentation_data,
                classification=None,
                rules=[],
                any_rule_fired=False,
                features=None,
                feature_provenance=Provenance.DERIVED,
                feature_scaling=FEATURE_SCALING,
                cohort=_cohort_data(cohort),
                note=f"{EMPTY_MASK_NOTE} {NOTE}",
            ),
            run=run,
        )

    classification = adapters.classifier.classify(image_path, served_mask)
    features = adapters.rules.features_for(image_path, served_mask)
    rules = adapters.rules.extract(features)

    rule_data = [
        DecisionRuleData(
            expression=rule.expression,
            rank=rule.rank,
            support=_rule_support(rule.support),
            fidelity=_rule_fidelity(rule.fidelity),
            fired=adapters.rules.holds(rule.expression, features),
        )
        for rule in rules
    ]
    any_fired = any(rule.fired for rule in rule_data)

    analysis = record_analysis(
        session,
        scan=scan,
        run_id=run.run_id,
        adapters=settings.adapters.value,
        label=classification.label,
        confidence=classification.confidence,
        latency_ms=classification.latency_ms,
        mask_path=served_mask,
    )
    record_rules(
        session,
        analysis,
        [
            # None, not the figure in the checkpoint: this checkpoint carries
            # neither per rule, and a stored zero would read as "covers nothing"
            # rather than "never counted" (ADR-0026).
            (rule.expression, data.support.value, data.fidelity.value, rule.rank)
            for rule, data in zip(rules, rule_data, strict=True)
        ],
    )

    return Envelope(
        data=AnalysisData(
            outcome="classified",
            segmentation=segmentation_data,
            classification=ClassificationData(
                label=classification.label,
                confidence=_derived(
                    classification.confidence,
                    note="this model's output for this scan; not a probability of being right",
                ),
                latency_ms=_derived(classification.latency_ms, "ms"),
                model_version=getattr(adapters.classifier, "model_version", "unknown"),
                synthetic=classification.synthetic,
            ),
            rules=rule_data,
            any_rule_fired=any_fired,
            features={name: round(value, 4) for name, value in sorted(features.items())},
            feature_provenance=Provenance.DERIVED,
            feature_scaling=FEATURE_SCALING,
            cohort=_cohort_data(cohort),
            note=(
                NOTE
                if any_fired
                else (
                    "No extracted rule fires for this case, so the rule shown is the "
                    "model's highest-ranked one, offered as context rather than as the "
                    f"reason for this result. {NOTE}"
                )
            ),
        ),
        run=run,
    )


def _run_png(run_id: str, name: str, what: str, settings: Settings) -> FileResponse:
    """One PNG from a run directory, with one path check for both routes.

    Written once deliberately. The guard below is the only thing standing
    between a user-supplied run id and the filesystem, and two copies of it
    are two chances for one to be weakened without the other.
    """
    if not is_run_id(run_id):
        msg = f"{run_id!r} is not a run id."
        raise NotFoundError(msg)

    candidate = settings.runs_dir / run_id / name
    resolved = candidate.resolve()
    root = settings.runs_dir.resolve()
    if not resolved.is_file() or root not in resolved.parents:
        msg = f"no {what} recorded for run {run_id}."
        raise NotFoundError(msg)

    return FileResponse(
        resolved,
        media_type="image/png",
        headers={
            # The bytes originate from this application, but the response is
            # still a file served from an upload directory; nosniff stops a
            # browser deciding it is something more interesting than a PNG.
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.get("/mask/{run_id}", response_class=FileResponse)
def mask(run_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    """The mask PNG produced by a given run."""
    return _run_png(run_id, MASK_NAME, "mask", settings)


@router.get("/probability/{run_id}", response_class=FileResponse)
def probability(run_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    """The sigmoid output before thresholding, at model resolution.

    Served so a reader can see how much of the boundary is a decision rather
    than a measurement. Thresholding this at the `threshold` the analysis
    reported, then scaling up with nearest-neighbour, reproduces the mask
    served beside it exactly.
    """
    return _run_png(run_id, PROBABILITY_NAME, "probability map", settings)
