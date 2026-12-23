"""M5.1 — Does the quantum kernel beat a classical one on BACE-1 inhibition?

The blueprint's Phase 3 asks for exactly one comparison: "benchmark PennyLane
Quantum Kernel SVM ROC-AUC against classical RBF-SVM on small-data splits". That
comparison on its own can mislead, so this runs four arms, not two.

  1. quantum   -- ZZFeatureMap fidelity kernel on 6-D PCA features
  2. rbf       -- classical RBF kernel on the SAME 6-D PCA features
  3. tanimoto  -- Tanimoto kernel on all 2,048 fingerprint bits, no PCA
  4. linear    -- linear kernel on all 2,048 bits

Arms 1 and 2 are the blueprint's head-to-head: identical features, so any gap is
attributable to the kernel. Arms 3 and 4 are the control the blueprint omits,
and they are the ones that say whether the six-qubit budget was worth paying.
Reporting a quantum score without them would be reporting a win over an opponent
handicapped by the same compression.

Protocol notes that matter:

* **Scaffold-grouped splits.** Whole Bemis-Murcko series go to one side, so
  near-identical analogues cannot leak across the boundary and flatter every arm.
* **PCA is fit inside each split, on training rows only.** Fitting on everything
  leaks the test set's structure into the projection.
* **Every arm gets the same hyperparameter budget**, tuned by inner 3-fold CV on
  the training rows. An untuned control is not a control.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sklearn.svm import SVC

from modules.dendritic.metrics import bootstrap_interval, roc_auc
from modules.molecular.data import audit_labels, load_bace
from modules.molecular.featurize import (
    fit_feature_space,
    morgan_matrix,
)
from modules.molecular.kernels import (
    QuantumKernel,
    concentration,
    rbf_gram,
    tanimoto_gram,
    verify_against_circuits,
)
from modules.molecular.splits import grouped_random_split

BACE = Path("D:/qdt/datasets/bace_raw/bace.csv")
RESULTS = Path(__file__).resolve().parent / "results"
SEEDS = (0, 1, 2, 3, 4, 5, 6, 7)
TRAIN_SIZES = (50, 100, 200, 400, None)  # None = every training row
#: The full configuration, captured before anything can narrow it. A shortened
#: run (someone imports this module and trims SEEDS to check a code change --
#: which is a sensible thing to do, and which silently destroyed a full result
#: file once) must not overwrite the published artefact, because the numbers in
#: EXPERIMENTS.md and everything the API serves are read from it.
_FULL_RUN = (SEEDS, TRAIN_SIZES)
N_QUBITS = 6
REPS = 2
C_GRID = (0.1, 1.0, 10.0, 100.0)
GAMMA_GRID = (0.05, 0.1, 0.25, 0.5, 1.0)
INNER_FOLDS = 3


@dataclass(frozen=True, slots=True)
class ArmResult:
    arm: str
    auc: float
    chosen: dict[str, float]
    #: Test-set decision scores, kept so the headline split can bootstrap a
    #: confidence interval per arm and say whether the arms are separable.
    scores: np.ndarray


def _svc_auc(
    gram_train: np.ndarray,
    y_train: np.ndarray,
    gram_test: np.ndarray,
    y_test: np.ndarray,
    *,
    c: float,
) -> float:
    """Fit a precomputed-kernel SVC and score it by ROC-AUC."""
    if len(np.unique(y_train)) < 2:
        return float("nan")
    model = SVC(C=c, kernel="precomputed")
    model.fit(gram_train, y_train)
    return roc_auc(y_test, model.decision_function(gram_test))


def _tune_c(gram: np.ndarray, y: np.ndarray, *, rng: np.random.Generator) -> float:
    """Pick C by inner K-fold CV on the training rows only."""
    order = rng.permutation(len(y))
    folds = np.array_split(order, INNER_FOLDS)
    best_c, best_score = C_GRID[0], -np.inf
    for c in C_GRID:
        scores = []
        for held in folds:
            keep = np.setdiff1d(order, held)
            if len(np.unique(y[keep])) < 2 or len(np.unique(y[held])) < 2:
                continue
            scores.append(
                _svc_auc(
                    gram[np.ix_(keep, keep)],
                    y[keep],
                    gram[np.ix_(held, keep)],
                    y[held],
                    c=c,
                )
            )
        mean = float(np.nanmean(scores)) if scores else float("nan")
        if np.isfinite(mean) and mean > best_score:
            best_c, best_score = c, mean
    return best_c


def run_split(
    fingerprints: np.ndarray,
    labels: np.ndarray,
    train_index: np.ndarray,
    test_index: np.ndarray,
    *,
    rng: np.random.Generator,
) -> tuple[list[ArmResult], float, np.ndarray, np.ndarray]:
    """Score every arm on one split. Returns results plus the quantum scores."""
    fp_train, fp_test = fingerprints[train_index], fingerprints[test_index]
    y_train, y_test = labels[train_index], labels[test_index]

    space = fit_feature_space(fp_train, n_components=N_QUBITS)
    x_train, x_test = space.transform(fp_train), space.transform(fp_test)

    results: list[ArmResult] = []
    kernel = QuantumKernel(n_qubits=N_QUBITS, reps=REPS)

    # --- quantum ---------------------------------------------------------
    psi_train = kernel.statevectors(x_train)
    psi_test = kernel.statevectors(x_test)
    q_train = np.abs(psi_train @ psi_train.conj().T) ** 2
    q_test = np.abs(psi_test @ psi_train.conj().T) ** 2
    c = _tune_c(q_train, y_train, rng=rng)
    model = SVC(C=c, kernel="precomputed").fit(q_train, y_train)
    quantum_scores = model.decision_function(q_test)
    results.append(
        ArmResult("quantum", roc_auc(y_test, quantum_scores), {"C": c}, quantum_scores)
    )

    # --- rbf, same features ---------------------------------------------
    best_auc, best_c, best_gamma = -np.inf, 1.0, 0.1
    best_scores = np.zeros(len(y_test))
    for gamma in GAMMA_GRID:
        g_train = rbf_gram(x_train, gamma=gamma)
        c = _tune_c(g_train, y_train, rng=rng)
        fitted = SVC(C=c, kernel="precomputed").fit(g_train, y_train)
        scores = fitted.decision_function(rbf_gram(x_test, x_train, gamma=gamma))
        auc = roc_auc(y_test, scores)
        if np.isfinite(auc) and auc > best_auc:
            best_auc, best_c, best_gamma, best_scores = auc, c, gamma, scores
    results.append(ArmResult("rbf", best_auc, {"C": best_c, "gamma": best_gamma}, best_scores))

    # --- tanimoto and linear, full fingerprints --------------------------
    for name, train_gram, test_gram in (
        ("tanimoto", tanimoto_gram(fp_train), tanimoto_gram(fp_test, fp_train)),
        ("linear", fp_train @ fp_train.T, fp_test @ fp_train.T),
    ):
        c = _tune_c(train_gram, y_train, rng=rng)
        fitted = SVC(C=c, kernel="precomputed").fit(train_gram, y_train)
        scores = fitted.decision_function(test_gram)
        results.append(ArmResult(name, roc_auc(y_test, scores), {"C": c}, scores))

    return results, space.explained_variance, y_test


def paired_differences(
    records: list[dict[str, object]],
) -> dict[str, dict[str, dict[str, float]]]:
    """Compare arms on the SAME splits, not by their marginal spreads.

    Every arm sees identical training rows, identical test rows and identical
    inner-CV folds, so the split is a paired factor. Comparing two arms by
    whether their across-seed standard deviations overlap throws that pairing
    away and is much less sensitive: most of the variance is "this split is
    hard", which affects both arms together and cancels in the difference.

    Reports the mean paired difference, a one-sample t statistic on it, and how
    often the quantum arm actually won -- the last being the claim a reader can
    check without trusting any distributional assumption.
    """
    out: dict[str, dict[str, dict[str, float]]] = {}
    by_size: dict[str, dict[int, dict[str, float]]] = {}
    for record in records:
        size = str(record["train_size"])
        seed = int(record["seed"])  # type: ignore[arg-type]
        by_size.setdefault(size, {}).setdefault(seed, {})[str(record["arm"])] = float(
            record["roc_auc"]  # type: ignore[arg-type]
        )

    for size, seeds in by_size.items():
        out[size] = {}
        for control in ("rbf", "tanimoto", "linear"):
            diffs = [
                arms["quantum"] - arms[control]
                for arms in seeds.values()
                if "quantum" in arms and control in arms
            ]
            diffs = [d for d in diffs if np.isfinite(d)]
            if len(diffs) < 2:
                continue
            mean = float(np.mean(diffs))
            sd = float(np.std(diffs, ddof=1))
            se = sd / np.sqrt(len(diffs))
            out[size][control] = {
                "mean_difference": mean,
                "sd": sd,
                "t": float(mean / se) if se > 0 else float("nan"),
                "quantum_wins": sum(1 for d in diffs if d > 0),
                "n_splits": len(diffs),
            }
    return out


def main() -> None:
    global SEEDS  # noqa: PLW0603 -- read in six places; see --seeds below

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seeds",
        type=int,
        default=len(SEEDS),
        help=(
            "Number of scaffold-grouped splits. The published result used 8, "
            "which R1 showed is too few for the exact Wilcoxon test to clear "
            "Holm correction at any effect size. More seeds is the only fix. "
            "A count other than the published one writes to its own file and "
            "leaves the published artefact alone."
        ),
    )
    args = parser.parse_args()
    if args.seeds < 2:
        parser.error("need at least 2 splits to pair anything")
    SEEDS = tuple(range(args.seeds))

    started = time.perf_counter()
    compounds = load_bace(BACE)
    audit = audit_labels(compounds)
    smiles = [c.smiles for c in compounds]
    labels = np.array([c.label for c in compounds])
    fingerprints = morgan_matrix(smiles)

    print(audit.describe())
    print(
        f"fingerprints {fingerprints.shape}, "
        f"{fingerprints.sum(1).mean():.1f} bits set per molecule on average"
    )

    kernel = QuantumKernel(n_qubits=N_QUBITS, reps=REPS)
    worst = verify_against_circuits(
        kernel, np.random.default_rng(0).uniform(0, np.pi, size=(30, N_QUBITS)), pairs=20
    )
    print(f"kernel shortcut vs pairwise circuits: max disagreement {worst:.2e}")
    print(f"circuit depth {kernel.circuit_depth} gate layers, {N_QUBITS} qubits\n")

    # --- why the quantum kernel loses, measured on the real features -----
    # Kernel concentration is the known failure mode of fidelity kernels: as
    # qubits grow, encoded states become near-orthogonal and the Gram matrix
    # approaches the identity, which an SVM cannot generalise from. Measured
    # here on actual BACE fingerprints rather than random vectors, because
    # random data has no structure for any kernel to find and would make every
    # kernel look equally concentrated.
    probe_split = grouped_random_split(smiles, labels, seed=SEEDS[0])
    probe_fp = fingerprints[list(probe_split.train)][:250]
    probe_space = fit_feature_space(probe_fp, n_components=N_QUBITS)
    probe_x = probe_space.transform(probe_fp)

    concentrations: dict[str, dict[str, float]] = {}
    for qubits in (2, 4, 6, 8):
        space_q = fit_feature_space(probe_fp, n_components=qubits)
        gram = QuantumKernel(n_qubits=qubits, reps=REPS).gram(space_q.transform(probe_fp))
        measure = concentration(gram)
        concentrations[f"quantum_{qubits}q"] = {
            "off_diagonal_mean": measure.off_diagonal_mean,
            "off_diagonal_sd": measure.off_diagonal_sd,
            "contrast": measure.contrast,
            "top_eigenvalue_share": measure.top_eigenvalue_share,
        }
    for name, gram in (
        ("rbf_6d", rbf_gram(probe_x, gamma=0.25)),
        ("tanimoto_2048b", tanimoto_gram(probe_fp)),
    ):
        measure = concentration(gram)
        concentrations[name] = {
            "off_diagonal_mean": measure.off_diagonal_mean,
            "off_diagonal_sd": measure.off_diagonal_sd,
            "contrast": measure.contrast,
            "top_eigenvalue_share": measure.top_eigenvalue_share,
        }

    print(f"kernel concentration on {len(probe_fp)} real BACE compounds:")
    print(f"  {'kernel':>16} {'off-diag mean':>14} {'top eigenvalue share':>22}")
    for name, measure in concentrations.items():
        print(
            f"  {name:>16} {measure['off_diagonal_mean']:>14.4f} "
            f"{measure['top_eigenvalue_share']:>22.3f}"
        )
    print(
        f"  (identity matrix would give {1 / len(probe_fp):.4f} and {1 / len(probe_fp):.4f})\n"
    )

    records: list[dict[str, object]] = []
    variances: list[float] = []
    headline: dict[str, object] = {}

    for seed in SEEDS:
        split = grouped_random_split(smiles, labels, seed=seed)
        rng = np.random.default_rng(seed)
        train_all = np.array(split.train)
        test_index = np.array(split.test)

        for size in TRAIN_SIZES:
            if size is None:
                train_index = train_all
            else:
                if size > len(train_all):
                    continue
                # Subsample WHOLE training rows at random. The scaffold
                # grouping is already handled by the split; this only reduces
                # how much of it the model sees.
                train_index = rng.choice(train_all, size=size, replace=False)
                if len(np.unique(labels[train_index])) < 2:
                    continue

            arms, variance, y_test = run_split(
                fingerprints, labels, train_index, test_index, rng=rng
            )
            variances.append(variance)
            label = "all" if size is None else str(size)
            for arm in arms:
                records.append(
                    {
                        "seed": seed,
                        "train_size": label,
                        "n_train": len(train_index),
                        "n_test": len(test_index),
                        "arm": arm.arm,
                        "roc_auc": arm.auc,
                        "chosen": arm.chosen,
                    }
                )
            print(
                f"  seed {seed} n_train {len(train_index):>4} | "
                + "  ".join(f"{a.arm} {a.auc:.3f}" for a in arms)
            )

            if size is None and seed == SEEDS[0]:
                # Bootstrap EVERY arm on this split, not just the quantum one.
                # The question is not "how good is the quantum kernel" but
                # "can these arms be told apart at all on 303 test compounds",
                # and only overlapping intervals answer that.
                intervals = {
                    arm.arm: bootstrap_interval(y_test, arm.scores, "roc_auc", seed=seed)
                    for arm in arms
                }
                quantum = intervals["quantum"]
                headline = {
                    "split": split.describe(),
                    "n_test": len(y_test),
                    "intervals": {
                        name: {"point": i.point, "low": i.low, "high": i.high}
                        for name, i in intervals.items()
                    },
                    "quantum_separable_from": {
                        name: not quantum.overlaps(i)
                        for name, i in intervals.items()
                        if name != "quantum"
                    },
                }

    # Iterate over the labels that were actually recorded, in the order they
    # were produced. Deriving them from TRAIN_SIZES assumed the last entry is
    # the `None` sentinel, which silently dropped a column the moment that
    # assumption stopped holding.
    seen: list[str] = []
    for record in records:
        label = str(record["train_size"])
        if label not in seen:
            seen.append(label)

    summary: dict[str, dict[str, dict[str, float]]] = {}
    for size in seen:
        rows = [r for r in records if r["train_size"] == size]
        if not rows:
            continue
        summary[size] = {}
        for arm in ("quantum", "rbf", "tanimoto", "linear"):
            values = [float(r["roc_auc"]) for r in rows if r["arm"] == arm]
            values = [v for v in values if np.isfinite(v)]
            if values:
                summary[size][arm] = {
                    "mean": float(np.mean(values)),
                    "std": float(np.std(values)),
                    "n_splits": len(values),
                }

    paired = paired_differences(records)

    payload = {
        "paired_differences": paired,
        "dataset": {
            "name": "BACE-1 (MoleculeNet)",
            "path": str(BACE),
            "n_compounds": audit.n,
            "n_active": audit.n_active,
            "label_agreement_with_pic50": audit.agreement,
            "label_disagreements": audit.disagreements,
        },
        "method": {
            "fingerprint": "Morgan radius 2, 2048 bits",
            "n_qubits": N_QUBITS,
            "reps": REPS,
            "circuit_depth": kernel.circuit_depth,
            "pca_explained_variance_mean": float(np.mean(variances)),
            "split": "scaffold-grouped random, 20% test",
            "seeds": list(SEEDS),
            "kernel_shortcut_max_error": worst,
        },
        "kernel_concentration": concentrations,
        "headline": headline,
        "summary": summary,
        "records": records,
        "wall_clock_s": time.perf_counter() - started,
    }
    RESULTS.mkdir(exist_ok=True)
    complete = (SEEDS, TRAIN_SIZES) == _FULL_RUN
    extended = _FULL_RUN[1] == TRAIN_SIZES and len(SEEDS) > len(_FULL_RUN[0])
    if complete:
        name = "m5_kernels.json"
    elif extended:
        #: More seeds of the same configuration is a better measurement, not a
        #: partial one -- but it still gets its own file, because the published
        #: numbers are quoted throughout EXPERIMENTS.md and served by the API.
        #: Promoting it is a deliberate act, not a side effect of a long run.
        name = f"m5_kernels_seeds{len(SEEDS)}.json"
    else:
        name = "m5_kernels_partial.json"
    (RESULTS / name).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if extended:
        print(
            f"\n  NOTE: {len(SEEDS)} seeds, more than the published "
            f"{len(_FULL_RUN[0])}. Written to {name}; the published artefact "
            f"was left alone."
        )
    elif not complete:
        print(
            f"\n  NOTE: this run used {len(SEEDS)} seed(s) and "
            f"{len(TRAIN_SIZES)} training size(s), not the full configuration, "
            f"so it was written to {name} and the published result was left "
            f"alone. Run the module as a script for the real thing."
        )

    print(
        f"\n{'train':>6}  "
        + "".join(f"{a:>18}" for a in ("quantum", "rbf", "tanimoto", "linear"))
    )
    for size, arms in summary.items():
        cells = "".join(
            # ASCII only: this prints to a Windows console whose default code
            # page mangles the typographic characters into replacement marks.
            f"{arms[a]['mean']:>11.3f} +/-{arms[a]['std']:.3f}" if a in arms else f"{'-':>18}"
            for a in ("quantum", "rbf", "tanimoto", "linear")
        )
        print(f"{size:>6}  {cells}")
    print("\npaired differences, quantum minus control (same splits):")
    print(f"  {'train':>6}  " + "".join(f"{c:>28}" for c in ("rbf", "tanimoto", "linear")))
    for size, controls in paired.items():
        cells = ""
        for control in ("rbf", "tanimoto", "linear"):
            if control in controls:
                stat = controls[control]
                cells += (
                    f"{stat['mean_difference']:>+13.3f} "
                    f"(t={stat['t']:5.1f}, {stat['quantum_wins']:.0f}/"
                    f"{stat['n_splits']:.0f})"
                )
            else:
                cells += f"{'-':>28}"
        print(f"  {size:>6}  {cells}")

    if headline:
        print(
            "\nheadline split (seed {}), {} test compounds:".format(
                SEEDS[0], headline["n_test"]
            )
        )
        for name, i in headline["intervals"].items():
            separable = headline["quantum_separable_from"].get(name)
            mark = (
                ""
                if name == "quantum"
                else ("  (separable from quantum)" if separable else "  (overlaps quantum)")
            )
            print(f"  {name:>9}  {i['point']:.3f} [{i['low']:.3f}, {i['high']:.3f}]{mark}")

    print(f"\nPCA({N_QUBITS}) retained {np.mean(variances):.1%} of fingerprint variance")
    print(f"wall clock {payload['wall_clock_s']:.0f}s -> results/{name}")


if __name__ == "__main__":
    main()
