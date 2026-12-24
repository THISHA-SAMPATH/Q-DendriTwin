"""Train and evaluate the compact U-Net on deduplicated BUSI.

Uses the split manifest written by m3_busi_dedup.py. It does not split for
itself: splitting twice is how a leak gets reintroduced.

Reports Dice and IoU on lesion cases, HD95 where it is defined, and the
false-positive area on normal scans separately -- averaging a perfect score from
every empty-mask normal into the headline Dice would inflate it by a third.

Run:
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_segment.py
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

import torch
import torch.nn.functional as F
from PIL import Image

from modules.dendritic.data import load_busi, load_image, load_mask
from modules.dendritic.metrics import bootstrap_mean_interval
from modules.dendritic.segmentation import (
    INPUT_SIZE,
    UNetConfig,
    build_unet,
    count_parameters,
    dice,
    false_positive_fraction,
    hausdorff_95,
    iou,
)

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
MODEL_DIR = Path(r"D:\qdt\models")
SEED = 20261222
EPOCHS = 60
BATCH = 8
LR = 1e-3

torch.manual_seed(SEED)
torch.set_num_threads(4)


def resize_image(array: np.ndarray, size: int, *, nearest: bool = False) -> np.ndarray:
    mode = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
    pil = Image.fromarray((np.clip(array, 0, 1) * 255).astype(np.uint8))
    return np.asarray(pil.resize((size, size), mode), dtype=np.float32) / 255.0


def build_cache(manifest: dict) -> dict[str, tuple[np.ndarray, np.ndarray, list[str]]]:
    records = {r.stem: r for r in load_busi(BUSI_ROOT)}
    out: dict[str, tuple[np.ndarray, np.ndarray, list[str]]] = {}
    for split in ("train", "validation", "test"):
        entries = [e for e in manifest["records"] if e["split"] == split]
        images = np.zeros((len(entries), INPUT_SIZE, INPUT_SIZE), dtype=np.float32)
        masks = np.zeros((len(entries), INPUT_SIZE, INPUT_SIZE), dtype=np.float32)
        classes: list[str] = []
        for i, entry in enumerate(entries):
            record = records[entry["stem"]]
            raw = load_image(record.image_path)
            images[i] = resize_image(raw, INPUT_SIZE)
            masks[i] = resize_image(
                load_mask(record, raw.shape).astype(np.float64), INPUT_SIZE, nearest=True
            )
            classes.append(entry["class"])
        out[split] = (images, masks, classes)
        print(f"  {split:11} {len(entries):4d} images cached")
    return out


def augment(images: torch.Tensor, masks: torch.Tensor, rng: np.random.Generator):
    if rng.random() < 0.5:
        images = torch.flip(images, dims=[3])
        masks = torch.flip(masks, dims=[3])
    gain = float(rng.uniform(0.9, 1.1))
    bias = float(rng.uniform(-0.05, 0.05))
    images = torch.clamp(images * gain + bias, 0.0, 1.0)
    return images, masks


def soft_dice_loss(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    probability = torch.sigmoid(logits)
    numerator = 2.0 * (probability * target).sum(dim=(1, 2, 3)) + 1.0
    denominator = probability.sum(dim=(1, 2, 3)) + target.sum(dim=(1, 2, 3)) + 1.0
    return (1.0 - numerator / denominator).mean()


@torch.no_grad()
def predict(model, images: np.ndarray, batch: int = 16) -> np.ndarray:
    model.eval()
    out = np.zeros_like(images)
    for start in range(0, len(images), batch):
        chunk = torch.from_numpy(images[start : start + batch]).unsqueeze(1)
        out[start : start + batch] = torch.sigmoid(model(chunk)).squeeze(1).numpy()
    return out


def evaluate(probabilities, masks, classes, threshold: float) -> dict:
    lesion = [i for i, c in enumerate(classes) if c in ("benign", "malignant")]
    normal = [i for i, c in enumerate(classes) if c == "normal"]

    dices, ious, hd95s = [], [], []
    for i in lesion:
        prediction = probabilities[i] > threshold
        target = masks[i] > 0.5
        dices.append(dice(prediction, target))
        ious.append(iou(prediction, target))
        hd95s.append(hausdorff_95(prediction, target))

    empty_predictions = sum(1 for i in lesion if (probabilities[i] > threshold).sum() == 0)
    finite = [h for h in hd95s if np.isfinite(h)]
    fp = [false_positive_fraction(probabilities[i] > threshold) for i in normal]
    clean = sum(1 for i in normal if (probabilities[i] > threshold).sum() == 0)

    return {
        "threshold": threshold,
        "n_lesion": len(lesion),
        "n_normal": len(normal),
        "dice_mean": float(np.mean(dices)) if dices else float("nan"),
        "dice_median": float(np.median(dices)) if dices else float("nan"),
        "iou_mean": float(np.mean(ious)) if ious else float("nan"),
        "hd95_median_px": float(np.median(finite)) if finite else float("nan"),
        "hd95_defined_on": f"{len(finite)}/{len(lesion)}",
        "empty_predictions_on_lesions": empty_predictions,
        "normal_false_positive_area_mean": float(np.mean(fp)) if fp else float("nan"),
        "normal_predicted_clean": f"{clean}/{len(normal)}",
        "_dices": dices,
        "_ious": ious,
    }


def main() -> None:
    results_dir = ROOT / "experiments" / "results"
    # Arguments, all defaulting to the original behaviour: this experiment is
    # cited and must keep reproducing byte for byte when run with no flags.
    # They exist so a second arm can be trained without touching the
    # checkpoint the application serves (ADR-0054).
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=results_dir / "m3_busi_splits.json")
    parser.add_argument("--checkpoint", type=Path, default=MODEL_DIR / "unet_busi_v1.pt")
    parser.add_argument("--out", type=Path, default=results_dir / "m3_segmentation.json")
    parser.add_argument("--experiment", default="m3_segment")
    parser.add_argument("--trained-on", default="busi-deduplicated-train-split")
    parser.add_argument(
        "--dataset-note", default="BUSI, deduplicated, grouped stratified split"
    )
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    print("caching images at", INPUT_SIZE)
    cache = build_cache(manifest)

    train_images, train_masks, _ = cache["train"]
    val_images, val_masks, val_classes = cache["validation"]
    test_images, test_masks, test_classes = cache["test"]

    model = build_unet(UNetConfig())
    print(f"\nU-Net parameters: {count_parameters(model):,}")
    optimiser = torch.optim.Adam(model.parameters(), lr=LR)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, T_max=EPOCHS)
    rng = np.random.default_rng(SEED)

    x_train = torch.from_numpy(train_images).unsqueeze(1)
    y_train = torch.from_numpy(train_masks).unsqueeze(1)

    best = {"dice": -1.0, "epoch": -1, "state": None}
    history = []
    started = time.perf_counter()

    for epoch in range(EPOCHS):
        model.train()
        order = rng.permutation(len(x_train))
        epoch_loss = 0.0
        batches = 0
        for start in range(0, len(order), BATCH):
            index = order[start : start + BATCH]
            images, masks = augment(x_train[index], y_train[index], rng)
            optimiser.zero_grad()
            logits = model(images)
            loss = F.binary_cross_entropy_with_logits(logits, masks) + soft_dice_loss(
                logits, masks
            )
            loss.backward()
            optimiser.step()
            epoch_loss += loss.detach().item()
            batches += 1
        scheduler.step()

        val_probabilities = predict(model, val_images)
        val_metrics = evaluate(val_probabilities, val_masks, val_classes, 0.5)
        history.append(
            {
                "epoch": epoch,
                "loss": epoch_loss / batches,
                "val_dice": val_metrics["dice_mean"],
            }
        )
        if val_metrics["dice_mean"] > best["dice"]:
            best = {
                "dice": val_metrics["dice_mean"],
                "epoch": epoch,
                "state": {k: v.clone() for k, v in model.state_dict().items()},
            }
        if epoch % 5 == 0 or epoch == EPOCHS - 1:
            print(
                f"  epoch {epoch:3d}  loss {epoch_loss / batches:.4f}  "
                f"val dice {val_metrics['dice_mean']:.4f}  "
                f"({time.perf_counter() - started:.0f}s)"
            )

    print(f"\nbest validation dice {best['dice']:.4f} at epoch {best['epoch']}")
    model.load_state_dict(best["state"])

    # Threshold chosen on validation, never on test.
    val_probabilities = predict(model, val_images)
    thresholds = [0.3, 0.4, 0.5, 0.6, 0.7]
    scored = [
        (t, evaluate(val_probabilities, val_masks, val_classes, t)["dice_mean"])
        for t in thresholds
    ]
    for t, d in scored:
        print(f"  threshold {t:.1f} -> val dice {d:.4f}")
    threshold = max(scored, key=lambda pair: pair[1])[0]
    print(f"  selected threshold {threshold}")

    print("\n=== TEST (evaluated once) ===")
    test_probabilities = predict(model, test_images)
    test_metrics = evaluate(test_probabilities, test_masks, test_classes, threshold)
    dice_ci = bootstrap_mean_interval(np.array(test_metrics["_dices"]), seed=SEED)
    iou_ci = bootstrap_mean_interval(np.array(test_metrics["_ious"]), seed=SEED)
    for key, value in test_metrics.items():
        if not key.startswith("_"):
            print(f"  {key:34} {value}")
    print(f"  dice 95% CI                        [{dice_ci.low:.3f}, {dice_ci.high:.3f}]")
    print(f"  iou  95% CI                        [{iou_ci.low:.3f}, {iou_ci.high:.3f}]")

    # Per-class Dice, because benign and malignant are not equally easy.
    for label_class in ("benign", "malignant"):
        indices = [i for i, c in enumerate(test_classes) if c == label_class]
        scores = [dice(test_probabilities[i] > threshold, test_masks[i] > 0.5) for i in indices]
        print(
            f"  dice on {label_class:10} ({len(indices):3d} cases)        {np.mean(scores):.4f}"
        )

    latency_input = torch.from_numpy(test_images[:1]).unsqueeze(1)
    model.eval()
    with torch.no_grad():
        for _ in range(3):
            model(latency_input)
        t0 = time.perf_counter()
        for _ in range(20):
            model(latency_input)
        latency_ms = (time.perf_counter() - t0) / 20 * 1000
    print(f"  single-scan forward                {latency_ms:.1f} ms")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": {"base_width": 8, "depth": 3, "input_size": INPUT_SIZE},
            "threshold": threshold,
            "trained_on": args.trained_on,
            "best_val_dice": best["dice"],
            "seed": SEED,
        },
        args.checkpoint,
    )
    print(f"\nsaved {args.checkpoint}")

    payload = {
        "experiment": args.experiment,
        "provenance": "measured",
        "dataset": args.dataset_note,
        "model": {"kind": "unet", "parameters": count_parameters(model), **{"base_width": 8}},
        "epochs": EPOCHS,
        "seed": SEED,
        "best_val_dice": best["dice"],
        "best_epoch": best["epoch"],
        "selected_threshold": threshold,
        "train_minutes": (time.perf_counter() - started) / 60,
        "test": {k: v for k, v in test_metrics.items() if not k.startswith("_")},
        "test_dice_ci": [dice_ci.low, dice_ci.high],
        "test_iou_ci": [iou_ci.low, iou_ci.high],
        "latency_ms_single_scan": latency_ms,
        "units_note": (
            "HD95 is in pixels at 128x128. BUSI ships no pixel spacing, so no "
            "conversion to millimetres is possible and no comparison with a "
            "published millimetre figure is meaningful."
        ),
        "history": history,
    }
    args.out.write_text(json.dumps(payload, indent=2))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
