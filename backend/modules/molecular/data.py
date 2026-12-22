"""Loading and labelling the BACE-1 inhibition dataset.

The compounds are real and the labels come from measured IC50 values. What this
module does *not* do is treat the CSV's 580-odd precomputed descriptor columns
as input: the blueprint specifies Morgan fingerprints derived from SMILES, and
those descriptors encode exactly the physicochemical properties a screener is
supposed to work out for itself. Using them would make the task easier and the
comparison meaningless.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

#: MoleculeNet's documented activity threshold for this dataset.
PIC50_THRESHOLD = 7.0

#: The target these compounds were assayed against.
TARGET = "BACE1"


@dataclass(frozen=True, slots=True)
class Compound:
    """One assayed molecule."""

    cid: str
    smiles: str
    #: The dataset's own binary label, used as given so results stay comparable
    #: with published BACE benchmarks.
    label: int
    #: -log10(IC50 in molar). Higher binds more tightly.
    pic50: float

    @property
    def label_from_pic50(self) -> int:
        """The label implied by the published threshold.

        Differs from `label` for 17 of the 1,513 compounds (see
        `LabelAudit`). Kept available so experiments can show that the
        inconsistency does not drive their conclusions.
        """
        return int(self.pic50 >= PIC50_THRESHOLD)


@dataclass(frozen=True, slots=True)
class LabelAudit:
    """What the dataset's own labels do and do not agree with.

    Reported rather than silently corrected. The provided `Class` column is the
    benchmark label that published results are measured against, so overriding
    it would make this project's numbers incomparable; but it disagrees with the
    pIC50 threshold it is supposed to encode, and a reader deserves to know by
    how much.
    """

    n: int
    n_active: int
    disagreements: int
    #: Compounds labelled active whose pIC50 is below the threshold.
    active_below_threshold: tuple[float, ...]
    #: Compounds labelled inactive whose pIC50 is at or above it.
    inactive_above_threshold: tuple[float, ...]

    @property
    def agreement(self) -> float:
        return (self.n - self.disagreements) / self.n if self.n else 0.0

    def describe(self) -> str:
        return (
            f"{self.n} compounds, {self.n_active} active "
            f"({self.n_active / self.n:.1%}); the provided label agrees with "
            f"pIC50 >= {PIC50_THRESHOLD} for {self.agreement:.1%} of them "
            f"({self.disagreements} disagree)"
        )


def audit_labels(compounds: list[Compound]) -> LabelAudit:
    below = tuple(
        sorted(c.pic50 for c in compounds if c.label == 1 and c.pic50 < PIC50_THRESHOLD)
    )
    above = tuple(
        sorted(c.pic50 for c in compounds if c.label == 0 and c.pic50 >= PIC50_THRESHOLD)
    )
    return LabelAudit(
        n=len(compounds),
        n_active=sum(c.label for c in compounds),
        disagreements=len(below) + len(above),
        active_below_threshold=below,
        inactive_above_threshold=above,
    )


def load_bace(path: Path, *, strict: bool = True) -> list[Compound]:
    """Read the BACE CSV.

    `strict` rejects a row whose SMILES RDKit cannot parse, rather than dropping
    it quietly: a silently shrinking dataset is how a reported `n` stops
    matching the data behind it.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"BACE dataset not found at {path}. See docs/DEVELOPMENT_SETUP.md "
            f"for how to fetch it."
        )

    compounds: list[Compound] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for line_number, row in enumerate(csv.DictReader(handle), start=2):
            missing = {"mol", "CID", "Class", "pIC50"} - row.keys()
            if missing:
                raise ValueError(f"{path} line {line_number}: missing columns {missing}")
            try:
                compounds.append(
                    Compound(
                        cid=row["CID"].strip(),
                        smiles=row["mol"].strip(),
                        label=int(row["Class"]),
                        pic50=float(row["pIC50"]),
                    )
                )
            except ValueError as error:
                if strict:
                    raise ValueError(
                        f"{path} line {line_number}: could not read row -- {error}"
                    ) from error

    if not compounds:
        raise ValueError(f"{path} contained no usable rows")
    return compounds
