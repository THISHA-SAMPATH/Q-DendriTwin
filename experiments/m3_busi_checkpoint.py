"""Train and ship the dendritic checkpoint the API actually serves.

The earlier checkpoint was trained on synthetic phantoms. Now that the segmenter
exists, serving a phantom-trained classifier behind a BUSI-trained segmenter
would be incoherent: the classifier would see feature distributions it was never
fitted to.

This trains on **condition C** -- real BUSI images, U-Net predicted masks -- which
is the only condition that matches what the deployed pipeline feeds it
(ADR-0017). The seed is chosen on the validation split; the test split is
touched once, at the end.

The checkpoint carries its own feature calibration, because its rule thresholds
are statements about scaled features and mean nothing without the ranges.

Run:
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_busi_checkpoint.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.checkpoint import save_checkpoint
from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.features import FEATURE_NAMES
from modules.dendritic.metrics import accuracy, bootstrap_interval, roc_auc
from modules.dendritic.rules import extract_rules, rule_fidelity

MODEL_DIR = Path(r"D:\qdt\models")
CANDIDATE_SEEDS = (0, 1, 2, 3, 4, 5, 6, 7)


def main() -> None:
    results_dir = ROOT / "experiments" / "results"
    # Defaults reproduce the committed run; the flags let a classifier be
    # trained behind a different segmenter without overwriting the served
    # one (ADR-0055). The classifier is calibrated on *that segmenter's*
    # predicted masks, so these three must move together.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=results_dir / "m3_busi_splits.json")
    parser.add_argument("--ablation", type=Path, default=results_dir / "m3_busi_ablation.json")
    parser.add_argument("--segmenter", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=MODEL_DIR / "dendritic_rules_v1.npz")
    parser.add_argument("--result", type=Path, default=None)
    args = parser.parse_args()
    ablation = json.loads(args.ablation.read_text(encoding="utf-8"))
    calibration = ablation["calibration_predicted"]

    # Re-extract under condition C. Imported here so the module import cost is
    # paid once, and so this script states plainly which condition it uses.
    from m3_busi_ablation import extract, load_segmenter, scale

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    segmenter, threshold = load_segmenter(args.segmenter)
    if segmenter is None:
        msg = "no U-Net checkpoint; run experiments/m3_segment.py first"
        raise SystemExit(msg)

    print(f"extracting condition-C features (U-Net masks, threshold {threshold})")
    started = time.perf_counter()
    data = extract(manifest, mask_source="predicted", segmenter=segmenter, threshold=threshold)
    print(f"  done in {time.perf_counter() - started:.0f}s")

    x_train = scale(data["train"][0], calibration)
    x_val = scale(data["validation"][0], calibration)
    x_test = scale(data["test"][0], calibration)
    y_train, y_val, y_test = data["train"][1], data["validation"][1], data["test"][1]

    print("\nseed selection on the validation split:")
    best = {"seed": None, "val_auc": -1.0, "model": None}
    for seed in CANDIDATE_SEEDS:
        model = DendriticNeuron(DNMConfig(n_features=len(FEATURE_NAMES), seed=20261222 + seed))
        model.fit(x_train, y_train)
        val_auc = roc_auc(y_val, model.predict_proba(x_val))
        val_acc = accuracy(y_val, model.predict(x_val))
        marker = ""
        if val_auc > best["val_auc"]:
            best = {"seed": seed, "val_auc": val_auc, "model": model}
            marker = "  <- best so far"
        print(f"  seed {seed}  val AUC {val_auc:.3f}  val acc {val_acc:.3f}{marker}")

    model = best["model"]
    seed = best["seed"]
    print(f"\nselected seed {seed} (validation AUC {best['val_auc']:.3f})")

    print("\n=== TEST (evaluated once, with the seed already fixed) ===")
    scores = model.predict_proba(x_test)
    predictions = (scores > 0.5).astype(float)
    test_acc = accuracy(y_test, predictions)
    test_auc = roc_auc(y_test, scores)
    interval = bootstrap_interval(y_test, scores, "accuracy")
    base_rate = float(max(y_test.mean(), 1 - y_test.mean()))

    # The literal cap trades faithfulness for readability. Measure both, so the
    # trade is visible instead of assumed.
    capped = extract_rules(model, FEATURE_NAMES, x_test, max_literals_per_branch=4)
    uncapped = extract_rules(model, FEATURE_NAMES, x_test)
    fidelity = rule_fidelity(capped, model, x_test)
    fidelity_uncapped = rule_fidelity(uncapped, model, x_test)
    ruleset = capped

    print(f"  base rate        {base_rate:.3f}")
    print(f"  accuracy         {test_acc:.3f}  [{interval.low:.3f}, {interval.high:.3f}]")
    print(f"  ROC AUC          {test_auc:.3f}")
    print(f"  rule fidelity    {fidelity:.3f}  (4-literal cap)")
    print(
        f"  rule fidelity    {fidelity_uncapped:.3f}  (uncapped, "
        f"{sum(len(b.literals) for b in uncapped.branches)} literals)"
    )
    print(f"  rules            {len(ruleset.branches)}")
    for branch in ruleset.branches:
        print(f"      {branch.expression()}")

    metrics = {
        "test_accuracy": test_acc,
        "test_accuracy_ci_low": interval.low,
        "test_accuracy_ci_high": interval.high,
        "test_roc_auc": test_auc,
        "test_base_rate": base_rate,
        "validation_roc_auc": best["val_auc"],
        "rule_fidelity_capped_4": fidelity,
        "rule_fidelity_uncapped": fidelity_uncapped,
        "n_train": len(y_train),
        "n_test": len(y_test),
        "seed": seed,
    }
    path = save_checkpoint(
        model,
        args.out,
        feature_names=FEATURE_NAMES,
        trained_on="busi-predicted-masks",
        metrics=metrics,
        calibration=calibration,
        notes=(
            "Condition C of ADR-0017: real BUSI images with U-Net predicted masks, "
            "which is what the deployed pipeline supplies. Trained on the "
            "deduplicated training split only (ADR-0016). Not clinically validated: "
            "one public dataset, one centre, and 8 of its duplicate groups carry "
            "inconsistent labels."
        ),
    )
    print(f"\nsaved {path} ({path.stat().st_size / 1024:.1f} KB)")

    out = args.result or results_dir / "m3_busi_checkpoint.json"
    out.write_text(
        json.dumps(
            {
                "experiment": "m3_busi_checkpoint",
                "provenance": "measured",
                "condition": "C -- U-Net predicted masks",
                "trained_on": "busi-predicted-masks",
                "candidate_seeds": list(CANDIDATE_SEEDS),
                "metrics": metrics,
                "rules_capped_4": [b.expression() for b in ruleset.branches],
                "rules_uncapped": [b.expression() for b in uncapped.branches],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
