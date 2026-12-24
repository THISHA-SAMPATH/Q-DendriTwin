"""Score every segmentation arm on one clean test set, paired image by image.

ADR-0053 found that this project's reported figures were measured over data
containing 70 axilla frames and 155 duplicates, with three duplicate groups
straddling its own train/test boundary. The obvious response is to retrain on
the clean subset and see whether the model improves. The obvious response is
also a trap, because the clean subset is the *smaller* subset: a model trained
on 318 images instead of 469 can be worse for a reason that has nothing to do
with cleanliness.

So three models are scored here, all on the same 105 clean, group-disjoint test
images:

- **served** -- the checkpoint the application serves, trained on the full
  unfiltered training split. Scoring it here answers a different question from
  the other two: how much of its published Dice came from a test set that
  contained duplicates of its own training images.
- **clean** -- trained on the audit's surviving images.
- **control** -- trained on the same *number* of images drawn from the
  unfiltered collection.

`clean` against `control` is the comparison that isolates data quality from
data quantity. `served` is context, not a control: it saw more images than
either, and some of this test set's near-duplicates.

Differences are reported paired per image, with a bootstrap interval and an
exact Wilcoxon signed-rank test, because a difference of means between two
models scored on the same images is not an independent-samples question.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments"))

import torch
from m3_segment import build_cache, evaluate, predict
from scipy.stats import wilcoxon

from modules.dendritic.metrics import bootstrap_mean_interval
from modules.dendritic.segmentation import UNetConfig, build_unet

SEED = 20261222


def load(checkpoint: Path):
    blob = torch.load(checkpoint, map_location="cpu", weights_only=False)
    config = blob.get("config", {})
    model = build_unet(
        UNetConfig(base_width=config.get("base_width", 8), depth=config.get("depth", 3))
    )
    model.load_state_dict(blob["state_dict"])
    model.eval()
    return model, float(blob["threshold"]), blob.get("trained_on", "?")


def paired(a: list[float], b: list[float], rng) -> dict:
    """b - a, paired on image."""
    diff = np.asarray(b) - np.asarray(a)
    boot = [float(np.mean(rng.choice(diff, size=len(diff), replace=True))) for _ in range(5000)]
    low, high = np.percentile(boot, [2.5, 97.5])
    # Exact where it can be; zsplit keeps ties from silently dropping pairs.
    # wilcoxon raises when every difference is zero, which is a real outcome
    # here (two arms can agree exactly on a small test set), not an error.
    p = 1.0 if np.allclose(diff, 0) else float(wilcoxon(diff, zero_method="zsplit").pvalue)
    return {
        "mean_difference": float(np.mean(diff)),
        "ci95": [float(low), float(high)],
        "wilcoxon_p": p,
        "n_pairs": len(diff),
        "better": int((diff > 0).sum()),
        "worse": int((diff < 0).sum()),
        "tied": int((diff == 0).sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("experiments/results/e11_clean_split.json"),
        help="supplies the shared test images",
    )
    parser.add_argument(
        "--arm",
        action="append",
        default=[],
        metavar="LABEL=CHECKPOINT=TRAIN_MANIFEST",
        help=(
            "a checkpoint to score, with the split manifest it was trained "
            "on so its training images can be checked against this test set; "
            "repeatable"
        ),
    )
    parser.add_argument(
        "--out", type=Path, default=Path("experiments/results/e12_clean_vs_dirty.json")
    )
    args = parser.parse_args()
    if not args.arm:
        raise SystemExit("give at least one --arm LABEL=PATH")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    cache = build_cache(manifest)
    images, masks, classes = cache["test"]
    print(f"shared test set: {len(images)} images")

    rng = np.random.default_rng(SEED)
    arms: dict[str, dict] = {}
    per_image: dict[str, list[float]] = {}
    test_stems = {record["stem"] for record in manifest["records"] if record["split"] == "test"}
    for spec in args.arm:
        label, path, train_manifest = [*spec.split("=", 2), "", ""][:3]

        # The check this experiment exists to not get wrong. An arm whose
        # training set intersects the shared test set is scoring itself on
        # images it has seen, and its number is memorisation, not skill. The
        # served checkpoint fails this by 64 of 105: its training split was
        # drawn before this test set existed, so nothing ever stopped them
        # overlapping. Caught by running it, not by remembering to look.
        seen = 0
        if train_manifest:
            trained_stems = {
                record["stem"]
                for record in json.loads(Path(train_manifest).read_text(encoding="utf-8"))[
                    "records"
                ]
                if record["split"] == "train"
            }
            seen = len(trained_stems & test_stems)
        model, threshold, trained_on = load(Path(path))
        probabilities = predict(model, images)
        metrics = evaluate(probabilities, masks, classes, threshold)
        dices = metrics.pop("_dices")
        metrics.pop("_ious")
        interval = bootstrap_mean_interval(dices, seed=SEED)
        arms[label] = {
            "checkpoint": path,
            "trained_on": trained_on,
            "train_manifest": train_manifest or None,
            "test_images_seen_in_training": seen if train_manifest else None,
            "held_out": (seen == 0) if train_manifest else None,
            "threshold": threshold,
            **metrics,
            "dice_ci": [interval.low, interval.high],
        }
        per_image[label] = dices
        print(
            f"  {label:9s} dice {metrics['dice_mean']:.4f} "
            f"[{interval.low:.4f}, {interval.high:.4f}]  "
            f"empty on {metrics['empty_predictions_on_lesions']} lesions"
            + (f"  CONTAMINATED: trained on {seen}/{len(test_stems)} of these" if seen else "")
        )

    comparisons = {}
    held_out = [a for a in per_image if arms[a]["held_out"] is True]
    if "control" in held_out and "clean" in held_out:
        comparisons["clean_minus_control"] = paired(
            per_image["control"], per_image["clean"], rng
        )
    # An arm that saw this test set is reported, because what it scores is
    # worth knowing, but comparing against it compares against memorisation.
    refused = {
        label: (
            f"trained on {arms[label]['test_images_seen_in_training']} of the "
            f"{len(test_stems)} test images; its score is memorisation and no "
            "comparison against it is meaningful"
        )
        for label in per_image
        if arms[label]["held_out"] is False
    }

    result = {
        "experiment": "e12_clean_vs_dirty",
        "provenance": "measured",
        "question": (
            "Does training on the audit's clean subset produce a better "
            "segmenter than training on the same number of unfiltered images?"
        ),
        "design": {
            "shared_test_images": len(images),
            "test_set": str(args.manifest),
            "pairing": "per image, same test set for every arm",
            "confound_controlled": (
                "training-set size: clean and control are identical in count, "
                "so a difference between them is about which images, not how "
                "many"
            ),
            "served_is_not_a_control": (
                "the served checkpoint trained on more images and on some "
                "near-duplicates of this test set; it is reported for context"
            ),
        },
        "arms": arms,
        "comparisons": comparisons,
        "refused_comparisons": refused,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    for name, body in comparisons.items():
        print(
            f"\n{name}: {body['mean_difference']:+.4f} "
            f"[{body['ci95'][0]:+.4f}, {body['ci95'][1]:+.4f}] "
            f"p={body['wilcoxon_p']:.4f}  "
            f"({body['better']} better / {body['worse']} worse)"
        )
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
