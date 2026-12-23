"""R3 — What duplicate leakage is worth to a model that actually memorises.

R2 established that leakage inflation on BUSI is capacity-dependent: zero for an
18-feature logistic regression, +0.072 ROC-AUC for 1-NN on raw pixels. 1-NN
proves the leakage is *exploitable*, but nobody publishes a 1-NN classifier.
The arm that matters is the one people actually use -- a convolutional network
trained on the images -- and R2 did not have it.

This is that arm. Same 638 images, same malignant-vs-benign task, same 20% test
fraction, paired on seed, and only the split protocol differs:

* **naive** -- stratified random over images, groups ignored;
* **grouped** -- duplicate groups held together.

The network is deliberately small and deliberately *allowed to overfit*. No
augmentation, no early stopping, a flattened head rather than global average
pooling. Memorisation is the mechanism under test, not a nuisance to be
regularised away, and a model that does not memorise cannot demonstrate the
effect either way. Train AUC is reported alongside test AUC precisely so the
reader can check the network did memorise -- if train AUC is not close to 1.0,
this experiment has not tested what it claims to.

Published audits report leakage inflation as a single figure per dataset
(0.019-0.026 macro-AUC on BUSI). R2 suggests that figure is the wrong shape,
because the effect varies by an order of magnitude *within* the dataset
depending on the model. This run says which end a CNN sits at.

Run (training environment, CPU; takes a while):

    D:/qdt/envs/qdt-train/Scripts/python.exe experiments/r3_deep_leakage.py --seeds 10
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from r1_paired_statistics import bca_interval
from scipy import stats
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from torch import nn

HERE = Path(__file__).resolve().parent
BUSI = Path("D:/qdt/datasets/busi_raw")
FEATURES = HERE / "cache" / "busi_features_condition_c.npz"
SPLITS = HERE / "results" / "m3_busi_splits.json"
OUTPUT = HERE / "results" / "r3_deep_leakage.json"

SIZE = 64
EPOCHS = 40
BATCH = 32
LR = 1e-3
TEST_FRACTION = 0.2

#: One thread per core and no more. Two paired fits run back to back on a 4-core
#: desktop CPU; oversubscribing makes the whole run slower, not faster.
torch.set_num_threads(4)


class SmallCNN(nn.Module):
    """Three conv blocks and a flattened head, ~0.2M parameters.

    Flatten rather than global average pooling: GAP discards spatial layout and
    measurably reduces a network's ability to memorise individual images, which
    would blunt the very effect being measured.
    """

    def __init__(self) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Linear(64 * (SIZE // 8) * (SIZE // 8), 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.head(self.features(x)).squeeze(1)


def load_images(stems: np.ndarray) -> torch.Tensor:
    from PIL import Image

    records = json.loads(SPLITS.read_text(encoding="utf-8"))["records"]
    path_of = {r["stem"]: r["relpath"] for r in records}
    rows = []
    for stem in stems:
        with Image.open(BUSI / path_of[stem]) as handle:
            image = handle.convert("L").resize((SIZE, SIZE), Image.BILINEAR)
        rows.append(np.asarray(image, dtype=np.float32) / 255.0)
    return torch.from_numpy(np.stack(rows)).unsqueeze(1)


def load() -> tuple[torch.Tensor, np.ndarray, np.ndarray]:
    data = np.load(FEATURES, allow_pickle=True)
    stems, y = data["stems"], data["y"].astype(int)
    records = json.loads(SPLITS.read_text(encoding="utf-8"))["records"]
    group_of = {r["stem"]: int(r["group"]) for r in records}
    groups = np.array([group_of[s] for s in stems], dtype=int)
    return load_images(stems), y, groups


def fit_and_score(
    images: torch.Tensor,
    y: np.ndarray,
    train: np.ndarray,
    test: np.ndarray,
    seed: int,
) -> tuple[float, float]:
    """Train from scratch, return (test AUC, train AUC)."""
    torch.manual_seed(seed)
    model = SmallCNN()
    optimiser = torch.optim.Adam(model.parameters(), lr=LR)
    #: Class imbalance is 430/208; weighting keeps the loss from collapsing to
    #: the majority class, which would make every AUC meaningless.
    weight = torch.tensor([(y[train] == 0).sum() / max((y[train] == 1).sum(), 1)])
    criterion = nn.BCEWithLogitsLoss(pos_weight=weight.float())

    x_train = images[train]
    y_train = torch.from_numpy(y[train]).float()
    generator = torch.Generator().manual_seed(seed)

    model.train()
    for _ in range(EPOCHS):
        order = torch.randperm(len(train), generator=generator)
        for start in range(0, len(order), BATCH):
            batch = order[start : start + BATCH]
            optimiser.zero_grad()
            loss = criterion(model(x_train[batch]), y_train[batch])
            loss.backward()
            optimiser.step()

    model.eval()
    with torch.no_grad():
        test_scores = model(images[test]).numpy()
        train_scores = model(x_train).numpy()
    return (
        float(roc_auc_score(y[test], test_scores)),
        float(roc_auc_score(y[train], train_scores)),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()

    started = time.perf_counter()
    images, y, groups = load()
    print(
        f"{len(y)} images at {SIZE}x{SIZE}, {len(np.unique(groups))} duplicate "
        f"groups, positive rate {y.mean():.3f}, {args.seeds} paired seeds"
    )

    naive_folds = list(
        StratifiedShuffleSplit(
            n_splits=args.seeds, test_size=TEST_FRACTION, random_state=0
        ).split(np.zeros(len(y)), y)
    )
    grouped_folds = list(
        GroupShuffleSplit(n_splits=args.seeds, test_size=TEST_FRACTION, random_state=0).split(
            np.zeros(len(y)), y, groups
        )
    )

    rows = []
    for seed, ((n_tr, n_te), (g_tr, g_te)) in enumerate(
        zip(naive_folds, grouped_folds, strict=True)
    ):
        leaked = int(np.isin(groups[n_te], np.unique(groups[n_tr])).sum())
        naive_test, naive_train = fit_and_score(images, y, n_tr, n_te, seed)
        grouped_test, grouped_train = fit_and_score(images, y, g_tr, g_te, seed)
        rows.append(
            {
                "seed": seed,
                "leaked_test_rows": leaked,
                "naive_test_auc": naive_test,
                "naive_train_auc": naive_train,
                "grouped_test_auc": grouped_test,
                "grouped_train_auc": grouped_train,
            }
        )
        print(
            f"  seed {seed}: leaked {leaked:>3}  naive {naive_test:.3f} "
            f"(train {naive_train:.3f})  grouped {grouped_test:.3f} "
            f"(train {grouped_train:.3f})  diff {naive_test - grouped_test:+.3f}"
        )

    naive = np.array([r["naive_test_auc"] for r in rows])
    grouped = np.array([r["grouped_test_auc"] for r in rows])
    diff = naive - grouped
    sd = float(diff.std(ddof=1))
    lo, hi = bca_interval(diff, rng=np.random.default_rng(20261223))
    wilcoxon = stats.wilcoxon(diff, alternative="two-sided")
    train_auc = float(np.mean([r["naive_train_auc"] for r in rows]))

    payload = {
        "description": (
            "ROC-AUC of a small CNN under a naive stratified split versus a "
            "duplicate-group-aware split, paired on seed. The arm R2 lacked."
        ),
        "provenance": "measured",
        "model": {
            "architecture": "3 conv blocks + flattened head",
            "parameters": sum(p.numel() for p in SmallCNN().parameters()),
            "input": f"{SIZE}x{SIZE} greyscale",
            "epochs": EPOCHS,
            "augmentation": "none -- memorisation is the mechanism under test",
        },
        "memorisation_check": {
            "mean_train_auc": train_auc,
            "memorised": train_auc > 0.99,
            "note": (
                "If this is not close to 1.0 the network did not memorise and "
                "the experiment has not tested what it claims to."
            ),
        },
        "leakage": {
            "naive_leaked_test_rows_mean": float(np.mean([r["leaked_test_rows"] for r in rows]))
        },
        "result": {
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
            "n_seeds": args.seeds,
        },
        "per_seed": rows,
        "wall_clock_s": time.perf_counter() - started,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(
        f"\nmean train AUC {train_auc:.4f} "
        f"({'memorised' if train_auc > 0.99 else 'DID NOT MEMORISE -- result void'})"
    )
    print(
        f"naive {naive.mean():.3f} | grouped {grouped.mean():.3f} | "
        f"inflation {diff.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] "
        f"d_z {payload['result']['cohens_dz']:+.2f} "
        f"p={wilcoxon.pvalue:.4f}"
    )
    print(f"naive higher in {int((diff > 0).sum())} of {args.seeds} seeds")
    print(f"wrote {OUTPUT} in {payload['wall_clock_s'] / 60:.1f} min")


if __name__ == "__main__":
    main()
