"""Export the U-Net to ONNX and verify numerical parity.

An export is only useful if it computes the same function. This checks the ONNX
Runtime output against PyTorch on real test images and fails loudly if they
diverge, rather than reporting a file size and calling it done.

It also measures the actual latency of both runtimes on this CPU, because
"ONNX is faster" is a claim that needs a number, and records the real file sizes
rather than the blueprint's assumed 70% memory reduction.

Run:
    D:\\qdt\\envs\\qdt-train\\Scripts\\python.exe experiments\\m3_onnx_export.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import onnxruntime as ort
import torch
from PIL import Image

from modules.dendritic.data import load_busi, load_image
from modules.dendritic.segmentation import (
    INPUT_SIZE,
    UNetConfig,
    build_unet,
    count_parameters,
)

BUSI_ROOT = Path(r"D:\qdt\datasets\busi_raw")
MODEL_DIR = Path(r"D:\qdt\models")
CHECKPOINT = MODEL_DIR / "unet_busi_v1.pt"
ONNX_PATH = MODEL_DIR / "unet_busi_v1.onnx"
PARITY_TOLERANCE = 1e-4


def main() -> None:
    # Arguments default to the v1 artefacts, so running this with no flags is
    # exactly what it always did. They exist so a second model can be exported
    # without overwriting the one the application serves (ADR-0055).
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--onnx", type=Path, default=ONNX_PATH)
    parser.add_argument("--model-name", default="unet_busi_v1")
    parser.add_argument(
        "--result",
        type=Path,
        default=None,
        help="where to write the parity/latency record; defaults to the v1 one",
    )
    args = parser.parse_args()
    payload = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    model = build_unet(
        UNetConfig(base_width=payload["config"]["base_width"], depth=payload["config"]["depth"])
    )
    model.load_state_dict(payload["state_dict"])
    model.eval()
    print(f"loaded checkpoint, {count_parameters(model):,} parameters")

    dummy = torch.zeros(1, 1, INPUT_SIZE, INPUT_SIZE)
    torch.onnx.export(
        model,
        (dummy,),
        str(args.onnx),
        input_names=["scan"],
        output_names=["logits"],
        dynamic_axes={"scan": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )
    print(f"exported {args.onnx}")

    session = ort.InferenceSession(str(args.onnx), providers=["CPUExecutionProvider"])

    # Parity on real images, not on noise: BatchNorm in eval mode and the
    # transposed convolutions are where exports usually diverge, and both are
    # input-dependent.
    manifest = json.loads(
        (ROOT / "experiments" / "results" / "m3_busi_splits.json").read_text(encoding="utf-8")
    )
    records = {r.stem: r for r in load_busi(BUSI_ROOT)}
    test_stems = [e["stem"] for e in manifest["records"] if e["split"] == "test"][:32]
    batch = np.zeros((len(test_stems), 1, INPUT_SIZE, INPUT_SIZE), dtype=np.float32)
    for i, stem in enumerate(test_stems):
        raw = load_image(records[stem].image_path)
        pil = Image.fromarray((np.clip(raw, 0, 1) * 255).astype(np.uint8))
        batch[i, 0] = (
            np.asarray(
                pil.resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.BILINEAR),
                dtype=np.float32,
            )
            / 255.0
        )

    with torch.no_grad():
        torch_out = model(torch.from_numpy(batch)).numpy()
    onnx_out = session.run(["logits"], {"scan": batch})[0]

    max_difference = float(np.abs(torch_out - onnx_out).max())
    mean_difference = float(np.abs(torch_out - onnx_out).mean())
    print(f"\nparity on {len(test_stems)} real test scans:")
    print(f"  max  absolute difference {max_difference:.3e}")
    print(f"  mean absolute difference {mean_difference:.3e}")

    # Agreement on the thresholded mask is what actually matters downstream.
    threshold = float(payload["threshold"])
    torch_mask = 1 / (1 + np.exp(-torch_out)) > threshold
    onnx_mask = 1 / (1 + np.exp(-onnx_out)) > threshold
    disagreeing = int((torch_mask != onnx_mask).sum())
    total = int(torch_mask.size)
    print(
        f"  mask pixels disagreeing   {disagreeing}/{total} ({disagreeing / total * 100:.4f}%)"
    )

    if max_difference > PARITY_TOLERANCE:
        msg = (
            f"ONNX output diverges from PyTorch by {max_difference:.3e}, over the "
            f"{PARITY_TOLERANCE:.0e} tolerance. The export is not usable."
        )
        raise AssertionError(msg)

    single = batch[:1]
    with torch.no_grad():
        for _ in range(5):
            model(torch.from_numpy(single))
        start = time.perf_counter()
        for _ in range(30):
            model(torch.from_numpy(single))
        torch_ms = (time.perf_counter() - start) / 30 * 1000

    for _ in range(5):
        session.run(["logits"], {"scan": single})
    start = time.perf_counter()
    for _ in range(30):
        session.run(["logits"], {"scan": single})
    onnx_ms = (time.perf_counter() - start) / 30 * 1000

    checkpoint_kb = args.checkpoint.stat().st_size / 1024
    onnx_kb = args.onnx.stat().st_size / 1024

    print("\nlatency, single 128x128 scan, 4 CPU threads:")
    print(f"  PyTorch       {torch_ms:6.1f} ms")
    print(f"  ONNX Runtime  {onnx_ms:6.1f} ms  ({torch_ms / onnx_ms:.2f}x)")
    print("\nfile size:")
    print(f"  .pt           {checkpoint_kb:7.1f} KB")
    print(f"  .onnx         {onnx_kb:7.1f} KB")

    result = {
        "experiment": "m3_onnx_export",
        "provenance": "measured",
        "opset": 17,
        "parameters": count_parameters(model),
        "parity": {
            "scans_checked": len(test_stems),
            "max_abs_difference": max_difference,
            "mean_abs_difference": mean_difference,
            "tolerance": PARITY_TOLERANCE,
            "mask_pixels_disagreeing": disagreeing,
            "mask_pixels_total": total,
        },
        "latency_ms": {
            "pytorch": torch_ms,
            "onnxruntime": onnx_ms,
            "speedup": torch_ms / onnx_ms,
        },
        "file_size_kb": {"pt": checkpoint_kb, "onnx": onnx_kb},
        "note": (
            "File sizes are the serialised weights of a 121k-parameter model, not "
            "process memory. The blueprint's claim that ONNX reduces memory by 70% "
            "is not tested here and is not supported by these figures."
        ),
    }
    # Sidecar beside the export. The serving adapter reads the threshold from
    # here: hard-coding 0.5 in the adapter would silently discard the value
    # chosen on the validation set and change every mask it produces.
    sidecar = {
        "model": args.model_name,
        "threshold": threshold,
        "input_size": INPUT_SIZE,
        "trained_on": payload["trained_on"],
        "best_val_dice": payload["best_val_dice"],
        "seed": payload["seed"],
        "parameters": count_parameters(model),
        "opset": 17,
        "provenance": "derived",
        "limitations": (
            "Trained on 389 deduplicated BUSI training images from one centre. "
            "Not clinically validated. Masks are predictions, not annotations."
        ),
    }
    args.onnx.with_suffix(".json").write_text(json.dumps(sidecar, indent=2), encoding="utf-8")
    print(f"wrote {args.onnx.with_suffix('.json')}")

    out = args.result or ROOT / "experiments" / "results" / "m3_onnx.json"
    out.write_text(json.dumps(result, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
