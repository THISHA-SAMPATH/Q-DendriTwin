"""Pruning and Boolean rule extraction.

Once the synaptic steepness `k` is high, each synapse behaves almost like a
threshold test, and a branch — a product of such tests — behaves like a
conjunction. That is what makes the dendritic model worth using: the trained
network can be read out as `IF ... AND ... THEN ...`, rather than explained
after the fact by a separate attribution method.

Each synapse falls into one of five states, decided by where its threshold
`q/w` sits relative to the feature domain [0, 1]:

| State | Meaning | Effect on the branch |
|---|---|---|
| `DIRECT` | passes when `x > t` | a literal |
| `INVERSE` | passes when `x < t` | a literal |
| `CONSTANT_1` | always passes | removed; it constrains nothing |
| `CONSTANT_0` | never passes | kills the branch |
| `UNRESOLVED` | output pinned near 0.5 | reported, not silently dropped |

`UNRESOLVED` exists because a synapse with `w` near zero and `q` near zero
outputs a constant 0.5. It is neither a literal nor removable: it scales the
branch without constraining it. Classifying it as `CONSTANT_1` would quietly
overstate the rule set's faithfulness, so it is surfaced instead.

The extracted rules are an approximation of the network, and the approximation
is measured, never assumed: `rule_fidelity` reports agreement with the full
network on held-out data.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from modules.dendritic.dnm import DendriticNeuron

Array = NDArray[np.float64]


class SynapseState(StrEnum):
    DIRECT = "direct"
    INVERSE = "inverse"
    CONSTANT_1 = "constant_1"
    CONSTANT_0 = "constant_0"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class Literal:
    """One readable condition, in the feature's own units."""

    feature: str
    feature_index: int
    comparison: str  # ">" or "<"
    threshold: float

    def __str__(self) -> str:
        return f"{self.feature} {self.comparison} {self.threshold:.3f}"

    def evaluate(self, x: Array) -> NDArray[np.bool_]:
        column = x[:, self.feature_index]
        return column > self.threshold if self.comparison == ">" else column < self.threshold


@dataclass(frozen=True, slots=True)
class BranchRule:
    """One surviving dendritic branch, as a conjunction."""

    index: int
    literals: tuple[Literal, ...]
    unresolved: tuple[str, ...]
    support: float
    """Fraction of the evaluation set on which this branch's conjunction holds."""

    @property
    def is_tautology(self) -> bool:
        return not self.literals

    def expression(self) -> str:
        if not self.literals:
            return "(always true)"
        return " AND ".join(str(literal) for literal in self.literals)

    def evaluate(self, x: Array) -> NDArray[np.bool_]:
        if not self.literals:
            return np.ones(x.shape[0], dtype=bool)
        result = np.ones(x.shape[0], dtype=bool)
        for literal in self.literals:
            result &= literal.evaluate(x)
        return result


@dataclass(frozen=True, slots=True)
class RuleSet:
    """The pruned network, as Boolean logic.

    `min_branches` is how many branches must fire for the soma to cross its
    threshold. It is almost always 1, which makes the rule set a disjunction of
    conjunctions; when the trained threshold exceeds 1 that is stated rather
    than rounded away.
    """

    positive_class: str
    branches: tuple[BranchRule, ...]
    min_branches: int
    pruned_branches: tuple[int, ...]
    removed_synapses: int
    total_synapses: int

    @property
    def compression(self) -> float:
        """Fraction of synapses eliminated by pruning."""
        if not self.total_synapses:
            return 0.0
        return self.removed_synapses / self.total_synapses

    @property
    def n_literals(self) -> int:
        return sum(len(branch.literals) for branch in self.branches)

    def evaluate(self, x: Array) -> NDArray[np.int_]:
        if not self.branches:
            return np.zeros(x.shape[0], dtype=np.int_)
        fired = np.stack([branch.evaluate(x) for branch in self.branches], axis=1)
        return (fired.sum(axis=1) >= self.min_branches).astype(np.int_)

    def as_text(self) -> list[str]:
        if not self.branches:
            return ["(no branch survived pruning: the network predicts the negative class)"]
        joiner = "IF" if self.min_branches <= 1 else f"IF at least {self.min_branches} of:"
        lines = []
        for position, branch in enumerate(self.branches):
            prefix = joiner if position == 0 else ("OR" if self.min_branches <= 1 else "  -")
            lines.append(f"{prefix} {branch.expression()} THEN {self.positive_class}")
        return lines


