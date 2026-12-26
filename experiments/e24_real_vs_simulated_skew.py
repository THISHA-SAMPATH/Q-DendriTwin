"""Does simulated label skew predict the federated cost of real acquisition skew?

Every federated-learning paper in breast ultrasound this project could find
builds its clients by partitioning one public dataset, and several say outright
that this is their biggest limitation: a Dirichlet draw over labels cannot
reproduce scanner-specific artefacts, population differences, or the
annotation variability a real site brings. The field's standard protocol is a
stand-in whose fidelity has not been measured. This project ships that same
protocol -- `dirichlet_partition`, alpha 0.5 -- so the question indicts its own
method before anyone else's.

BUS-BRA records the acquisition device for every image, and the four scanners
differ in ways a label partition cannot manufacture, all at once and
correlated: field of view (GE Logiq 5 is 323x448 against GE Logiq 7's
276x352), malignancy prevalence (30.0% to 48.9%), and case mix (BIRADS 4+
34.7% to 80.6%). That makes a controlled comparison possible on *the same
images*: hold the model, the budget, the test set and the client sizes fixed,
and change only who holds what.

Three partitions of one training set:

* **device**   -- the real scanners, as the dataset records them.
* **dirichlet** -- alpha 0.5 label skew, client sizes forced to match `device`
                   exactly, so quantity skew cannot confound the comparison.
* **iid**      -- no skew, the same sizes. The floor.

Pre-registered claims 2.9, 2.10 and 2.11 (register entries written and
committed before this script was run):

* **2.9**  device clients sit at least 1.5x further apart than dirichlet ones
           in the 18-feature space. A feasibility gate: if the real partition
           carries no more shift than the simulated one, the comparison in 2.10
           has nothing to measure and must not be read as agreement.
* **2.10** federated AUC differs by at most 0.02 between dirichlet and device.
           PASS means simulation is an adequate proxy for this task; FAIL means
           the field's standard protocol does not predict the thing it stands
           in for. Both outcomes are informative, which is why it is registered
           this way round.
* **2.11** federation over the real device partition still clears the 90%
           of-skill-above-chance bar that claim 2.6 was judged against
           (ADR-0072's floor-preserving reading).

Honest limits, stated before the numbers exist:

* All four scanners sit in **one Brazilian institute**. This is acquisition
  shift within a centre, not four hospitals. It is not a multi-institutional
  federation and must never be described as one.
* Features come from U-Net masks predicted by a segmenter trained on BUSI,
  which scores Dice 0.578 on BUS-BRA (E14/R5) -- out of domain. That is
  realistic for a model deployed to a new centre, and it is *identical across
  all three arms*, so it cannot explain a difference between them. It does
  lower every absolute number.
* U-Systems holds 25 images. A 25-image client is not a centre. The rule,
  fixed here before running: the primary analysis keeps all four devices, and
  a secondary analysis drops U-Systems (1.3% of the data) entirely. Both are
  reported. Merging it into another scanner would be an arbitrary choice made
  after seeing the data.

Run:  python experiments/e24_real_vs_simulated_skew.py
"""

from __future__ import annotations

import ast
import csv
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.adapters.segmenter import UNetSegmenter
from modules.dendritic.data import load_image
from modules.dendritic.features import FEATURE_SPECS, extract_features
from modules.dendritic.metrics import roc_auc
from modules.federated.adapters import FederatedDendritic, FederatedLogistic
from modules.federated.orchestrator import FederatedConfig, run_federated
from modules.federated.partition import ClientShard, Partition

RESULTS = REPO_ROOT / "experiments" / "results"
CACHE = REPO_ROOT / "experiments" / "cache"
BRA_DIR = Path("D:/qdt/datasets/busbra_raw/extracted/BUSBRA")
MODEL_DIR = Path("D:/qdt/models")

SEED = 20261226
ROUNDS = 15
LOCAL_EPOCHS = 60
#: The m4 lesson: centralised must see the same number of gradient steps a
#: federated client sees in total, or the comparison measures training budget.
CENTRAL_EPOCHS = ROUNDS * LOCAL_EPOCHS
N_SEEDS = 5
TEST_FRACTION = 0.2
ALPHA = 0.5
#: Claim 2.9's bar, fixed in the register before this ran.
DISTANCE_RATIO_BAR = 1.5
#: Claim 2.10's bar.
AUC_GAP_BAR = 0.02
#: Claim 2.11's bar, inherited from claim 2.6 via ADR-0072.
SKILL_BAR = 0.90


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------


