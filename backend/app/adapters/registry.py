"""Adapter selection.

`QDT_ADAPTERS=fake` wires the fixture-backed implementations; `real` wires the
scientific modules, which do not exist yet. Requesting `real` today raises
`AdapterUnavailableError` rather than silently falling back — a caller must
never be unable to tell whether it is talking to a model or to a fixture.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.adapters import fakes
from app.adapters.protocols import (
    ClassifierProtocol,
    MesherProtocol,
    QKDProtocol,
    RuleEngineProtocol,
    ScreenerProtocol,
    SegmenterProtocol,
    StrategyProtocol,
)
from app.config import AdapterSet, Settings
from app.errors import AdapterUnavailableError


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
    mesher: MesherProtocol

    @property
    def is_fake(self) -> bool:
        return self.kind is AdapterSet.FAKE


#: Which modules have a real implementation. Updated as each milestone lands,
#: and surfaced through /api/meta so the interface can state what is real.
REAL_AVAILABLE: dict[str, bool] = {
    "segmenter": False,  # Milestone 3
    "classifier": False,  # Milestone 3
    "rules": False,  # Milestone 3
    "qkd": False,  # Milestone 4
    "strategy": False,  # Milestone 4
    "screener": False,  # Milestone 5
    "mesher": False,  # Milestone 6
}


def build_adapters(settings: Settings) -> Adapters:
    if settings.adapters is AdapterSet.REAL:
        missing = sorted(name for name, available in REAL_AVAILABLE.items() if not available)
        msg = (
            "QDT_ADAPTERS=real was requested but no real implementation exists yet for: "
            f"{', '.join(missing)}. Set QDT_ADAPTERS=fake, whose output is labelled "
            "SYNTHETIC throughout."
        )
        raise AdapterUnavailableError(msg)

    seed = settings.seed
    return Adapters(
        kind=AdapterSet.FAKE,
        segmenter=fakes.FakeSegmenter(seed),
        classifier=fakes.FakeClassifier(seed),
        rules=fakes.FakeRuleEngine(seed),
        qkd=fakes.FakeQKD(seed),
        strategy=fakes.FakeStrategy(seed),
        screener=fakes.FakeScreener(seed),
        mesher=fakes.FakeMesher(seed),
    )
