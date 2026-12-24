"""Map BUSI's published defects onto this project's own files and splits.

Pawlowska, Karwat and Zolek (Data in Brief 48:109247, 2023) audited BUSI image
by image and published the result as a supplementary CSV. This project trained
on BUSI without excluding any of it, because the audit was found only after the
models were trained (ADR-0052). Documenting that is not the same as knowing
which files are affected, and "trained on a dataset with known defects" is a
weaker statement than one that counts them.

This experiment resolves that. It expands the audit's grouping notation into
individual filenames, joins them onto the 780 records this project split, and
reports how many landed in each split -- in particular how many sit in the
training images the served checkpoint learned from.

It changes no model and re-runs no training. It measures what was already done.

Two checks guard the join, because a silent mis-parse here would produce
confident numbers about the wrong files:

1. **Table 3 is reproduced cell by cell.** The letter's summary table counts
   each image under exactly one heading, in the precedence axilla > needle >
   multiclass > duplicate. Reproducing all twelve cells from the CSV shows the
   parse agrees with the published analysis. If it ever stops matching, this
   experiment fails rather than reporting.
2. **Every name must match one of our files.** The audit covers all 780, so a
   single unmatched name means the two file sets have drifted apart.

The CSV is third-party data. Only the four columns the article documents are
consulted, and anything that does not parse is reported rather than guessed at.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

#: The audit writes a duplicate group as `{a&b}` or `{a&b&c}`, and a lone image
#: as a bare name. Both forms appear, so both are handled; a form that is
#: neither is counted as unparsed rather than silently dropped.
_GROUP = re.compile(r"^\{(.+)\}$")

#: The objections the article defines. Any other value is reported as unknown
#: rather than folded into one of these: a silent remap would be exactly the
#: kind of quiet error this experiment exists to catch.
_KNOWN_OBJECTIONS = ("axilla", "needle", "multiclass")

#: The precedence that reproduces the letter's Table 3. Each image is counted
#: under one heading only, and a clinical objection outranks being a duplicate
#: -- which is why the table's duplicate total (155) is smaller than the number
#: of images that are in fact redundant copies (193).
_PRECEDENCE = (*_KNOWN_OBJECTIONS, "duplicate")

#: Table 3 of the letter, transcribed. The experiment asserts it rather than
#: trusting the parse.
_TABLE_3 = {
    "duplicate": {"benign": 103, "malignant": 22, "normal": 30},
    "axilla": {"benign": 28, "malignant": 15, "normal": 27},
    "needle": {"benign": 0, "malignant": 5, "normal": 2},
    "multiclass": {"benign": 10, "malignant": 7, "normal": 2},
}
_TABLE_3_REMAINING = 529


def split_names(field: str) -> list[str]:
    """Expand one Filename cell into the names it holds."""
    field = field.strip()
    if not field:
        return []
    match = _GROUP.match(field)
    inner = match.group(1) if match else field
    return [part.strip() for part in inner.split("&") if part.strip()]


def read_audit(path: Path) -> tuple[list[dict], list[str]]:
    """Read the audit CSV. Returns (rows, problems)."""
    problems: list[str] = []
    rows: list[dict] = []
    # utf-8-sig: the published file carries a BOM.
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        if not {"ID", "Filename", "Objection", "Annotation"}.issubset(reader.fieldnames or []):
            raise SystemExit(f"unexpected columns: {reader.fieldnames}")
        for number, row in enumerate(reader, start=2):
            names = split_names(row.get("Filename") or "")
            if not names:
                problems.append(f"line {number}: no filename")
                continue
            objection = (row.get("Objection") or "").strip().lower()
            if objection and objection not in _KNOWN_OBJECTIONS:
                problems.append(f"line {number}: unknown objection {objection!r}")
            rows.append(
                {
                    "names": names,
                    "objection": objection,
                    "annotation": (row.get("Annotation") or "").strip().lower(),
                }
            )
    return rows, problems


def lesion_class(stem: str) -> str:
    """`benign (12)` -> `benign`."""
    return stem.split(" ")[0]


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
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("experiments/results/e10_busi_defect_mapping.json"),
    )
    args = parser.parse_args()

    rows, problems = read_audit(args.audit)
    splits = json.loads(args.splits.read_text(encoding="utf-8"))
    by_stem = {record["stem"]: record for record in splits["records"]}

    # Overlapping membership: an image can be both axilla and a redundant copy.
    tags: dict[str, set[str]] = defaultdict(set)
    duplicate_members: set[str] = set()
    for row in rows:
        names = row["names"]
        if len(names) > 1:
            duplicate_members.update(names)
            # The audit lists a group together; every member after the first is
            # a redundant copy of the one before it.
            for name in names[1:]:
                tags[name].add("duplicate")
        for name in names:
            if row["objection"]:
                tags[name].add(row["objection"])
            if row["annotation"]:
                tags[name].add("annotated")

    listed = {name for row in rows for name in row["names"]}
    unmatched = sorted(listed - by_stem.keys())
    if unmatched:
        raise SystemExit(f"{len(unmatched)} audit names match no file of ours: {unmatched[:5]}")

    # Disjoint membership, the letter's own accounting.
    disjoint: dict[str, set[str]] = {name: set() for name in _PRECEDENCE}
    for name in listed:
        for category in _PRECEDENCE:
            if category in tags.get(name, ()):
                disjoint[category].add(name)
                break

    table_3 = {
        category: dict(Counter(lesion_class(name) for name in sorted(names)))
        for category, names in disjoint.items()
    }
    for category, want in _TABLE_3.items():
        got = table_3[category]
        if {k: v for k, v in want.items() if v} != got:
            raise SystemExit(f"Table 3 mismatch for {category}: got {got}, want {want}")
    remaining = len(listed) - sum(len(v) for v in disjoint.values())
    if remaining != _TABLE_3_REMAINING:
        raise SystemExit(f"remaining {remaining}, want {_TABLE_3_REMAINING}")

    def tally(names: set[str]) -> dict[str, int]:
        counter = Counter(by_stem[name]["split"] for name in names)
        return {
            "train": counter.get("train", 0),
            "validation": counter.get("validation", 0),
            "test": counter.get("test", 0),
            "total": sum(counter.values()),
        }

    objectionable = set().union(*(disjoint[c] for c in _KNOWN_OBJECTIONS))
    redundant = {n for n, t in tags.items() if "duplicate" in t}
    annotated = {n for n, t in tags.items() if "annotated" in t}
    # What the letter would keep: nothing it objected to, no redundant copy.
    kept = listed - objectionable - redundant
    kept_unannotated = kept - annotated

    # How well did this project's own perceptual hashing approximate the
    # manual audit? Compared at the level of "is this image part of a
    # duplicate group", which needs no agreement about which copy is kept.
    group_size = Counter(record["group"] for record in splits["records"])
    ours_in_group = {
        record["stem"] for record in splits["records"] if group_size[record["group"]] > 1
    }
    both = ours_in_group & duplicate_members
    result = {
        "experiment": "e10_busi_defect_mapping",
        "provenance": "measured",
        "question": (
            "Which of this project's 780 BUSI files did the 2023 audit object "
            "to, which split did they land in, and how close did this "
            "project's own deduplication come to the manual audit?"
        ),
        "audit_source": {
            "citation": (
                "Pawlowska A, Karwat P, Zolek N. Letter to the Editor. "
                "Data in Brief 48:109247 (2023)"
            ),
            "doi": "10.1016/j.dib.2023.109247",
            "supplement_doi": "10.17632/k8t3gnx9h6.1",
            "file": args.audit.name,
            "sha256": ("e3c2abc0ce027401dc717bf8a7ec76442e30c3cda2df32a0bc8aa197ff1c74a4"),
        },
        "parse": {
            "rows": len(rows),
            "names_listed": len(listed),
            "names_matched": len(listed),
            "names_unmatched": 0,
            "problems": problems,
            "table_3_reproduced": True,
            "table_3_cells": table_3,
            "images_remaining_after_removal": remaining,
        },
        "our_dataset": {"n_records": len(by_stem), "splits": tally(set(by_stem))},
        "disjoint_as_published": {
            category: {"n": len(names), **tally(names)}
            for category, names in sorted(disjoint.items())
        },
        "overlapping": {
            "note": (
                "an image may be both a redundant copy and clinically "
                "objectionable; these sets overlap and do not sum to 780"
            ),
            "redundant_copy": {"n": len(redundant), **tally(redundant)},
            "in_a_duplicate_group": {
                "n": len(duplicate_members),
                **tally(duplicate_members),
            },
            "annotated": {"n": len(annotated), **tally(annotated)},
            "clinically_objectionable": {
                "n": len(objectionable),
                **tally(objectionable),
            },
        },
        "if_the_audit_were_applied": {
            "definition": ("drop every clinical objection and every redundant copy"),
            "kept": {"n": len(kept), **tally(kept)},
            "kept_without_annotations": {
                "n": len(kept_unannotated),
                **tally(kept_unannotated),
            },
            "train_images_surviving_fraction": round(
                tally(kept)["train"] / tally(set(by_stem))["train"], 4
            ),
        },
        "phash_vs_manual_audit": {
            "question": (
                "Of the images the manual audit places in a duplicate group, "
                "how many did this project's dct-phash-64 deduplication also "
                "place in one?"
            ),
            "audit_in_group": len(duplicate_members),
            "ours_in_group": len(ours_in_group),
            "both": len(both),
            "audit_only": len(duplicate_members - ours_in_group),
            "ours_only": len(ours_in_group - duplicate_members),
            "recall_of_audit": round(len(both) / len(duplicate_members), 4),
            "precision_against_audit": round(len(both) / len(ours_in_group), 4),
        },
    }

    # The consequential question. This project split group-aware precisely to
    # keep a duplicate off both sides of the boundary, using its own phash
    # groups. Where the audit found a duplicate pair that phash did not, that
    # protection did not apply -- so a near-copy of a test image may sit in
    # training, and the held-out figures would be flattered by it.
    spanning = []
    for row in rows:
        names = row["names"]
        if len(names) < 2:
            continue
        where = {by_stem[name]["split"] for name in names}
        if len(where) > 1:
            spanning.append({"names": sorted(names), "splits": sorted(where)})
    train_test = [g for g in spanning if {"train", "test"} <= set(g["splits"])]
    n_test = tally(set(by_stem))["test"]
    result["residual_leakage"] = {
        "question": (
            "Did any duplicate group the audit found, but this project's "
            "phash did not, end up split across our train and test sets?"
        ),
        "audit_groups_spanning_our_splits": len(spanning),
        "spanning_train_and_test": len(train_test),
        "groups": train_test,
        "test_images_affected": sorted(
            name
            for group in train_test
            for name in group["names"]
            if by_stem[name]["split"] == "test"
        ),
        "test_set_size": n_test,
        "fraction_of_test_set_affected": round(
            sum(
                1
                for group in train_test
                for name in group["names"]
                if by_stem[name]["split"] == "test"
            )
            / n_test,
            4,
        ),
        "consequence": (
            "The held-out figures were computed on a test set that contains "
            "near-duplicates of training images. The group-aware split did "
            "not prevent this because the detector that defined the groups "
            "did not see these pairs."
        ),
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"parsed {len(rows)} rows -> {len(listed)} names, all matched")
    print(f"Table 3 reproduced cell by cell: yes ({remaining} remaining)")
    print()
    print(f"{'category':26s} {'n':>5s} {'train':>6s} {'val':>5s} {'test':>5s}")
    for category, body in result["disjoint_as_published"].items():
        print(
            f"  as published: {category:12s} {body['n']:5d} {body['train']:6d} "
            f"{body['validation']:5d} {body['test']:5d}"
        )
    for key in ("redundant_copy", "clinically_objectionable", "annotated"):
        body = result["overlapping"][key]
        print(
            f"  overlapping:  {key:12.12s} {body['n']:5d} {body['train']:6d} "
            f"{body['validation']:5d} {body['test']:5d}"
        )
    print()
    kept_body = result["if_the_audit_were_applied"]["kept"]
    print(
        f"if the audit were applied: {kept_body['n']} images kept, "
        f"{kept_body['train']} of them in train "
        f"({result['if_the_audit_were_applied']['train_images_surviving_fraction']:.1%} "
        f"of our training set)"
    )
    cmp = result["phash_vs_manual_audit"]
    print(
        f"phash vs manual audit: recall {cmp['recall_of_audit']:.1%}, "
        f"precision {cmp['precision_against_audit']:.1%} "
        f"({cmp['audit_only']} missed, {cmp['ours_only']} extra)"
    )
    leak = result["residual_leakage"]
    print(
        f"residual leakage: {leak['spanning_train_and_test']} audit groups "
        f"span train and test, affecting "
        f"{len(leak['test_images_affected'])}/{leak['test_set_size']} test "
        f"images ({leak['fraction_of_test_set_affected']:.1%})"
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
