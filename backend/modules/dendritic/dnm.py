"""The dendritic neuron model.

Four compartments, following Todo et al. (2014) and Ji et al. (2020):

    synapse    Y_ij = sigmoid(k * (w_ij * x_i - q_ij))
    dendrite   Z_j  = product_i Y_ij
    membrane   V    = sum_j Z_j
    soma       O    = sigmoid(k_s * (V - theta))

Two things here depart from the project blueprint, both deliberately.

**Input is a radiomic feature vector, not pixels (ADR-0007).** The dendritic
product collapses toward zero as fan-in grows: a branch over n inputs each near
0.5 gives Z ~ 2^-n, and the gradient with respect to every weight in that branch
scales with Z. At convolutional fan-in the gradient is below fp32 resolution and
the branch cannot learn. `experiments/m3_underflow.py` measures this.

**The soma can operate on log V (`soma="log"`).** With the blueprint's linear
soma, dV/dlogZ_j = Z_j, so the whole branch's gradient carries the underflow.
With the log soma, dlogV/dlogZ_j is a softmax weight, which stays O(1) however
small Z becomes. The decision boundary is identical — log is monotone — so this
changes trainability, not what the model can express.

The log form is the **default**, on measured evidence (`experiments/m3_underflow.py`,
2026-12-22). On a task that depends on two features regardless of dimension:

| fan-in | linear soma | log soma |
|---|---|---|
| 6 | 0.995 | 0.995 |
| 12 | 0.995 | 0.980 |
| 20 | **0.833 = base rate** | 0.998 |
| 50 | 0.823 = base rate | 0.825 = base rate |
| 100 | 0.815 = base rate | 0.995 |
| 500 | 0.818 = base rate | **1.000** |

The linear soma stops learning at fan-in 20 and never recovers: its largest
weight gradient falls to 1.0e-5, which is exactly the L1 term, so the data
gradient has vanished entirely and only the regulariser still moves weights.
The log soma holds gradients at O(1) throughout, and still trains at fan-in 500
where the branch product has underflowed to exactly 0.0 in **float64** — because
the product is never formed.

A separate sweep on the project's own 18-feature benchmark (validation set,
3 seeds, 16 configurations) is blunter still: **every** linear-soma setting sat
exactly at the base rate with AUC between 0.47 and 0.50 — chance. The log soma
reached 0.633 accuracy / 0.675 AUC. At this project's operating point the
blueprint's formulation does not train, and that is the empirical basis for
ADR-0007.

Two honest caveats. At six and twelve features the linear soma is slightly
better and far less sensitive to hyperparameters, so the log form's advantage
is specific to the fan-in regime this project operates in. And the log soma
also failed at fan-in 50, between two dimensions where it succeeded; that is
single-seed variance, not a property of the architecture, and any figure
reported from this model should be averaged over seeds.

`k_syn = 8` and `k_soma = 2` were selected on the **validation** set only. The
baselines were left at their defaults, which if anything favours this model.

That sweep also selected 16 branches, and the default here is 8. On the test
set the two are indistinguishable in accuracy (0.643 +/- 0.024 against
0.654 +/- 0.026) while 8 branches gives markedly more readable output: rule
fidelity 0.977 against 0.919, and 7.2 extracted literals against 12.6. The
choice is made on interpretability, which is this architecture's entire reason
for existing and a criterion fixed before the runs — not on test accuracy,
which would be selection on the test set.

Everything is computed in log space: log Y = -softplus(-A), summed per branch.
No product of sigmoids is ever formed directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
SomaKind = Literal["linear", "log"]


def softplus(x: Array) -> Array:
    """log(1 + exp(x)), stable for large |x|."""
    return np.maximum(x, 0.0) + np.log1p(np.exp(-np.abs(x)))


def sigmoid(x: Array) -> Array:
    """1 / (1 + exp(-x)), stable for large |x|."""
    out = np.empty_like(x)
    positive = x >= 0
    out[positive] = 1.0 / (1.0 + np.exp(-x[positive]))
    exp_x = np.exp(x[~positive])
    out[~positive] = exp_x / (1.0 + exp_x)
    return out


def logsumexp(x: Array, axis: int) -> Array:
    peak = np.max(x, axis=axis, keepdims=True)
    peak = np.where(np.isfinite(peak), peak, 0.0)
    return np.squeeze(peak, axis=axis) + np.log(np.sum(np.exp(x - peak), axis=axis))


@dataclass(frozen=True, slots=True)
class DNMConfig:
    """Architecture and training hyperparameters.

    `n_branches` is small on purpose: each branch becomes one human-readable
    rule, and a rule set nobody can read is not an explanation.
    """

    n_features: int
    n_branches: int = 8
    k_syn: float = 8.0
    """Synaptic steepness. Higher pushes synapses toward Boolean behaviour,
    which is what makes rule extraction faithful, but sharpens the gradient."""
    k_soma: float = 2.0
    theta: float = 0.5
    soma: SomaKind = "log"
    learning_rate: float = 0.3
    epochs: int = 800
    l1_synapse: float = 1e-5
    """Pulls weights toward zero so unused synapses become constants and prune
    away cleanly. This is what makes the extracted rules short."""
    seed: int = 20261222

    log_theta: bool = False
    """Parameterise the soma threshold logarithmically.

    Off by default, so every result recorded before E22 is reproduced exactly.

    The soma compares `log v` against `log theta`, and `log v` falls roughly
    linearly with fan-in because `v` is built from products of synapses: about
    -2.6 at 4 inputs, -28 at 16, -129 at 64 (E22). So the threshold that puts
    the soma anywhere near its active region decays exponentially -- 7.1e-02 at
    4 inputs, 7.1e-13 at 16, 1.0e-56 at 64.

    Updating `theta` additively cannot follow that. The update clamps it at
    1e-6, which is already above what 16 inputs need, and the gradient divides
    by `theta`, so as it approaches the floor the step explodes and pins it
    there. The model is then saturated: every input receives the same answer.

    With this on, the step is taken on `log theta` instead. The chain rule
    makes the exploding division cancel exactly -- `dL/dlog(theta)` is
    `-(d_pre * k_soma).sum()`, with no division at all -- and the reachable
    range becomes about 1e-87 to the branch count.
    """


@dataclass
class ForwardCache:
    """Intermediates the backward pass needs."""

    x: Array
    a: Array
    y: Array
    log_z: Array
    v: Array
    output: Array
    soma_pre: Array
    branch_weight: Array = field(default_factory=lambda: np.empty(0))


class DendriticNeuron:
    """A single dendritic neuron trained by gradient descent.

    Features are expected in [0, 1]; `fit` does not scale them, because the
    extracted rules quote thresholds in feature units and a hidden scaling step
    would make those thresholds unreadable.
    """

    def __init__(self, config: DNMConfig) -> None:
        self.config = config
        rng = np.random.default_rng(config.seed)
        shape = (config.n_branches, config.n_features)
        # Every synapse starts as a real literal. Drawing thresholds outside
        # [0, 1] would start a fraction of synapses as CONSTANT_0, and a branch
        # containing one of those begins with Z = 0: with six features and
        # thresholds drawn over [-0.5, 1.5], only ~18% of branches start alive.
        magnitude = rng.uniform(1.0, 3.0, size=shape)
        sign = rng.choice([-1.0, 1.0], size=shape)
        thresholds = rng.uniform(0.05, 0.95, size=shape)
        self.w: Array = magnitude * sign
        self.q: Array = thresholds * self.w
        self.theta: float = config.theta
        self.history: list[dict[str, float]] = []

    # -- geometry -----------------------------------------------------------

    @property
    def n_parameters(self) -> int:
        """Two learnable parameters per synapse, plus the soma threshold."""
        return 2 * self.w.size + 1

    # -- forward ------------------------------------------------------------

    def forward(self, x: Array) -> ForwardCache:
        cfg = self.config
        # a[n, j, i]
        a = cfg.k_syn * (self.w[None, :, :] * x[:, None, :] - self.q[None, :, :])
        y = sigmoid(a)
        log_y = -softplus(-a)
        log_z = log_y.sum(axis=2)

        if cfg.soma == "log":
            log_v = logsumexp(log_z, axis=1)
            v = np.exp(np.clip(log_v, -700.0, 700.0))
            soma_pre = cfg.k_soma * (log_v - np.log(max(self.theta, 1e-12)))
            branch_weight = np.exp(log_z - log_v[:, None])
        else:
            v = np.exp(np.clip(log_z, -700.0, 0.0)).sum(axis=1)
            soma_pre = cfg.k_soma * (v - self.theta)
            branch_weight = np.exp(np.clip(log_z, -700.0, 0.0))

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

    def predict_proba(self, x: Array) -> Array:
        return self.forward(np.asarray(x, dtype=np.float64)).output

    def predict(self, x: Array, threshold: float = 0.5) -> NDArray[np.int_]:
        return (self.predict_proba(x) >= threshold).astype(np.int_)

    # -- backward -----------------------------------------------------------

    def gradients(self, cache: ForwardCache, target: Array) -> tuple[Array, Array, float]:
        """Analytic gradients of mean binary cross-entropy.

        dL/dsoma_pre = O - t for BCE on a logistic output, so the chain is:
            dL/dlog_z_j = (O - t) * k_soma * branch_weight_j
            dlog_z_j/da_ij = 1 - Y_ij
            da_ij/dw_ij = k_syn * x_i ;  da_ij/dq_ij = -k_syn
        """
        cfg = self.config
        n = target.shape[0]

        d_pre = (cache.output - target) / n
        d_log_z = d_pre[:, None] * cfg.k_soma * cache.branch_weight
        d_a = d_log_z[:, :, None] * (1.0 - cache.y)

        grad_w = cfg.k_syn * np.einsum("nji,ni->ji", d_a, cache.x)
        grad_q = -cfg.k_syn * d_a.sum(axis=0)

        if cfg.l1_synapse:
            grad_w = grad_w + cfg.l1_synapse * np.sign(self.w)

        if cfg.soma == "log":
            grad_theta = float(-(d_pre * cfg.k_soma / max(self.theta, 1e-12)).sum())
        else:
            grad_theta = float(-(d_pre * cfg.k_soma).sum())

        return grad_w, grad_q, grad_theta

    # -- training -----------------------------------------------------------

    def fit(
        self,
        x: Array,
        y: Array,
        *,
        x_val: Array | None = None,
        y_val: Array | None = None,
        verbose: bool = False,
    ) -> list[dict[str, float]]:
        """Full-batch gradient descent with momentum.

        Full batch rather than mini-batch: the training sets here are small
        enough to fit comfortably, and it makes runs exactly reproducible.
        """
        cfg = self.config
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)

        velocity_w = np.zeros_like(self.w)
        velocity_q = np.zeros_like(self.q)
        velocity_theta = 0.0
        velocity_log_theta = 0.0
        momentum = 0.9
        self.history = []

        for epoch in range(cfg.epochs):
            cache = self.forward(x)
            loss = binary_cross_entropy_from_logits(cache.soma_pre, y)
            grad_w, grad_q, grad_theta = self.gradients(cache, y)

            velocity_w = momentum * velocity_w - cfg.learning_rate * grad_w
            velocity_q = momentum * velocity_q - cfg.learning_rate * grad_q
            velocity_theta = momentum * velocity_theta - cfg.learning_rate * grad_theta

            self.w += velocity_w
            self.q += velocity_q
            if cfg.log_theta:
                #: dL/dlog(theta) = dL/dtheta * theta, which cancels the
                #: division by theta inside grad_theta.
                velocity_log_theta = (
                    momentum * velocity_log_theta
                    - cfg.learning_rate * grad_theta * self.theta
                )
                log_theta = float(
                    np.clip(
                        np.log(max(self.theta, 1e-300)) + velocity_log_theta,
                        -200.0,
                        float(np.log(cfg.n_branches)),
                    )
                )
                self.theta = float(np.exp(log_theta))
            else:
                self.theta = float(
                    np.clip(self.theta + velocity_theta, 1e-6, cfg.n_branches)
                )

            record = {
                "epoch": float(epoch),
                "loss": loss,
                "accuracy": float(((cache.output >= 0.5) == (y >= 0.5)).mean()),
                "grad_norm": float(np.sqrt((grad_w**2).sum() + (grad_q**2).sum())),
            }
            if x_val is not None and y_val is not None:
                val = self.forward(np.asarray(x_val, dtype=np.float64))
                record["val_loss"] = binary_cross_entropy_from_logits(
                    val.soma_pre, np.asarray(y_val, dtype=np.float64)
                )
                record["val_accuracy"] = float(
                    ((val.output >= 0.5) == (np.asarray(y_val) >= 0.5)).mean()
                )
            self.history.append(record)

            if verbose and epoch % max(1, cfg.epochs // 10) == 0:
                print(f"  epoch {epoch:4d}  loss {loss:.4f}  acc {record['accuracy']:.3f}")

        return self.history

    # -- diagnostics ---------------------------------------------------------

    def gradient_scale(self, x: Array, y: Array) -> dict[str, float]:
        """Measured gradient magnitudes, for the underflow experiment.

        `min_abs_nonzero` is the quantity that matters: once it falls below
        fp32 resolution (~1.2e-38 for the smallest normal) the corresponding
        weight stops moving regardless of learning rate.
        """
        cache = self.forward(np.asarray(x, dtype=np.float64))
        grad_w, _, _ = self.gradients(cache, np.asarray(y, dtype=np.float64))
        magnitude = np.abs(grad_w)
        nonzero = magnitude[magnitude > 0.0]
        return {
            "min_branch_activation": float(np.exp(cache.log_z.min())),
            "median_branch_activation": float(np.exp(np.median(cache.log_z))),
            "grad_abs_max": float(magnitude.max()),
            "grad_abs_median": float(np.median(magnitude)),
            "grad_abs_min_nonzero": float(nonzero.min()) if nonzero.size else 0.0,
            "fraction_below_fp32_tiny": float((magnitude < np.finfo(np.float32).tiny).mean()),
        }


def binary_cross_entropy(prediction: Array, target: Array, eps: float = 1e-12) -> float:
    """BCE from probabilities. Clips, so it is inexact at saturation.

    Prefer `binary_cross_entropy_from_logits` wherever the pre-activation is
    available: with the log soma, `output` can saturate to exactly 0.0 or 1.0,
    and the clip then flattens the loss surface. That is harmless for monitoring
    but makes this function unusable as a finite-difference reference, and it
    understates the loss on saturated samples.
    """
    p = np.clip(prediction, eps, 1.0 - eps)
    return float(-np.mean(target * np.log(p) + (1.0 - target) * np.log(1.0 - p)))


def binary_cross_entropy_from_logits(soma_pre: Array, target: Array) -> float:
    """Exact mean BCE, computed from the pre-activation.

    Uses the identity BCE = softplus(z) - t*z, which needs no clipping and stays
    finite and differentiable however far z saturates. This is what `fit`
    reports, so the training curve is trustworthy at the extremes.
    """
    return float(np.mean(softplus(soma_pre) - target * soma_pre))
