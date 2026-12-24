"""Does training on the audit's clean subset improve transfer to another centre?

ADR-0055 put the clean-subset pipeline in front of the application on the
strength of two facts: cleaning the data is worth +0.0329 Dice with training-set
size held constant (ADR-0054), and the clean model's held-out figures are the
only ones not measured partly on copies of their own training images.

Neither fact says anything about transfer. This script answers the question
that was left open: run both checkpoints over the same 1,875 BUS-BRA images,
pair the result on the image, and report the difference.

The comparison is paired because both models see identical inputs: the same
scans, the same preprocessing, the same threshold (0.6, selected on BUSI and
carried over unchanged for both). A paired test is therefore the correct one
and is far more sensitive than comparing two independent intervals.

Nothing here is tuned on BUS-BRA. Both models were trained and thresholded
before this dataset was read.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.metrics import bootstrap_mean_interval

RESULTS = ROOT / "experiments" / "results"


def read_arm(path: Path) -> tuple[dict[str, float], dict]:
    """Per-image Dice keyed by image id, plus the run's own summary."""
    body = json.loads(path.read_text(encoding="utf-8"))
    per_image = {record["id"]: float(record["dice"]) for record in body["per_image"]}
    if len(per_image) != len(body["per_image"]):
        raise SystemExit(f"{path}: duplicate image ids; the pairing would be wrong")
    return per_image, body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1", type=Path, default=RESULTS / "r5_external_validation.json")
    parser.add_argument("--v2", type=Path, default=RESULTS / "e14_external_v2.json")
    parser.add_argument("--out", type=Path, default=RESULTS / "e14_external_v1_vs_v2.json")
    args = parser.parse_args()

    v1, v1_body = read_arm(args.v1)
    v2, v2_body = read_arm(args.v2)

    shared = sorted(set(v1) & set(v2))
    if not shared:
        raise SystemExit("the two runs share no image; nothing can be paired")
    if len(shared) != len(v1) or len(shared) != len(v2):
        raise SystemExit(
            f"the runs cover different images ({len(v1)} vs {len(v2)}, "
            f"{len(shared)} shared); the pairing would be partial"
        )

    a = np.array([v1[i] for i in shared], dtype=float)
    b = np.array([v2[i] for i in shared], dtype=float)
    diff = b - a  # v2 minus v1: positive means the clean model transfers better

    interval = bootstrap_mean_interval(diff.tolist())
    mean, low, high = interval.point, interval.low, interval.high
    p = 1.0 if np.allclose(diff, 0) else float(wilcoxon(diff, zero_method="zsplit").pvalue)

    better = int((diff > 0).sum())
    worse = int((diff < 0).sum())
    tied = int((diff == 0).sum())

    # Both models' own BUSI-internal figures, for the contrast that matters:
    # whether the ranking on held-out BUSI survives the move to another centre.
    internal = {
        "v1_busi_dice": round(float(v1_body["busi_baseline"]["dice_mean"]), 4),
        "v2_busi_dice": round(float(v2_body["busi_baseline"]["dice_mean"]), 4),
    }

    result = {
        "experiment": "e14_external_v1_vs_v2",
        "provenance": "measured",
        "question": (
            "does training on the audit's clean subset improve transfer to "
            "another centre, measured on the same external images?"
        ),
        "n_paired": len(shared),
        "v1": {
            "model": v1_body["model"],
            "external_dice_mean": round(float(a.mean()), 4),
            "empty_prediction_rate": v1_body["empty_prediction_rate"],
        },
        "v2": {
            "model": v2_body["model"],
            "external_dice_mean": round(float(b.mean()), 4),
            "empty_prediction_rate": v2_body["empty_prediction_rate"],
        },
        "v2_minus_v1": {
            "dice_mean_difference": round(mean, 4),
            "ci_low": round(low, 4),
            "ci_high": round(high, 4),
            "wilcoxon_p": round(p, 6),
            "images_better": better,
            "images_worse": worse,
            "images_tied": tied,
        },
        "internal_busi": internal,
        "threshold": v2_body["threshold"],
        "threshold_note": (
            "0.6 for both, selected on BUSI validation and carried over "
            "unchanged; not re-tuned on BUS-BRA for either model"
        ),
    }

    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"paired on {len(shared)} external images\n")
    print(f"  v1 external Dice   {a.mean():.4f}")
    print(f"  v2 external Dice   {b.mean():.4f}")
    print(f"  v2 - v1            {mean:+.4f} [{low:+.4f}, {high:+.4f}]  Wilcoxon p = {p:.6f}")
    print(f"  {better} better / {worse} worse / {tied} tied")
    print()
    print(
        f"  on held-out BUSI:  v1 {internal['v1_busi_dice']:.4f}  "
        f"v2 {internal['v2_busi_dice']:.4f}"
    )
    print(
        f"  empty on external: v1 {v1_body['empty_prediction_rate']:.4f}  "
        f"v2 {v2_body['empty_prediction_rate']:.4f}"
    )
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
