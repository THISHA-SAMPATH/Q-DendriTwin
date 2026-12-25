"""Does each dendritic compartment earn its place? A structural ablation.

Claim 1.7 asks whether "ablation of synaptic gate / branch product / membrane
sum each degrades performance measurably". It has sat at NOT TESTED because the
ablation this project already had -- `m3_busi_ablation.py` -- varies the
**input**: shape features withheld, oracle masks against predicted masks. That
is a useful experiment and it answers a different question. Nothing had ever
removed a compartment.

The model has three structural compartments between the features and the
output (`backend/modules/dendritic/dnm.py`):

1. **The synaptic gate.** `y = sigmoid(k_syn * (w*x - q))`, one saturating
   gate per (branch, feature). This is what makes a synapse behave like a
   Boolean literal, and it is why the extracted rules are faithful.
2. **The dendritic branch product.** `z_j = prod_i y_ij`, a soft AND: a branch
   fires only when every one of its synapses does.
3. **The membrane sum.** `v = sum_j z_j`, a soft OR: any branch can carry the
   soma. Computed as `logsumexp` over `log z`, which is the same sum in log
   space.

Each ablation replaces exactly one of them with a structure-free equivalent of
**identical parameter count**, so a drop is attributable to the structure and
not to capacity:

| arm | change | what it removes |
|---|---|---|
| `full` | -- | nothing; the architecture as served |
| `linear-synapse` | `y = clip(0.25a + 0.5)` | saturation. The sigmoid's
  first-order Taylor expansion at 0: same range, same parameters, no
  threshold behaviour |
| `sum-branch` | `z_j = mean_i y_ij` | the conjunction. A branch now averages
  its synapses instead of requiring all of them |
| `max-membrane` | `v = max_j z_j` | the disjunction. Only the strongest
  branch reaches the soma; branches stop combining |

Trained and evaluated on the real BUSI condition-C features -- U-Net predicted
masks, the representation the served classifier actually uses (ADR-0017) -- on
the committed group-aware split, over the same eight seeds the checkpoint
selected from. Not synthetic phantoms: `m3_dendritic.py` is explicit that its
label is a two-term DNF the dendritic model represents natively, so an ablation
there would be biased toward finding the compartments useful.

Every ablated backward pass is checked against finite differences before it is
trained, and the check is recorded in the result file. A hand-derived gradient
that is quietly wrong would produce an undertrained arm and a confident,
meaningless "the compartment matters".

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\e19_compartment_ablation.py
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.dnm import (
    DendriticNeuron,
    DNMConfig,
    ForwardCache,
    binary_cross_entropy_from_logits,
    sigmoid,
    softplus,
)
from modules.dendritic.features import FEATURE_SPECS
from modules.dendritic.metrics import (
    balanced_accuracy,
    bootstrap_mean_interval,
    roc_auc,
)

ARMS = ("full", "linear-synapse", "sum-branch", "max-membrane")
CANDIDATE_SEEDS = (0, 1, 2, 3, 4, 5, 6, 7)
SEED_BASE = 20261222
EPS = 1e-9


def logsumexp(values: np.ndarray, axis: int) -> np.ndarray:
    peak = values.max(axis=axis, keepdims=True)
    return (peak + np.log(np.exp(values - peak).sum(axis=axis, keepdims=True))).squeeze(axis)


class AblatedNeuron(DendriticNeuron):
    """One compartment replaced, every parameter kept.

    Subclassing rather than branching inside the production class on purpose:
    the served model must not grow an `if ablation:` in its forward pass to
    satisfy an experiment.
    """

    def __init__(self, config: DNMConfig, arm: str) -> None:
        if arm not in ARMS:
            raise ValueError(f"unknown arm {arm!r}")
        super().__init__(config)
        self.arm = arm

    # -- forward ------------------------------------------------------------

    def forward(self, x: np.ndarray) -> ForwardCache:
        cfg = self.config
        a = cfg.k_syn * (self.w[None, :, :] * x[:, None, :] - self.q[None, :, :])

        if self.arm == "linear-synapse":
            raw = 0.25 * a + 0.5
            y = np.clip(raw, EPS, 1.0)
            log_y = np.log(y)
        else:
            y = sigmoid(a)
            log_y = -softplus(-a)

        if self.arm == "sum-branch":
            z = y.mean(axis=2)
            log_z = np.log(np.clip(z, EPS, None))
        else:
            log_z = log_y.sum(axis=2)

        if self.arm == "max-membrane":
            log_v = log_z.max(axis=1)
            hottest = log_z.argmax(axis=1)
            branch_weight = np.zeros_like(log_z)
            branch_weight[np.arange(log_z.shape[0]), hottest] = 1.0
        else:
            log_v = logsumexp(log_z, axis=1)
            branch_weight = np.exp(log_z - log_v[:, None])

        v = np.exp(np.clip(log_v, -700.0, 700.0))
        soma_pre = cfg.k_soma * (log_v - np.log(max(self.theta, 1e-12)))

        return ForwardCache(
            x=x,
            a=a,
            y=y,
            log_z=log_z,
            v=v,
            output=sigmoid(soma_pre),
            soma_pre=soma_pre,
            branch_weight=branch_weight,
        )

    # -- backward -----------------------------------------------------------

    def gradients(self, cache: ForwardCache, target: np.ndarray) -> tuple:
        cfg = self.config
        n = target.shape[0]

        d_pre = (cache.output - target) / n
        d_log_z = d_pre[:, None] * cfg.k_soma * cache.branch_weight

        if self.arm == "linear-synapse":
            #: y = clip(0.25a + 0.5); dy/da = 0.25 inside the clip, 0 outside.
            raw = 0.25 * cache.a + 0.5
            live = (raw > EPS) & (raw < 1.0)
            dy_da = np.where(live, 0.25, 0.0)
            dlog_y_da = dy_da / cache.y
        else:
            dy_da = cache.y * (1.0 - cache.y)
            dlog_y_da = 1.0 - cache.y

        if self.arm == "sum-branch":
            #: z_j = mean_i y_ij, so dlog z_j/da_ij = (dy/da) / (N * z_j).
            n_features = cache.y.shape[2]
            z = np.exp(np.clip(cache.log_z, -700.0, 700.0))
            d_a = d_log_z[:, :, None] * dy_da / (n_features * z[:, :, None])
        else:
            d_a = d_log_z[:, :, None] * dlog_y_da

        grad_w = cfg.k_syn * np.einsum("nji,ni->ji", d_a, cache.x)
        grad_q = -cfg.k_syn * d_a.sum(axis=0)
        if cfg.l1_synapse:
            grad_w = grad_w + cfg.l1_synapse * np.sign(self.w)
        grad_theta = float(-(d_pre * cfg.k_soma / max(self.theta, 1e-12)).sum())
        return grad_w, grad_q, grad_theta


def gradient_check(arm: str, rng: np.random.Generator) -> dict:
    """Finite differences against the analytic gradient, on random data.

    A wrong backward pass trains badly and then looks like evidence that the
    compartment mattered. This is the guard against reporting that.
    """
    n_features, n_samples = 6, 24
    model = AblatedNeuron(DNMConfig(n_features=n_features, n_branches=4, seed=7), arm)
    x = rng.random((n_samples, n_features))
    target = (rng.random(n_samples) > 0.5).astype(np.float64)

    cache = model.forward(x)
    grad_w, grad_q, grad_theta = model.gradients(cache, target)

    def loss() -> float:
        return float(binary_cross_entropy_from_logits(model.forward(x).soma_pre, target))

    step = 1e-6
    worst = 0.0
    checked = 0
    for name, grad, param in (("w", grad_w, model.w), ("q", grad_q, model.q)):
        #: A sample of coordinates: the full Jacobian is not needed to catch a
        #: sign error or a missing factor, and each probe costs two forwards.
        for _ in range(12):
            j = int(rng.integers(param.shape[0]))
            i = int(rng.integers(param.shape[1]))
            original = param[j, i]
            param[j, i] = original + step
            high = loss()
            param[j, i] = original - step
            low = loss()
            param[j, i] = original
            numeric = (high - low) / (2 * step)
            analytic = float(grad[j, i])
            scale = max(1.0, abs(numeric), abs(analytic))
            worst = max(worst, abs(numeric - analytic) / scale)
            checked += 1
        del name

    original = model.theta
    model.theta = original + step
    high = loss()
    model.theta = original - step
    low = loss()
    model.theta = original
    numeric = (high - low) / (2 * step)
    scale = max(1.0, abs(numeric), abs(grad_theta))
    worst = max(worst, abs(numeric - grad_theta) / scale)
    checked += 1

    return {"arm": arm, "coordinates_checked": checked, "worst_relative_error": worst}


def scale(rows: np.ndarray, calibration: dict) -> np.ndarray:
    """The checkpoint's own feature scaling, so the arms see what it saw."""
    out = np.zeros_like(rows)
    for index, spec in enumerate(FEATURE_SPECS):
        low, high = calibration[spec.name]["low"], calibration[spec.name]["high"]
        span = high - low
        column = np.nan_to_num(rows[:, index], nan=low, posinf=high, neginf=low)
        out[:, index] = np.clip((column - low) / span, 0.0, 1.0) if span > 0 else 0.0
    return out


