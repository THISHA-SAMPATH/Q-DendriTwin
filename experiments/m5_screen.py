"""M5.2 — Produce the ranked candidate list the dashboard serves.

Screening is recorded rather than computed per request, for the same reason
federated aggregation is (ADR-0020): the quantum backend needs a statevector per
molecule, so ranking the full held-out set takes tens of seconds. That is fine
for an experiment and wrong for an HTTP handler.

The ranking is over **held-out assayed compounds**, not unassayed candidates.
That is a deliberate choice: every ranked molecule carries a measured label, so
the UI can show whether the ranking actually put actives at the top instead of
asserting that it did. Enrichment at K is the number that answers it, and it is
only computable because the labels are known.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from modules.dendritic.metrics import bootstrap_interval, roc_auc
from modules.molecular.data import TARGET, load_bace
from modules.molecular.screen import BACKENDS, enrichment_at_k, screen
from modules.molecular.splits import grouped_random_split

BACE = Path("D:/qdt/datasets/bace_raw/bace.csv")
RESULTS = Path(__file__).resolve().parent / "results"
SEED = 0
TOP_K = 25
N_QUBITS = 6


def main() -> None:
    compounds = load_bace(BACE)
    smiles = [c.smiles for c in compounds]
    labels = np.array([c.label for c in compounds])
    split = grouped_random_split(smiles, labels, seed=SEED)
    print(split.describe())

    train = list(split.train)
    test = list(split.test)
    base_rate = float(labels[test].mean())

    payload: dict[str, object] = {
        "target": TARGET,
        "seed": SEED,
        "split": split.describe(),
        "n_train": len(train),
        "n_candidates": len(test),
        "candidate_base_rate": base_rate,
        "top_k": TOP_K,
        "backends": {},
    }

    for backend in BACKENDS:
        started = time.perf_counter()
        run = screen(
            train_smiles=[smiles[i] for i in train],
            train_labels=labels[train],
            candidate_smiles=[smiles[i] for i in test],
            candidate_ids=[compounds[i].cid for i in test],
            candidate_labels=[int(labels[i]) for i in test],
            backend=backend,
            top_k=len(test),  # rank everything, truncate when serving
            n_qubits=N_QUBITS,
        )
        # ROC-AUC over the whole ranked candidate set, with an interval.
        order = {c.cid: c for c in run.ranked}
        y = np.array([labels[i] for i in test])
        s = np.array([order[compounds[i].cid].score for i in test])
        interval = bootstrap_interval(y, s, "roc_auc", seed=SEED)
        top = run.ranked[:TOP_K]
        enrichment = enrichment_at_k(top, base_rate)

        payload["backends"][backend] = {
            "roc_auc": roc_auc(y, s),
            "ci_low": interval.low,
            "ci_high": interval.high,
            "enrichment_at_k": enrichment,
            "n_qubits": run.n_qubits,
            "circuit_depth": run.circuit_depth,
            "pca_explained_variance": run.pca_explained_variance,
            "wall_clock_s": time.perf_counter() - started,
            "ranked": [
                {
                    "cid": c.cid,
                    "smiles": c.smiles,
                    "score": c.score,
                    "rank": c.rank,
                    "known_label": c.known_label,
                }
                for c in top
            ],
        }
        hits = sum(c.known_label or 0 for c in top)
        print(
            f"  {backend:>9}  AUC {roc_auc(y, s):.3f} "
            f"[{interval.low:.3f}, {interval.high:.3f}]  "
            f"top-{TOP_K} hits {hits}/{TOP_K}  "
            f"enrichment {enrichment:.2f}x  ({run.wall_clock_s:.1f}s)"
        )

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "m5_screen.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\ncandidate base rate {base_rate:.3f} -> results/m5_screen.json")


if __name__ == "__main__":
    main()
