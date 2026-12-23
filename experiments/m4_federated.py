"""Federated averaging over non-IID BUSI shards, with QKD gating.

Four questions, each with a measurement:

1. **What does federation cost?** Centralised training on the pooled data is the
   ceiling. FedAvg over three hospitals that never share data is the thing we
   actually ship. The gap is the price of privacy.

2. **Does FedAvg work on a dendritic neuron at all?** Its branches are
   exchangeable, so coordinate-wise averaging may mix unrelated conjunctions.
   Logistic regression, which has no such symmetry, is the control. If the
   dendritic model degrades where logistic does not, the cause is the
   permutation symmetry and not the federation.

3. **Does branch alignment fix it?** Match client branches to the global model's
   by weight direction before averaging.

4. **What does the security gate cost?** One hospital under a PNS attack is
   excluded every round. The accuracy lost is the availability price of
   aborting, which the blueprint's benchmark does not mention.

Features come from condition C of Milestone 3 -- all 18 features on U-Net
predicted masks -- because that is the deployable pipeline. Condition A's
radiologist masks leak the annotation and inflate every number by ~16 points.

Run:  python experiments/m4_federated.py
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.adapters.segmenter import UNetSegmenter
from modules.dendritic.data import (
    group_near_duplicates,
    grouped_stratified_split,
    load_busi,
    load_image,
    perceptual_hash,
)
from modules.dendritic.features import FEATURE_NAMES, FEATURE_SPECS, extract_features
from modules.dendritic.metrics import bootstrap_interval, roc_auc
from modules.federated.adapters import FederatedDendritic, FederatedLogistic
from modules.federated.orchestrator import (
    FederatedConfig,
    constant_eavesdropper,
    run_federated,
)
from modules.federated.partition import dirichlet_partition, iid_partition
from modules.qkd.eve import PhotonNumberSplitting

RESULTS = REPO_ROOT / "experiments" / "results"
CACHE = REPO_ROOT / "experiments" / "cache"
DATA_ROOT = Path("D:/qdt/datasets/busi_raw")
MODEL_DIR = Path("D:/qdt/models")
SEED = 20261222
ROUNDS = 15
LOCAL_EPOCHS = 60
#: Centralised training must see the same number of gradient steps as a
#: federated client does in total, or the comparison measures training budget
#: rather than federation. A first run without this made FedAvg appear to BEAT
#: centralised training, which was purely the 15x budget difference.
CENTRAL_EPOCHS = ROUNDS * LOCAL_EPOCHS
N_SEEDS = 5
PULSES = 4_000_000


def build_features() -> dict[str, np.ndarray]:
    """Extract condition-C features, caching to disk.

    U-Net inference over every lesion scan takes a few minutes, and this
    experiment is run repeatedly while tuning the federated settings, so the
    result is cached. The cache is keyed only by this function's own
    assumptions; delete it if the segmenter or the feature set changes.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE / "busi_features_condition_c.npz"
    if cache_path.exists():
        print(f"loading cached features from {cache_path.name}")
        blob = np.load(cache_path, allow_pickle=True)
        return {key: blob[key] for key in blob.files}

    print("extracting features (U-Net masks). This takes a few minutes.")
    records = load_busi(DATA_ROOT)
    lesions = [record for record in records if record.is_lesion]
    print(f"  {len(lesions)} lesion scans")

    segmenter = UNetSegmenter(MODEL_DIR)
    out_dir = CACHE / "masks"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows, labels, hashes, stems = [], [], [], []
    for index, record in enumerate(lesions):
        if index % 100 == 0:
            print(f"  {index}/{len(lesions)}")
        image = load_image(record.image_path)
        result = segmenter.segment(record.image_path, out_dir=out_dir)
        mask = load_image(Path(result.mask_path)) > 0.5
        if not mask.any():
            # No lesion found: the classifier has nothing to measure, and
            # Milestone 3 established that inventing a feature vector here
            # produces a confident benign call on a malignant scan.
            continue
        raw = extract_features(image, mask, scaled=False)
        rows.append([spec.scale(raw[spec.name]) for spec in FEATURE_SPECS])
        labels.append(record.label_class)
        hashes.append(perceptual_hash(image))
        stems.append(record.stem)

    payload = {
        "x": np.asarray(rows, dtype=np.float64),
        # Two label forms are kept: the class string, which the group-aware
        # splitter stratifies on, and the binary target the models fit.
        "label_class": np.asarray(labels),
        "y": np.asarray([1.0 if name == "malignant" else 0.0 for name in labels]),
        "hashes": np.asarray(hashes, dtype=np.uint64),
        "stems": np.asarray(stems),
    }
    np.savez_compressed(cache_path, **payload)
    print(f"  cached {payload['x'].shape[0]} feature vectors to {cache_path.name}")
    return payload


