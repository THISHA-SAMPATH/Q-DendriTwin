"""Federated averaging, and the permutation problem it has with dendritic models.

FedAvg averages client parameters coordinate by coordinate. That is only
meaningful if coordinate k means the same thing on every client. For logistic
regression it does: weight k is the coefficient of feature k, on every client,
always.

**For a dendritic neuron it need not.** The branches are exchangeable -- the
model computes `sigmoid(k_s (sum_j prod_i Y_ij - theta))`, and permuting j
leaves the function unchanged. Two clients training from *different
initialisations* would discover the same logical structure in different branch
slots, and averaging branch 0 of one with branch 0 of the other would mix two
unrelated conjunctions.

**Measured result: this does not happen under FedAvg as implemented, and
`align_branches` is a no-op here.** `experiments/m4_federated.py` trains the
three clients independently and compares their branch matrices: mean pairwise
cosine similarity is +0.9321 in the slots as given, and +0.9321 under the best
available matching. There is no permutation to correct. The reason is
structural -- every client is re-synchronised to the global parameters at the
start of each round, so no client ever wanders into a different branch ordering.

The hazard is therefore real in principle and absent in this configuration. It
would return with independent per-client initialisation, with enough local
epochs for clients to drift into different optima, or with asynchronous
aggregation where a stale client rejoins. `align_branches` is kept for those
cases, is covered by tests, and costs nothing when there is nothing to fix --
but it is not currently buying anything, and saying otherwise would be a claim
the measurement does not support.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


@runtime_checkable
class FederatedModel(Protocol):
    """A model FedAvg can operate on."""

    def get_parameters(self) -> dict[str, Array]: ...
    def set_parameters(self, parameters: dict[str, Array]) -> None: ...
    def fit_local(self, x: Array, y: Array) -> None: ...
    def predict_proba(self, x: Array) -> Array: ...


@dataclass(frozen=True, slots=True)
class RoundReport:
    """What happened in one federated round."""

    round_index: int
    accepted_clients: tuple[str, ...]
    rejected_clients: tuple[str, ...]
    rejection_reasons: tuple[str, ...]
    global_metric: float | None
    client_metrics: dict[str, float] = field(default_factory=dict)
    bytes_transferred: int = 0

    @property
    def accepted(self) -> int:
        return len(self.accepted_clients)


def weighted_average(
    updates: list[tuple[dict[str, Array], int]],
) -> dict[str, Array]:
    """FedAvg proper: average parameters weighted by local sample count.

    Weighting by sample count is what makes FedAvg equal to one step of
    centralised training when every client takes one full-batch gradient step.
    Weighting equally instead would silently let a 30-sample hospital outvote a
    300-sample one.
    """
    if not updates:
        msg = "cannot average an empty set of updates"
        raise ValueError(msg)

    total = sum(count for _, count in updates)
    if total <= 0:
        msg = "total sample count across clients is zero"
        raise ValueError(msg)

    keys = set(updates[0][0])
    for parameters, _ in updates[1:]:
        if set(parameters) != keys:
            missing = keys.symmetric_difference(set(parameters))
            msg = f"clients disagree on parameter names: {sorted(missing)}"
            raise ValueError(msg)

    averaged: dict[str, Array] = {}
    for key in keys:
        shapes = {updates[0][0][key].shape}
        for parameters, _ in updates[1:]:
            shapes.add(parameters[key].shape)
        if len(shapes) > 1:
            msg = f"clients disagree on the shape of {key!r}: {sorted(shapes)}"
            raise ValueError(msg)
        stacked = sum(parameters[key] * (count / total) for parameters, count in updates)
        averaged[key] = np.asarray(stacked, dtype=np.float64)
    return averaged


def align_branches(client: dict[str, Array], reference: dict[str, Array]) -> dict[str, Array]:
    """Permute a client's dendritic branches to match a reference model.

    Greedy matching on cosine similarity of the branch weight vectors. Greedy
    rather than Hungarian because at 8 branches the difference is negligible and
    the dependency is not worth adding; if branch counts grow, revisit.

    Returns the client parameters unchanged when they carry no branch structure,
    so this is safe to apply to any model.
    """
    if "w" not in client or client["w"].ndim != 2:
        return client

    client_w, reference_w = client["w"], reference["w"]
    if client_w.shape != reference_w.shape:
        return client

    n_branches = client_w.shape[0]

    # Row-normalise so the match is on direction, not magnitude: a branch that
    # learned the same conjunction more strongly is still the same branch.
    def normalise(matrix: Array) -> Array:
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.where(norms > 0, norms, 1.0)

    similarity = normalise(client_w) @ normalise(reference_w).T

    assignment: dict[int, int] = {}
    taken: set[int] = set()
    # Work through the most confident pairings first.
    order = np.dstack(np.unravel_index(np.argsort(-similarity, axis=None), similarity.shape))[0]
    for client_branch, reference_branch in order:
        if int(client_branch) in assignment or int(reference_branch) in taken:
            continue
        assignment[int(client_branch)] = int(reference_branch)
        taken.add(int(reference_branch))
        if len(assignment) == n_branches:
            break

    permutation = np.empty(n_branches, dtype=np.int64)
    for client_branch, reference_branch in assignment.items():
        permutation[reference_branch] = client_branch

    aligned = dict(client)
    aligned["w"] = client_w[permutation]
    if "q" in client and client["q"].shape == client_w.shape:
        aligned["q"] = client["q"][permutation]
    return aligned


def parameter_bytes(parameters: dict[str, Array]) -> int:
    """Payload size of one update, for the telemetry the dashboard shows."""
    return int(sum(array.nbytes for array in parameters.values()))
