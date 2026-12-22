"""Train the shipped dendritic checkpoint and save it for the API.

The checkpoint this writes is what `QDT_ADAPTERS=real` loads. It is trained on
**synthetic phantoms**, and the checkpoint records that fact so every response
derived from it can say so.

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\m3_train_checkpoint.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings
from modules.dendritic.checkpoint import save_checkpoint
from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.features import (
    FEATURE_NAMES,
    N_FEATURES,
    extract_features,
)
from modules.dendritic.metrics import bootstrap_interval, roc_auc
from modules.dendritic.rules import extract_rules, rule_fidelity
from modules.dendritic.synthetic import generate_dataset

CANDIDATE_SEEDS = (1, 2, 3, 4, 5)
"""The seed is chosen on the validation set under the final configuration.

An earlier version hard-coded seed 3, carried over from a sweep run with a
different k_soma. That seed turned out to score 0.544 accuracy / 0.431 AUC on
test under the final settings -- below chance. Selecting on stale results from
a different configuration is how a checkpoint ends up worse than its own
reported numbers.
"""


def main() -> None:
    settings = get_settings()
    destination = settings.resolved_model_dir / "dendritic_rules_v1.npz"

    print("Generating phantoms and extracting features...")
    phantoms = generate_dataset(900, seed=20261222)
    x = np.array(
        [[extract_features(p.image, p.mask)[n] for n in FEATURE_NAMES] for p in phantoms],
        dtype=np.float64,
    )
    y = np.array([p.label for p in phantoms], dtype=np.float64)
    x_train, y_train = x[:540], y[:540]
    x_val, y_val = x[540:720], y[540:720]
    x_test, y_test = x[720:], y[720:]

    print("Selecting the seed on the validation set...")
    best_seed, best_val = None, -1.0
    for seed in CANDIDATE_SEEDS:
        candidate = DendriticNeuron(DNMConfig(n_features=N_FEATURES, n_branches=8, seed=seed))
        candidate.fit(x_train, y_train)
        val_auc = float(roc_auc(y_val, candidate.predict_proba(x_val)))
        val_accuracy = float((candidate.predict(x_val) == y_val).mean())
        print(f"  seed {seed}: val acc {val_accuracy:.3f}  val auc {val_auc:.3f}")
        if val_auc > best_val:
            best_seed, best_val = seed, val_auc

    print(f"Training the selected model (seed {best_seed}, val auc {best_val:.3f})...")
    model = DendriticNeuron(DNMConfig(n_features=N_FEATURES, n_branches=8, seed=best_seed))
    model.fit(x_train, y_train, x_val=x_val, y_val=y_val)

    proba = model.predict_proba(x_test)
    accuracy = bootstrap_interval(y_test, proba, "accuracy")
    auc = float(roc_auc(y_test, proba))

    rules = extract_rules(model, FEATURE_NAMES, x_val, max_literals_per_branch=4)
    fidelity = rule_fidelity(rules, model, x_test)

    metrics = {
        "test_accuracy": accuracy.point,
        "test_accuracy_ci_low": accuracy.low,
        "test_accuracy_ci_high": accuracy.high,
        "test_roc_auc": auc,
        "test_base_rate": float(max(y_test.mean(), 1.0 - y_test.mean())),
        "rule_fidelity": fidelity,
        "seed": float(best_seed),
        "validation_roc_auc": best_val,
        "n_rules": float(len(rules.branches)),
        "n_literals": float(rules.n_literals),
    }

    print(f"  accuracy {accuracy}  auc {auc:.3f}  base rate {metrics['test_base_rate']:.3f}")
    print(
        f"  rules {len(rules.branches)}, literals {rules.n_literals}, fidelity {fidelity:.3f}"
    )

    path = save_checkpoint(
        model,
        destination,
        feature_names=FEATURE_NAMES,
        trained_on="synthetic-phantoms",
        metrics=metrics,
        notes=(
            "Trained on parametric phantoms from modules.dendritic.synthetic, NOT on "
            "clinical ultrasound. Rule expressions are DERIVED from data by a real "
            "model; they carry no clinical validity. Feature scaling ranges are "
            "calibrated to the phantom generator and need recalibrating for real data."
        ),
    )
    print(f"\nWrote {path} ({path.stat().st_size / 1024:.1f} KB)")
    for line in rules.as_text():
        print(f"  {line}")


if __name__ == "__main__":
    main()
