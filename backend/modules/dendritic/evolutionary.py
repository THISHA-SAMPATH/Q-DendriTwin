"""Gradient-free training for the dendritic neuron, by differential evolution.

This exists to settle an ambiguity that `fit` cannot settle on its own.

A branch's output is a product of its synapses, so the gradient with respect to
every weight in that branch is proportional to that product. `m3_underflow`
measured the decay: a branch of 20 half-open synapses carries 9.5e-07, one of
50 carries 8.9e-16. The forward pass survives this because it works in log
space, but the backward pass does not -- the signal reaching a synapse shrinks
geometrically with the fan-in of the branch it sits in.

So when a gradient-trained dendritic neuron performs badly at high fan-in,
there are two explanations and no way to choose between them:

1. the architecture is a poor model for the task, or
2. the architecture is fine and gradient descent cannot train it.

Every dendritic-neuron-model result this project could find in the literature
trains with an evolutionary algorithm -- differential evolution, IFDE, SHADE --
and never with backpropagation. A gradient-free optimiser does not care how
small the product is, because it never differentiates through it. Running both
trainers on the same architecture is what separates (1) from (2).

This is not a reimplementation of any published DNM trainer, and it is not
tuned to match one. It is the plainest gradient-free baseline that can be
written, so that a difference between it and `fit` is attributable to the use
of gradients rather than to the cleverness of a particular metaheuristic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import differential_evolution

if TYPE_CHECKING:
    from modules.dendritic.dnm import DendriticNeuron

Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class DEConfig:
    """Budget and search box for the evolutionary trainer.

    The defaults are deliberately modest. A metaheuristic given an unbounded
    budget can be made to win any comparison, and the question here is not
    which optimiser is better but whether the gradient is the obstacle.
    """

    popsize: int = 15
    """Population multiplier: scipy uses `popsize * n_parameters` members."""

    maxiter: int = 150
    tol: float = 0.01
    weight_bound: float = 5.0
    """Search box for w and q. The gradient trainer initialises w in
    [-3, -1] u [1, 3] and q = threshold * w, so this contains its basin."""

    theta_bounds: tuple[float, float] = (0.01, 2.0)
    seed: int = 20261222

    #: scipy's own default is 'latinhypercube'; stated here so a change to the
    #: library default cannot silently change a recorded result.
    init: str = "latinhypercube"


def pack(neuron: DendriticNeuron) -> Array:
    """The neuron's learnable state as one flat vector."""
    return np.concatenate([neuron.w.ravel(), neuron.q.ravel(), [neuron.theta]])


def unpack(neuron: DendriticNeuron, vector: Array) -> None:
    """Write a flat vector back into the neuron, in place."""
    size = neuron.w.size
    neuron.w = vector[:size].reshape(neuron.w.shape).copy()
    neuron.q = vector[size : 2 * size].reshape(neuron.q.shape).copy()
    neuron.theta = float(vector[2 * size])


def _cross_entropy(probability: Array, target: Array) -> float:
    #: Clipped because a saturated soma returns exactly 0 or 1 in float64 and
    #: log(0) would make the objective infinite for a candidate that is merely
    #: confident and wrong.
    p = np.clip(probability, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(target * np.log(p) + (1.0 - target) * np.log(1.0 - p)))


def fit_differential_evolution(
    neuron: DendriticNeuron,
    x: Array,
    y: Array,
    config: DEConfig | None = None,
) -> dict[str, float]:
    """Train `neuron` in place, without gradients.

    Returns the objective reached, the number of objective evaluations spent,
    and whether scipy reported convergence -- all three, because a trainer that
    stopped early and a trainer that converged are different evidence and the
    distinction is the point of this module.
    """
    cfg = config or DEConfig()
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)

    n_synapses = neuron.w.size
    bounds = (
        [(-cfg.weight_bound, cfg.weight_bound)] * n_synapses
        + [(-cfg.weight_bound, cfg.weight_bound)] * n_synapses
        + [cfg.theta_bounds]
    )

    evaluations = 0

    def objective(vector: Array) -> float:
        nonlocal evaluations
        evaluations += 1
        unpack(neuron, vector)
        return _cross_entropy(neuron.predict_proba(x), y)

    result = differential_evolution(
        objective,
        bounds,
        seed=cfg.seed,
        popsize=cfg.popsize,
        maxiter=cfg.maxiter,
        tol=cfg.tol,
        init=cfg.init,
        polish=False,
        #: Sequential. The objective is cheap and the datasets are small, so
        #: workers > 1 would spend more on process overhead than it saves --
        #: and it would make the run non-reproducible across machines.
        workers=1,
        updating="immediate",
    )

    unpack(neuron, result.x)
    return {
        "objective": float(result.fun),
        "evaluations": float(evaluations),
        "iterations": float(result.nit),
        "converged": float(bool(result.success)),
    }