def split_data(payload: dict[str, np.ndarray]):
    """Group-aware split, so near-duplicate scans cannot straddle it.

    Milestone 3 measured that a naive split leaks 30% of the test set through
    near-duplicates, so the grouping is not optional. The validation share is
    folded back into training here: this experiment selects no hyperparameters
    on a held-out split -- every condition uses the same fixed settings -- so a
    third split would only shrink the training data for nothing.
    """
    labels = payload["label_class"].tolist()
    groups, report = group_near_duplicates(payload["hashes"].tolist(), labels, threshold=6)
    train, val, test = grouped_stratified_split(
        groups, labels, fractions=(0.7, 0.1, 0.2), seed=SEED
    )
    train_index = np.asarray(sorted(train) + sorted(val), dtype=int)
    return train_index, np.asarray(sorted(test), dtype=int), report


def evaluator(x_test: np.ndarray, y_test: np.ndarray):
    def evaluate(model) -> float:
        return roc_auc(y_test, model.predict_proba(x_test))

    return evaluate


def centralised(factory, x_train, y_train, evaluate, seeds: int):
    """Pooled-data ceiling, at a matched gradient budget.

    Returns the scores and the first seed's model, so a bootstrap interval can
    be taken over the test set for a concrete predictor.
    """
    scores, first = [], None
    for seed in range(seeds):
        model = factory(seed, epochs=CENTRAL_EPOCHS)
        model.fit_local(x_train, y_train)
        scores.append(evaluate(model))
        if first is None:
            first = model
    return scores, first


def branch_divergence(partition, x_train, y_train, seed: int) -> dict:
    """Do independently trained clients discover branches in different slots?

    This is the premise behind `align_branches`. FedAvg as implemented
    re-synchronises every client to the global model at the start of each round,
    so clients may never diverge enough for the permutation to matter. That is a
    measurable question, and this answers it rather than assuming either way.

    Returns the mean cosine similarity between client branch matrices in their
    given order, and under the best available matching. If the two are equal,
    there is no permutation to correct.
    """
    from modules.federated.fedavg import align_branches

    trained = []
    for shard in partition.shards:
        model = FederatedDendritic(x_train.shape[1], epochs=LOCAL_EPOCHS, seed=seed)
        model.fit_local(x_train[shard.indices], y_train[shard.indices])
        trained.append(model.get_parameters())

    def mean_diagonal_similarity(a, b) -> float:
        def unit(matrix):
            norms = np.linalg.norm(matrix, axis=1, keepdims=True)
            return matrix / np.where(norms > 0, norms, 1.0)

        return float(np.mean(np.sum(unit(a["w"]) * unit(b["w"]), axis=1)))

    as_given, as_matched = [], []
    for i in range(len(trained)):
        for j in range(i + 1, len(trained)):
            as_given.append(mean_diagonal_similarity(trained[i], trained[j]))
            aligned = align_branches(trained[i], trained[j])
            as_matched.append(mean_diagonal_similarity(aligned, trained[j]))

    return {
        "mean_similarity_as_given": statistics.fmean(as_given),
        "mean_similarity_best_matched": statistics.fmean(as_matched),
        "alignment_changes_anything": not np.isclose(
            statistics.fmean(as_given), statistics.fmean(as_matched), atol=1e-9
        ),
    }


