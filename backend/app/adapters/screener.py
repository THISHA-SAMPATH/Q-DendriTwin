"""Module 3 adapter — serving the recorded molecular screen.

Recorded rather than computed per request, for the reason given in ADR-0020 and
repeated here because it matters: the quantum backend needs one simulated
statevector per molecule, so ranking the full held-out set takes tens of
seconds. Acceptable in an experiment, wrong in an HTTP handler. The ranking,
its ROC-AUC and its confidence interval all come from
`experiments/results/m5_screen.json`, and every response says so in `source`.

`backend` and `top_k` are honoured against the recorded data: all three kernels
are recorded, and the stored ranking is longer than any `top_k` the API allows.
`target` is checked rather than ignored -- a request for a target this project
has no assay data for is refused, not quietly answered with BACE-1 numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

from .protocols import ScoredCompound, ScreeningResult

#: Written by experiments/m5_screen.py.
RESULTS_NAME = "m5_screen.json"


class RecordedScreener:
    """Serves the ranking recorded by `experiments/m5_screen.py`."""

    def __init__(self, results_dir: Path) -> None:
        self._path = results_dir / RESULTS_NAME
        self._cache: dict[str, object] | None = None

    def _load(self) -> dict[str, object]:
        if self._cache is None:
            if not self._path.exists():
                raise FileNotFoundError(
                    f"No recorded screening run at {self._path}. "
                    f"Run `python experiments/m5_screen.py` first."
                )
            self._cache = json.loads(self._path.read_text(encoding="utf-8"))
        return self._cache

    @property
    def target(self) -> str:
        return str(self._load()["target"])

    @property
    def backends(self) -> tuple[str, ...]:
        return tuple(self._load()["backends"])  # type: ignore[arg-type]

    def screen(self, *, target: str, backend: str, top_k: int) -> ScreeningResult:
        record = self._load()
        recorded_target = str(record["target"])
        if target != recorded_target:
            raise ValueError(
                f"no assay data for target {target!r}; this project has measured "
                f"compounds for {recorded_target!r} only"
            )

        backends = record["backends"]
        if backend not in backends:  # type: ignore[operator]
            raise ValueError(
                f"unknown backend {backend!r}; recorded backends are "
                f"{', '.join(sorted(backends))}"  # type: ignore[arg-type]
            )

        entry = backends[backend]  # type: ignore[index]
        ranked = entry["ranked"][:top_k]
        return ScreeningResult(
            backend=backend,
            compounds=[
                ScoredCompound(
                    source_id=str(c["cid"]),
                    smiles=str(c["smiles"]),
                    score=float(c["score"]),
                    rank=int(c["rank"]),
                    known_label=(None if c["known_label"] is None else int(c["known_label"])),
                )
                for c in ranked
            ],
            roc_auc=float(entry["roc_auc"]),
            ci_low=float(entry["ci_low"]),
            ci_high=float(entry["ci_high"]),
            # The AUC and the interval describe the WHOLE candidate set, not
            # the truncated top-K being returned. Reporting the count of the
            # set the metric was computed on keeps those two consistent.
            n_compounds=int(record["n_candidates"]),
            n_qubits=None if entry["n_qubits"] is None else int(entry["n_qubits"]),
            circuit_depth=(
                None if entry["circuit_depth"] is None else int(entry["circuit_depth"])
            ),
            wall_clock_s=float(entry["wall_clock_s"]),
            synthetic=False,
            source=f"recorded:{RESULTS_NAME}",
            pca_explained_variance=(
                None
                if entry["pca_explained_variance"] is None
                else float(entry["pca_explained_variance"])
            ),
            enrichment_at_k=(
                None if entry["enrichment_at_k"] is None else float(entry["enrichment_at_k"])
            ),
        )
