"""Non-IID partitioning of a dataset across simulated hospital nodes.

Federated learning is only interesting when clients disagree. An IID split
makes FedAvg nearly equivalent to centralised training and hides every problem
the method has, so the default here is a Dirichlet partition, which is the
standard way to produce controllable label skew.

The concentration parameter `alpha` controls the skew: as alpha approaches
infinity every client sees the population label distribution, and as it
approaches zero each client sees essentially one class. The measured skew is
reported rather than assumed, because a draw at moderate alpha can come out
almost balanced by chance and a partition that is accidentally IID would make
the whole experiment say nothing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
IndexArray = NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class ClientShard:
    """One simulated hospital's local data."""

    client_id: str
    indices: IndexArray
    positive_rate: float

    @property
    def size(self) -> int:
        return int(self.indices.size)


@dataclass(frozen=True, slots=True)
class Partition:
    """A complete split, with its measured skew."""

    shards: tuple[ClientShard, ...]
    alpha: float
    seed: int

    @property
    def n_clients(self) -> int:
        return len(self.shards)

    @property
    def total(self) -> int:
        return sum(shard.size for shard in self.shards)

    @property
    def positive_rate_spread(self) -> float:
        """Difference between the most and least positive client.

        This is the number that says whether the partition is actually non-IID.
        A spread near zero means the clients are interchangeable and any
        federated result is indistinguishable from centralised training.
        """
        rates = [shard.positive_rate for shard in self.shards]
        return float(max(rates) - min(rates))

    @property
    def size_imbalance(self) -> float:
        """Ratio of the largest client to the smallest."""
        sizes = [shard.size for shard in self.shards]
        smallest = min(sizes)
        return float(max(sizes) / smallest) if smallest > 0 else float("inf")

    def describe(self) -> str:
        parts = [
            f"{shard.client_id}: n={shard.size}, positive={shard.positive_rate:.3f}"
            for shard in self.shards
        ]
        return " | ".join(parts)


def dirichlet_partition(
    labels: Array,
    *,
    n_clients: int = 3,
    alpha: float = 0.5,
    seed: int = 20261222,
    min_per_client: int = 20,
    max_attempts: int = 200,
) -> Partition:
    """Split indices across clients with Dirichlet label skew.

    Each class's indices are dealt across clients in proportions drawn from
    Dir(alpha). Draws that leave a client below `min_per_client` are rejected
    and redrawn: a client with three samples cannot train at all, and silently
    allowing one turns a federated experiment into a centralised one with extra
    steps.
    """
    if n_clients < 2:
        msg = f"federated learning needs at least 2 clients, got {n_clients}"
        raise ValueError(msg)
    if alpha <= 0.0:
        msg = f"alpha must be positive, got {alpha}"
        raise ValueError(msg)

    labels = np.asarray(labels, dtype=np.float64)
    classes = np.unique(labels)

    for attempt in range(max_attempts):
        rng = np.random.default_rng(seed + attempt)
        buckets: list[list[int]] = [[] for _ in range(n_clients)]

        for label_value in classes:
            class_indices = np.flatnonzero(labels == label_value)
            rng.shuffle(class_indices)
            proportions = rng.dirichlet(np.full(n_clients, alpha))
            cuts = (np.cumsum(proportions)[:-1] * class_indices.size).astype(int)
            for client, chunk in enumerate(np.split(class_indices, cuts)):
                buckets[client].extend(chunk.tolist())

        sizes = [len(bucket) for bucket in buckets]
        if min(sizes) >= min_per_client:
            shards = []
            for client, bucket in enumerate(buckets):
                indices = np.sort(np.asarray(bucket, dtype=np.int64))
                shards.append(
                    ClientShard(
                        client_id=f"hospital-{chr(ord('A') + client)}",
                        indices=indices,
                        positive_rate=float(labels[indices].mean()),
                    )
                )
            return Partition(shards=tuple(shards), alpha=alpha, seed=seed + attempt)

    msg = (
        f"could not partition {labels.size} samples across {n_clients} clients with "
        f"at least {min_per_client} each at alpha={alpha} in {max_attempts} attempts. "
        f"Raise alpha, lower min_per_client, or use fewer clients."
    )
    raise RuntimeError(msg)


def iid_partition(labels: Array, *, n_clients: int = 3, seed: int = 20261222) -> Partition:
    """An even, label-balanced split. The control condition.

    Exists so the non-IID result has something to be compared against: if
    FedAvg underperforms centralised training on an IID split too, the cause is
    not heterogeneity.
    """
    labels = np.asarray(labels, dtype=np.float64)
    rng = np.random.default_rng(seed)
    order = rng.permutation(labels.size)
    buckets = np.array_split(order, n_clients)
    shards = tuple(
        ClientShard(
            client_id=f"hospital-{chr(ord('A') + client)}",
            indices=np.sort(bucket.astype(np.int64)),
            positive_rate=float(labels[bucket].mean()),
        )
        for client, bucket in enumerate(buckets)
    )
    return Partition(shards=shards, alpha=float("inf"), seed=seed)