def federated(
    factory, partition, x_train, y_train, evaluate, *, align: bool, attacked=(), seeds: int
):
    finals, bests, runs, models = [], [], [], []
    for seed in range(seeds):
        # Bound explicitly: a bare closure over `seed` would be a late-binding
        # trap the moment the factory is stored rather than consumed at once.
        def make(bound_seed: int = seed):
            return factory(bound_seed)

        result = run_federated(
            model_factory=make,
            partition=partition,
            x_train=x_train,
            y_train=y_train,
            evaluate=evaluate,
            config=FederatedConfig(
                rounds=ROUNDS, align=align, pulses_per_session=PULSES, seed=SEED + seed * 97
            ),
            eavesdropper_factory=(
                constant_eavesdropper(PhotonNumberSplitting(), clients=attacked)
                if attacked
                else None
            ),
        )
        finals.append(result.final_metric)
        bests.append(result.best_metric)
        runs.append(result)
        models.append(result.final_model)
    return finals, bests, runs, models


def describe(label: str, scores: list[float]) -> dict:
    """Summarise a condition.

    `stdev` is the spread across random seeds. For a convex model like logistic
    regression it is ~0 -- full-batch gradient descent reaches the same optimum
    whatever the initialisation -- and reporting that alone would imply a
    precision the experiment does not have. The uncertainty that matters comes
    from the 128-case test set, which `test_interval` carries.
    """
    return {
        "label": label,
        "mean": statistics.fmean(scores),
        "stdev_across_seeds": statistics.stdev(scores) if len(scores) > 1 else 0.0,
        "scores": scores,
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    payload = build_features()
    x, y = payload["x"], payload["y"]
    train_index, test_index, duplicate_report = split_data(payload)
    x_train, y_train = x[train_index], y[train_index]
    x_test, y_test = x[test_index], y[test_index]
    evaluate = evaluator(x_test, y_test)

    print(
        f"\ntrain {x_train.shape[0]} / test {x_test.shape[0]}, "
        f"base rate {y_test.mean():.3f}, {x.shape[1]} features"
    )
    print(
        f"near-duplicate grouping: {duplicate_report.n_records} scans -> "
        f"{duplicate_report.n_groups} groups "
        f"({duplicate_report.exact_duplicate_pairs} exact pairs, "
        f"{duplicate_report.near_duplicate_pairs} near pairs)"
    )

    skewed = dirichlet_partition(y_train, n_clients=3, alpha=0.5, seed=SEED)
    balanced = iid_partition(y_train, n_clients=3, seed=SEED)
    print(f"non-IID: {skewed.describe()}")
    print(f"   spread {skewed.positive_rate_spread:.3f}, imbalance {skewed.size_imbalance:.2f}")
    print(f"IID    : {balanced.describe()}")

    def logistic(seed: int, epochs: int = LOCAL_EPOCHS):
        return FederatedLogistic(x.shape[1], epochs=epochs, seed=SEED + seed)

    def dendritic(seed: int, epochs: int = LOCAL_EPOCHS):
        return FederatedDendritic(x.shape[1], epochs=epochs, seed=SEED + seed)

    conditions: dict[str, dict] = {}
    print(
        f"\n{'condition':52} {'mean+/-sd(seeds)':>16}   "
        f"{'seed0 AUC [95% CI over the test set]':<36}"
    )
    print("-" * 110)

    def record(key: str, label: str, scores: list[float], model=None) -> None:
        entry = describe(label, scores)
        if model is not None:
            interval = bootstrap_interval(
                y_test,
                model.predict_proba(x_test),
                metric="roc_auc",
                n_resamples=2000,
                seed=SEED,
            )
            entry["test_interval"] = {
                "point": interval.point,
                "low": interval.low,
                "high": interval.high,
            }
        conditions[key] = entry
        # Two different uncertainties, reported separately because they answer
        # different questions and conflating them would overstate precision:
        #   mean +/- sigma  -- spread across retraining seeds
        #   point [lo, hi]  -- bootstrap over the 128-case test set, for seed 0
        # For a convex model sigma is ~0 and only the interval is informative;
        # for the dendritic model sigma dominates and the interval is the
        # narrower of the two stories.
        line = f"{label:52} {entry['mean']:.3f} +/-{entry['stdev_across_seeds']:.3f}"
        if "test_interval" in entry:
            ti = entry["test_interval"]
            line += f"   seed0 {ti['point']:.3f} [{ti['low']:.3f}, {ti['high']:.3f}]"
        print(line)

    scores, model = centralised(logistic, x_train, y_train, evaluate, N_SEEDS)
    record(
        "central_logistic",
        f"centralised logistic, pooled, {CENTRAL_EPOCHS} epochs (ceiling)",
        scores,
        model,
    )
    scores, model = centralised(dendritic, x_train, y_train, evaluate, N_SEEDS)
    record(
        "central_dendritic",
        f"centralised dendritic, pooled, {CENTRAL_EPOCHS} epochs (ceiling)",
        scores,
        model,
    )

    finals, _, _, models = federated(
        logistic, balanced, x_train, y_train, evaluate, align=False, seeds=N_SEEDS
    )
    record("fedavg_logistic_iid", "FedAvg logistic, IID", finals, models[0])

    finals, _, honest_runs, models = federated(
        logistic, skewed, x_train, y_train, evaluate, align=False, seeds=N_SEEDS
    )
    record("fedavg_logistic_noniid", "FedAvg logistic, non-IID (alpha=0.5)", finals, models[0])

    finals, _, _, models = federated(
        dendritic, balanced, x_train, y_train, evaluate, align=False, seeds=N_SEEDS
    )
    record("fedavg_dendritic_iid", "FedAvg dendritic, IID", finals, models[0])

    finals, _, _, models = federated(
        dendritic, skewed, x_train, y_train, evaluate, align=False, seeds=N_SEEDS
    )
    record("fedavg_dendritic_noniid", "FedAvg dendritic, non-IID", finals, models[0])

    finals, _, _, models = federated(
        dendritic, skewed, x_train, y_train, evaluate, align=True, seeds=N_SEEDS
    )
    record(
        "fedavg_dendritic_aligned",
        "FedAvg dendritic, non-IID, branch-aligned",
        finals,
        models[0],
    )

    finals, _, attacked_runs, models = federated(
        logistic,
        skewed,
        x_train,
        y_train,
        evaluate,
        align=False,
        attacked=("hospital-B",),
        seeds=N_SEEDS,
    )
    record(
        "fedavg_logistic_attacked",
        "FedAvg logistic, non-IID, hospital-B under PNS",
        finals,
        models[0],
    )

    # Local-only: what a hospital gets by not federating at all.
    local_scores = []
    for shard in skewed.shards:
        model = logistic(0, epochs=CENTRAL_EPOCHS)
        model.fit_local(x_train[shard.indices], y_train[shard.indices])
        local_scores.append(evaluate(model))
    record(
        "local_only_logistic", "local-only logistic (no federation, per hospital)", local_scores
    )

    divergence = branch_divergence(skewed, x_train, y_train, SEED)
    print("\nbranch divergence between independently trained clients:")
    print(
        f"  mean cosine similarity as given   : {divergence['mean_similarity_as_given']:+.4f}"
    )
    print(
        f"  mean cosine similarity best-matched: "
        f"{divergence['mean_similarity_best_matched']:+.4f}"
    )
    print(f"  alignment changes anything          : {divergence['alignment_changes_anything']}")

    elapsed = time.perf_counter() - started

    # --- the recorded run the API serves (ADR-0020) -------------------------
    def rounds_of(result) -> list[dict]:
        return [
            {
                "round": report.round_index,
                "accepted": report.accepted,
                "rejected": len(report.rejected_clients),
                "global_metric": report.global_metric,
                "rejection_reasons": list(report.rejection_reasons),
                "bytes_transferred": report.bytes_transferred,
            }
            for report in result.reports
        ]

    gate_cost = (
        conditions["fedavg_logistic_noniid"]["mean"]
        - conditions["fedavg_logistic_attacked"]["mean"]
    )
    federation_cost = (
        conditions["central_logistic"]["mean"] - conditions["fedavg_logistic_noniid"]["mean"]
    )
    dendritic_damage = (
        conditions["central_dendritic"]["mean"] - conditions["fedavg_dendritic_noniid"]["mean"]
    )
    alignment_gain = (
        conditions["fedavg_dendritic_aligned"]["mean"]
        - conditions["fedavg_dendritic_noniid"]["mean"]
    )

    out_payload = {
        "description": "FedAvg over non-IID BUSI shards with QKD-gated rounds",
        "provenance": "DERIVED",
        "configuration": {
            "rounds": ROUNDS,
            "local_epochs": LOCAL_EPOCHS,
            "centralised_epochs": CENTRAL_EPOCHS,
            "budget_note": (
                "Centralised and local-only baselines train for rounds x "
                "local_epochs steps so every condition sees the same gradient "
                "budget; otherwise the comparison measures budget, not federation."
            ),
            "seeds": N_SEEDS,
            "clients": 3,
            "dirichlet_alpha": 0.5,
            "pulses_per_session": PULSES,
            "features": FEATURE_NAMES,
            "feature_condition": "C -- all 18 features on U-Net predicted masks",
            "train_size": int(x_train.shape[0]),
            "test_size": int(x_test.shape[0]),
            "test_base_rate": float(y_test.mean()),
            "metric": "ROC AUC",
        },
        "deduplication": {
            "n_records": duplicate_report.n_records,
            "n_groups": duplicate_report.n_groups,
            "exact_duplicate_pairs": duplicate_report.exact_duplicate_pairs,
            "near_duplicate_pairs": duplicate_report.near_duplicate_pairs,
            "largest_group": duplicate_report.largest_group,
            "cross_class_groups": duplicate_report.cross_class_groups,
        },
        "partition": {
            "non_iid": {
                "description": skewed.describe(),
                "positive_rate_spread": skewed.positive_rate_spread,
                "size_imbalance": skewed.size_imbalance,
            },
            "iid": {
                "description": balanced.describe(),
                "positive_rate_spread": balanced.positive_rate_spread,
            },
        },
        "conditions": conditions,
        "branch_divergence": divergence,
        "findings": {
            "cost_of_federation_auc": federation_cost,
            "cost_of_the_security_gate_auc": gate_cost,
            "dendritic_fedavg_damage_auc": dendritic_damage,
            "branch_alignment_recovery_auc": alignment_gain,
        },
        "runs": {
            "honest": {"rounds": rounds_of(honest_runs[0])},
            "attacked": {"rounds": rounds_of(attacked_runs[0])},
        },
        "runtime_seconds": elapsed,
    }
    out = RESULTS / "m4_federated.json"
    out.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")

    print("\n--- findings (ROC AUC) ---")
    print(f"  cost of federating (centralised -> FedAvg, non-IID): {federation_cost:+.3f}")
    print(f"  cost of the security gate (one hospital excluded)  : {gate_cost:+.3f}")
    print(f"  dendritic damage from naive FedAvg                 : {dendritic_damage:+.3f}")
    print(f"  recovered by branch alignment                      : {alignment_gain:+.3f}")
    print(f"\nwrote {out.relative_to(REPO_ROOT)}  ({elapsed:.0f} s)")


if __name__ == "__main__":
    main()
