"""BUSI loading, deduplication and leak-free splits.

The Breast Ultrasound Images dataset (Al-Dhabyani et al., *Data in Brief* 28,
2020, DOI 10.1016/j.dib.2019.104863) contains 780 images in three classes.
It is **known to contain duplicated and near-duplicated images**, which a naive
random split spreads across train and test. A model then scores well by having
memorised the test set, and the figure is worthless.

This module therefore does three things before any model sees the data:

1. Loads image/mask pairs, merging the 18 cases that have more than one
   annotated region into a single union mask.
2. Groups near-duplicates with a perceptual hash, so every copy of an image
   lands in the same split.
3. Splits by **group**, stratified by class.

The perceptual hash is a 64-bit DCT hash computed with NumPy only, so this
module stays importable in the lean API environment (ADR-0002). The DCT matrix
is built directly rather than taken from scipy.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

BUSI_CLASSES = ("benign", "malignant", "normal")

#: Published composition, asserted on load so a truncated or substituted
#: download is caught immediately rather than silently halving the dataset.
BUSI_EXPECTED_COUNTS = {"benign": 437, "malignant": 210, "normal": 133}


@dataclass(frozen=True, slots=True)
class ScanRecord:
    """One BUSI case."""

    stem: str
    image_path: Path
    mask_paths: tuple[Path, ...]
    label_class: str

    @property
    def is_lesion(self) -> bool:
        """Normal scans carry an all-zero mask and no lesion."""
        return self.label_class in ("benign", "malignant")

    @property
    def malignant(self) -> int:
        return int(self.label_class == "malignant")


@dataclass
class DuplicateReport:
    n_records: int
    n_groups: int
    exact_duplicate_pairs: int
    near_duplicate_pairs: int
    largest_group: int
    cross_class_groups: list[tuple[str, ...]] = field(default_factory=list)
    """Groups whose members disagree on class. These are the dangerous ones:
    the same image labelled two ways means the label itself is unreliable."""


# -- loading ------------------------------------------------------------------


def load_busi(root: Path, *, strict: bool = True) -> list[ScanRecord]:
    """Discover image/mask pairs under a BUSI directory tree.

    Expects `<root>/<class>/<class> (<n>).png` with a matching `_mask.png`, which
    is the layout the original release uses.
    """
    root = Path(root)
    if not root.exists():
        msg = f"BUSI not found at {root}"
        raise FileNotFoundError(msg)

    records: list[ScanRecord] = []
    for label_class in BUSI_CLASSES:
        directory = root / label_class
        if not directory.is_dir():
            if strict:
                msg = f"expected a '{label_class}' directory under {root}"
                raise FileNotFoundError(msg)
            continue

        # Listed once and matched by prefix. BUSI stems contain parentheses --
        # "benign (100)" -- and glob reads "(...)"-adjacent brackets as pattern
        # syntax, so glob() silently found no extra masks at all.
        names = {path.name for path in directory.iterdir() if path.suffix == ".png"}

        for image_path in sorted(directory.glob("*.png")):
            if "_mask" in image_path.stem:
                continue
            stem = image_path.stem
            extras = sorted(
                directory / name
                for name in names
                if re.fullmatch(rf"{re.escape(stem)}_mask_\d+\.png", name)
            )
            primary = directory / f"{stem}_mask.png"
            masks = tuple(p for p in (primary, *extras) if p.exists())
            if not masks and strict:
                msg = f"no mask for {image_path}"
                raise FileNotFoundError(msg)
            records.append(
                ScanRecord(
                    stem=stem,
                    image_path=image_path,
                    mask_paths=masks,
                    label_class=label_class,
                )
            )

    if strict:
        counts = {c: sum(1 for r in records if r.label_class == c) for c in BUSI_CLASSES}
        if counts != BUSI_EXPECTED_COUNTS:
            msg = (
                f"BUSI composition mismatch. Expected {BUSI_EXPECTED_COUNTS}, found "
                f"{counts}. The download may be incomplete or a different variant "
                f"(several circulating mirrors are pruned subsets)."
            )
            raise ValueError(msg)

    return records


def load_image(path: Path) -> Array:
    """Greyscale image in [0, 1]."""
    from PIL import Image

    with Image.open(path) as handle:
        return np.asarray(handle.convert("L"), dtype=np.float64) / 255.0


def load_mask(record: ScanRecord, shape: tuple[int, int] | None = None) -> NDArray[np.bool_]:
    """Union of every annotated region for this case.

    18 BUSI cases have two or three separate mask files. Taking only the first
    would silently discard annotated lesion area.
    """
    from PIL import Image

    combined: NDArray[np.bool_] | None = None
    for mask_path in record.mask_paths:
        with Image.open(mask_path) as handle:
            layer = np.asarray(handle.convert("L")) > 127
        combined = layer if combined is None else (combined | layer)

    if combined is None:
        if shape is None:
            msg = f"{record.stem} has no mask and no shape was given"
            raise ValueError(msg)
        return np.zeros(shape, dtype=bool)
    return combined


# -- perceptual hashing ---------------------------------------------------------


def _dct_matrix(n: int) -> Array:
    """Orthonormal DCT-II matrix. Built here so scipy is not required."""
    k = np.arange(n).reshape(-1, 1)
    i = np.arange(n).reshape(1, -1)
    matrix = np.cos(np.pi * (2 * i + 1) * k / (2 * n))
    matrix[0, :] *= np.sqrt(1.0 / n)
    matrix[1:, :] *= np.sqrt(2.0 / n)
    return matrix


def _resize_box(image: Array, size: int) -> Array:
    """Box-average resize. Adequate for hashing; not for model input."""
    from PIL import Image

    scaled = Image.fromarray((np.clip(image, 0.0, 1.0) * 255).astype(np.uint8))
    scaled = scaled.resize((size, size), Image.Resampling.BOX)
    return np.asarray(scaled, dtype=np.float64) / 255.0


def perceptual_hash(image: Array, *, hash_size: int = 8, dct_size: int = 32) -> int:
    """64-bit DCT perceptual hash.

    Resize to 32x32, take the 2D DCT, keep the low-frequency 8x8 block excluding
    the DC term, and threshold at the median. Robust to rescaling, mild
    compression and small brightness shifts, which is exactly the family of
    near-duplicates BUSI contains.
    """
    small = _resize_box(image, dct_size)
    basis = _dct_matrix(dct_size)
    coefficients = basis @ small @ basis.T
    block = coefficients[:hash_size, :hash_size].flatten()
    median = np.median(block[1:])  # exclude DC
    bits = block > median
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return value


def hamming(a: int, b: int) -> int:
    return int((a ^ b).bit_count())


# -- grouping -------------------------------------------------------------------


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def group_near_duplicates(
    hashes: list[int],
    labels: list[str],
    *,
    threshold: int = 6,
) -> tuple[list[int], DuplicateReport]:
    """Assign each record a group id; near-duplicates share one.

    `threshold` is the maximum Hamming distance between 64-bit hashes that still
    counts as the same image. 6 is deliberately conservative: a false merge only
    costs a little training data, while a missed duplicate leaks the test set.

    This is an O(n^2) comparison. At 780 records that is 304k integer XORs,
    which is immediate; it would need an index at a hundred times the size.
    """
    n = len(hashes)
    union = _UnionFind(n)
    exact = 0
    near = 0

    for i in range(n):
        for j in range(i + 1, n):
            distance = hamming(hashes[i], hashes[j])
            if distance == 0:
                exact += 1
                union.union(i, j)
            elif distance <= threshold:
                near += 1
                union.union(i, j)

    roots = [union.find(i) for i in range(n)]
    remap = {root: index for index, root in enumerate(sorted(set(roots)))}
    groups = [remap[root] for root in roots]

    members: dict[int, list[int]] = defaultdict(list)
    for index, group in enumerate(groups):
        members[group].append(index)

    cross_class = [
        tuple(sorted({labels[i] for i in indices}))
        for indices in members.values()
        if len({labels[i] for i in indices}) > 1
    ]

    report = DuplicateReport(
        n_records=n,
        n_groups=len(members),
        exact_duplicate_pairs=exact,
        near_duplicate_pairs=near,
        largest_group=max((len(v) for v in members.values()), default=0),
        cross_class_groups=cross_class,
    )
    return groups, report


def grouped_stratified_split(
    groups: list[int],
    labels: list[str],
    *,
    fractions: tuple[float, float, float] = (0.6, 0.2, 0.2),
    seed: int = 20261222,
) -> tuple[list[int], list[int], list[int]]:
    """Split by group, keeping the class balance.

    Groups are assigned whole, so no near-duplicate pair straddles a boundary.
    Within each class, groups are shuffled and dealt to whichever split is
    furthest below its target share — greedy, but with ~750 groups the resulting
    balance is close and, more importantly, reproducible.
    """
    if not np.isclose(sum(fractions), 1.0):
        msg = f"fractions must sum to 1.0, got {fractions}"
        raise ValueError(msg)

    rng = np.random.default_rng(seed)
    group_label: dict[int, str] = {}
    group_members: dict[int, list[int]] = defaultdict(list)
    for index, group in enumerate(groups):
        group_members[group].append(index)
        group_label.setdefault(group, labels[index])

    assignment: dict[int, int] = {}
    for label_class in sorted(set(labels)):
        class_groups = [g for g, c in group_label.items() if c == label_class]
        rng.shuffle(class_groups)
        total = sum(len(group_members[g]) for g in class_groups)
        targets = [f * total for f in fractions]
        filled = [0.0, 0.0, 0.0]
        for group in class_groups:
            deficits = [targets[k] - filled[k] for k in range(3)]
            pick = int(np.argmax(deficits))
            assignment[group] = pick
            filled[pick] += len(group_members[group])

    buckets: tuple[list[int], list[int], list[int]] = ([], [], [])
    for index, group in enumerate(groups):
        buckets[assignment[group]].append(index)
    return buckets


def verify_no_group_leaks(
    groups: list[int], splits: tuple[list[int], list[int], list[int]]
) -> None:
    """Assert that no group appears in more than one split.

    Called after every split. If this ever fails, every metric downstream of it
    is meaningless, so it raises rather than warns.
    """
    seen: dict[int, int] = {}
    for split_index, indices in enumerate(splits):
        for index in indices:
            group = groups[index]
            if group in seen and seen[group] != split_index:
                msg = (
                    f"group {group} appears in split {seen[group]} and split "
                    f"{split_index}: near-duplicates would leak across the boundary"
                )
                raise AssertionError(msg)
            seen[group] = split_index
