"""R2 — What duplicate leakage is worth, in AUC.

E3 found that BUSI contains 174 redundant images of 780, in 606 perceptual-hash
groups, and that a naive random split would place 47 images on both sides of the
train/test boundary. It stopped there. "Would leak" is a property of the split;
it is not yet a claim about anybody's reported score.

This measures the consequence. The same model, the same features, the same test
proportion, trained and evaluated under two split protocols:

* **naive** -- stratified random over images, which is what a BUSI paper does
  when it does not know the duplicates are there;
* **grouped** -- the same split with duplicate groups held together, so no image
  in test has a near-copy in train.

The difference between them is the inflation. It is paired on the seed: both
protocols see the same random draw, so the comparison removes "this draw is
easy", which otherwise dominates the variance.

Two classifiers, deliberately boring. Logistic regression and a small MLP on the
18 shape/intensity features from condition C (predicted masks -- the honest
condition, not the annotation-leaking one; see E5). Nothing here depends on the
classifier being good. Leakage inflates weak and strong models alike, and using
a simple one makes the effect attributable to the split rather than to capacity.

Run (training environment):

    D:/qdt/envs/qdt-train/Scripts/python.exe experiments/r2_leakage.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
from r1_paired_statistics import bca_interval
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
BUSI = Path("D:/qdt/datasets/busi_raw")
FEATURES = HERE / "cache" / "busi_features_condition_c.npz"
THUMB = 32
SPLITS = HERE / "results" / "m3_busi_splits.json"
OUTPUT = HERE / "results" / "r2_leakage.json"

SEEDS = 50
TEST_FRACTION = 0.2
ALPHA = 0.05


def models() -> dict[str, object]:
    """Fresh estimators per fit. Scaling is inside the pipeline, so it is fit on
    the training rows only -- scaling on all rows first would be its own, much
    subtler, leak."""
    return {
        "logistic_regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=2000)
        ),
        "mlp": make_pipeline(
            StandardScaler(),
            MLPClassifier(hidden_layer_sizes=(14,), max_iter=3000, random_state=0),
        ),
    }


def pixel_models() -> dict[str, object]:
    """Models that can memorise, run on raw pixels rather than 18 features.

    This is the arm that matters. A logistic regression over 18 shape
    descriptors has nowhere to *put* a memorised image, so finding no inflation
    there says little -- it is close to the least sensitive probe available, and
    reporting it alone would understate the risk.

    1-nearest-neighbour is the opposite: it is the canonical leakage detector,
    because a test image with a near-copy in the training set is classified by
    that copy and nothing else. If duplicate leakage can inflate a score on
    BUSI, 1-NN on raw pixels will show it. The pixels are independent of the
    perceptual hash that defined the groups, so the probe is not circular.
    """
    return {
        "nn1_pixels": KNeighborsClassifier(n_neighbors=1),
        "nn5_pixels": KNeighborsClassifier(n_neighbors=5),
    }


def thumbnails(stems: np.ndarray) -> np.ndarray:
    """Greyscale TxT thumbnails, flattened. Small on purpose: the question is
    whether near-duplicates are findable, not whether texture is classifiable."""
    from PIL import Image

    records = json.loads(SPLITS.read_text(encoding="utf-8"))["records"]
    path_of = {r["stem"]: r["relpath"] for r in records}
    rows = []
    for stem in stems:
        with Image.open(BUSI / path_of[stem]) as handle:
            thumb = handle.convert("L").resize((THUMB, THUMB), Image.BILINEAR)
        rows.append(np.asarray(thumb, dtype=np.float64).ravel() / 255.0)
    return np.vstack(rows)


def load() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    data = np.load(FEATURES, allow_pickle=True)
    x, y, stems = data["x"], data["y"].astype(int), data["stems"]

    records = json.loads(SPLITS.read_text(encoding="utf-8"))["records"]
    group_of = {r["stem"]: int(r["group"]) for r in records}
    missing = [s for s in stems if s not in group_of]
    if missing:
        msg = f"{len(missing)} feature rows have no split record, e.g. {missing[:3]}"
        raise KeyError(msg)

    groups = np.array([group_of[s] for s in stems], dtype=int)
    return x, y, groups


def leaked_rows(groups: np.ndarray, train: np.ndarray, test: np.ndarray) -> int:
    """Test rows whose duplicate group also appears in train.

    This is the mechanism, counted rather than asserted: it is exactly the set
    of test images the model may have already seen a near-copy of.
    """
    return int(np.isin(groups[test], np.unique(groups[train])).sum())


def main() -> None:
    started = time.perf_counter()
    x, y, groups = load()
    n_groups = len(np.unique(groups))
    print(
        f"{x.shape[0]} images, {x.shape[1]} features, {n_groups} duplicate groups, "
        f"positive rate {y.mean():.3f}"
    )

    naive_split = StratifiedShuffleSplit(
        n_splits=SEEDS, test_size=TEST_FRACTION, random_state=0
    )
    grouped_split = GroupShuffleSplit(n_splits=SEEDS, test_size=TEST_FRACTION, random_state=0)

    pixels = thumbnails(np.load(FEATURES, allow_pickle=True)["stems"])
    print(f"thumbnails {pixels.shape} for the memorising arm")

    all_names = list(models()) + list(pixel_models())
    scores: dict[str, dict[str, list[float]]] = {
        name: {"naive": [], "grouped": []} for name in all_names
    }
    leaks: list[int] = []
    grouped_leaks: list[int] = []

    naive_folds = list(naive_split.split(x, y))
    grouped_folds = list(grouped_split.split(x, y, groups))

    for (n_train, n_test), (g_train, g_test) in zip(naive_folds, grouped_folds, strict=True):
        leaks.append(leaked_rows(groups, n_train, n_test))
        grouped_leaks.append(leaked_rows(groups, g_train, g_test))
        for name, model in models().items():
            for label, (tr, te) in (
                ("naive", (n_train, n_test)),
                ("grouped", (g_train, g_test)),
            ):
                fitted = model.fit(x[tr], y[tr])
                proba = fitted.predict_proba(x[te])[:, 1]
                scores[name][label].append(float(roc_auc_score(y[te], proba)))
        for name, model in pixel_models().items():
            for label, (tr, te) in (
                ("naive", (n_train, n_test)),
                ("grouped", (g_train, g_test)),
            ):
                fitted = model.fit(pixels[tr], y[tr])
                proba = fitted.predict_proba(pixels[te])[:, 1]
                scores[name][label].append(float(roc_auc_score(y[te], proba)))

    rng = np.random.default_rng(20261223)
    report = {}
    for name, arms in scores.items():
        naive = np.array(arms["naive"])
        grouped = np.array(arms["grouped"])
        diff = naive - grouped
        sd = float(diff.std(ddof=1))
        lo, hi = bca_interval(diff, rng=rng)
        wilcoxon = stats.wilcoxon(diff, alternative="two-sided")
        report[name] = {
            "naive_auc_mean": float(naive.mean()),
            "naive_auc_sd": float(naive.std(ddof=1)),
            "grouped_auc_mean": float(grouped.mean()),
            "grouped_auc_sd": float(grouped.std(ddof=1)),
            "inflation_mean": float(diff.mean()),
            "inflation_sd": sd,
            "bca_lower": lo,
            "bca_upper": hi,
            "cohens_dz": float(diff.mean() / sd) if sd else float("nan"),
            "p_wilcoxon": float(wilcoxon.pvalue),
            "naive_higher_in": int((diff > 0).sum()),
            "n_seeds": SEEDS,
        }

    payload = {
        "description": (
            "ROC-AUC under a naive stratified split versus a duplicate-group-aware "
            "split, paired on seed. The difference is what duplicate leakage is "
            "worth on BUSI."
        ),
        "provenance": "measured",
        "dataset": {
            "images": int(x.shape[0]),
            "features": int(x.shape[1]),
            "condition": "C (predicted masks)",
            "duplicate_groups": n_groups,
            "positive_rate": float(y.mean()),
        },
        "protocol": {
            "seeds": SEEDS,
            "test_fraction": TEST_FRACTION,
            "naive": "StratifiedShuffleSplit over images, groups ignored",
            "grouped": "GroupShuffleSplit on perceptual-hash group",
            "pairing": "same seed index; both protocols drawn from the same stream",
        },
        "leakage": {
            "naive_leaked_test_rows_mean": float(np.mean(leaks)),
            "naive_leaked_test_rows_max": int(np.max(leaks)),
            "grouped_leaked_test_rows_total": int(np.sum(grouped_leaks)),
        },
        "results": report,
        "wall_clock_s": time.perf_counter() - started,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(
        f"\nnaive split leaks {np.mean(leaks):.1f} test rows on average "
        f"(max {np.max(leaks)}); grouped leaks {np.sum(grouped_leaks)} in total\n"
    )
    print(f"{'model':<22}{'naive':>8}{'grouped':>9}{'inflation':>11}{'95% BCa':>18}")
    for name, r in report.items():
        print(
            f"{name:<22}{r['naive_auc_mean']:>8.3f}{r['grouped_auc_mean']:>9.3f}"
            f"{r['inflation_mean']:>+11.3f}"
            f"  [{r['bca_lower']:>+6.3f},{r['bca_upper']:>+6.3f}]"
        )
    print(f"\nwrote {OUTPUT}")


if __name__ == "__main__":
    main()
