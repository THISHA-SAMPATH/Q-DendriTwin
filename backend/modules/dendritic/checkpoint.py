"""Saving and loading trained dendritic models.

A checkpoint is a `.npz` holding the two weight matrices, the soma threshold,
the configuration and — crucially — **what the model was trained on**. A model
file that does not record its own training provenance is how a synthetic-trained
model ends up quietly serving results that look clinical.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from modules.dendritic.dnm import DendriticNeuron, DNMConfig

CHECKPOINT_VERSION = 1


def save_checkpoint(
    model: DendriticNeuron,
    path: Path,
    *,
    feature_names: list[str],
    trained_on: str,
    metrics: dict[str, float] | None = None,
    notes: str = "",
    calibration: dict[str, dict[str, float]] | None = None,
) -> Path:
    """Write a checkpoint.

    `trained_on` is required and is carried into every response the model
    produces. Use "synthetic-phantoms" for the generator in `synthetic.py`, and
    a dataset identifier with its version for real data.

    `calibration` is the feature scaling the model was trained under. A rule
    threshold such as `extent > 0.631` is a statement about a *scaled* feature,
    so it is meaningless without the range that produced it. Omit it only for a
    model trained on the defaults in `FEATURE_SPECS`; a model trained on
    recalibrated ranges and loaded without them silently misreads every input.
    """
    if not trained_on:
        msg = "trained_on is required: a checkpoint must record its own data provenance"
        raise ValueError(msg)

    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "checkpoint_version": CHECKPOINT_VERSION,
        "config": asdict(model.config),
        "feature_names": feature_names,
        "trained_on": trained_on,
        "metrics": metrics or {},
        "notes": notes,
        "calibration": calibration or {},
    }
    np.savez_compressed(
        path,
        w=model.w,
        q=model.q,
        theta=np.array([model.theta]),
        metadata=np.array([json.dumps(metadata)]),
    )
    return path


def load_checkpoint(path: Path) -> tuple[DendriticNeuron, dict[str, Any]]:
    """Load a checkpoint and its metadata.

    Raises if the feature names do not match the current extractor: a model
    trained on a different feature set would silently produce nonsense.
    """
    if not path.exists():
        msg = f"no checkpoint at {path}"
        raise FileNotFoundError(msg)

    with np.load(path, allow_pickle=False) as data:
        metadata = json.loads(str(data["metadata"][0]))
        config = DNMConfig(**metadata["config"])
        model = DendriticNeuron(config)
        model.w = data["w"]
        model.q = data["q"]
        model.theta = float(data["theta"][0])

    from modules.dendritic.features import FEATURE_NAMES

    stored = metadata.get("feature_names", [])
    if stored != FEATURE_NAMES:
        msg = (
            "checkpoint feature names do not match the current extractor. "
            f"Checkpoint has {len(stored)} features, extractor has {len(FEATURE_NAMES)}. "
            "Retrain rather than loading this file."
        )
        raise ValueError(msg)

    return model, metadata