def load_data() -> dict:
    cache = np.load(ROOT / "experiments" / "cache" / "busi_features_condition_c.npz")
    splits = json.loads(
        (ROOT / "experiments" / "results" / "m3_busi_splits.json").read_text(encoding="utf-8")
    )
    ablation = json.loads(
        (ROOT / "experiments" / "results" / "m3_busi_ablation.json").read_text(encoding="utf-8")
    )
    calibration = ablation["calibration_predicted"]

    where = {record["stem"]: record["split"] for record in splits["records"]}
    stems = [str(s) for s in cache["stems"]]
    x_all = scale(cache["x"], calibration)
    y_all = cache["y"].astype(np.float64)

    out = {}
    for split in ("train", "validation", "test"):
        index = [i for i, stem in enumerate(stems) if where.get(stem) == split]
        out[split] = (x_all[index], y_all[index])
    return out


def best_threshold(y: np.ndarray, score: np.ndarray) -> float:
    """The cut that maximises balanced accuracy, chosen on validation only.

    Needed because the arms are not on an equal footing at a fixed 0.5. Each
    one changes the scale of `v`, and the soma reads `log v - log theta`, so
    replacing a product of eighteen gates with their mean moves the whole
    distribution of outputs. Two arms saturate above 0.5 and score exactly
    0.5000 balanced accuracy at the default cut while ranking perfectly well.
    Judging them there would measure the mismatch, not the compartment.

    ROC AUC is threshold-free and is the primary metric for that reason; this
    is reported beside it so the arms can also be compared as decisions.
    """
    candidates = np.unique(np.clip(score, 1e-6, 1 - 1e-6))
    if candidates.size > 256:
        candidates = np.quantile(candidates, np.linspace(0.0, 1.0, 256))
    best, best_score = 0.5, -1.0
    for cut in candidates:
        value = balanced_accuracy(y, (score >= cut).astype(np.int_))
        if value > best_score:
            best, best_score = float(cut), float(value)
    return best


