"""Real segmentation adapter for Module 1, backed by the exported U-Net.

Serves the ONNX export rather than the PyTorch checkpoint, so the API
environment needs onnxruntime (about 15 MB) instead of torch (about 900 MB).
That is the whole point of the export: the training environment and the serving
environment have different dependency budgets (ADR-0002).

**What this is:** a 121k-parameter U-Net trained on 389 deduplicated BUSI
training images, producing a lesion mask at 128x128 which is resampled to the
input's native size.

**What this is not:** a clinically validated segmentation. Its measured test
Dice and the fact that it was trained on one public dataset from one centre are
recorded in `docs/EXPERIMENTS.md`, and every response carries the model version
so a result can be traced to the run that produced it.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import numpy as np

from app.adapters.protocols import SegmentationResult
from app.config import get_settings
from app.errors import AdapterUnavailableError, UnsupportedMediaError

log = logging.getLogger(__name__)

#: Default only. The served name comes from settings, so it can be changed
#: without editing code (ADR-0055).
ONNX_NAME = "unet_busi_v1.onnx"
INPUT_SIZE = 128
#: Fallback only. The trained threshold is read from the sidecar written beside
#: the export; a mismatch between the two would silently change every mask.
DEFAULT_THRESHOLD = 0.5


class UNetSegmenter:
    """Loads the ONNX model once, lazily, and reuses the session."""

    def __init__(self, model_dir: Path) -> None:
        self._model_dir = model_dir
        self._session: Any | None = None
        self._threshold = DEFAULT_THRESHOLD
        self._metadata: dict[str, Any] = {}

    @property
    def onnx_path(self) -> Path:
        # settings wins; the module constant is the fallback so a
        # direct construction in a test still works (ADR-0055).
        return self._model_dir / (get_settings().segmenter_name or ONNX_NAME)

    @property
    def sidecar_path(self) -> Path:
        return self.onnx_path.with_suffix(".json")

    @property
    def model_version(self) -> str:
        # The name comes from the sidecar, never a literal: hardcoded as
        # "unet-v1", this reported v1 in the interface while v2 was being
        # served, which is the one thing a version string must not do.
        trained_on = self._metadata.get("trained_on", "unknown")
        name = self._metadata.get("model", "unet")
        return f"{name}-{trained_on}"

    def _load(self) -> Any:
        if self._session is not None:
            return self._session

        if not self.onnx_path.exists():
            msg = (
                f"segmentation model not found at {self.onnx_path}. Export it with "
                f"experiments/m3_onnx_export.py."
            )
            raise AdapterUnavailableError(msg)

        try:
            import onnxruntime as ort
        except ModuleNotFoundError as error:  # pragma: no cover - environment dependent
            msg = "onnxruntime is not installed in this environment"
            raise AdapterUnavailableError(msg) from error

        if self.sidecar_path.exists():
            import json

            self._metadata = json.loads(self.sidecar_path.read_text(encoding="utf-8"))
            self._threshold = float(self._metadata.get("threshold", DEFAULT_THRESHOLD))
        else:
            log.warning(
                "no sidecar at %s; falling back to threshold %.2f, which is NOT the "
                "value selected on the validation set",
                self.sidecar_path,
                DEFAULT_THRESHOLD,
            )

        self._session = ort.InferenceSession(
            str(self.onnx_path), providers=["CPUExecutionProvider"]
        )
        log.info("loaded segmentation model %s", self.model_version)
        return self._session

    def segment(self, image_path: Path, *, out_dir: Path) -> SegmentationResult:
        from PIL import Image, UnidentifiedImageError

        session = self._load()
        started = time.perf_counter()

        try:
            with Image.open(image_path) as handle:
                grey = handle.convert("L")
                native_size = grey.size  # (width, height)
                small = grey.resize((INPUT_SIZE, INPUT_SIZE), Image.Resampling.BILINEAR)
                tensor = np.asarray(small, dtype=np.float32)[None, None] / 255.0
        except (UnidentifiedImageError, OSError) as error:
            msg = f"{image_path.name} is not a readable image"
            raise UnsupportedMediaError(msg) from error

        logits = session.run(["logits"], {"scan": tensor})[0][0, 0]
        probability = 1.0 / (1.0 + np.exp(-logits))
        mask_small = (probability > self._threshold).astype(np.uint8) * 255

        mask_image = Image.fromarray(mask_small).resize(native_size, Image.Resampling.NEAREST)
        mask = np.asarray(mask_image) > 127

        out_dir.mkdir(parents=True, exist_ok=True)
        mask_path = out_dir / f"{image_path.stem}_mask.png"
        mask_image.save(mask_path)

        # Saved at model resolution, not upscaled: the threshold is applied
        # here, before the nearest-neighbour resize above, so this is the array
        # the decision was actually made on. Upscaling it first would smooth
        # values the model never produced and let a sweep disagree with the
        # mask beside it.
        probability_path = out_dir / f"{image_path.stem}_probability.png"
        Image.fromarray((probability * 255).round().astype(np.uint8)).save(probability_path)

        latency_ms = (time.perf_counter() - started) * 1000
        area = int(mask.sum())
        if area == 0:
            log.info("%s: no lesion above threshold %.2f", image_path.name, self._threshold)

        return SegmentationResult(
            mask_path=mask_path,
            area_px=area,
            latency_ms=latency_ms,
            synthetic=False,
            probability_path=probability_path,
            threshold=self._threshold,
        )
