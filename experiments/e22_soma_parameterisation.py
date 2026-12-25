"""The soma threshold cannot be reached by adding to it.

E21 set out to test whether gradients were the obstacle at high fan-in, and its
first measurement refuted the mechanism it was registered on: the branch output
falls 75 orders of magnitude from 4 inputs to 64, but the median gradient does
not fall at all. The forward pass works in log space and the soma normalises
the branch weight by `log v`, so the geometric decay cancels before it reaches
a synapse. The registered story was wrong.

What is actually wrong is the soma threshold, and it is three lines:

    soma_pre = k_soma * (log v - log theta)
    grad_theta = -(d_pre * k_soma / theta).sum()
    theta = clip(theta + velocity_theta, 1e-6, n_branches)

`log v` falls about linearly with fan-in -- -2.6 at 4 inputs, -28 at 16, -129
at 64 -- so a soma anywhere near its active region needs `theta` near `exp` of
that: 7.1e-02, 7.1e-13, 1.0e-56. The clip floor is 1e-6, which is already above
what 16 inputs need. And the gradient divides by `theta`, so as the step drives
it toward that floor the step itself explodes, pins it there, and takes the rest
of the update with it.

This measures three things:

A. What the soma sees at each fan-in, against the floor it is clipped to.
B. Whether taking the step on `log theta` instead changes the outcome, on a
   task where fan-in is the only thing that varies.
C. Whether E19's finding -- that removing the branch product raises AUC --
   survives the change, on 30 real features.

C is the one with something to lose. If the penalty vanished, E19 measured a
parameterisation artefact and ADR-0071 would need withdrawing.

Run (needs the training environment):
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\e22_soma_parameterisation.py
"""

from __future__ import annotations

import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.datasets import load_breast_cancer
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.dnm import DendriticNeuron, DNMConfig

_spec = importlib.util.spec_from_file_location(
    "e19", str(ROOT / "experiments" / "e19_compartment_ablation.py")
)
e19 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e19)

SEED_BASE = 20261225
N_BRANCHES = 4
FAN_INS = (4, 8, 16, 32, 64)
CLIP_FLOOR = 1e-6
"""The floor in dnm.py's update. Restated here so a change there shows up as a
failing comparison rather than as a silently different conclusion."""


def conjunction(n: int, fan_in: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.0, 1.0, size=(n, fan_in))
    return x, ((x[:, 0] > 0.5) & (x[:, 1] > 0.5)).astype(float)


def auc(neuron, x, y) -> float:
    p = neuron.predict_proba(x)
    #: A constant output is chance, not an error. Scoring it any other way
    #: would hide the exact failure this experiment is about.
    return 0.5 if float(np.ptp(p)) < 1e-12 else float(roc_auc_score(y, p))


# --- A. what the soma sees -------------------------------------------------


def soma_demand() -> list[dict]:
    rows = []
    for fan_in in FAN_INS:
        rng = np.random.default_rng(SEED_BASE)
        x = rng.uniform(0.0, 1.0, size=(256, fan_in))
        neuron = DendriticNeuron(
            DNMConfig(n_features=fan_in, n_branches=N_BRANCHES, seed=SEED_BASE)
        )
        cache = neuron.forward(x)
        log_v = float(np.median(np.log(np.clip(cache.v, 1e-320, None))))
        needed = float(np.exp(log_v))
        rows.append(
            {
                "fan_in": fan_in,
                "median_log_v": log_v,
                "median_soma_pre": float(np.median(cache.soma_pre)),
                "output_dynamic_range": float(np.ptp(cache.output)),
                "theta_needed": needed,
                "reachable_under_clip_floor": bool(needed >= CLIP_FLOOR),
            }
        )
    return rows


# --- B. the same task at every fan-in --------------------------------------


def parameterisation_sweep(seeds: int = 3) -> list[dict]:
    rows = []
    for fan_in in FAN_INS:
        row: dict = {"fan_in": fan_in, "seeds": seeds}
        for mode, name in ((False, "linear"), (True, "log")):
            scores, thetas = [], []
            for s in range(seeds):
                x, y = conjunction(400, fan_in, SEED_BASE + s)
                x_tr, x_te, y_tr, y_te = train_test_split(
                    x, y, test_size=0.3, random_state=s, stratify=y
                )
                neuron = DendriticNeuron(
                    DNMConfig(
                        n_features=fan_in,
                        n_branches=N_BRANCHES,
                        seed=SEED_BASE + s,
                        log_theta=mode,
                    )
                )
                neuron.fit(x_tr, y_tr)
                scores.append(auc(neuron, x_te, y_te))
                thetas.append(neuron.theta)
            row[f"{name}_mean"] = float(np.mean(scores))
            row[f"{name}_std"] = float(np.std(scores))
            row[f"{name}_final_theta_median"] = float(np.median(thetas))
        row["change"] = row["log_mean"] - row["linear_mean"]
        rows.append(row)
    return rows


