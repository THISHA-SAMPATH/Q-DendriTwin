"""What a reader actually waits for: CPU inference latency on Module 1.

`docs/TESTING.md` promised a latency benchmark for several revisions and never
had one. Single-sample figures did exist -- claim 1.6 records 2.46 ms for the
ONNX model on one scan, claim 5.1 records 111 ms observed on one run -- but a
single sample is not a measurement of a pipeline. There was no distribution, no
p95, and no attribution of the cost to a stage, so nobody could say what was
slow or whether anything was.

What is measured, on the real adapters the API serves:

1. **Cold start.** Creating the ONNX session and running the first scan
   through it. Paid once per process, and it is the figure that decides
   whether the first request after a restart feels broken.
2. **Segmentation**, as the adapter itself reports it -- the same
   `latency_ms` the API returns, not a re-timing of a re-implementation.
3. **The model alone.** `session.run` on an already-prepared tensor, so the
   share of segmentation that is the network rather than image handling is
   visible.
4. **Classification**, the dendritic half of Module 1: radiomic features over
   the predicted mask, then the trained network.

What is deliberately not measured: HTTP parsing, the upload itself, the
database write and the browser. Those are real waiting time but they are not
inference, and mixing them in would hide the figure this file exists to
report. The numbers here are a floor on request latency, not an estimate of
it.

**These numbers are machine-specific.** They are recorded with the machine
that produced them and they will not reproduce on different hardware, which is
why this experiment's timings are excluded from `reprodiff verify` (ADR-0066).

Runs on the serve environment: ONNX Runtime and Pillow, no torch.

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\e16_inference_latency.py
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import onnxruntime as ort
from PIL import Image

from app.adapters.dendritic import CHECKPOINT_NAME, DendriticModule
from app.adapters.segmenter import INPUT_SIZE, UNetSegmenter
from app.errors import AdapterUnavailableError

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
MODEL_DIR = Path(r"D:\qdt\models")

#: Scans to time. Latency does not depend on the lesion, so this samples
#: rather than sweeping: every scan is resized to the same 128x128 tensor
#: before the model sees it, and the only per-scan variation left is decoding
#: the source PNG, whose size does vary.
DEFAULT_SCANS = 40
#: Timed passes per scan, after a warm-up pass that is thrown away. More than
#: one because a single sample on a laptop under Windows is mostly noise.
DEFAULT_REPEATS = 5
#: Scans used to warm the session before anything is timed.
WARMUP_SCANS = 3


def lesion_scans(root: Path) -> list[Path]:
    """Every BUSI scan that has a mask, in a stable order.

    Normal scans are excluded for the same reason as in E15: the classifier
    refuses an empty mask, so half the pipeline would not run on them.
    """
    found: list[Path] = []
    for kind in ("benign", "malignant"):
        folder = root / kind
        if not folder.is_dir():
            continue
        for image in sorted(folder.glob("*.png")):
            if image.stem.endswith("_mask"):
                continue
            if (folder / f"{image.stem}_mask.png").is_file():
                found.append(image)
    return found


def sample(scans: list[Path], count: int) -> list[Path]:
    """A deterministic spread across the set rather than the first N.

    The first N would be all of `benign`, and benign scans are smaller on
    average, which would quietly understate decode time.
    """
    if count >= len(scans):
        return scans
    stride = len(scans) / count
    return [scans[int(i * stride)] for i in range(count)]


def cpu_name() -> str:
    """The CPU's brand string, so the figures can be attributed to a machine.

    `platform.processor()` returns a family/model/stepping string on Windows,
    which is correct but unreadable. The brand string is the thing a reader can
    look up and compare their own hardware against.
    """
    if sys.platform != "win32":  # pragma: no cover - this project develops on Windows
        return platform.processor()
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
        )
        with key:
            value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        return str(value).strip()
    except OSError:
        return platform.processor()


def quantiles(values: list[float]) -> dict[str, float]:
    array = np.asarray(values, dtype=np.float64)
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return {"n": 0}
    return {
        "n": int(finite.size),
        "mean": float(finite.mean()),
        "median": float(np.median(finite)),
        "p05": float(np.quantile(finite, 0.05)),
        "p95": float(np.quantile(finite, 0.95)),
        "min": float(finite.min()),
        "max": float(finite.max()),
    }


def tensor_for(image_path: Path) -> np.ndarray:
    """The input the segmenter builds, so the model can be timed on its own.

    Mirrors `UNetSegmenter.segment` exactly. If that preprocessing ever
    changes, this would time a tensor the product does not use, so the caller
    checks the shape against the session's own input signature before timing.
    """
    with Image.open(image_path) as handle:
        grey = handle.convert("L")
        small = grey.resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.BILINEAR)
        return np.asarray(small, dtype=np.float32)[None, None] / 255.0


def measure_cold_start(model_dir: Path, scan: Path, out_dir: Path) -> dict[str, float]:
    """Session creation and the first scan, on a segmenter nothing has touched.

    Separate from the steady-state figures because it is paid once and it is
    an order of magnitude larger; averaging it in would flatter neither number.
    """
    segmenter = UNetSegmenter(model_dir)
    started = time.perf_counter()
    segmenter._load()  # the lazy load is what is being timed
    session_ms = (time.perf_counter() - started) * 1000.0

    first = segmenter.segment(scan, out_dir=out_dir)
    return {
        "session_creation_ms": session_ms,
        "first_segment_ms": first.latency_ms,
        "total_ms": session_ms + first.latency_ms,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--busi-root", default=str(BUSI_ROOT))
    parser.add_argument("--model-dir", default=str(MODEL_DIR))
    parser.add_argument("--scans", type=int, default=DEFAULT_SCANS)
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    parser.add_argument(
        "--out", default=str(ROOT / "experiments" / "results" / "e16_inference_latency.json")
    )
    args = parser.parse_args()

    model_dir = Path(args.model_dir)
    everything = lesion_scans(Path(args.busi_root))
    if not everything:
        print(f"no lesion scans under {args.busi_root}", file=sys.stderr)
        return 1
    scans = sample(everything, args.scans)
    started = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="qdt-e16-") as workspace:
        out_dir = Path(workspace)
        cold = measure_cold_start(model_dir, scans[0], out_dir)

        segmenter = UNetSegmenter(model_dir)
        session = segmenter._load()  # the session is needed for the model-only timing
        classifier = DendriticModule(model_dir)

        # Warm up: the first few calls through a fresh session are not
        # representative, and the figure that covers them is `cold` above.
        for scan in scans[:WARMUP_SCANS]:
            segmenter.segment(scan, out_dir=out_dir)

        segment_ms: list[float] = []
        model_ms: list[float] = []
        classify_ms: list[float] = []
        pipeline_ms: list[float] = []
        decode_px: list[int] = []
        refused = 0

        # The batch dimension is symbolic in the export ('batch'), so only the
        # fixed dimensions can be checked. Those are the ones preprocessing
        # could get wrong.
        expected = tuple(session.get_inputs()[0].shape)
        fixed = [(i, d) for i, d in enumerate(expected) if isinstance(d, int)]
        for scan in scans:
            tensor = tensor_for(scan)
            if any(tensor.shape[i] != d for i, d in fixed):
                msg = f"preprocessing produces {tensor.shape}, model wants {expected}"
                raise SystemExit(msg)
            with Image.open(scan) as handle:
                decode_px.append(handle.size[0] * handle.size[1])

            for _ in range(args.repeats):
                result = segmenter.segment(scan, out_dir=out_dir)
                segment_ms.append(result.latency_ms)

                model_started = time.perf_counter()
                session.run(["logits"], {"scan": tensor})
                model_ms.append((time.perf_counter() - model_started) * 1000.0)

                try:
                    classification = classifier.classify(scan, result.mask_path)
                except AdapterUnavailableError:
                    # An empty predicted mask. The classifier refusing is
                    # correct behaviour (ADR-0011), not a measurement failure.
                    refused += 1
                    continue
                classify_ms.append(classification.latency_ms)
                pipeline_ms.append(result.latency_ms + classification.latency_ms)

    payload = {
        "description": (
            "CPU inference latency for Module 1 on the served adapters, measured on "
            "one machine. Timings are hardware-specific and are not reproducible "
            "across machines."
        ),
        "provenance": "MEASURED",
        "machine": {
            "platform": platform.platform(),
            "cpu": cpu_name(),
            "processor": platform.processor(),
            "logical_cpus": os.cpu_count() or 0,
            "python": platform.python_version(),
            "onnxruntime": ort.__version__,
            "numpy": np.__version__,
            "providers": list(ort.get_available_providers()),
            "note": (
                "No CUDA and no discrete GPU, which is the constraint the platform "
                "was designed against (CLAUDE.md section 5). It is not, however, the "
                "8 GB laptop with integrated graphics that section describes: this "
                "is a 2014 quad-core desktop. The figures are of the right class "
                "for that constraint but were not measured on that machine."
            ),
        },
        "configuration": {
            "segmenter": segmenter.onnx_path.name,
            "classifier_checkpoint": CHECKPOINT_NAME,
            "n_scans": len(scans),
            "repeats_per_scan": args.repeats,
            "warmup_scans": WARMUP_SCANS,
            "input_size": INPUT_SIZE,
            "scans_available": len(everything),
            "source_pixels": quantiles([float(px) for px in decode_px]),
        },
        "cold_start_ms": cold,
        "steady_state_ms": {
            "segment": quantiles(segment_ms),
            "model_only": quantiles(model_ms),
            "classify": quantiles(classify_ms),
            "segment_plus_classify": quantiles(pipeline_ms),
        },
        "findings": {
            "median_segment_ms": float(np.median(segment_ms)),
            "median_model_only_ms": float(np.median(model_ms)),
            "model_share_of_segment": float(np.median(model_ms) / np.median(segment_ms)),
            "median_pipeline_ms": float(np.median(pipeline_ms)) if pipeline_ms else None,
            "p95_pipeline_ms": float(np.quantile(pipeline_ms, 0.95)) if pipeline_ms else None,
            "classifier_refusals": refused,
            "note": (
                "model_share_of_segment is the fraction of segmentation spent inside "
                "the network. A small share means the cost is image handling and "
                "file writing, not the model, and that optimising the model would "
                "buy almost nothing."
            ),
        },
        "runtime_seconds": time.perf_counter() - started,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    f = payload["findings"]
    print(f"{len(scans)} scans x {args.repeats} repeats on {cpu_name()}")
    print(
        f"  cold start: {cold['session_creation_ms']:.1f} ms session + "
        f"{cold['first_segment_ms']:.1f} ms first scan"
    )
    print(f"  segment: median {f['median_segment_ms']:.1f} ms")
    print(
        f"  of which the model: {f['median_model_only_ms']:.1f} ms "
        f"({f['model_share_of_segment']:.0%})"
    )
    if f["median_pipeline_ms"] is not None:
        print(
            f"  segment + classify: median {f['median_pipeline_ms']:.1f} ms, "
            f"p95 {f['p95_pipeline_ms']:.1f} ms"
        )
    print(f"  classifier refusals (empty mask): {f['classifier_refusals']}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
