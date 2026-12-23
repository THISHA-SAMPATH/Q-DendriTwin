"""Adapter selection.

`QDT_ADAPTERS=fake` wires fixture-backed implementations whose every output is
labelled SYNTHETIC. `QDT_ADAPTERS=real` wires the genuine scientific modules
where they exist, and an `Unavailable` stub where they do not.

The stub is the point. It satisfies the protocol so the application starts and
the implemented modules are reachable, but **any call to it raises**
`AdapterUnavailableError` naming the module and the milestone that will deliver
it. Nothing ever returns a fixture while presenting itself as real (ADR-0011),
and nothing silently degrades.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, NoReturn

from app.adapters import fakes
from app.adapters.protocols import (
    ClassifierProtocol,
    QKDProtocol,
    RuleEngineProtocol,
    ScreenerProtocol,
    SegmenterProtocol,
    StrategyProtocol,
)
from app.config import AdapterSet, Settings
from app.errors import AdapterUnavailableError

#: Which **adapter-backed** modules have a real implementation, and the
#: milestone that delivers each. Served through /api/meta so the interface
#: states the truth from one source rather than from hard-coded strings that
#: drift.
#:
#: Not every implemented module is adapter-backed. Module 4 is not: it has no
#: heavy dependency to isolate, so it is called directly and is recorded in
#: `routers/meta.NON_ADAPTER_MODULES` instead (ADR-0030). A module must appear
#: in exactly one of the two, and a contract test enforces it -- otherwise a
#: module that was genuinely forgotten looks the same as one deliberately kept
#: out of the adapter layer.
REAL_AVAILABLE: dict[str, bool] = {
    "segmenter": True,  # Milestone 3 — U-Net, served from its ONNX export
    "classifier": True,  # Milestone 3 — dendritic model over radiomic features
    "rules": True,  # Milestone 3 — Boolean rule extraction
    "qkd": True,  # Milestone 4 — decoy-state BB84 simulation + GLLP rate
    "strategy": True,  # Milestone 4 — FedAvg; serves the recorded run (ADR-0020)
    "screener": True,  # Milestone 5 — quantum/classical kernels; recorded run
}

MODULE_MILESTONE: dict[str, int] = {
    "segmenter": 3,
    "classifier": 3,
    "rules": 3,
    "qkd": 4,
    "strategy": 4,
    "screener": 5,
}


class Unavailable:
    """A protocol-shaped object that refuses every call.

    Deliberately not a fallback: it exists so an application running with real
    adapters can start and serve the modules that are implemented, while any
    attempt to use an unimplemented one fails loudly and says why.
    """

    def __init__(self, name: str, detail: str = "") -> None:
        self._name = name
        self._detail = detail

    def _refuse(self, *_: Any, **__: Any) -> NoReturn:
        milestone = MODULE_MILESTONE.get(self._name, 0)
        extra = f" {self._detail}" if self._detail else ""
        msg = (
            f"no real implementation of '{self._name}' exists yet "
            f"(Milestone {milestone}).{extra} Set QDT_ADAPTERS=fake to use the "
            f"fixture adapters, whose output is labelled SYNTHETIC."
        )
        raise AdapterUnavailableError(msg)

    # The protocol surface. Each refuses identically.
    segment = classify = extract = exchange = aggregate = screen = build = _refuse


@dataclass(frozen=True, slots=True)
class Adapters:
    """The set of module implementations backing this process."""

    kind: AdapterSet
    segmenter: SegmenterProtocol
    classifier: ClassifierProtocol
    rules: RuleEngineProtocol
    qkd: QKDProtocol
    strategy: StrategyProtocol
    screener: ScreenerProtocol

    @property
    def is_fake(self) -> bool:
        return self.kind is AdapterSet.FAKE

    def availability(self) -> dict[str, bool]:
        """Which of this set's modules will actually answer a call."""
        return {
            name: not isinstance(getattr(self, name), Unavailable) for name in MODULE_MILESTONE
        }


def build_adapters(settings: Settings) -> Adapters:
    if settings.adapters is AdapterSet.FAKE:
        seed = settings.seed
        return Adapters(
            kind=AdapterSet.FAKE,
            segmenter=fakes.FakeSegmenter(seed),
            classifier=fakes.FakeClassifier(seed),
            rules=fakes.FakeRuleEngine(seed),
            qkd=fakes.FakeQKD(seed),
            strategy=fakes.FakeStrategy(seed),
            screener=fakes.FakeScreener(seed),
        )

    from app.adapters.dendritic import DendriticModule
    from app.adapters.qkd import FedAvgStrategy, SimulatedQKD
    from app.adapters.screener import RecordedScreener
    from app.adapters.segmenter import UNetSegmenter
    from app.config import REPO_ROOT

    dendritic = DendriticModule(settings.resolved_model_dir)
    segmenter = UNetSegmenter(settings.resolved_model_dir)

    return Adapters(
        kind=AdapterSet.REAL,
        segmenter=segmenter,
        classifier=dendritic,
        rules=dendritic,
        qkd=SimulatedQKD(seed=settings.seed),
        strategy=FedAvgStrategy(REPO_ROOT / "experiments" / "results"),
        screener=RecordedScreener(REPO_ROOT / "experiments" / "results"),
    )