# --- C. does E19's finding survive? ----------------------------------------


def branch_penalty(seeds: int = 5) -> dict:
    X, y = load_breast_cancer(return_X_y=True)
    lo, hi = X.min(0), X.max(0)
    X = (X - lo) / np.where(hi - lo == 0, 1, hi - lo)
    y = y.astype(float)

    result: dict = {
        "dataset": "breast_cancer_wisconsin",
        "fan_in": int(X.shape[1]),
        "n_samples": int(X.shape[0]),
        "seeds": seeds,
    }
    for arm in ("full", "sum-branch"):
        for mode, name in ((False, "linear"), (True, "log")):
            scores = []
            for s in range(seeds):
                x_tr, x_te, y_tr, y_te = train_test_split(
                    X, y, test_size=0.3, random_state=s, stratify=y
                )
                neuron = e19.AblatedNeuron(
                    DNMConfig(
                        n_features=X.shape[1],
                        n_branches=N_BRANCHES,
                        seed=SEED_BASE + s,
                        log_theta=mode,
                    ),
                    arm,
                )
                neuron.fit(x_tr, y_tr)
                scores.append(auc(neuron, x_te, y_te))
            result[f"{arm}__{name}_mean"] = float(np.mean(scores))
            result[f"{arm}__{name}_std"] = float(np.std(scores))

    for name in ("linear", "log"):
        result[f"penalty_{name}"] = (
            result[f"sum-branch__{name}_mean"] - result[f"full__{name}_mean"]
        )
    result["penalty_explained_by_parameterisation"] = (
        result["penalty_linear"] - result["penalty_log"]
    )
    return result


def main() -> None:
    started = time.perf_counter()

    print("A. what the soma needs, against the 1e-6 clip floor")
    demand = soma_demand()
    for r in demand:
        verdict = "reachable" if r["reachable_under_clip_floor"] else "BELOW THE FLOOR"
        print(
            f"   fan_in {r['fan_in']:3d}  log v {r['median_log_v']:8.2f}"
            f"  output range {r['output_dynamic_range']:.3e}"
            f"  theta needed {r['theta_needed']:.2e}  {verdict}"
        )

    print("\nB. linear against logarithmic steps, same task at every fan-in")
    sweep = parameterisation_sweep()
    for r in sweep:
        print(
            f"   fan_in {r['fan_in']:3d}  linear {r['linear_mean']:.3f}"
            f"  log {r['log_mean']:.3f}  change {r['change']:+.3f}"
        )

    print("\nC. does E19's branch-product penalty survive the change?")
    penalty = branch_penalty()
    for arm in ("full", "sum-branch"):
        print(
            f"   {arm:>12}  linear {penalty[f'{arm}__linear_mean']:.3f}"
            f" +- {penalty[f'{arm}__linear_std']:.3f}"
            f"   log {penalty[f'{arm}__log_mean']:.3f}"
            f" +- {penalty[f'{arm}__log_std']:.3f}"
        )
    print(f"   penalty with linear theta {penalty['penalty_linear']:+.3f}")
    print(f"   penalty with log theta    {penalty['penalty_log']:+.3f}")
    print(
        "   explained by parameterisation "
        f"{penalty['penalty_explained_by_parameterisation']:+.3f}"
    )

    payload = {
        "experiment": "e22_soma_parameterisation",
        "provenance": "measured",
        "seed_base": SEED_BASE,
        "n_branches": N_BRANCHES,
        "clip_floor_in_dnm": CLIP_FLOOR,
        "platform": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "processor": platform.processor(),
        },
        "a_soma_demand": demand,
        "b_parameterisation_sweep": sweep,
        "c_branch_penalty": penalty,
        "wall_clock_seconds": time.perf_counter() - started,
    }
    out = ROOT / "experiments" / "results" / "e22_soma_parameterisation.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {out}  ({payload['wall_clock_seconds']:.0f}s)")


if __name__ == "__main__":
    main()
