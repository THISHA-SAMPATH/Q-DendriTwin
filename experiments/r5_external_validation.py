"""R5 - What the segmenter scores on a dataset it has never seen.

Every segmentation figure this project reports comes from BUSI: one dataset,
one centre. The number a reader actually wants is how the model behaves on
somebody else's scanner, and until now the honest answer was "unknown".

R4 established that BUS-BRA (1,875 images, 1,064 patients, Brazil) shares no
image with BUSI. This evaluates the shipped model against all of it.

Nothing is trained, fine-tuned or selected here. The model is the exported
checkpoint the application serves, the threshold is the one chosen on BUSI's
validation split, and every BUS-BRA image is scored. That is what makes it a
held-out set: not one decision in this script was informed by it.

Matching the BUSI protocol exactly, because a comparison between two
differently-measured numbers is not a comparison:

* the same 128x128 bilinear resize and [0, 1] scaling as `m3_segment.py`;
* masks resized nearest and thresholded at 0.5, as in training;
* **threshold 0.6**, the value selected on BUSI validation, not 0.5;
* the same per-image `dice`, and the same `bootstrap_mean_interval` for the
  confidence interval, so the BUSI CI and this one are the same kind of
  object.

Inference runs through the ONNX model rather than torch. `m3_onnx.json`
records parity at 0 disagreeing mask pixels of 524,288, so this is the same
arithmetic, and it is additionally the artefact the application actually
serves -- the thing a reader would be told about.

A note on what the headline number can and cannot say. BUS-BRA is 32.4%
malignant against the 67.4% of the deduplicated BUSI condition, and its images
are roughly half BUSI's linear size. Dice is a per-image overlap and does not
depend on class balance, so it transfers; anything threshold-dependent and
prevalence-sensitive does not, and none is reported here.

Run (serving environment):

    D:/qdt/envs/qdt-serve/Scripts/python.exe experiments/r5_external_validation.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.metrics import bootstrap_mean_interval
from modules.dendritic.segmentation import INPUT_SIZE, dice, iou

BRA_DIR = Path("D:/qdt/datasets/busbra_raw/extracted/BUSBRA")
MODEL = Path("D:/qdt/models/unet_busi_v1.onnx")
OUT = Path(__file__).parent / "results" / "r5_external_validation.json"

#: Selected on BUSI's validation split (m3_segmentation.json). Carried over
#: unchanged. Re-tuning it on BUS-BRA would turn a held-out set into a
#: development set and make every number below meaningless.
THRESHOLD = 0.6

#: The BUSI test figures this is measured against, quoted from
#: results/m3_segmentation.json rather than retyped from a paper.
BUSI_BASELINE = {
    "dice_mean": 0.7182942977430408,
    "dice_median": 0.8194050991501416,
    "dice_ci": [0.6653477893685245, 0.7640133800328203],
    "n_lesion": 129,
    "empty_predictions_on_lesions": 4,
    "empty_prediction_rate": 4 / 129,
}


def busi_baseline_from(path: Path) -> dict:
    """Read the BUSI-internal figures this run is measured against.

    Quoted from a result file rather than retyped, for the same reason the v1
    constant above is: a baseline typed by hand is a baseline nobody can check.
    Accepts the arm-result shape written by m3_segment.py (ADR-0054), where the
    test block holds the means and the interval sits beside it.
    """
    body = json.loads(path.read_text(encoding="utf-8"))
    test = body["test"]
    n_lesion = int(test["n_lesion"])
    empty = int(test["empty_predictions_on_lesions"])
    return {
        "dice_mean": float(test["dice_mean"]),
        "dice_median": float(test["dice_median"]),
        "dice_ci": [float(x) for x in body["test_dice_ci"]],
        "n_lesion": n_lesion,
        "empty_predictions_on_lesions": empty,
        "empty_prediction_rate": empty / n_lesion,
        "source": str(path),
    }


def load_grey(path: Path) -> np.ndarray:
    with Image.open(path) as handle:
        return np.asarray(handle.convert("L"), dtype=np.float64) / 255.0


def resize(array: np.ndarray, *, nearest: bool = False) -> np.ndarray:
    mode = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
    pil = Image.fromarray((np.clip(array, 0, 1) * 255).astype(np.uint8))
    return np.asarray(pil.resize((INPUT_SIZE, INPUT_SIZE), mode), dtype=np.float32) / 255.0


def summarise(values: list[float], label: str) -> dict:
    array = np.asarray(values, dtype=np.float64)
    interval = bootstrap_mean_interval(array)
    return {
        "group": label,
        "n": int(array.size),
        "dice_mean": round(float(array.mean()), 4),
        "dice_median": round(float(np.median(array)), 4),
        "dice_ci": [round(interval.low, 4), round(interval.high, 4)],
    }


def histogram(dices: list[float], out: Path, width: int = 760, height: int = 300) -> None:
    """Draw the distribution, because the mean hides the shape of this result.

    The mean and the median are 0.14 apart. That gap is the finding: the model
    does not degrade gradually on unseen data, it either localises the lesion
    or misses it outright, and a single number cannot show two modes.
    """
    from PIL import ImageDraw

    bins = 25
    counts, _ = np.histogram(np.asarray(dices), bins=bins, range=(0.0, 1.0))
    peak = max(int(counts.max()), 1)
    pad_l, pad_b, pad_t = 48, 34, 16
    plot_w = width - pad_l - 16
    plot_h = height - pad_b - pad_t

    canvas = Image.new("RGB", (width, height), (18, 24, 26))
    draw = ImageDraw.Draw(canvas)
    for index, count in enumerate(counts):
        x0 = pad_l + int(index * plot_w / bins)
        x1 = pad_l + int((index + 1) * plot_w / bins) - 2
        bar = int(count * plot_h / peak)
        #: The first bin is outright failure, and it is the tallest thing on
        #: the chart. Colouring it apart stops it reading as "just the left end
        #: of a smooth distribution", which is exactly what it is not.
        fill = (196, 86, 86) if index == 0 else (43, 168, 196)
        draw.rectangle([x0, pad_t + plot_h - bar, x1, pad_t + plot_h], fill=fill)

    draw.line([pad_l, pad_t + plot_h, pad_l + plot_w, pad_t + plot_h], fill=(90, 110, 115))
    for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = pad_l + int(fraction * plot_w)
        draw.line([x, pad_t + plot_h, x, pad_t + plot_h + 4], fill=(90, 110, 115))
        draw.text((x - 8, pad_t + plot_h + 8), f"{fraction:.2f}", fill=(150, 175, 180))
    draw.text((pad_l, 2), "Per-image Dice on BUS-BRA (external)", fill=(190, 230, 235))
    draw.text((pad_l, pad_t + plot_h + 20), "Dice", fill=(150, 175, 180))
    draw.text((4, pad_t), f"n={peak}", fill=(150, 175, 180))
    canvas.save(out)


def main() -> None:
    # Defaults reproduce the committed v1 run exactly. The flags exist so the
    # same test can be run against a retrained model without overwriting that
    # result (ADR-0056); the threshold is deliberately NOT a flag, because
    # re-tuning it on BUS-BRA would turn a held-out set into a development set.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--busi-baseline-file",
        type=Path,
        default=None,
        help="arm result whose BUSI test figures this run is compared against",
    )
    args = parser.parse_args()
    model_path = args.model
    baseline = (
        busi_baseline_from(args.busi_baseline_file)
        if args.busi_baseline_file
        else BUSI_BASELINE
    )

    started = time.time()
    if not model_path.exists():
        raise SystemExit(
            f"model not found at {model_path}; export it with experiments/m3_onnx_export.py"
        )

    meta = {
        r["ID"]: r
        for r in csv.DictReader((BRA_DIR / "bus_data.csv").open(encoding="utf-8-sig"))
    }
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    dices: list[float] = []
    ious: list[float] = []
    empty_predictions = 0
    by_device: dict[str, list[float]] = defaultdict(list)
    by_pathology: dict[str, list[float]] = defaultdict(list)
    by_birads: dict[str, list[float]] = defaultdict(list)
    per_image: list[dict] = []

    images = sorted((BRA_DIR / "Images").glob("*.png"))
    for index, image_path in enumerate(images, 1):
        stem = image_path.stem
        mask_path = BRA_DIR / "Masks" / f"mask_{stem.removeprefix('bus_')}.png"
        if not mask_path.exists():
            raise SystemExit(f"mask missing for {stem}")

        x = resize(load_grey(image_path))
        target = resize(load_grey(mask_path), nearest=True) > 0.5

        logits = session.run(None, {input_name: x[None, None].astype(np.float32)})[0]
        probability = 1.0 / (1.0 + np.exp(-logits))
        prediction = probability[0, 0] > THRESHOLD

        d = dice(prediction, target)
        dices.append(d)
        ious.append(iou(prediction, target))
        if prediction.sum() == 0:
            empty_predictions += 1

        row = meta.get(stem)
        if row is not None:
            by_device[row["Device"]].append(d)
            by_pathology[row["Pathology"]].append(d)
            by_birads[f"BI-RADS {row['BIRADS']}"].append(d)
        per_image.append({"id": stem, "dice": round(d, 4)})

        if index % 250 == 0:
            print(f"  {index:5d}/{len(images)}  running mean Dice {np.mean(dices):.4f}")

    overall = summarise(dices, "all")
    iou_interval = bootstrap_mean_interval(np.asarray(ious))
    delta = overall["dice_mean"] - baseline["dice_mean"]

    result = {
        "experiment": "r5_external_validation",
        "provenance": "measured",
        "question": "How does the BUSI-trained segmenter score on BUS-BRA, unseen?",
        "model": model_path.name,
        "threshold": THRESHOLD,
        "threshold_note": (
            "Selected on BUSI validation and carried over unchanged. Not tuned "
            "on BUS-BRA, which would have made this a development set."
        ),
        "disjointness": "established in r4_dataset_overlap.json",
        "n_images": len(images),
        "overall": overall,
        "iou_mean": round(float(np.mean(ious)), 4),
        "iou_ci": [round(iou_interval.low, 4), round(iou_interval.high, 4)],
        "empty_predictions": empty_predictions,
        "empty_prediction_rate": round(empty_predictions / len(images), 4),
        #: The mechanism behind the headline drop. BUSI misses a lesion
        #: entirely on 3.1% of scans; this is the same model's rate on another
        #: centre's images. The failure is not gradual degradation.
        "empty_prediction_rate_busi": round(baseline["empty_prediction_rate"], 4),
        "busi_baseline": baseline,
        "delta_dice_vs_busi": round(delta, 4),
        "by_device": sorted(
            (summarise(v, k) for k, v in by_device.items()),
            key=lambda row: row["n"],
            reverse=True,
        ),
        "by_pathology": sorted(
            (summarise(v, k) for k, v in by_pathology.items()),
            key=lambda row: row["n"],
            reverse=True,
        ),
        "by_birads": sorted(
            (summarise(v, k) for k, v in by_birads.items()), key=lambda r: r["group"]
        ),
        "per_image": per_image,
        "wall_clock_s": round(time.time() - started, 1),
    }

    histogram(dices, args.out.with_name(args.out.stem + "_dice_distribution.png"))
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    printable = {k: v for k, v in result.items() if k != "per_image"}
    print(json.dumps(printable, indent=2))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