def evaluate(
    model: AblatedNeuron,
    x: np.ndarray,
    y: np.ndarray,
    *,
    threshold: float,
) -> dict:
    score = model.predict_proba(x)
    return {
        "roc_auc": float(roc_auc(y, score)),
        "balanced_accuracy_at_half": float(
            balanced_accuracy(y, (score >= 0.5).astype(np.int_))
        ),
        "balanced_accuracy_tuned": float(
            balanced_accuracy(y, (score >= threshold).astype(np.int_))
        ),
        "threshold": threshold,
        "score_min": float(score.min()),
        "score_max": float(score.max()),
        "positive_rate": float(y.mean()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(ROOT / "experiments" / "results" / "e19_compartment_ablation.json"),
    )
    args = parser.parse_args()
    started = time.perf_counter()

    rng = np.random.default_rng(SEED_BASE)
    checks = [gradient_check(arm, rng) for arm in ARMS]
    worst = max(c["worst_relative_error"] for c in checks)
    for check in checks:
        error = check["worst_relative_error"]
        print(f"gradient check {check['arm']:>15}: worst rel. error {error:.2e}")
    if worst > 1e-4:
        print(
            "\nREFUSING TO REPORT: a backward pass disagrees with finite "
            f"differences ({worst:.2e})."
        )
        return 2

    data = load_data()
    x_train, y_train = data["train"]
    x_val, y_val = data["validation"]
    x_test, y_test = data["test"]
    n_features = x_train.shape[1]
    print(
        f"\ntrain {x_train.shape[0]} / validation {data['validation'][0].shape[0]} / "
        f"test {x_test.shape[0]} scans, {n_features} features"
    )

    arms: dict[str, dict] = {}
    for arm in ARMS:
        per_seed = []
        for seed in CANDIDATE_SEEDS:
            model = AblatedNeuron(
                DNMConfig(n_features=n_features, seed=SEED_BASE + seed), arm
            )
            model.fit(x_train, y_train)
            #: Chosen on validation, applied to test. The test split is never
            #: consulted to pick it.
            cut = best_threshold(y_val, model.predict_proba(x_val))
            per_seed.append(
                {"seed": seed, **evaluate(model, x_test, y_test, threshold=cut)}
            )
        aucs = [r["roc_auc"] for r in per_seed]
        tuned = [r["balanced_accuracy_tuned"] for r in per_seed]
        at_half = [r["balanced_accuracy_at_half"] for r in per_seed]
        arms[arm] = {
            "per_seed": per_seed,
            "mean_roc_auc": statistics.fmean(aucs),
            "median_roc_auc": statistics.median(aucs),
            "mean_balanced_accuracy_tuned": statistics.fmean(tuned),
            "mean_balanced_accuracy_at_half": statistics.fmean(at_half),
        }
        print(
            f"  {arm:>15}: mean AUC {arms[arm]['mean_roc_auc']:.4f}  "
            f"balanced acc {arms[arm]['mean_balanced_accuracy_tuned']:.4f} tuned, "
            f"{arms[arm]['mean_balanced_accuracy_at_half']:.4f} at 0.5"
        )

    baseline = arms["full"]
    comparisons = {}
    for arm in ARMS:
        if arm == "full":
            continue
        paired = [
            baseline["per_seed"][i]["roc_auc"] - arms[arm]["per_seed"][i]["roc_auc"]
            for i in range(len(CANDIDATE_SEEDS))
        ]
        interval = bootstrap_mean_interval(np.asarray(paired), seed=SEED_BASE)
        comparisons[arm] = {
            "paired_auc_drop": paired,
            "mean_auc_drop": statistics.fmean(paired),
            "ci_low": float(interval.low),
            "ci_high": float(interval.high),
            "seeds_degraded": sum(1 for d in paired if d > 0),
            "n_seeds": len(paired),
            "excludes_zero": bool(interval.low > 0 or interval.high < 0),
        }
        c = comparisons[arm]
        print(
            f"  full - {arm:>15}: mean AUC drop {c['mean_auc_drop']:+.4f} "
            f"[{c['ci_low']:+.4f}, {c['ci_high']:+.4f}], "
            f"degraded in {c['seeds_degraded']}/{c['n_seeds']} seeds"
        )

    degrade = {a: comparisons[a]["excludes_zero"] and comparisons[a]["mean_auc_drop"] > 0
               for a in comparisons}
    payload = {
        "experiment": "e19_compartment_ablation",
        "claim": "1.7",
        "provenance": "MEASURED",
        "dataset": {
            "name": "BUSI, condition C (U-Net predicted masks)",
            "split": "experiments/results/m3_busi_splits.json (group-aware, ADR-0016)",
            "train": int(x_train.shape[0]),
            "test": int(x_test.shape[0]),
            "features": int(n_features),
        },
        "configuration": {
            "arms": list(ARMS),
            "seeds": list(CANDIDATE_SEEDS),
            "seed_base": SEED_BASE,
            "parameters_per_arm": int(2 * 8 * n_features + 1),
        },
        "gradient_checks": checks,
        "arms": arms,
        "comparisons": comparisons,
        "findings": {
            "compartments_that_degrade_when_removed": [a for a, ok in degrade.items() if ok],
            "compartments_that_do_not": [a for a, ok in degrade.items() if not ok],
            "claim_1_7_holds": all(degrade.values()),
            "note": (
                "A compartment counts as contributing when removing it lowers mean "
                "paired test ROC AUC and the bootstrap interval on the paired "
                "difference excludes zero. Every arm has the same parameter count, "
                "so a drop is structural."
            ),
        },
        "runtime_seconds": time.perf_counter() - started,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    f = payload["findings"]
    print(f"\nclaim 1.7 holds for every compartment: {f['claim_1_7_holds']}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
