"""Module boundaries.

Each scientific module is reached through exactly one typed interface. The web
layer depends on these protocols and never on torch, RDKit or PennyLane, which
is what lets the API environment stay at 188 MB while the heavy stacks live in
separate environments (ADR-0002).

Every protocol has at least two implementations: the real one, and a fake used
by tests and by the UI before a model exists. A fake's output is always labelled
SYNTHETIC — a caller must never be unable to tell which it is talking to.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

# --- Module 1: Dendritic Edge AI ---------------------------------------------


@dataclass(frozen=True, slots=True)
class SegmentationResult:
    mask_path: Path
    area_px: int
    latency_ms: float
    synthetic: bool
    #: The sigmoid output before thresholding, saved at model resolution as an
    #: 8-bit greyscale PNG. None when the adapter has no probabilities to show
    #: (the fake adapter draws its masks rather than inferring them).
    #:
    #: Served so a reader can see how much of the boundary is a decision. The
    #: threshold is applied at model resolution and only then upscaled with
    #: nearest-neighbour, so thresholding this map and upscaling the same way
    #: reproduces the served mask exactly -- the sweep cannot drift from what
    #: the model actually did.
    probability_path: Path | None = None
    #: The threshold the served mask was made at, from the model's sidecar.
    threshold: float | None = None


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    label: str
    confidence: float
    latency_ms: float
    synthetic: bool


@dataclass(frozen=True, slots=True)
class DecisionRule:
    expression: str
    support: float
    fidelity: float
    rank: int


@runtime_checkable
class SegmenterProtocol(Protocol):
    def segment(self, image_path: Path, *, out_dir: Path) -> SegmentationResult: ...


@runtime_checkable
class ClassifierProtocol(Protocol):
    def classify(self, image_path: Path, mask_path: Path | None) -> ClassificationResult: ...


@runtime_checkable
class RuleEngineProtocol(Protocol):
    def extract(self, features: dict[str, float]) -> list[DecisionRule]: ...

    def features_for(self, image_path: Path, mask_path: Path) -> dict[str, float]:
        """The radiomic features this case is described by.

        On the protocol rather than only on the concrete class because a caller
        that wants rules needs the features the rules are written over, and
        reaching past the protocol to get them would defeat the boundary this
        module exists to draw.
        """
        ...

    def holds(self, expression: str, features: dict[str, float]) -> bool:
        """Whether a rule actually fires for these features.

        `extract` falls back to the highest-ranked rule when nothing fires, so
        a caller cannot tell a reason from a default without asking. Showing a
        rule that did not fire as the explanation for a result would be the
        explainability equivalent of inventing data.
        """
        ...


# --- Module 2: Federated learning and simulated QKD ---------------------------


@dataclass(frozen=True, slots=True)
class QKDSessionResult:
    """Outcome of one simulated decoy-state BB84 exchange.

    `aborted` is driven by `key_rate <= 0`, not by a fixed QBER threshold, and
    `pns_flagged` comes from decoy-state yield consistency rather than from
    QBER — a PNS attacker introduces no errors. See ADR-0006.
    """

    distance_km: float
    qber: float
    y1_lower: float
    e1_upper: float
    key_rate: float
    pns_flagged: bool
    aborted: bool
    abort_reason: str | None
    pulses: int


@runtime_checkable
class QKDProtocol(Protocol):
    def exchange(
        self, *, distance_km: float, pulses: int, attack: str | None
    ) -> QKDSessionResult: ...


@dataclass(frozen=True, slots=True)
class RoundRecord:
    """One round of a recorded federated run.

    Separate from `AggregationResult` because it answers a different question.
    `AggregationResult` is "what happened in the round you asked for"; this is
    "what happened across the whole run", and it carries the two fields that
    only mean something in a series: the round index, and the bytes that
    crossed the wire in it.
    """

    index: int
    accepted_clients: int
    rejected_clients: int
    global_metric: float | None
    #: Payload size for this round. Drops by exactly one client's share when a
    #: client is refused, which is the clearest evidence in the record that the
    #: gate actually withheld an update rather than merely flagging it.
    bytes_transferred: int
    rejected_reasons: list[str]


@dataclass(frozen=True, slots=True)
class AggregationResult:
    """Outcome of one federated round.

    `source` says where these numbers came from. Aggregation trains every
    client from scratch and takes minutes, so it cannot run inside a request;
    the API serves the figures recorded by `experiments/m4_federated.py` and
    says so, rather than either recomputing them live or presenting a recorded
    run as a live one (ADR-0020).
    """

    accepted_clients: int
    rejected_clients: int
    global_metric: float | None
    #: "live" or "recorded:<file>". Never omitted: a figure whose origin is
    #: unstated is the thing this whole project is built to avoid.
    source: str
    rejected_reasons: list[str] = field(default_factory=list)


@runtime_checkable
class StrategyProtocol(Protocol):
    """Federated aggregation.

    Flower is attempted first and its memory footprint measured; a direct
    FedAvg implementation substitutes behind this same interface if Flower
    breaches the available RAM (ADR-0005).
    """

    def aggregate(self, *, round_id: str, eve: bool) -> AggregationResult: ...

    def progression(self, *, eve: bool) -> list[RoundRecord]: ...

    def client_names(self) -> list[str]: ...


# --- Module 3: Molecular screener ---------------------------------------------


@dataclass(frozen=True, slots=True)
class ScoredCompound:
    source_id: str
    smiles: str
    score: float
    rank: int
    #: The measured activity label, when this compound is a held-out assay
    #: record rather than an unassayed candidate. `None` means "not known",
    #: never "inactive".
    known_label: int | None = None


@dataclass(frozen=True, slots=True)
class ScreeningResult:
    backend: str
    compounds: list[ScoredCompound]
    roc_auc: float
    ci_low: float
    ci_high: float
    n_compounds: int
    n_qubits: int | None
    circuit_depth: int | None
    wall_clock_s: float
    synthetic: bool
    #: Where these figures came from, e.g. "recorded:m5_screen.json". Required
    #: for the same reason as on `AggregationResult` (ADR-0020): a reader who
    #: assumes a recorded ranking was computed live has misunderstood what is
    #: on screen.
    source: str = "unknown"
    #: Fraction of fingerprint variance surviving PCA. `None` for backends
    #: that do not compress, rather than a misleading 1.0.
    pca_explained_variance: float | None = None
    #: Hit rate in the top K divided by the base rate. `None` when the
    #: candidates carry no known labels and there is nothing to measure.
    enrichment_at_k: float | None = None


@runtime_checkable
class ScreenerProtocol(Protocol):
    def screen(self, *, target: str, backend: str, top_k: int) -> ScreeningResult: ...


# --- Module 4: 3D bio-digital twin --------------------------------------------
#
# There is no mesher protocol. One was declared here before Module 4 existed,
# returning a `.glb` path, a triangle count and a bounding box. The
# implementation superseded all three: reconstruction is pure NumPy and Pillow
# in the serve environment (ADR-0030), so there is no heavy dependency for an
# adapter to isolate -- which is the only reason the protocols in this file
# exist. `app.mesh.build_twin` is called directly by the router, and the
# figures the response reports are the ones it actually computed rather than a
# summary chosen before anybody knew what the mesher would produce.
