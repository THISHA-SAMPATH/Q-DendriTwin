"""Real adapters for Module 1, backed by a trained dendritic model.

These are genuine implementations, not fixtures: a checkpoint is loaded from
disk and its forward pass runs on real extracted features. What they are *not*
is clinically meaningful, and the distinction is carried explicitly.

**The shipped checkpoint was trained on synthetic phantoms.** Its rule
expressions are `DERIVED` — computed from data by a real model — but every
response names the training data, because a model trained on a parametric
generator has learned that generator's assumptions, not breast tissue.

The segmenter is deliberately absent. It needs a convolutional network, which
needs PyTorch, which is not installed; `REAL_AVAILABLE["segmenter"]` stays False
and requesting it raises rather than quietly returning a fixture (ADR-0011).
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np

from app.adapters.protocols import ClassificationResult, DecisionRule
from app.config import get_settings
from app.errors import AdapterUnavailableError

log = logging.getLogger(__name__)

CHECKPOINT_NAME = "dendritic_rules_v1.npz"


class DendriticModule:
    """Loads one checkpoint and serves both the classifier and the rule engine.

    Loading is lazy and cached: the import of `modules.dendritic` pulls in NumPy
    work that is wasted if no diagnostic request ever arrives.
    """

    def __init__(self, model_dir: Path, *, max_literals: int | None = None) -> None:
        """`max_literals` caps literals per branch, trading faithfulness for
        brevity. Measured on the shipped checkpoint (condition C, 129 held-out
        lesions):

        | cap | literals | rule fidelity |
        |-----|----------|---------------|
        | 2   | 12       | 0.364         |
        | 4   | 10       | 0.442         |
        | 5   | 11       | 0.744         |
        | 6   | 12       | 0.806         |
        | 8   | 14       | 0.845         |
        | None| 20       | **0.938**     |

        The default was 4, which is what "explainable Boolean rules" implies --
        and at 0.442 those rules disagree with the model they claim to explain
        more often than they agree. An unfaithful explanation is worse than
        none, so the default is now uncapped: 20 literals over 3 branches, about
        7 each, which is still readable. See `docs/EXPERIMENTS.md`, E8.
        """

        self._model_dir = model_dir
        self._max_literals = max_literals
        self._model = None
        self._metadata: dict[str, object] = {}
        self._rule_cache: list[DecisionRule] | None = None

    @property
    def checkpoint_path(self) -> Path:
        # settings wins; the module constant is the fallback so a
        # direct construction in a test still works (ADR-0055).
        return self._model_dir / (get_settings().classifier_name or CHECKPOINT_NAME)

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return

        from modules.dendritic.checkpoint import load_checkpoint

        try:
            self._model, self._metadata = load_checkpoint(self.checkpoint_path)
        except (FileNotFoundError, ValueError) as exc:
            msg = (
                f"the dendritic checkpoint could not be loaded ({exc}). "
                f"Train one with experiments/m3_train_checkpoint.py, or set "
                f"QDT_ADAPTERS=fake, whose output is labelled SYNTHETIC."
            )
            raise AdapterUnavailableError(msg) from exc

        log.info(
            "dendritic checkpoint loaded",
            extra={
                "trained_on": self._metadata.get("trained_on"),
                "path": str(self.checkpoint_path),
            },
        )

    @property
    def trained_on(self) -> str:
        self._ensure_loaded()
        return str(self._metadata.get("trained_on", "unknown"))

    @property
    def model_version(self) -> str:
        self._ensure_loaded()
        return f"dnm-v1-{self.trained_on}"

    # -- features ------------------------------------------------------------

    @staticmethod
    def _load_grayscale(image_path: Path) -> np.ndarray:
        from PIL import Image

        with Image.open(image_path) as handle:
            return np.asarray(handle.convert("L"), dtype=np.float64) / 255.0

    def features_for(self, image_path: Path, mask_path: Path) -> dict[str, float]:
        """Extract features under *this checkpoint's* scaling.

        A rule threshold like `extent > 0.631` describes a scaled feature, so it
        only means anything under the range it was trained with. A checkpoint
        trained on recalibrated BUSI ranges and read with the phantom defaults
        would mis-scale every input -- `margin_definition`, for instance, has
        64.8% of real values outside the phantom range. When the checkpoint
        carries no calibration, the module defaults apply.
        """
        from modules.dendritic.features import FEATURE_SPECS, extract_features

        image = self._load_grayscale(image_path)
        mask = self._load_grayscale(mask_path) > 0.5

        calibration = self._metadata.get("calibration") or {}
        if not calibration:
            return extract_features(image, mask)

        raw = extract_features(image, mask, scaled=False)
        scaled: dict[str, float] = {}
        for spec in FEATURE_SPECS:
            entry = calibration.get(spec.name)
            if entry is None:
                scaled[spec.name] = spec.scale(raw[spec.name])
                continue
            low, high = float(entry["low"]), float(entry["high"])
            value = raw[spec.name]
            if not np.isfinite(value) or high <= low:
                scaled[spec.name] = 0.0
            else:
                scaled[spec.name] = float(np.clip((value - low) / (high - low), 0.0, 1.0))
        return scaled

    # -- ClassifierProtocol ---------------------------------------------------

    @staticmethod
    def _mask_is_empty(mask_path: Path) -> bool:
        """Whether a mask marks no lesion pixels at all."""
        from PIL import Image

        with Image.open(mask_path) as handle:
            return not bool((np.asarray(handle.convert("L")) > 127).any())

    def classify(self, image_path: Path, mask_path: Path | None) -> ClassificationResult:
        """Classify one scan. Requires a mask.

        Without a segmentation there is nothing to compute shape or margin
        features from, and guessing a mask would be inventing data.
        """
        self._ensure_loaded()

        if mask_path is None:
            msg = (
                "the dendritic classifier operates on radiomic features (ADR-0007) "
                "and so requires a lesion mask. No real segmenter is available yet "
                "(Milestone 3 remains open on this point)."
            )
            raise AdapterUnavailableError(msg)

        from modules.dendritic.features import features_to_vector

        started = time.perf_counter()

        # An empty mask is not a benign finding. The segmenter returns one when
        # it finds nothing above threshold (4 of 129 held-out lesions), and
        # every shape, margin and acoustic feature is then either zero or
        # undefined. Classifying that vector produced a confident
        # "not_suspicious" at 0.744 in end-to-end testing -- a silent failure
        # presented as a negative result, which is the worst possible behaviour
        # for this module. It refuses instead (ADR-0011).
        if self._mask_is_empty(mask_path):
            msg = (
                f"{mask_path.name} contains no lesion pixels. The classifier cannot "
                f"characterise a lesion that was not localised; an empty mask yields "
                f"all-zero features, which is not evidence of a benign finding. "
                f"Segment the scan again or supply a mask."
            )
            raise AdapterUnavailableError(msg)

        features = self.features_for(image_path, mask_path)
        vector = features_to_vector(features)[None, :]
        probability = float(self._model.predict_proba(vector)[0])  # type: ignore[union-attr]
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        return ClassificationResult(
            label="suspicious" if probability >= 0.5 else "not_suspicious",
            confidence=probability if probability >= 0.5 else 1.0 - probability,
            latency_ms=elapsed_ms,
            synthetic=False,
        )

    # -- RuleEngineProtocol ---------------------------------------------------

    def extract(self, features: dict[str, float]) -> list[DecisionRule]:
        """The network's decision rules, filtered to those this case satisfies.

        The rule set is a property of the trained model, not of the input, so it
        is extracted once and cached. What varies per case is which rules fire,
        and only those are returned — a reader wants the reason for *this*
        result, not the whole rulebook.
        """
        self._ensure_loaded()

        if self._rule_cache is None:
            self._rule_cache = self._extract_all()

        from modules.dendritic.features import FEATURE_NAMES

        missing = set(FEATURE_NAMES) - set(features)
        if missing:
            msg = f"missing features: {sorted(missing)}"
            raise ValueError(msg)

        firing = [rule for rule in self._rule_cache if rule_holds(rule.expression, features)]
        log.debug(
            "rules firing", extra={"n_firing": len(firing), "n_total": len(self._rule_cache)}
        )
        return firing or self._rule_cache[:1]

    def holds(self, expression: str, features: dict[str, float]) -> bool:
        """Whether this rule fires for these features. See RuleEngineProtocol."""
        return rule_holds(expression, features)

    def _extract_all(self) -> list[DecisionRule]:
        from modules.dendritic.features import FEATURE_NAMES
        from modules.dendritic.rules import extract_rules

        # No evaluation set is shipped with the checkpoint, so `support` comes
        # back as 0.0 — meaning "not measured here", not "never fires". The
        # measured support for this checkpoint is in the training report.
        rule_set = extract_rules(
            self._model,  # type: ignore[arg-type]
            FEATURE_NAMES,
            np.zeros((0, len(FEATURE_NAMES))),
            max_literals_per_branch=self._max_literals,
        )
        fidelity = float(self._metadata.get("metrics", {}).get("rule_fidelity", float("nan")))  # type: ignore[union-attr]
        return [
            DecisionRule(
                expression=branch.expression(),
                support=branch.support,
                fidelity=fidelity,
                rank=index,
            )
            for index, branch in enumerate(rule_set.branches)
            if not branch.is_tautology
        ]


def rule_holds(expression: str, features: dict[str, float]) -> bool:
    """Evaluate an extracted expression against one feature dictionary.

    The expressions are generated by `rules.BranchRule.expression`, so the
    grammar is fixed: `name op value` joined by ` AND `. Anything else is a
    programming error rather than untrusted input, and is reported as such.
    """
    for clause in expression.split(" AND "):
        parts = clause.strip().split()
        if len(parts) != 3:
            msg = f"unparseable rule clause {clause!r}"
            raise ValueError(msg)
        name, operator, raw = parts
        if name not in features:
            return False
        threshold = float(raw)
        value = features[name]
        if operator == ">" and not value > threshold:
            return False
        if operator == "<" and not value < threshold:
            return False
        if operator not in {">", "<"}:
            msg = f"unexpected operator {operator!r} in rule {expression!r}"
            raise ValueError(msg)
    return True