def load_busbra() -> list[dict]:
    """Read the BUS-BRA index.

    `Case` is the dataset's own patient identifier and is what the split must
    group on: 1,875 images come from 1,064 cases, so a naive image-level split
    would put the same patient's left and right scans on both sides of it.
    This project already measured what that costs on BUSI -- 30% of the test
    set leaked through near-duplicates (ADR-0053) -- and BUS-BRA hands us the
    grouping directly rather than making us infer it from a hash.
    """
    rows = list(csv.DictReader((BRA_DIR / "bus_data.csv").open(encoding="utf-8-sig")))
    records = []
    for row in rows:
        image = BRA_DIR / "Images" / f"{row['ID']}.png"
        mask = BRA_DIR / "Masks" / f"{row['ID'].replace('bus_', 'mask_', 1)}.png"
        if not image.exists() or not mask.exists():
            continue
        bbox = ast.literal_eval(row["BBOX"])
        records.append(
            {
                "id": row["ID"],
                "case": row["Case"],
                "device": row["Device"],
                "pathology": row["Pathology"],
                "birads": row["BIRADS"],
                "image_path": image,
                "width": int(row["Width"]),
                "height": int(row["Height"]),
                "bbox_area_fraction": (
                    bbox[2] * bbox[3] / (int(row["Width"]) * int(row["Height"]))
                ),
            }
        )
    return records


