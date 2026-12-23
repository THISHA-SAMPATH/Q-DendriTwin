"""R6 - Why the segmenter fails outright on one external scan in seven.

R5 found Dice falling from 0.718 on BUSI to 0.578 on BUS-BRA, and that the
collapse is bimodal: the lesion is missed entirely on 11.3% of external images
against 3.1% on BUSI, while the rest score near the BUSI distribution. A mean
cannot explain that; something separates the two modes.

The question this script exists to answer is not "what are failures like" but
the one that decides what the finding means:

    Is the model worse on BUS-BRA's images, or does BUS-BRA simply contain
    more of the images that were always hard?

Those have different consequences. If BUS-BRA holds more small or faint
lesions and the model fails on small faint lesions everywhere at the same
rate, the drop is a **composition** effect and the model has not got worse --
BUSI was an easier sample. If the model fails more often on BUS-BRA images
*within the same difficulty stratum*, that is a genuine **generalisation**
failure and the domain shift is real.

Stratifying by difficulty and comparing like with like is the only way to tell
them apart, and reporting the headline drop without doing so would leave the
more flattering reading available by default.

Three candidate factors, measured on both datasets so they can be compared:

* **lesion area fraction** -- at a fixed 128x128 input a small lesion survives
  as a handful of pixels, and BUS-BRA frames are roughly half BUSI's linear
  size before that resize;
* **lesion contrast** -- mean intensity inside the mask minus outside, the
  signal the model has to find;
* **bright burned-in annotation** -- the fraction of near-white pixels. BUS-BRA
  carries calipers and Portuguese labels (MAMA DIR., MAMA ESQ.) that BUSI
  frames do not, and they are high-intensity structures absent from training.

Evaluation is R5's exactly: same ONNX model, same 128x128 bilinear resize, same
threshold 0.6 selected on BUSI validation. BUSI is restricted to its **test**
split -- the model trained on the rest, so any other split would compare a
memorised set against an unseen one.

Run (serving environment):

    D:/qdt/envs/qdt-serve/Scripts/python.exe experiments/r6_failure_analysis.py
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from modules.dendritic.data import load_busi, load_image, load_mask
from modules.dendritic.segmentation import INPUT_SIZE, dice

BUSI_ROOT = Path("D:/qdt/datasets/busi_raw")
BRA_DIR = Path("D:/qdt/datasets/busbra_raw/extracted/BUSBRA")
SPLITS = Path(__file__).parent / "results" / "m3_busi_splits.json"
MODEL = Path("D:/qdt/models/unet_busi_v1.onnx")
OUT = Path(__file__).parent / "results" / "r6_failure_analysis.json"

THRESHOLD = 0.6
#: Near-white. Burned-in callipers and text are drawn at full intensity; real
#: tissue almost never reaches this.
BRIGHT = 0.9


def resize(array: np.ndarray, *, nearest: bool = False) -> np.ndarray:
    mode = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
    pil = Image.fromarray((np.clip(array, 0, 1) * 255).astype(np.uint8))
    return np.asarray(pil.resize((INPUT_SIZE, INPUT_SIZE), mode), dtype=np.float32) / 255.0


def describe(image: np.ndarray, mask: np.ndarray) -> dict:
    inside = image[mask]
    outside = image[~mask]
    return {
        "area_fraction": float(mask.mean()),
        "contrast": float(inside.mean() - outside.mean()) if inside.size else float("nan"),
        "bright_fraction": float((image > BRIGHT).mean()),
    }


def score(session, input_name: str, image: np.ndarray, mask: np.ndarray) -> tuple[float, bool]:
    logits = session.run(None, {input_name: image[None, None].astype(np.float32)})[0]
    probability = 1.0 / (1.0 + np.exp(-logits))
    prediction = probability[0, 0] > THRESHOLD
    return dice(prediction, mask), bool(prediction.sum() == 0)


def busi_cases(session, input_name):
    manifest = json.loads(SPLITS.read_text(encoding="utf-8"))
    test = {
        e["stem"]
        for e in manifest["records"]
        if e["split"] == "test" and e["class"] != "normal"
    }
    rows = []
    for record in load_busi(BUSI_ROOT):
        if record.stem not in test:
            continue
        raw = load_image(record.image_path)
        image = resize(raw)
        mask = resize(load_mask(record, raw.shape).astype(np.float64), nearest=True) > 0.5
        if not mask.any():
            continue
        d, empty = score(session, input_name, image, mask)
        rows.append({"id": record.stem, "dice": d, "empty": empty, **describe(image, mask)})
    return rows


def busbra_cases(session, input_name):
    rows = []
    for path in sorted((BRA_DIR / "Images").glob("*.png")):
        mask_path = BRA_DIR / "Masks" / f"mask_{path.stem.removeprefix('bus_')}.png"
        raw = load_image(path)
        image = resize(raw)
        mask = resize(load_image(mask_path), nearest=True) > 0.5
        if not mask.any():
            continue
        d, empty = score(session, input_name, image, mask)
        rows.append({"id": path.stem, "dice": d, "empty": empty, **describe(image, mask)})
    return rows


def wilson(successes: int, n: int, z: float = 1.96) -> list[float] | None:
    """Wilson score interval for a proportion.

    Needed because the BUSI strata hold about 32 images each, where a rate of
    "6.25%" is two events. Without an interval the stratified table invites a
    reading its sample size cannot support -- and the normal approximation is
    useless at these counts, and undefined at zero events, which one stratum
    has.
    """
    if n == 0:
        return None
    p = successes / n
    d = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / d
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def stratified(busi: list[dict], bra: list[dict], edges: np.ndarray) -> list[dict]:
    """Failure rate per difficulty stratum, with the strata fixed on BUSI.

    The cut points come from BUSI's quartiles rather than from the pooled data,
    so a stratum means the same thing in both columns. Deriving them from the
    pool would let BUS-BRA's own distribution move the boundaries and quietly
    re-ask the question.
    """
    out = []
    for low, high in itertools.pairwise(edges):
        a = [r for r in busi if low <= r["area_fraction"] < high]
        b = [r for r in bra if low <= r["area_fraction"] < high]
        fa = sum(1 for r in a if r["dice"] == 0)
        fb = sum(1 for r in b if r["dice"] == 0)
        ci_a, ci_b = wilson(fa, len(a)), wilson(fb, len(b))
        #: Only a stratum whose two intervals do not overlap is evidence of a
        #: difference. The rest are underpowered, which is not the same as
        #: equal, and the field below says so rather than leaving a ratio to
        #: imply more than the counts support.
        separated = bool(ci_a and ci_b and (ci_a[1] < ci_b[0] or ci_b[1] < ci_a[0]))
        out.append(
            {
                "area_fraction": f"[{low:.4f}, {high:.4f})",
                "busi_n": len(a),
                "busi_failures": fa,
                "busi_failure_rate": round(fa / len(a), 4) if a else None,
                "busi_failure_ci": ci_a,
                "busi_dice": round(float(np.mean([r["dice"] for r in a])), 4) if a else None,
                "busbra_n": len(b),
                "busbra_failures": fb,
                "busbra_failure_rate": round(fb / len(b), 4) if b else None,
                "busbra_failure_ci": ci_b,
                "busbra_dice": round(float(np.mean([r["dice"] for r in b])), 4) if b else None,
                "intervals_separated": separated,
            }
        )
    return out


def summary(rows: list[dict], key: str) -> dict:
    values = np.asarray([r[key] for r in rows], dtype=np.float64)
    values = values[np.isfinite(values)]
    return {
        "mean": round(float(values.mean()), 4),
        "median": round(float(np.median(values)), 4),
        "p10": round(float(np.percentile(values, 10)), 4),
        "p90": round(float(np.percentile(values, 90)), 4),
    }


def main() -> None:
    started = time.time()
    session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    busi = busi_cases(session, input_name)
    print(f"BUSI test lesions scored : {len(busi)}")
    bra = busbra_cases(session, input_name)
    print(f"BUS-BRA images scored    : {len(bra)}")

    failures = [r for r in bra if r["dice"] == 0.0]
    successes = [r for r in bra if r["dice"] > 0.0]

    edges = np.array(
        [0.0, *np.percentile([r["area_fraction"] for r in busi], [25, 50, 75]), 1.0]
    )

    result = {
        "experiment": "r6_failure_analysis",
        "provenance": "measured",
        "question": "Is the external drop a worse model, or a harder sample?",
        "threshold": THRESHOLD,
        "counts": {
            "busi_test_lesions": len(busi),
            "busbra_images": len(bra),
            "busbra_total_failures": len(failures),
            "busbra_failures_that_predicted_nothing": sum(1 for r in failures if r["empty"]),
            "busbra_failures_that_predicted_elsewhere": sum(
                1 for r in failures if not r["empty"]
            ),
        },
        "failure_vs_success_on_busbra": {
            factor: {
                "failures": summary(failures, factor),
                "successes": summary(successes, factor),
            }
            for factor in ("area_fraction", "contrast", "bright_fraction")
        },
        "dataset_comparison": {
            factor: {"busi_test": summary(busi, factor), "busbra": summary(bra, factor)}
            for factor in ("area_fraction", "contrast", "bright_fraction")
        },
        "stratified_by_lesion_area": stratified(busi, bra, edges),
        "wall_clock_s": round(time.time() - started, 1),
    }

    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "per_image"}, indent=2))
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
