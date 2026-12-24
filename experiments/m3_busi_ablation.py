"""Does the Milestone 3 finding survive on real data -- and is the real-data
score even measuring what it claims to?

The first BUSI run produced logistic regression at 0.961 accuracy / 0.974 AUC,
with `extent` alone at 0.940 AUC. That is far too good, and the reason is
**annotation leakage**: six of the eighteen features (the shape group) are
computed entirely from the lesion mask, and when the mask is the radiologist's
hand-drawn contour those features encode a human expert's judgement of the
lesion, made with the diagnosis known. "Classify malignancy from a
radiologist's outline" is a much easier problem than "classify malignancy from
an ultrasound image", and only the latter is what the platform claims to do.

This script measures the size of that leak by running the same four models
under three conditions:

  A  all 18 features,  radiologist masks  -- leaky upper bound
  B  12 features (no shape group), radiologist masks  -- leak reduced, not gone:
     the mask still says *where* to measure
  C  all 18 features,  U-Net predicted masks  -- the deployable pipeline

The gap between A and C is the leak. C is the number that may be reported as the
platform's performance; A is not.

Run (needs the U-Net checkpoint for condition C):
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_busi_ablation.py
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
from PIL import Image

from modules.dendritic.baselines import MLP, DecisionTree, LogisticRegression
from modules.dendritic.data import load_busi, load_image, load_mask
from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.features import FEATURE_NAMES, FEATURE_SPECS, extract_features
from modules.dendritic.metrics import accuracy, bootstrap_mean_interval, roc_auc
from modules.dendritic.rules import extract_rules, rule_fidelity
from modules.dendritic.segmentation import INPUT_SIZE, UNetConfig, build_unet

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
CHECKPOINT = Path(r"D:\qdt\models\unet_busi_v1.pt")
SEEDS = (0, 1, 2, 3, 4)
SEED = 20261222

SHAPE_FEATURES = [s.name for s in FEATURE_SPECS if s.group == "shape"]
NON_SHAPE = [n for n in FEATURE_NAMES if n not in SHAPE_FEATURES]


def load_segmenter(checkpoint: Path | None = None):
    """Load the U-Net. Defaults to the served checkpoint (ADR-0055)."""
    checkpoint = checkpoint or CHECKPOINT
    if not checkpoint.exists():
        return None, 0.5
    payload = torch.load(checkpoint, map_location="cpu", weights_only=False)
    model = build_unet(
        UNetConfig(base_width=payload["config"]["base_width"], depth=payload["config"]["depth"])
    )
    model.load_state_dict(payload["state_dict"])
    model.eval()
    return model, float(payload["threshold"])


def predict_mask(model, threshold: float, image: np.ndarray) -> np.ndarray:
    """Predict at 128x128, then resample the mask back to the native size, so
    features are measured on the same grid in every condition."""
    pil = Image.fromarray((np.clip(image, 0, 1) * 255).astype(np.uint8))
    small = (
        np.asarray(
            pil.resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.BILINEAR), dtype=np.float32
        )
        / 255.0
    )
    with torch.no_grad():
        probability = torch.sigmoid(model(torch.from_numpy(small)[None, None])).numpy()[0, 0]
    back = Image.fromarray((probability > threshold).astype(np.uint8) * 255)
    back = back.resize((image.shape[1], image.shape[0]), Image.Resampling.NEAREST)
    return np.asarray(back) > 127


def extract(manifest: dict, *, mask_source: str, segmenter=None, threshold=0.5):
    records = {r.stem: r for r in load_busi(BUSI_ROOT)}
    out = {}
    for split in ("train", "validation", "test"):
        entries = [
            e
            for e in manifest["records"]
            if e["split"] == split and e["class"] in ("benign", "malignant")
        ]
        rows = np.zeros((len(entries), len(FEATURE_NAMES)))
        labels = np.zeros(len(entries))
        empty = 0
        for i, entry in enumerate(entries):
            record = records[entry["stem"]]
            image = load_image(record.image_path)
            if mask_source == "oracle":
                mask = load_mask(record, image.shape)
            else:
                mask = predict_mask(segmenter, threshold, image)
                if mask.sum() == 0:
                    empty += 1
            raw = extract_features(image, mask, scaled=False)
            rows[i] = [raw[name] for name in FEATURE_NAMES]
            labels[i] = float(entry["class"] == "malignant")
        out[split] = (rows, labels, empty)
        note = f", {empty} empty predictions" if mask_source != "oracle" else ""
        print(f"    {split:11} {len(entries):4d} lesions{note}")
    return out


def calibrate(train_raw: np.ndarray) -> dict:
    calibration = {}
    for index, spec in enumerate(FEATURE_SPECS):
        column = train_raw[:, index]
        finite = column[np.isfinite(column)]
        if finite.size == 0:
            calibration[spec.name] = {"low": 0.0, "high": 1.0}
            continue
        calibration[spec.name] = {
            "low": float(np.percentile(finite, 1)),
            "high": float(np.percentile(finite, 99)),
        }
    return calibration


def scale(rows: np.ndarray, calibration: dict) -> np.ndarray:
    out = np.zeros_like(rows)
    for index, spec in enumerate(FEATURE_SPECS):
        low, high = calibration[spec.name]["low"], calibration[spec.name]["high"]
        span = high - low
        column = np.nan_to_num(rows[:, index], nan=low, posinf=high, neginf=low)
        out[:, index] = np.clip((column - low) / span, 0.0, 1.0) if span > 0 else 0.0
    return out


def run_condition(name: str, x_train, y_train, x_test, y_test, names: list[str]) -> dict:
    print(f"\n--- {name} ---")
    base_rate = float(max(y_test.mean(), 1 - y_test.mean()))
    single = sorted(
        (
            (max(a, 1 - a), n)
            for n, a in ((n, roc_auc(y_test, x_test[:, i])) for i, n in enumerate(names))
        ),
        reverse=True,
    )
    print(
        f"  base rate {base_rate:.3f}; strongest single feature "
        f"{single[0][1]} at AUC {single[0][0]:.3f}"
    )

    out: dict = {
        "base_rate": base_rate,
        "strongest_single_feature": {"feature": single[0][1], "auc": single[0][0]},
        "models": {},
    }

    def report(label: str, accs, aucs, params, extra=None):
        interval = bootstrap_mean_interval(np.array(accs), seed=SEED) if len(accs) > 2 else None
        ci = f" [{interval.low:.3f}, {interval.high:.3f}]" if interval else ""
        print(
            f"  {label:26} acc {np.mean(accs):.3f} +/- {np.std(accs):.3f}{ci}"
            f"  AUC {np.mean(aucs):.3f}  params {params}"
        )
        out["models"][label] = {
            "accuracy_mean": float(np.mean(accs)),
            "accuracy_sd": float(np.std(accs)),
            "auc_mean": float(np.mean(aucs)),
            "parameters": int(params),
            **(extra or {}),
        }

    accs, aucs = [], []
    for seed in SEEDS:
        model = LogisticRegression(x_train.shape[1], seed=seed)
        model.fit(x_train, y_train)
        scores = model.predict_proba(x_test)
        accs.append(accuracy(y_test, (scores > 0.5).astype(float)))
        aucs.append(roc_auc(y_test, scores))
    report("logistic regression", accs, aucs, model.n_parameters)

    accs, aucs, fidelities, literals = [], [], [], []
    params = 0
    for seed in SEEDS:
        model = DendriticNeuron(DNMConfig(n_features=x_train.shape[1], seed=20261222 + seed))
        model.fit(x_train, y_train)
        params = model.n_parameters
        scores = model.predict_proba(x_test)
        accs.append(accuracy(y_test, (scores > 0.5).astype(float)))
        aucs.append(roc_auc(y_test, scores))
        ruleset = extract_rules(model, names, x_test, max_literals_per_branch=4)
        fidelities.append(rule_fidelity(ruleset, model, x_test))
        literals.append(sum(len(b.literals) for b in ruleset.branches))
    report(
        "dendritic",
        accs,
        aucs,
        params,
        {
            "rule_fidelity_mean": float(np.mean(fidelities)),
            "rule_fidelity_sd": float(np.std(fidelities)),
            "literals_mean": float(np.mean(literals)),
        },
    )
    print(
        f"      rule fidelity {np.mean(fidelities):.3f} +/- {np.std(fidelities):.3f}, "
        f"{np.mean(literals):.1f} literals"
    )

    hidden = MLP.hidden_for_budget(x_train.shape[1], params)
    accs, aucs = [], []
    for seed in SEEDS:
        model = MLP(x_train.shape[1], hidden, seed=seed)
        model.fit(x_train, y_train)
        scores = model.predict_proba(x_test)
        accs.append(accuracy(y_test, (scores > 0.5).astype(float)))
        aucs.append(roc_auc(y_test, scores))
    report(f"MLP ({hidden} hidden)", accs, aucs, model.n_parameters)

    tree = DecisionTree(max_depth=3, min_samples_leaf=8)
    tree.fit(x_train, y_train, feature_names=names)
    scores = tree.predict_proba(x_test)
    report(
        "decision tree (depth 3)",
        [accuracy(y_test, (scores > 0.5).astype(float))],
        [roc_auc(y_test, scores)],
        tree.n_parameters,
    )
    out["tree_rules"] = tree.as_rules()[:6]
    for line in out["tree_rules"]:
        print(f"      {line}")
    return out


def main() -> None:
    results_dir = ROOT / "experiments" / "results"
    # Defaults reproduce the committed run exactly; the flags let the clean
    # arm be ablated without disturbing it (ADR-0055).
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=results_dir / "m3_busi_splits.json")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--out", type=Path, default=results_dir / "m3_busi_ablation.json")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    segmenter, threshold = load_segmenter(args.checkpoint)
    payload: dict = {
        "experiment": "m3_busi_ablation",
        "provenance": "measured",
        "dataset": "BUSI, deduplicated, grouped stratified split",
        "task": "malignant vs benign (normal scans excluded)",
        "seeds": list(SEEDS),
        "conditions": {},
    }

    print("=== condition A/B: radiologist masks ===")
    started = time.perf_counter()
    oracle = extract(manifest, mask_source="oracle")
    print(f"    extracted in {time.perf_counter() - started:.0f}s")
    calibration = calibrate(oracle["train"][0])
    xo_train = scale(oracle["train"][0], calibration)
    xo_test = scale(oracle["test"][0], calibration)
    y_train, y_test = oracle["train"][1], oracle["test"][1]

    payload["conditions"]["A_all18_oracle_masks"] = run_condition(
        "A: all 18 features, radiologist masks (LEAKY)",
        xo_train,
        y_train,
        xo_test,
        y_test,
        FEATURE_NAMES,
    )

    keep = [FEATURE_NAMES.index(n) for n in NON_SHAPE]
    payload["conditions"]["B_no_shape_oracle_masks"] = run_condition(
        f"B: {len(NON_SHAPE)} features, no shape group, radiologist masks",
        xo_train[:, keep],
        y_train,
        xo_test[:, keep],
        y_test,
        NON_SHAPE,
    )

    if segmenter is None:
        print("\n=== condition C skipped: no U-Net checkpoint yet ===")
        payload["conditions"]["C_all18_predicted_masks"] = None
    else:
        print(f"\n=== condition C: U-Net masks (threshold {threshold}) ===")
        started = time.perf_counter()
        predicted = extract(
            manifest, mask_source="predicted", segmenter=segmenter, threshold=threshold
        )
        print(f"    extracted in {time.perf_counter() - started:.0f}s")
        calibration_p = calibrate(predicted["train"][0])
        payload["conditions"]["C_all18_predicted_masks"] = run_condition(
            "C: all 18 features, U-Net predicted masks (DEPLOYABLE)",
            scale(predicted["train"][0], calibration_p),
            predicted["train"][1],
            scale(predicted["test"][0], calibration_p),
            predicted["test"][1],
            FEATURE_NAMES,
        )
        payload["conditions"]["C_all18_predicted_masks"]["empty_predictions"] = {
            "train": predicted["train"][2],
            "test": predicted["test"][2],
        }
        payload["calibration_predicted"] = calibration_p

    payload["calibration_oracle"] = calibration
    payload["shape_features_excluded_in_B"] = SHAPE_FEATURES
    args.out.write_text(json.dumps(payload, indent=2))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
