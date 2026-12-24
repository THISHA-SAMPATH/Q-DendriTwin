"""Build a clean BUSI split, and a size-matched control, from the 2023 audit.

ADR-0053 established two things about the split this project has been using:
every Module 1 figure was measured over data containing 70 axilla frames and
155 duplicates, and three audit duplicate groups straddle its own train/test
boundary because perceptual hashing missed them.

This builds the replacement, and the control needed to interpret it.

**The clean arm.** Images the letter would keep -- no axilla, no biopsy needle,
no questionable label, no redundant copy -- split group-aware.

**The control arm.** The same question asked of a worse dataset: a training set
of *identical size* drawn from the unfiltered collection. Without it the
comparison is uninterpretable, because the clean subset is also the smaller
subset, and a model trained on fewer images can be worse for a reason that has
nothing to do with cleanliness. Any difference between the arms is then about
what the images are, not how many.

**One test set.** Both arms are scored on the same clean, group-disjoint test
images, so the comparison is not also a comparison of test sets.

Groups are the union of this project's `dct-phash-64` groups and the audit's
duplicate groups. Using either alone is what let three pairs through: the hash
missed them, and the audit does not cover near-duplicates the hash catches.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments"))

import numpy as np
from e10_busi_defect_mapping import read_audit

from modules.dendritic.data import (
    grouped_stratified_split,
    verify_no_group_leaks,
)

SEED = 20261222


class Union:
    """Union-find over record indices."""

    def __init__(self, size: int) -> None:
        self._parent = list(range(size))

    def find(self, item: int) -> int:
        while self._parent[item] != item:
            self._parent[item] = self._parent[self._parent[item]]
            item = self._parent[item]
        return item

    def join(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self._parent[rb] = ra


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--audit",
        type=Path,
        default=Path("D:/qdt/datasets/busi_defects/dataset_comment_list.csv"),
    )
    parser.add_argument(
        "--splits",
        type=Path,
        default=Path("experiments/results/m3_busi_splits.json"),
    )
    parser.add_argument("--out-dir", type=Path, default=Path("experiments/results"))
    args = parser.parse_args()

    source = json.loads(args.splits.read_text(encoding="utf-8"))
    records = source["records"]
    index_of = {record["stem"]: i for i, record in enumerate(records)}

    rows, problems = read_audit(args.audit)
    if problems:
        raise SystemExit(f"audit did not parse cleanly: {problems[:3]}")

    # Merge both notions of "same lesion" before splitting anything.
    union = Union(len(records))
    by_phash: dict[int, list[int]] = {}
    for i, record in enumerate(records):
        by_phash.setdefault(record["group"], []).append(i)
    for members in by_phash.values():
        for other in members[1:]:
            union.join(members[0], other)
    for row in rows:
        members = [index_of[name] for name in row["names"]]
        for other in members[1:]:
            union.join(members[0], other)

    merged = [union.find(i) for i in range(len(records))]
    n_phash_groups = len({r["group"] for r in records})
    n_merged = len(set(merged))

    # The letter's exclusions.
    objectionable: set[str] = set()
    redundant: set[str] = set()
    for row in rows:
        if row["objection"]:
            objectionable.update(row["names"])
        redundant.update(row["names"][1:])
    clean_stems = {
        record["stem"]
        for record in records
        if record["stem"] not in objectionable and record["stem"] not in redundant
    }

    clean_index = sorted(index_of[s] for s in clean_stems)
    clean_groups = [merged[i] for i in clean_index]
    clean_labels = [records[i]["class"] for i in clean_index]
    train_i, val_i, test_i = grouped_stratified_split(clean_groups, clean_labels, seed=SEED)
    verify_no_group_leaks(clean_groups, (train_i, val_i, test_i))

    # Translate back to record indices.
    clean_train = [clean_index[i] for i in train_i]
    clean_val = [clean_index[i] for i in val_i]
    clean_test = [clean_index[i] for i in test_i]

    held_out_groups = {merged[i] for i in clean_val} | {merged[i] for i in clean_test}

    # The control: same size as the clean training set, drawn from everything
    # that is not group-linked to the shared validation or test images. It is
    # allowed to contain axilla frames, needles and duplicates -- that is the
    # point of it.
    eligible = [i for i in range(len(records)) if merged[i] not in held_out_groups]
    rng = np.random.default_rng(SEED)
    # Sample whole groups, so the control is not leak-free by accident while
    # carrying duplicates internally -- it should look like what you get
    # without filtering, including repeated images inside the training set.
    groups_available = sorted({merged[i] for i in eligible})
    rng.shuffle(groups_available)
    members_of: dict[int, list[int]] = {}
    for i in eligible:
        members_of.setdefault(merged[i], []).append(i)
    control_train: list[int] = []
    for group in groups_available:
        if len(control_train) >= len(clean_train):
            break
        control_train.extend(members_of[group])
    control_train = sorted(control_train[: len(clean_train)])

    def manifest(train: list[int], val: list[int], test: list[int], note: str) -> dict:
        assignment = (
            dict.fromkeys(train, "train")
            | dict.fromkeys(val, "validation")
            | dict.fromkeys(test, "test")
        )
        return {
            "dataset": "BUSI",
            "provenance": "measured",
            "note": note,
            "seed": SEED,
            "derived_from": {
                "splits": str(args.splits),
                "audit": args.audit.name,
                "audit_doi": "10.17632/k8t3gnx9h6.1",
            },
            "grouping": {
                "kind": "union of dct-phash-64 groups and audit duplicate groups",
                "phash_groups": n_phash_groups,
                "merged_groups": n_merged,
            },
            "counts": {
                "train": len(train),
                "validation": len(val),
                "test": len(test),
                "total": len(assignment),
            },
            "class_balance": {
                split: dict(
                    sorted(
                        Counter(
                            records[i]["class"] for i, s in assignment.items() if s == split
                        ).items()
                    )
                )
                for split in ("train", "validation", "test")
            },
            "records": [
                {**records[i], "group": merged[i], "split": assignment[i]}
                for i in sorted(assignment)
            ],
        }

    clean = manifest(
        clean_train,
        clean_val,
        clean_test,
        "the 529 images the 2023 letter would keep, split on merged groups",
    )
    control = manifest(
        control_train,
        clean_val,
        clean_test,
        "size-matched training set drawn from the unfiltered collection; "
        "same validation and test images as the clean arm",
    )

    # The control must not have smuggled a held-out image into training.
    overlap = {r["stem"] for r in control["records"] if r["split"] == "train"} & {
        r["stem"] for r in clean["records"] if r["split"] in ("validation", "test")
    }
    if overlap:
        raise SystemExit(f"control training set overlaps held-out images: {overlap}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "e11_clean_split.json").write_text(
        json.dumps(clean, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "e11_control_split.json").write_text(
        json.dumps(control, indent=2) + "\n", encoding="utf-8"
    )

    summary = {
        "experiment": "e11_clean_split",
        "provenance": "measured",
        "grouping": clean["grouping"],
        "clean": {
            "counts": clean["counts"],
            "class_balance": clean["class_balance"],
        },
        "control": {
            "counts": control["counts"],
            "class_balance": control["class_balance"],
            "defective_images_in_train": sum(
                1
                for r in control["records"]
                if r["split"] == "train"
                and (r["stem"] in objectionable or r["stem"] in redundant)
            ),
        },
        "shared_test_images": len(clean_test),
        "excluded": {
            "clinically_objectionable": len(objectionable),
            "redundant_copies": len(redundant),
            "kept": len(clean_stems),
        },
    }
    (args.out_dir / "e11_clean_split_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print(f"phash groups {n_phash_groups} -> merged with audit: {n_merged}")
    print(f"clean pool   {len(clean_stems)} images")
    print(
        f"  clean   train {clean['counts']['train']:4d}  "
        f"val {clean['counts']['validation']:4d}  "
        f"test {clean['counts']['test']:4d}"
    )
    print(
        f"  control train {control['counts']['train']:4d}  "
        f"(of which {summary['control']['defective_images_in_train']} are "
        f"images the letter objected to or redundant copies)"
    )
    print(f"  shared test set: {len(clean_test)} images")
    print(f"wrote {args.out_dir / 'e11_clean_split.json'} and the control")


if __name__ == "__main__":
    main()
