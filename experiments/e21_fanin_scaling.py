"""Does the dendritic branch product fail because of fan-in, and if so, how?

E19 found that removing the branch product *raises* test AUC. That was one
dataset, and a result nobody predicted is the kind most easily explained after
the fact, so claims 1.9 to 1.11 were registered in EXPERIMENTS.md before this
script was run.

The registered mechanism: a branch's output is a product of its synapses, so
the gradient to every synapse in a branch is proportional to that product,
which decays geometrically with fan-in. If that is the whole story, a
gradient-free optimiser should be unaffected.

Four measurements, in order of how much they can be argued with:

A. Gradient magnitude against fan-in at initialisation. Arithmetic, no
   training, nothing to tune. Claim 1.11.
B. The shape of the objective landscape against fan-in: how much the loss even
   varies across the search box, and how often a random parameter vector
   produces a constant output. If the landscape flattens, no optimiser can
   help, and the registered hypothesis is too narrow.
C. Gradient training versus differential evolution, on a task where fan-in is
   the only thing that changes: a two-literal conjunction padded with noise
   features. Claims 1.9 and 1.10.
D. The same comparison on real datasets at their natural fan-in, for external
   validity. Only sklearn's bundled sets are used, so nothing is downloaded.

Run (needs the training environment, for scipy and sklearn):
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\e21_fanin_scaling.py

Writes `experiments/results/e21_fanin_scaling.json`.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.datasets import load_breast_cancer, load_iris, load_wine
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments"))

import importlib.util

from modules.dendritic.dnm import DendriticNeuron, DNMConfig
from modules.dendritic.evolutionary import (
    DEConfig,
    fit_differential_evolution,
    pack,
    unpack,
)

_spec = importlib.util.spec_from_file_location(
    "e19", str(ROOT / "experiments" / "e19_compartment_ablation.py")
)
e19 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e19)

SEED_BASE = 20261225
N_BRANCHES = 4
#: 64 was dropped after the first launch ran 8 hours without finishing, before
#: any result had been seen -- so this is a budget cut, not a choice of outcome.
#: The evolutionary trainer costs about parameters^1.75, and fan-in 64 is 513
#: parameters, which alone projected at 2.2 hours of the sweep. The per-run
#: optimiser budget below is UNCHANGED, deliberately: starving the optimiser
#: would make the gradient-free arm look bad for a reason that has nothing to
#: do with the hypothesis, and claim 1.10 is precisely about that arm. The
#: sweep therefore spans 4 to 32 (33 to 257 parameters, an 8x range) and claim
#: 1.10 must be read as a statement about that range, not about fan-in 64.
FAN_INS = (4, 8, 16, 32)
SEEDS = (0, 1, 2)
#: Only the two arms the hypothesis is about. E19 already measured all four.
ARMS = ("full", "sum-branch")


def conjunction(n: int, fan_in: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """y = (x0 > 0.5) AND (x1 > 0.5). Features 2.. are noise.

    The task is identical at every fan-in, so a difference across fan-in is
    about the model and not about the problem getting harder.
    """
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, fan_in))
    y = ((x[:, 0] > 0.5) & (x[:, 1] > 0.5)).astype(float)
    return x, y


# --- A. the gradient, measured rather than asserted -------------------------


def gradient_scale() -> list[dict]:
    out = []
    for fan_in in FAN_INS:
        magnitudes, branch_outputs = [], []
        for seed in SEEDS:
            x, y = conjunction(256, fan_in, SEED_BASE + seed)
            neuron = DendriticNeuron(
                DNMConfig(n_features=fan_in, n_branches=N_BRANCHES, seed=SEED_BASE + seed)
            )
            cache = neuron.forward(x)
            grads = neuron.gradients(cache, y)
            magnitudes.append(float(np.median(np.abs(grads[0]))))
            branch_outputs.append(float(np.median(np.exp(cache.log_z))))
        out.append(
            {
                "fan_in": fan_in,
                "median_abs_grad_w": float(np.median(magnitudes)),
                "median_branch_output": float(np.median(branch_outputs)),
            }
        )
    return out


# --- B. is there anything for an optimiser to climb? ------------------------


def landscape(n_samples: int = 400) -> list[dict]:
    """How much does the objective vary across the search box at all?

    A flat landscape defeats every optimiser equally, so this is what decides
    whether claim 1.10 is even the right question.
    """
    out = []
    for fan_in in FAN_INS:
        rng = np.random.default_rng(SEED_BASE + fan_in)
        x, y = conjunction(256, fan_in, SEED_BASE)
        neuron = DendriticNeuron(
            DNMConfig(n_features=fan_in, n_branches=N_BRANCHES, seed=SEED_BASE)
        )
        size = pack(neuron).size
        losses, degenerate = [], 0
        for _ in range(n_samples):
            vector = rng.uniform(-5.0, 5.0, size=size)
            vector[-1] = rng.uniform(0.01, 2.0)
            unpack(neuron, vector)
            p = neuron.predict_proba(x)
            #: "Degenerate" = the model gives every sample the same answer, so
            #: the output carries no information about the input at all.
            if float(np.ptp(p)) < 1e-6:
                degenerate += 1
            p = np.clip(p, 1e-12, 1 - 1e-12)
            losses.append(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))))
        out.append(
            {
                "fan_in": fan_in,
                "loss_std": float(np.std(losses)),
                "loss_range": float(np.ptp(losses)),
                "degenerate_fraction": degenerate / n_samples,
                "samples": n_samples,
            }
        )
    return out


# --- C and D. both trainers, same architecture ------------------------------


def _auc(neuron, x_te, y_te) -> float:
    p = neuron.predict_proba(x_te)
    if float(np.ptp(p)) < 1e-12:
        return 0.5  #: a constant output is exactly chance, not undefined
    return float(roc_auc_score(y_te, p))


def train_both(x, y, fan_in: int, arm: str, seed: int) -> dict:
    x_tr, x_te, y_tr, y_te = train_test_split(
        x, y, test_size=0.3, random_state=seed, stratify=y
    )
    cfg = DNMConfig(n_features=fan_in, n_branches=N_BRANCHES, seed=SEED_BASE + seed)

    gradient_model = e19.AblatedNeuron(cfg, arm)
    t0 = time.perf_counter()
    gradient_model.fit(x_tr, y_tr)
    gradient_seconds = time.perf_counter() - t0

    de_model = e19.AblatedNeuron(cfg, arm)
    t0 = time.perf_counter()
    #: Budget scaled with dimension so the comparison is not rigged by giving
    #: a 513-parameter problem the same iteration count as a 33-parameter one.
    report = fit_differential_evolution(
        de_model,
        x_tr,
        y_tr,
        DEConfig(maxiter=60, popsize=8, seed=SEED_BASE + seed),
    )
    de_seconds = time.perf_counter() - t0

    return {
        "gradient_auc": _auc(gradient_model, x_te, y_te),
        "de_auc": _auc(de_model, x_te, y_te),
        "gradient_seconds": gradient_seconds,
        "de_seconds": de_seconds,
        "de_evaluations": report["evaluations"],
        "de_converged": report["converged"],
    }


def sweep(loader, label: str, fan_in: int) -> dict:
    rows = {arm: {"gradient": [], "de": []} for arm in ARMS}
    cost = []
    for arm in ARMS:
        for seed in SEEDS:
            x, y = loader(seed)
            r = train_both(x, y, fan_in, arm, seed)
            rows[arm]["gradient"].append(r["gradient_auc"])
            rows[arm]["de"].append(r["de_auc"])
            cost.append((r["gradient_seconds"], r["de_seconds"], r["de_evaluations"]))
    summary = {
        "dataset": label,
        "fan_in": fan_in,
        "n_parameters": 2 * N_BRANCHES * fan_in + 1,
        "seeds": len(SEEDS),
    }
    for arm in ARMS:
        for trainer in ("gradient", "de"):
            values = rows[arm][trainer]
            summary[f"{arm}__{trainer}_mean"] = float(np.mean(values))
            summary[f"{arm}__{trainer}_std"] = float(np.std(values))
    #: The quantity the hypothesis is about: what removing the product buys.
    summary["gain_gradient"] = (
        summary["sum-branch__gradient_mean"] - summary["full__gradient_mean"]
    )
    summary["gain_de"] = summary["sum-branch__de_mean"] - summary["full__de_mean"]
    summary["gradient_seconds_mean"] = float(np.mean([c[0] for c in cost]))
    summary["de_seconds_mean"] = float(np.mean([c[1] for c in cost]))
    summary["de_evaluations_mean"] = float(np.mean([c[2] for c in cost]))
    return summary


def binarise(X, y):
    """Largest class against the rest, so every dataset poses a binary task."""
    counts = np.bincount(y.astype(int))
    return X, (y == counts.argmax()).astype(float)


def scale(X):
    lo, hi = X.min(0), X.max(0)
    return (X - lo) / np.where(hi - lo == 0, 1, hi - lo)


def main() -> None:
    started = time.perf_counter()
    print("A. gradient magnitude against fan-in")
    grads = gradient_scale()
    for row in grads:
        print(
            f"   fan_in {row['fan_in']:3d}"
            f"  median |dL/dw| {row['median_abs_grad_w']:.3e}"
            f"  median branch output {row['median_branch_output']:.3e}"
        )

    print("\nB. objective landscape against fan-in")
    land = landscape()
    for row in land:
        print(
            f"   fan_in {row['fan_in']:3d}  loss std {row['loss_std']:.4f}"
            f"  range {row['loss_range']:.4f}"
            f"  degenerate {row['degenerate_fraction']:.1%}"
        )

    print("\nC. controlled fan-in, both trainers")
    synthetic = []
    for fan_in in FAN_INS:
        row = sweep(
            lambda s, f=fan_in: conjunction(400, f, SEED_BASE + s), "conjunction", fan_in
        )
        synthetic.append(row)
        print(
            f"   fan_in {fan_in:3d}"
            f"  gradient: full {row['full__gradient_mean']:.3f}"
            f" -> sum {row['sum-branch__gradient_mean']:.3f}"
            f" (gain {row['gain_gradient']:+.3f})"
            f" | DE: full {row['full__de_mean']:.3f}"
            f" -> sum {row['sum-branch__de_mean']:.3f}"
            f" (gain {row['gain_de']:+.3f})"
        )

    print("\nD. real datasets at natural fan-in")
    real = []
    for loader, name in (
        (load_iris, "iris"),
        (load_wine, "wine"),
        (load_breast_cancer, "breast_cancer"),
        #: digits (64 features, 1797 samples) was dropped for the same reason:
        #: it projected at 9.9 hours, about 70% of the whole experiment's cost.
        #: breast_cancer (30 features, 569 samples) remains as the real
        #: high-dimensional case.
    ):
        X, y = loader(return_X_y=True)
        X, y = binarise(scale(X), y)
        row = sweep(lambda s, X=X, y=y: (X, y), name, X.shape[1])
        real.append(row)
        print(
            f"   {name:15s} fan_in {row['fan_in']:3d}"
            f"  gradient gain {row['gain_gradient']:+.3f}"
            f"  DE gain {row['gain_de']:+.3f}"
        )

    payload = {
        "experiment": "e21_fanin_scaling",
        "provenance": "measured",
        "claims": ["1.9", "1.10", "1.11"],
        "registered_before_running": True,
        "seed_base": SEED_BASE,
        "n_branches": N_BRANCHES,
        "seeds": list(SEEDS),
        "arms": list(ARMS),
        "fan_ins": list(FAN_INS),
        "budget_note": (
            "The first launch was stopped after 8 hours without finishing and "
            "without any result having been seen. Fan-in 64 and the digits "
            "dataset were removed to make the run affordable; the per-run "
            "optimiser budget (popsize 8, maxiter 60, scaled with dimension) "
            "was left unchanged so the gradient-free arm is not starved. "
            "Claim 1.10 therefore covers fan-in 4 to 32 only."
        ),
        "platform": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "processor": platform.processor(),
        },
        "a_gradient_scale": grads,
        "b_landscape": land,
        "c_controlled_fan_in": synthetic,
        "d_real_datasets": real,
        "wall_clock_seconds": time.perf_counter() - started,
    }
    out = ROOT / "experiments" / "results" / "e21_fanin_scaling.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {out}  ({payload['wall_clock_seconds']:.0f}s)")


if __name__ == "__main__":
    main()
