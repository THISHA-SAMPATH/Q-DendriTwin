"""Dendritic neuron vs parameter-matched baselines, on synthetic phantoms.

**Every number this produces is SYNTHETIC.** It measures whether the
implementation works on data whose ground truth is known by construction. It
says nothing about breast ultrasound, and nothing here is clinically validated.

Pre-registered questions, fixed before the run:

1. Does the dendritic model beat the majority-class base rate?
2. Does it match parameter-matched logistic regression and an MLP on the same
   eighteen features?
3. **Does its extracted rule set beat a depth-3 decision tree's rules?** This is
   the one that decides whether the dendritic machinery earns its place: the
   tree is also readable, and if it matches, the complexity bought nothing.
   Note that the label is a two-term DNF, which the dendritic model represents
   natively — the benchmark is biased in its favour and the result must be read
   with that in mind.
4. Are the extracted rules faithful to the network they came from?
5. What is the measured inference latency on this CPU?

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\m3_dendritic.py
"""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from modules.dendritic.baselines import MLP, DecisionTree, LogisticRegression
from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.features import (
    FEATURE_NAMES,
    N_FEATURES,
    extract_features,
)
from modules.dendritic.metrics import (
    balanced_accuracy,
    bootstrap_interval,
    sensitivity_specificity,
)
from modules.dendritic.rules import extract_rules, rule_fidelity
from modules.dendritic.synthetic import generate_dataset

N_SAMPLES = 900
DATA_SEED = 20261222
TRAIN_SEEDS = (1, 2, 3, 4, 5)
SPLIT = (0.6, 0.2, 0.2)


def build_matrix() -> tuple[np.ndarray, np.ndarray, float]:
    print(f"Generating {N_SAMPLES} synthetic phantoms (seed {DATA_SEED})...")
    started = time.perf_counter()
    phantoms = generate_dataset(N_SAMPLES, seed=DATA_SEED)
    generation = time.perf_counter() - started

    print("Extracting features...")
    started = time.perf_counter()
    x = np.array(
        [[extract_features(p.image, p.mask)[name] for name in FEATURE_NAMES] for p in phantoms],
        dtype=np.float64,
    )
    extraction = time.perf_counter() - started
    y = np.array([p.label for p in phantoms], dtype=np.float64)

    per_sample_ms = extraction / N_SAMPLES * 1000.0
    print(
        f"  generation {generation:.1f}s, extraction {extraction:.1f}s "
        f"({per_sample_ms:.1f} ms/sample)"
    )
    return x, y, per_sample_ms


def split(x: np.ndarray, y: np.ndarray) -> tuple[tuple[np.ndarray, np.ndarray], ...]:
    """A fixed index split.

    Synthetic phantoms are independent by construction, so there are no
    near-duplicates to leak across the boundary. Real data needs perceptual-hash
    deduplication before any split; BUSI in particular contains duplicates.
    """
    n = y.size
    n_train = int(n * SPLIT[0])
    n_val = int(n * SPLIT[1])
    return (
        (x[:n_train], y[:n_train]),
        (x[n_train : n_train + n_val], y[n_train : n_train + n_val]),
        (x[n_train + n_val :], y[n_train + n_val :]),
    )


