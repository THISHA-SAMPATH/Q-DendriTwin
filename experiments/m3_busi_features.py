"""Measure how wrong the phantom-calibrated feature ranges are on real data.

The 18 feature scaling ranges in `FEATURE_SPECS` were set from the synthetic
phantom generator. This measures, per feature, what fraction of real BUSI
training values fall outside that range -- a feature clipped at 0 or 1 for half
its inputs carries far less information than its name suggests -- and emits the
replacement ranges measured from the **training split only**.

The model comparison lives in `m3_busi_ablation.py`, which runs it under three
mask conditions; a single-condition comparison on radiologist masks is not a
measurement of this platform's task (ADR-0017).

Run:
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_busi_features.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.data import load_busi, load_image, load_mask
from modules.dendritic.features import FEATURE_NAMES, FEATURE_SPECS, extract_features

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")


def main() -> None:
    results_dir = ROOT / "experiments" / "results"
    manifest = json.loads((results_dir / "m3_busi_splits.json").read_text(encoding="utf-8"))
    records = {r.stem: r for r in load_busi(BUSI_ROOT)}

    entries = [
        e
        for e in manifest["records"]
        if e["split"] == "train" and e["class"] in ("benign", "malignant")
    ]
    print(f"extracting raw features from {len(entries)} training lesions")
    started = time.perf_counter()
    rows = np.zeros((len(entries), len(FEATURE_NAMES)))
    for i, entry in enumerate(entries):
        record = records[entry["stem"]]
        image = load_image(record.image_path)
        raw = extract_features(image, load_mask(record, image.shape), scaled=False)
        rows[i] = [raw[name] for name in FEATURE_NAMES]
    print(f"  done in {time.perf_counter() - started:.0f}s")

    print(f"\n{'feature':24} {'phantom range':>22}  {'BUSI p1-p99':>22}  clipped")
    report = {}
    for index, spec in enumerate(FEATURE_SPECS):
        finite = rows[:, index][np.isfinite(rows[:, index])]
        p1, p99 = float(np.percentile(finite, 1)), float(np.percentile(finite, 99))
        clipped = float(np.mean((finite <= spec.low) | (finite >= spec.high)))
        report[spec.name] = {
            "phantom_low": spec.low,
            "phantom_high": spec.high,
            "busi_p1": round(p1, 4),
            "busi_p99": round(p99, 4),
            "fraction_clipped_by_phantom_range": round(clipped, 4),
        }
        print(
            f"{spec.name:24} [{spec.low:8.3f},{spec.high:8.3f}]  "
            f"[{p1:8.3f},{p99:8.3f}]  {clipped * 100:5.1f}%"
        )

    worst = sorted(report.items(), key=lambda kv: -kv[1]["fraction_clipped_by_phantom_range"])
    print("\nworst-calibrated features:")
    for name, entry in worst[:5]:
        print(f"  {name:24} {entry['fraction_clipped_by_phantom_range'] * 100:5.1f}% clipped")

    payload = {
        "experiment": "m3_busi_features",
        "provenance": "measured",
        "source": "BUSI training split only, radiologist masks",
        "n_lesions": len(entries),
        "features": report,
        "note": (
            "Percentiles are measured on the training split alone. Calibrating on "
            "all splits would leak test-set distribution into the feature scaling."
        ),
    }
    out = results_dir / "m3_feature_calibration.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