def classify_synapse(
    weight: float,
    bias: float,
    k: float,
    *,
    domain: tuple[float, float] = (0.0, 1.0),
    weight_tolerance: float = 1e-6,
    saturation: float = 0.98,
) -> tuple[SynapseState, float]:
    """Classify one synapse and return its threshold in feature units.

    `saturation` is how close to 1 or 0 a constant synapse must sit before it
    is treated as constant. At the default k = 8 this corresponds to roughly
    0.49 in the sigmoid's argument.
    """
    low, high = domain

    if abs(weight) < weight_tolerance:
        constant = 1.0 / (1.0 + np.exp(k * bias))
        if constant >= saturation:
            return SynapseState.CONSTANT_1, float("nan")
        if constant <= 1.0 - saturation:
            return SynapseState.CONSTANT_0, float("nan")
        return SynapseState.UNRESOLVED, float("nan")

    threshold = bias / weight

    if weight > 0:
        if threshold <= low:
            return SynapseState.CONSTANT_1, threshold
        if threshold >= high:
            return SynapseState.CONSTANT_0, threshold
        return SynapseState.DIRECT, threshold

    if threshold >= high:
        return SynapseState.CONSTANT_1, threshold
    if threshold <= low:
        return SynapseState.CONSTANT_0, threshold
    return SynapseState.INVERSE, threshold


def extract_rules(
    model: DendriticNeuron,
    feature_names: list[str],
    x_eval: Array,
    *,
    positive_class: str = "malignant",
    max_literals_per_branch: int | None = None,
) -> RuleSet:
    """Read a trained network out as Boolean logic.

    `x_eval` is used only to compute each branch's support. It should be held-out
    data; using the training set inflates support without warning.
    """
    cfg = model.config
    if len(feature_names) != cfg.n_features:
        msg = f"expected {cfg.n_features} feature names, got {len(feature_names)}"
        raise ValueError(msg)

    x_eval = np.asarray(x_eval, dtype=np.float64)
    branches: list[BranchRule] = []
    pruned: list[int] = []
    removed = 0

    for j in range(cfg.n_branches):
        literals: list[Literal] = []
        unresolved: list[str] = []
        dead = False
        # Counted per branch, then added once. Accumulating into the running
        # total and then adding n_features for a dead branch double-counts the
        # constants already seen in it, which made `compression` exceed 1.
        removed_here = 0

        for i in range(cfg.n_features):
            state, threshold = classify_synapse(
                float(model.w[j, i]), float(model.q[j, i]), cfg.k_syn
            )
            if state is SynapseState.CONSTANT_0:
                dead = True
                break
            if state is SynapseState.CONSTANT_1:
                removed_here += 1
                continue
            if state is SynapseState.UNRESOLVED:
                unresolved.append(feature_names[i])
                continue
            literals.append(
                Literal(
                    feature=feature_names[i],
                    feature_index=i,
                    comparison=">" if state is SynapseState.DIRECT else "<",
                    threshold=float(np.clip(threshold, 0.0, 1.0)),
                )
            )

        if dead:
            # The entire branch goes, however its synapses were classified.
            pruned.append(j)
            removed += cfg.n_features
            continue

        removed += removed_here

        # Keep the tightest literals: a branch with twenty conditions is not an
        # explanation. Tightness is distance from the permissive end of the range.
        if max_literals_per_branch is not None and len(literals) > max_literals_per_branch:
            literals.sort(
                key=lambda lit: lit.threshold if lit.comparison == ">" else 1.0 - lit.threshold,
                reverse=True,
            )
            removed += len(literals) - max_literals_per_branch  # truncated literals
            literals = literals[:max_literals_per_branch]

        candidate = BranchRule(
            index=j,
            literals=tuple(literals),
            unresolved=tuple(unresolved),
            support=0.0,
        )
        support = float(candidate.evaluate(x_eval).mean()) if x_eval.size else 0.0
        branches.append(
            BranchRule(
                index=j,
                literals=candidate.literals,
                unresolved=candidate.unresolved,
                support=support,
            )
        )

    # Drop branches that never fire on the evaluation set: they contribute
    # nothing a reader could act on. With no evaluation data every support is
    # 0.0, so the filter is skipped rather than discarding the whole rule set.
    if x_eval.size:
        surviving = tuple(b for b in branches if b.support > 0.0 or b.is_tautology)
        pruned.extend(b.index for b in branches if b not in surviving)
    else:
        surviving = tuple(branches)

    return RuleSet(
        positive_class=positive_class,
        branches=tuple(sorted(surviving, key=lambda b: b.support, reverse=True)),
        # Both soma forms fire when V exceeds theta; log is monotone in V.
        min_branches=max(1, int(np.ceil(model.theta))),
        pruned_branches=tuple(sorted(pruned)),
        removed_synapses=removed,
        total_synapses=cfg.n_branches * cfg.n_features,
    )


def rule_fidelity(rules: RuleSet, model: DendriticNeuron, x: Array) -> float:
    """Agreement between the rule set and the full network, on held-out data.

    This is the number that says whether the explanation is honest. It is not
    accuracy against ground truth, and it is not evidence that any rule is
    clinically correct.
    """
    x = np.asarray(x, dtype=np.float64)
    return float((rules.evaluate(x) == model.predict(x)).mean())
