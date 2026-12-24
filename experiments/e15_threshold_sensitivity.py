"""How much of the segmentation boundary is the threshold, and is 0.60 right?

The served U-Net turns a probability surface into a mask with one comparison,
`probability > threshold`, and from that point the boundary looks exactly as
definite as a hand tracing. This measures what that comparison is actually
worth on BUSI:

1. **Saturation.** What share of pixels sit in the undecided band (0.1-0.9)?
   A surface that is almost entirely 0 or 1 has a stable boundary, and the
   threshold is not where its uncertainty lives.
2. **Area sensitivity.** How much does the mask grow as the threshold falls
   from 0.75 to 0.25? This is the figure the interface quotes to a reader.
3. **Whether the trained threshold is any good.** Dice against ground truth
   across the sweep, so the question is not "does the mask move" but "would a
   different threshold have segmented better". A flat curve means the choice
   barely matters; a peak well away from 0.60 would mean it was chosen badly.

Point 3 is the one that can embarrass the project, which is why it is here.

Runs on the serve environment: ONNX Runtime and Pillow, no torch.

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\e15_threshold_sensitivity.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import onnxruntime as ort
from PIL import Image

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
MODEL_DIR = Path(r"D:\qdt\models")
INPUT_SIZE = 128

#: The band a pixel has to be inside to be called undecided. Deliberately
#: generous: anything outside it is a pixel the model has effectively already
#: assigned, whatever the threshold.
UNDECIDED = (0.1, 0.9)
#: The pair the interface quotes. Kept here so the two cannot drift.
SENSITIVITY_PAIR = (0.25, 0.75)
#: The sweep for the Dice curve. Coarser than the interface's, because each
#: step costs a full pass over every scan.
SWEEP = [round(0.05 + 0.05 * i, 2) for i in range(19)]


def lesion_scans(root: Path) -> list[tuple[Path, Path]]:
    """Every lesion scan paired with its mask.

    Normal scans are excluded: they have no lesion to segment, so a Dice
    against an empty mask is either 1 or 0 and says nothing about where the
    boundary should sit.
    """
    pairs: list[tuple[Path, Path]] = []
    for kind in ("benign", "malignant"):
        for scan in sorted((root / kind).glob("*.png")):
            if "mask" in scan.name.lower():
                continue
            mask = scan.with_name(f"{scan.stem}_mask.png")
            if mask.is_file():
                pairs.append((scan, mask))
    return pairs


def probability_map(session: ort.InferenceSession, scan: Path) -> np.ndarray:
    """The sigmoid surface, exactly as the adapter computes it."""
    with Image.open(scan) as handle:
        grey = handle.convert("L").resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.BILINEAR)
        tensor = np.asarray(grey, dtype=np.float32)[None, None] / 255.0
    logits = session.run(["logits"], {"scan": tensor})[0][0, 0]
    return 1.0 / (1.0 + np.exp(-logits))


def truth_mask(mask_path: Path) -> np.ndarray:
    """Ground truth at model resolution.

    Downsampled with nearest-neighbour rather than the mask being upsampled to
    the scan: the comparison has to happen where the decision happens, or the
    Dice reported here would not be the Dice the threshold controls.
    """
    with Image.open(mask_path) as handle:
        small = handle.convert("L").resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.NEAREST)
    return np.asarray(small) > 127


def dice(predicted: np.ndarray, truth: np.ndarray) -> float:
    overlap = float(np.logical_and(predicted, truth).sum())
    total = float(predicted.sum() + truth.sum())
    #: Both empty is a perfect agreement, not a division by zero.
    return 1.0 if total == 0.0 else 2.0 * overlap / total


def quantiles(values: list[float]) -> dict[str, float]:
    array = np.asarray(values, dtype=np.float64)
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return {"n": 0}
    return {
        "n": int(finite.size),
        "n_not_finite": int(array.size - finite.size),
        "mean": float(finite.mean()),
        "median": float(np.median(finite)),
        "p05": float(np.quantile(finite, 0.05)),
        "p95": float(np.quantile(finite, 0.95)),
        "min": float(finite.min()),
        "max": float(finite.max()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=str(MODEL_DIR / "unet_busi_v1.onnx"))
    parser.add_argument("--busi", default=str(BUSI_ROOT))
    parser.add_argument("--limit", type=int, default=0, help="0 means every scan")
    parser.add_argument(
        "--out", default=str(ROOT / "experiments/results/e15_threshold_sensitivity.json")
    )
    args = parser.parse_args()

    model = Path(args.model)
    sidecar = model.with_suffix(".json")
    if not model.is_file():
        print(f"no model at {model}", file=sys.stderr)
        return 1

    trained_threshold = 0.5
    if sidecar.is_file():
        trained_threshold = float(json.loads(sidecar.read_text()).get("threshold", 0.5))

    pairs = lesion_scans(Path(args.busi))
    if args.limit:
        pairs = pairs[: args.limit]
    if not pairs:
        print(f"no lesion scans under {args.busi}", file=sys.stderr)
        return 1

    session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    started = time.perf_counter()

    undecided_share: list[float] = []
    sensitivity: list[float] = []
    dice_at: dict[float, list[float]] = {t: [] for t in SWEEP}
    dice_at_trained: list[float] = []
    best_per_scan: list[float] = []

    low_t, high_t = SENSITIVITY_PAIR
    for scan, mask_path in pairs:
        probability = probability_map(session, scan)
        truth = truth_mask(mask_path)

        band = np.logical_and(probability > UNDECIDED[0], probability < UNDECIDED[1])
        undecided_share.append(float(band.mean()))

        high_area = float((probability > high_t).mean())
        low_area = float((probability > low_t).mean())
        sensitivity.append(low_area / high_area if high_area > 0 else np.inf)

        scores = []
        for threshold in SWEEP:
            score = dice(probability > threshold, truth)
            dice_at[threshold].append(score)
            scores.append(score)
        best_per_scan.append(SWEEP[int(np.argmax(scores))])
        dice_at_trained.append(dice(probability > trained_threshold, truth))

    mean_dice = {str(t): float(np.mean(dice_at[t])) for t in SWEEP}
    best_threshold = max(mean_dice, key=lambda t: mean_dice[t])
    trained_mean = float(np.mean(dice_at_trained))
    best_mean = mean_dice[best_threshold]

    payload = {
        "description": (
            "How much of the segmentation boundary is the threshold rather than "
            "the model, measured on every BUSI lesion scan."
        ),
        "provenance": "MEASURED",
        "configuration": {
            "model": model.name,
            "trained_threshold": trained_threshold,
            "input_size": INPUT_SIZE,
            "n_scans": len(pairs),
            "undecided_band": list(UNDECIDED),
            "sensitivity_pair": list(SENSITIVITY_PAIR),
            "sweep": SWEEP,
            "note": (
                "Dice is computed at model resolution, where the threshold is "
                "applied, not at the scan's own resolution. Normal scans are "
                "excluded: they have no boundary for a threshold to move."
            ),
        },
        "saturation": {
            "undecided_pixel_share": quantiles(undecided_share),
            "note": (
                "Share of pixels with probability strictly between 0.1 and 0.9. "
                "A small number means the surface is saturated and the boundary "
                "is stable wherever the line is drawn."
            ),
        },
        "area_sensitivity": {
            "ratio_low_over_high": quantiles(sensitivity),
            "note": (
                "Area at threshold 0.25 divided by area at 0.75. This is the "
                "figure the diagnostics panel quotes to a reader."
            ),
        },
        "dice_by_threshold": mean_dice,
        "findings": {
            "mean_dice_at_trained_threshold": trained_mean,
            "best_mean_dice": best_mean,
            "best_threshold_on_this_set": float(best_threshold),
            "dice_lost_to_the_trained_threshold": best_mean - trained_mean,
            "scans_whose_own_best_threshold_is_the_trained_one": int(
                sum(1 for t in best_per_scan if abs(t - trained_threshold) < 1e-9)
            ),
            "dice_spread_across_the_whole_sweep": (
                max(mean_dice.values()) - min(mean_dice.values())
            ),
        },
        "runtime_seconds": time.perf_counter() - started,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    f = payload["findings"]
    undecided = payload["saturation"]["undecided_pixel_share"]["median"]
    ratio = payload["area_sensitivity"]["ratio_low_over_high"]["median"]
    print(f"{len(pairs)} lesion scans, trained threshold {trained_threshold}")
    print(f"  undecided pixels: median {undecided:.4f}")
    print(f"  area ratio .25/.75: median {ratio:.3f}")
    print(f"  mean Dice at trained: {f['mean_dice_at_trained_threshold']:.4f}")
    print(
        f"  best threshold here: {f['best_threshold_on_this_set']} -> {f['best_mean_dice']:.4f}"
    )
    print(f"  lost to the trained choice: {f['dice_lost_to_the_trained_threshold']:+.4f}")
    print(f"  Dice spread over the whole sweep: {f['dice_spread_across_the_whole_sweep']:.4f}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