def evaluate(name: str, y_true: np.ndarray, proba: np.ndarray) -> dict[str, object]:
    predicted = (proba >= 0.5).astype(np.float64)
    sensitivity, specificity = sensitivity_specificity(y_true, predicted)
    accuracy_ci = bootstrap_interval(y_true, proba, "accuracy")
    auc_ci = bootstrap_interval(y_true, proba, "roc_auc")
    return {
        "model": name,
        "accuracy": accuracy_ci.point,
        "accuracy_ci": [accuracy_ci.low, accuracy_ci.high],
        "balanced_accuracy": balanced_accuracy(y_true, predicted),
        "roc_auc": auc_ci.point,
        "roc_auc_ci": [auc_ci.low, auc_ci.high],
        "sensitivity": sensitivity,
        "specificity": specificity,
    }


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    x, y, feature_ms = build_matrix()
    (x_train, y_train), (x_val, y_val), (x_test, y_test) = split(x, y)
    base_rate = float(max(y_test.mean(), 1.0 - y_test.mean()))

    print(f"\nsplit: train {y_train.size}, val {y_val.size}, test {y_test.size}")
    print(f"test base rate (majority class) = {base_rate:.3f}")

    dnm_budget = 2 * 8 * N_FEATURES + 1
    hidden = MLP.hidden_for_budget(N_FEATURES, dnm_budget)
    print(f"parameter budget from the dendritic model: {dnm_budget}; MLP hidden width {hidden}")

    per_seed: dict[str, list[dict[str, object]]] = {
        "dendritic": [],
        "logistic": [],
        "mlp": [],
        "tree": [],
    }
    rule_records: list[dict[str, object]] = []
    latency: dict[str, float] = {}

    for seed in TRAIN_SEEDS:
        print(f"\n--- seed {seed} ---")

        model = DendriticNeuron(DNMConfig(n_features=N_FEATURES, n_branches=8, seed=seed))
        started = time.perf_counter()
        model.fit(x_train, y_train, x_val=x_val, y_val=y_val)
        train_seconds = time.perf_counter() - started
        result = evaluate("dendritic", y_test, model.predict_proba(x_test))
        result["train_seconds"] = train_seconds
        result["n_parameters"] = model.n_parameters
        per_seed["dendritic"].append(result)
        print(
            f"  dendritic  acc {result['accuracy']:.3f}  auc {result['roc_auc']:.3f}  "
            f"({train_seconds:.1f}s)"
        )

        rules = extract_rules(model, FEATURE_NAMES, x_val, max_literals_per_branch=4)
        fidelity = rule_fidelity(rules, model, x_test)
        rule_accuracy = float((rules.evaluate(x_test) == y_test).mean())
        rule_records.append(
            {
                "seed": seed,
                "n_branches_kept": len(rules.branches),
                "n_literals": rules.n_literals,
                "compression": rules.compression,
                "fidelity": fidelity,
                "rule_accuracy": rule_accuracy,
                "text": rules.as_text(),
            }
        )
        print(
            f"  rules      {len(rules.branches)} branches, {rules.n_literals} literals, "
            f"fidelity {fidelity:.3f}, acc {rule_accuracy:.3f}"
        )

        logistic = LogisticRegression(N_FEATURES, seed=seed).fit(x_train, y_train)
        result = evaluate("logistic", y_test, logistic.predict_proba(x_test))
        result["n_parameters"] = logistic.n_parameters
        per_seed["logistic"].append(result)
        print(f"  logistic   acc {result['accuracy']:.3f}  auc {result['roc_auc']:.3f}")

        mlp = MLP(N_FEATURES, hidden, seed=seed).fit(x_train, y_train)
        result = evaluate("mlp", y_test, mlp.predict_proba(x_test))
        result["n_parameters"] = mlp.n_parameters
        per_seed["mlp"].append(result)
        print(f"  mlp        acc {result['accuracy']:.3f}  auc {result['roc_auc']:.3f}")

        tree = DecisionTree(max_depth=3).fit(x_train, y_train, FEATURE_NAMES)
        result = evaluate("tree", y_test, tree.predict_proba(x_test))
        result["n_parameters"] = tree.n_parameters
        result["rules"] = tree.as_rules()
        per_seed["tree"].append(result)
        print(
            f"  tree(d=3)  acc {result['accuracy']:.3f}  auc {result['roc_auc']:.3f}  "
            f"({len(result['rules'])} rules)"
        )

        if seed == TRAIN_SEEDS[0]:
            one = x_test[:1]
            for _ in range(20):
                model.predict_proba(one)
            started = time.perf_counter()
            for _ in range(200):
                model.predict_proba(one)
            latency["dendritic_forward_ms"] = (time.perf_counter() - started) / 200 * 1000.0
            latency["feature_extraction_ms"] = feature_ms
            latency["total_per_scan_ms"] = latency["dendritic_forward_ms"] + feature_ms

    print("\n=== Summary across seeds (test set) ===")
    print(f"{'model':11} {'params':>7} {'accuracy':>18} {'roc auc':>18} {'bal acc':>8}")
    summary = {}
    for name, records in per_seed.items():
        accuracies = np.array([float(r["accuracy"]) for r in records])
        aucs = np.array([float(r["roc_auc"]) for r in records])
        balanced = np.array([float(r["balanced_accuracy"]) for r in records])
        params = int(records[0]["n_parameters"])  # type: ignore[arg-type]
        summary[name] = {
            "accuracy_mean": float(accuracies.mean()),
            "accuracy_sd": float(accuracies.std(ddof=1)),
            "roc_auc_mean": float(aucs.mean()),
            "roc_auc_sd": float(aucs.std(ddof=1)),
            "balanced_accuracy_mean": float(balanced.mean()),
            "n_parameters": params,
        }
        print(
            f"{name:11} {params:>7} "
            f"{accuracies.mean():>10.3f} +/-{accuracies.std(ddof=1):<5.3f} "
            f"{aucs.mean():>10.3f} +/-{aucs.std(ddof=1):<5.3f} "
            f"{balanced.mean():>8.3f}"
        )

    fidelities = np.array([float(r["fidelity"]) for r in rule_records])
    literals = np.array([float(r["n_literals"]) for r in rule_records])
    print(
        f"\nrule fidelity {fidelities.mean():.3f} +/- {fidelities.std(ddof=1):.3f}; "
        f"literals {literals.mean():.1f}"
    )
    print(
        f"latency: features {latency['feature_extraction_ms']:.1f} ms + "
        f"forward {latency['dendritic_forward_ms']:.3f} ms = "
        f"{latency['total_per_scan_ms']:.1f} ms per scan"
    )

    print("\nBest-seed dendritic rules:")
    # Selected by accuracy, not fidelity: a degenerate rule set that always
    # predicts the majority class is perfectly faithful to a network that does
    # the same, and tells a reader nothing.
    best = max(rule_records, key=lambda r: float(r["rule_accuracy"]))
    for line in best["text"]:  # type: ignore[union-attr]
        print(f"  {line}")
    print("\nDepth-3 tree rules (seed 1):")
    for line in per_seed["tree"][0]["rules"]:  # type: ignore[index]
        print(f"  {line}")

    payload = {
        "experiment": "m3_dendritic",
        "provenance": "synthetic",
        "warning": (
            "All data is synthetic phantoms. These numbers describe the implementation, "
            "not breast ultrasound. Nothing here is clinically validated."
        ),
        "data_seed": DATA_SEED,
        "train_seeds": list(TRAIN_SEEDS),
        "n_samples": N_SAMPLES,
        "n_features": N_FEATURES,
        "test_base_rate": base_rate,
        "platform": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "processor": platform.processor(),
        },
        "summary": summary,
        "per_seed": per_seed,
        "rules": rule_records,
        "latency_ms": latency,
    }
    path = out_dir / "m3_dendritic.json"
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
