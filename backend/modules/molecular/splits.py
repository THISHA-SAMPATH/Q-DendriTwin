"""Scaffold splitting.

A random train/test split on molecular data reports a number that will not
survive contact with a new chemical series. Medicinal-chemistry datasets are
built from *analogue series*: dozens of molecules sharing one core with small
decorations. Split at random and near-identical analogues land on both sides,
so the model is tested on molecules it has effectively already seen.

Bemis-Murcko scaffolds -- the ring systems and the linkers joining them, with
side chains stripped -- group those series. Holding out whole scaffolds asks the
question a screener is actually for: does this generalise to a core it has never
seen? It produces markedly lower scores than a random split, and those are the
honest ones.

This is the same concern that `dendritic.data.group_near_duplicates` handles for
BUSI, in the form molecules take.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from rdkit import Chem
from rdkit.Chem.Scaffolds import MurckoScaffold

from .featurize import parse


def scaffold_of(smiles: str, *, generic: bool = False) -> str:
    """The Bemis-Murcko scaffold of a molecule, as canonical SMILES.

    `generic` additionally replaces every atom with carbon and every bond with a
    single bond, grouping series that share a shape but differ in heteroatoms.
    Stricter, and so a harder split.
    """
    molecule = parse(smiles)
    scaffold = MurckoScaffold.GetScaffoldForMol(molecule)
    if generic:
        scaffold = MurckoScaffold.MakeScaffoldGeneric(scaffold)
    return Chem.MolToSmiles(scaffold)


@dataclass(frozen=True, slots=True)
class ScaffoldSplit:
    train: tuple[int, ...]
    test: tuple[int, ...]
    n_scaffolds: int
    #: Size of the largest analogue series, as a fraction of the dataset. A
    #: large value means a random split would have leaked heavily.
    largest_scaffold_fraction: float
    train_positive_rate: float
    test_positive_rate: float

    def describe(self) -> str:
        return (
            f"{len(self.train)} train / {len(self.test)} test across "
            f"{self.n_scaffolds} scaffolds; largest series "
            f"{self.largest_scaffold_fraction:.1%} of the data; positive rate "
            f"{self.train_positive_rate:.3f} train, {self.test_positive_rate:.3f} test"
        )


def scaffold_split(
    smiles: list[str],
    labels: np.ndarray,
    *,
    test_fraction: float = 0.2,
    generic: bool = False,
) -> ScaffoldSplit:
    """Hold out whole scaffolds, largest series first.

    Assigning the largest groups first is the standard deterministic
    construction (it is what MoleculeNet does): it keeps the split reproducible
    without a seed and puts the big, easy analogue series in training, so the
    test set is the harder, more diverse tail. That makes the reported score
    conservative rather than flattering.
    """
    if not 0.0 < test_fraction < 1.0:
        raise ValueError(f"test_fraction must be in (0, 1), got {test_fraction}")
    if len(smiles) != len(labels):
        raise ValueError(f"{len(smiles)} molecules but {len(labels)} labels")

    groups: dict[str, list[int]] = defaultdict(list)
    for index, text in enumerate(smiles):
        groups[scaffold_of(text, generic=generic)].append(index)

    ordered = sorted(groups.values(), key=lambda members: (-len(members), members[0]))
    n_test_target = round(len(smiles) * test_fraction)

    train: list[int] = []
    test: list[int] = []
    for members in ordered:
        # Fill training first; everything that no longer fits becomes test.
        if len(train) < len(smiles) - n_test_target:
            train.extend(members)
        else:
            test.extend(members)

    labels = np.asarray(labels)
    largest = max(len(members) for members in ordered)
    return ScaffoldSplit(
        train=tuple(sorted(train)),
        test=tuple(sorted(test)),
        n_scaffolds=len(groups),
        largest_scaffold_fraction=largest / len(smiles),
        train_positive_rate=float(labels[list(train)].mean()) if train else 0.0,
        test_positive_rate=float(labels[list(test)].mean()) if test else 0.0,
    )


def grouped_random_split(
    smiles: list[str],
    labels: np.ndarray,
    *,
    test_fraction: float = 0.2,
    seed: int = 20261222,
    generic: bool = False,
) -> ScaffoldSplit:
    """Assign whole scaffold groups to train or test at random.

    `scaffold_split` above is the standard deterministic construction, and on
    BACE it produces a severe prevalence shift: the large analogue series are
    mostly actives and all land in training, leaving a test set at 12.5%
    positive against training's 54%. ROC-AUC is insensitive to prevalence so the
    comparison stays fair, but a single fixed split gives one number with no way
    to tell a real difference between two kernels from a lucky partition.

    Randomising which groups go where keeps the leakage protection -- a scaffold
    is never split across the boundary -- while allowing many splits, so a
    result can carry a spread across partitions rather than a point estimate
    from one.
    """
    if not 0.0 < test_fraction < 1.0:
        raise ValueError(f"test_fraction must be in (0, 1), got {test_fraction}")
    if len(smiles) != len(labels):
        raise ValueError(f"{len(smiles)} molecules but {len(labels)} labels")

    groups: dict[str, list[int]] = defaultdict(list)
    for index, text in enumerate(smiles):
        groups[scaffold_of(text, generic=generic)].append(index)

    keys = sorted(groups)
    rng = np.random.default_rng(seed)
    rng.shuffle(keys)

    n_test_target = round(len(smiles) * test_fraction)
    test: list[int] = []
    train: list[int] = []
    for key in keys:
        if len(test) < n_test_target:
            test.extend(groups[key])
        else:
            train.extend(groups[key])

    labels = np.asarray(labels)
    largest = max(len(members) for members in groups.values())
    return ScaffoldSplit(
        train=tuple(sorted(train)),
        test=tuple(sorted(test)),
        n_scaffolds=len(groups),
        largest_scaffold_fraction=largest / len(smiles),
        train_positive_rate=float(labels[list(train)].mean()) if train else 0.0,
        test_positive_rate=float(labels[list(test)].mean()) if test else 0.0,
    )