def build_features(records: list[dict]) -> dict[str, np.ndarray]:
    """Condition-C features: 18 descriptors over U-Net *predicted* masks.

    Condition C is the deployable pipeline. The radiologist masks BUS-BRA ships
    would leak the annotation and inflate every number, exactly as Milestone 3
    measured on BUSI (~16 points), so they are used for nothing here.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE / "busbra_features_condition_c.npz"
    if cache_path.exists():
        print(f"loading cached features from {cache_path.name}")
        blob = np.load(cache_path, allow_pickle=True)
        return {key: blob[key] for key in blob.files}

    print(f"extracting features over {len(records)} BUS-BRA scans (U-Net masks)")
    segmenter = UNetSegmenter(MODEL_DIR)
    out_dir = CACHE / "busbra_masks"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows, labels, cases, devices, ids = [], [], [], [], []
    empty = 0
    started = time.perf_counter()
    for index, record in enumerate(records):
        if index % 100 == 0:
            rate = index / max(time.perf_counter() - started, 1e-9)
            print(f"  {index}/{len(records)}  ({rate:.1f}/s)", flush=True)
        image = load_image(record["image_path"])
        result = segmenter.segment(record["image_path"], out_dir=out_dir)
        mask = load_image(Path(result.mask_path)) > 0.5
        if not mask.any():
            # Same rule as m4: an empty prediction gives the classifier nothing
            # to measure, and inventing a feature vector here produced a
            # confident benign call on a malignant scan in Milestone 3.
            empty += 1
            continue
        raw = extract_features(image, mask, scaled=False)
        rows.append([spec.scale(raw[spec.name]) for spec in FEATURE_SPECS])
        labels.append(record["pathology"])
        cases.append(record["case"])
        devices.append(record["device"])
        ids.append(record["id"])

    payload = {
        "x": np.asarray(rows, dtype=np.float64),
        "y": np.asarray([1.0 if p == "malignant" else 0.0 for p in labels], dtype=np.float64),
        "pathology": np.asarray(labels),
        "case": np.asarray(cases),
        "device": np.asarray(devices),
        "id": np.asarray(ids),
        "empty_predictions": np.asarray([empty]),
    }
    np.savez_compressed(cache_path, **payload)
    print(f"  cached {payload['x'].shape[0]} vectors, {empty} empty predictions dropped")
    return payload


def case_level_split(cases: np.ndarray, y: np.ndarray, *, seed: int):
    """Hold out whole cases, stratified on the case's own label.

    The test set is drawn once and shared by every arm. If each partition got
    its own test set the comparison would carry the split's variance as well as
    the partition's, and 0.02 is a small enough bar for that to matter.
    """
    rng = np.random.default_rng(seed)
    case_label: dict[str, int] = {}
    for case, label in zip(cases.tolist(), y.tolist(), strict=True):
        # A case is positive if any of its images is: the patient has cancer or
        # does not, and the per-image label is the same diagnosis recorded twice.
        case_label[case] = max(case_label.get(case, 0), int(label))

    test_cases: set[str] = set()
    for label_value in (0, 1):
        pool = sorted(c for c, lab in case_label.items() if lab == label_value)
        rng.shuffle(pool)
        take = round(len(pool) * TEST_FRACTION)
        test_cases.update(pool[:take])

    is_test = np.array([case in test_cases for case in cases.tolist()])
    return np.flatnonzero(~is_test), np.flatnonzero(is_test), len(test_cases), len(case_label)


# --------------------------------------------------------------------------
# Partitions
# --------------------------------------------------------------------------


def device_partition(devices: np.ndarray, y: np.ndarray, indices: np.ndarray) -> Partition:
    """The real thing: one client per scanner, exactly as recorded."""
    buckets: dict[str, list[int]] = defaultdict(list)
    for position in indices.tolist():
        buckets[devices[position]].append(position)
    shards = []
    for name in sorted(buckets, key=lambda k: -len(buckets[k])):
        picked = np.sort(np.asarray(buckets[name], dtype=np.int64))
        shards.append(
            ClientShard(
                client_id=name,
                indices=picked,
                positive_rate=float(y[picked].mean()),
            )
        )
    return Partition(shards=tuple(shards), alpha=float("nan"), seed=SEED)


def size_matched_partition(
    y: np.ndarray,
    indices: np.ndarray,
    sizes: list[int],
    *,
    alpha: float | None,
    seed: int,
    labels: list[str],
) -> Partition:
    """Client sizes copied from the device partition; label skew simulated.

    With `alpha` set, each client's *label ratio* is drawn the way
    `dirichlet_partition` draws it and then projected onto its target size, so
    the arm differs from `device` in where the skew comes from and in nothing
    else. With `alpha` None the split is even -- the IID floor.

    Forcing the sizes is the whole point. A plain Dirichlet draw sets sizes as
    well as ratios, and a comparison against it would be measuring quantity
    skew and label skew together, with no way to say which moved the result.
    """
    rng = np.random.default_rng(seed)
    pool_pos = [i for i in indices.tolist() if y[i] > 0.5]
    pool_neg = [i for i in indices.tolist() if y[i] <= 0.5]
    rng.shuffle(pool_pos)
    rng.shuffle(pool_neg)

    n_clients = len(sizes)
    if alpha is None:
        base = len(pool_pos) / (len(pool_pos) + len(pool_neg))
        ratios = [base] * n_clients
    else:
        # The positive class dealt across clients at Dir(alpha), read as the
        # ratio each client wants rather than the count it gets.
        share = rng.dirichlet(np.full(n_clients, alpha))
        wanted = share * len(pool_pos)
        ratios = [
            min(1.0, float(wanted[i] / sizes[i])) if sizes[i] else 0.0 for i in range(n_clients)
        ]

    shards = []
    for client, (size, ratio) in enumerate(zip(sizes, ratios, strict=True)):
        want_pos = min(round(size * ratio), len(pool_pos))
        want_neg = min(size - want_pos, len(pool_neg))
        # A client short of one class takes the remainder from the other, so
        # the size constraint holds exactly even when the draw is extreme.
        if want_pos + want_neg < size:
            short = size - want_pos - want_neg
            extra_pos = min(short, len(pool_pos) - want_pos)
            want_pos += extra_pos
            want_neg += min(short - extra_pos, len(pool_neg) - want_neg)
        picked = [pool_pos.pop() for _ in range(want_pos)] + [
            pool_neg.pop() for _ in range(want_neg)
        ]
        taken = np.sort(np.asarray(picked, dtype=np.int64))
        shards.append(
            ClientShard(
                client_id=labels[client],
                indices=taken,
                positive_rate=float(y[taken].mean()) if taken.size else 0.0,
            )
        )
    return Partition(shards=tuple(shards), alpha=alpha if alpha is not None else 0.0, seed=seed)


def client_distance(
    x: np.ndarray, partition: Partition, mean: np.ndarray, std: np.ndarray
) -> float:
    """Claim 2.9's metric, defined here so it cannot be chosen after the fact.

    Standardise the 18 features on the pooled training set, take each client's
    mean vector, and return the mean Euclidean distance over all client pairs.
    Reads as: how far apart are two clients' average cases, in pooled standard
    deviations of the feature space the classifier actually consumes.
    """
    centres = []
    for shard in partition.shards:
        if shard.indices.size == 0:
            continue
        centres.append(((x[shard.indices] - mean) / std).mean(axis=0))
    pairs = [
        float(np.linalg.norm(centres[i] - centres[j]))
        for i in range(len(centres))
        for j in range(i + 1, len(centres))
    ]
    return statistics.fmean(pairs) if pairs else 0.0


# --------------------------------------------------------------------------
# Training
# --------------------------------------------------------------------------


def evaluator(x_test: np.ndarray, y_test: np.ndarray):
    def evaluate(model) -> float:
        return roc_auc(y_test, model.predict_proba(x_test))

    return evaluate


def centralised(factory, x_train, y_train, evaluate) -> list[float]:
    scores = []
    for seed in range(N_SEEDS):
        model = factory(seed, epochs=CENTRAL_EPOCHS)
        model.fit_local(x_train, y_train)
        scores.append(evaluate(model))
    return scores


def federated(factory, partition, x_train, y_train, evaluate) -> list[float]:
    finals = []
    for seed in range(N_SEEDS):

        def make(bound_seed: int = seed):
            return factory(bound_seed)

        result = run_federated(
            model_factory=make,
            partition=partition,
            x_train=x_train,
            y_train=y_train,
            evaluate=evaluate,
            config=FederatedConfig(rounds=ROUNDS, align=False, seed=SEED + seed * 97),
        )
        finals.append(result.final_metric)
    return finals


def skill_ratio(federated_auc: float, central_auc: float) -> float:
    """Fraction of centralised *skill above chance* that federation keeps.

    ADR-0072: reading a 90% bar against the raw AUC lets a model that has
    learned nothing score 0.5/0.5 = 100%. Skill above chance is AUC - 0.5.
    """
    denominator = central_auc - 0.5
    return float((federated_auc - 0.5) / denominator) if denominator > 1e-12 else float("nan")


def summarise(scores: list[float]) -> dict:
    return {
        "mean": statistics.fmean(scores),
        "stdev_across_seeds": statistics.stdev(scores) if len(scores) > 1 else 0.0,
        "scores": scores,
    }


def run_arms(tag: str, x, y, devices, train_index, x_test, y_test, evaluate) -> dict:
    """One full comparison: three partitions, two model families."""
    real = device_partition(devices, y, train_index)
    sizes = [shard.size for shard in real.shards]
    names = [shard.client_id for shard in real.shards]
    print(f"\n[{tag}] device partition: {real.describe()}")
    print(f"[{tag}] sizes {sizes}, positive-rate spread {real.positive_rate_spread:.4f}")

    simulated = size_matched_partition(
        y, train_index, sizes, alpha=ALPHA, seed=SEED, labels=[f"dirichlet-{n}" for n in names]
    )
    even = size_matched_partition(
        y, train_index, sizes, alpha=None, seed=SEED, labels=[f"iid-{n}" for n in names]
    )
    print(f"[{tag}] dirichlet:  {simulated.describe()}")
    print(f"[{tag}] iid:        {even.describe()}")

    pooled = x[train_index]
    mean = pooled.mean(axis=0)
    std = np.where(pooled.std(axis=0) > 1e-12, pooled.std(axis=0), 1.0)
    distances = {
        name: client_distance(x, part, mean, std)
        for name, part in (("device", real), ("dirichlet", simulated), ("iid", even))
    }
    shown = ", ".join(f"{k}={v:.4f}" for k, v in distances.items())
    print(f"[{tag}] client distance: {shown}")

    x_train, y_train = x, y  # partitions index into the full arrays
    out: dict = {
        "partitions": {
            name: {
                "n_clients": part.n_clients,
                "sizes": [s.size for s in part.shards],
                "positive_rates": [s.positive_rate for s in part.shards],
                "positive_rate_spread": part.positive_rate_spread,
                "size_imbalance": part.size_imbalance,
                "client_distance": distances[name],
                "clients": [s.client_id for s in part.shards],
            }
            for name, part in (("device", real), ("dirichlet", simulated), ("iid", even))
        },
        "models": {},
    }

    families = {
        "dendritic": (
            lambda seed, epochs=LOCAL_EPOCHS: FederatedDendritic(
                x.shape[1], epochs=epochs, seed=seed
            )
        ),
        "logistic": (
            lambda seed, epochs=LOCAL_EPOCHS: FederatedLogistic(
                x.shape[1], epochs=epochs, seed=seed
            )
        ),
    }

    for family, factory in families.items():
        print(f"\n[{tag}] --- {family} ---", flush=True)
        central = centralised(factory, x_train[train_index], y_train[train_index], evaluate)
        print(f"[{tag}] centralised      {statistics.fmean(central):.4f}")
        entry = {"centralised": summarise(central)}
        for name, part in (("device", real), ("dirichlet", simulated), ("iid", even)):
            scores = federated(factory, part, x_train, y_train, evaluate)
            entry[name] = summarise(scores)
            entry[name]["skill_ratio"] = skill_ratio(
                statistics.fmean(scores), statistics.fmean(central)
            )
            print(
                f"[{tag}] federated {name:10s} {statistics.fmean(scores):.4f}"
                f"  skill {entry[name]['skill_ratio']:.3f}"
            )
        out["models"][family] = entry

    return out


def main() -> None:
    started = time.perf_counter()
    RESULTS.mkdir(parents=True, exist_ok=True)

    records = load_busbra()
    print(f"BUS-BRA: {len(records)} indexed scans")
    payload = build_features(records)
    x, y = payload["x"], payload["y"]
    devices, cases = payload["device"], payload["case"]
    print(f"features: {x.shape[0]} x {x.shape[1]}")

    train_index, test_index, n_test_cases, n_cases = case_level_split(cases, y, seed=SEED)
    x_test, y_test = x[test_index], y[test_index]
    evaluate = evaluator(x_test, y_test)
    print(
        f"split: {train_index.size} train / {test_index.size} test images, "
        f"{n_test_cases} of {n_cases} cases held out"
    )
    overlap = set(cases[train_index].tolist()) & set(cases[test_index].tolist())
    assert not overlap, f"case leakage across the split: {sorted(overlap)[:5]}"

    primary = run_arms("4-client", x, y, devices, train_index, x_test, y_test, evaluate)

    #: Pre-committed before running: U-Systems holds 25 images and is not a
    #: centre, so the comparison is also reported without it.
    keep = np.array([d != "U-Systems @10-14MHz" for d in devices[train_index].tolist()])
    secondary = run_arms("3-client", x, y, devices, train_index[keep], x_test, y_test, evaluate)

    def verdicts(arms: dict) -> dict:
        parts = arms["partitions"]
        ratio = (
            parts["device"]["client_distance"] / parts["dirichlet"]["client_distance"]
            if parts["dirichlet"]["client_distance"] > 1e-12
            else float("inf")
        )
        per_family = {}
        for family, entry in arms["models"].items():
            gap = abs(entry["dirichlet"]["mean"] - entry["device"]["mean"])
            per_family[family] = {
                "auc_gap_dirichlet_vs_device": gap,
                "claim_2_10_pass": bool(gap <= AUC_GAP_BAR),
                "device_skill_ratio": entry["device"]["skill_ratio"],
                "claim_2_11_pass": bool(entry["device"]["skill_ratio"] >= SKILL_BAR),
            }
        return {
            "client_distance_ratio": ratio,
            "claim_2_9_pass": bool(ratio >= DISTANCE_RATIO_BAR),
            "per_family": per_family,
        }

    out = {
        "experiment": "e24_real_vs_simulated_skew",
        "question": (
            "Does Dirichlet label skew predict the federated accuracy cost of real "
            "acquisition skew, measured on the same images at matched client sizes?"
        ),
        "provenance": {
            "dataset": "BUS-BRA (Gomez-Flores, Gregorio-Calas & Pereira, Medical Physics 2023)",
            "dataset_licence": "MIT-style, citation required; see LICENSE.txt in the release",
            "single_institute": (
                "All four scanners are at one Brazilian institute. This is acquisition "
                "shift within a centre, NOT a multi-institutional federation."
            ),
            "features": "condition C -- 18 descriptors over U-Net predicted masks",
            "segmenter_is_out_of_domain": (
                "unet_busi_v1 scores Dice 0.578 on BUS-BRA (R5). Identical across all "
                "three arms, so it cannot explain a difference between them."
            ),
            "images_indexed": len(records),
            "empty_predictions_dropped": int(payload["empty_predictions"][0]),
            "cases": n_cases,
            "test_cases_held_out": n_test_cases,
        },
        "protocol": {
            "rounds": ROUNDS,
            "local_epochs": LOCAL_EPOCHS,
            "central_epochs": CENTRAL_EPOCHS,
            "seeds": N_SEEDS,
            "alpha": ALPHA,
            "test_fraction": TEST_FRACTION,
            "seed": SEED,
            "bars": {
                "claim_2_9_distance_ratio": DISTANCE_RATIO_BAR,
                "claim_2_10_auc_gap": AUC_GAP_BAR,
                "claim_2_11_skill_ratio": SKILL_BAR,
            },
        },
        "primary_4_clients": primary,
        "secondary_3_clients": secondary,
        "verdicts": {
            "primary_4_clients": verdicts(primary),
            "secondary_3_clients": verdicts(secondary),
        },
        "runtime_seconds": time.perf_counter() - started,
    }

    path = RESULTS / "e24_real_vs_simulated_skew.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nwrote {path.name} in {out['runtime_seconds']:.1f}s")
    print(json.dumps(out["verdicts"], indent=2))


if __name__ == "__main__":
    main()
