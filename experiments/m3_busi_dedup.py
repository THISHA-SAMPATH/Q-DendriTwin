"""Deduplicate BUSI and build leak-free splits.

BUSI is known to contain duplicated and near-duplicated images. A naive random
split puts copies of the same scan in both train and test, and the resulting
score measures memorisation. This script measures how bad the problem is here,
groups the duplicates, and writes a split manifest that every later experiment
loads instead of splitting for itself.

Run:
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_busi_dedup.py
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.data import (
    group_near_duplicates,
    grouped_stratified_split,
    load_busi,
    load_image,
    perceptual_hash,
    verify_no_group_leaks,
)

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
THRESHOLD = 6
SEED = 20261222


def main() -> None:
    out_dir = ROOT / "experiments" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    records = load_busi(BUSI_ROOT)
    print(f"loaded {len(records)} BUSI records")
    print("  by class:", dict(Counter(r.label_class for r in records)))

    print("\nhashing...")
    started = time.perf_counter()
    hashes = [perceptual_hash(load_image(r.image_path)) for r in records]
    print(f"  {len(hashes)} hashes in {time.perf_counter() - started:.1f}s")

    labels = [r.label_class for r in records]
    groups, report = group_near_duplicates(hashes, labels, threshold=THRESHOLD)

    print(f"\n=== duplicates at Hamming threshold {THRESHOLD} ===")
    print(f"  records                : {report.n_records}")
    print(f"  distinct groups        : {report.n_groups}")
    print(f"  redundant images       : {report.n_records - report.n_groups}")
    print(f"  exact-hash pairs       : {report.exact_duplicate_pairs}")
    print(f"  near-duplicate pairs   : {report.near_duplicate_pairs}")
    print(f"  largest group          : {report.largest_group}")
    print(f"  cross-class groups     : {len(report.cross_class_groups)}")
    for combination in Counter(report.cross_class_groups).most_common():
        print(f"      {combination[0]} x{combination[1]}")

    members: dict[int, list[int]] = defaultdict(list)
    for index, group in enumerate(groups):
        members[group].append(index)
    worst = sorted(members.values(), key=len, reverse=True)[:5]
    print("\n  largest duplicate groups:")
    for indices in worst:
        if len(indices) < 2:
            continue
        print(f"      {len(indices)}x: {[records[i].stem for i in indices]}")

    # How much would a naive split have leaked?
    import numpy as np

    rng = np.random.default_rng(SEED)
    order = rng.permutation(len(records))
    naive_train = set(order[: int(0.6 * len(records))].tolist())
    naive_test = set(order[int(0.8 * len(records)) :].tolist())
    leaked = sum(
        1
        for indices in members.values()
        for i in indices
        if i in naive_test and any(j in naive_train for j in indices if j != i)
    )
    print(
        f"\n  a naive random 60/20/20 split would leak {leaked} test images "
        f"({leaked / max(len(naive_test), 1) * 100:.1f}% of the test set)"
    )

    splits = grouped_stratified_split(groups, labels, seed=SEED)
    verify_no_group_leaks(groups, splits)
    names = ("train", "validation", "test")
    print("\n=== grouped stratified split (verified leak-free) ===")
    for name, indices in zip(names, splits, strict=True):
        counts = Counter(records[i].label_class for i in indices)
        print(f"  {name:11} {len(indices):4d}  {dict(counts)}")

    manifest = {
        "dataset": "BUSI",
        "source": "theshoaibme/panorgan-busi-breast-ultrasound (Hugging Face), CC-BY-4.0",
        "original_citation": (
            "Al-Dhabyani W, Gomaa M, Khaled H, Fahmy A. Dataset of breast ultrasound "
            "images. Data in Brief. 2020;28:104863. doi:10.1016/j.dib.2019.104863"
        ),
        "provenance": "measured",
        "hash": {"kind": "dct-phash-64", "threshold": THRESHOLD},
        "seed": SEED,
        "duplicate_report": {
            "n_records": report.n_records,
            "n_groups": report.n_groups,
            "redundant_images": report.n_records - report.n_groups,
            "exact_duplicate_pairs": report.exact_duplicate_pairs,
            "near_duplicate_pairs": report.near_duplicate_pairs,
            "largest_group": report.largest_group,
            "cross_class_groups": [list(c) for c in report.cross_class_groups],
            "naive_split_would_leak": leaked,
        },
        "records": [
            {
                "stem": r.stem,
                "class": r.label_class,
                "relpath": str(r.image_path.relative_to(BUSI_ROOT)).replace("\\", "/"),
                "n_masks": len(r.mask_paths),
                "group": groups[i],
                "phash": f"{hashes[i]:016x}",
                "split": names[next(k for k, s in enumerate(splits) if i in set(s))],
            }
            for i, r in enumerate(records)
        ],
    }

    # Recompute split membership efficiently rather than the O(n^2) above.
    lookup = {}
    for name, indices in zip(names, splits, strict=True):
        for i in indices:
            lookup[i] = name
    for i, entry in enumerate(manifest["records"]):  # type: ignore[index]
        entry["split"] = lookup[i]

    path = out_dir / "m3_busi_splits.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
