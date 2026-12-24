"""Recorded 3D structures for the ranked compounds.

RDKit is not installed in the serving environment (ADR-0002), so geometry is
not computed per request. `experiments/m6_conformers.py` embeds every ranked
compound once and records the result; this adapter reads that file.

The same reasoning as the screener next door: a molecular embedding is an
experiment's job, not an HTTP handler's.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

RESULTS_NAME = "m6_conformers.json"


@dataclass(frozen=True)
class Structure:
    """One recorded conformer. Positions are in angstroms."""

    cid: str
    smiles: str
    formula: str
    elements: tuple[str, ...]
    positions: tuple[tuple[float, float, float], ...]
    #: (atom index, atom index, order) where order 4 means aromatic.
    bonds: tuple[tuple[int, int, int], ...]
    mmff_converged: bool
    descriptors: dict[str, float]


class ConformerStore:
    def __init__(self, results_dir: Path) -> None:
        self._path = results_dir / RESULTS_NAME
        self._cache: dict | None = None

    def _load(self) -> dict:
        if self._cache is None:
            if not self._path.exists():
                raise FileNotFoundError(
                    f"No recorded conformers at {self._path}. "
                    "Run experiments/m6_conformers.py in the training environment."
                )
            self._cache = json.loads(self._path.read_text(encoding="utf-8"))
        return self._cache

    @property
    def method(self) -> str:
        return str(self._load()["method"])

    @property
    def rdkit_version(self) -> str:
        return str(self._load()["rdkit_version"])

    def get(self, cid: str) -> Structure:
        structures = self._load()["structures"]
        if cid not in structures:
            # Naming what is available rather than only what is missing: a
            # caller that asked for a compound outside the recorded rankings
            # has a different problem from one that typo'd an id.
            raise KeyError(
                f"no recorded structure for {cid!r}; "
                f"{len(structures)} compounds were embedded from the rankings"
            )
        raw = structures[cid]
        return Structure(
            cid=str(raw["cid"]),
            smiles=str(raw["smiles"]),
            formula=str(raw["formula"]),
            elements=tuple(str(e) for e in raw["elements"]),
            positions=tuple((float(p[0]), float(p[1]), float(p[2])) for p in raw["positions"]),
            bonds=tuple((int(b[0]), int(b[1]), int(b[2])) for b in raw["bonds"]),
            mmff_converged=bool(raw["mmff_converged"]),
            descriptors={str(k): float(v) for k, v in raw["descriptors"].items()},
        )
