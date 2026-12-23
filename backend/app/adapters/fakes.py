"""Fixture-backed adapters.

These exist so the full pipeline, the test suite and the interface can run with
no models present. Everything they produce is deterministic from a seed and is
marked `synthetic=True`, which carries through to a SYNTHETIC provenance label
and a visible badge in the interface.

They are not a fallback. If a real adapter is requested and unavailable, the
application raises `AdapterUnavailableError` rather than quietly substituting
one of these — a caller must never be unable to tell which it is talking to.
"""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

from app.adapters.protocols import (
    AggregationResult,
    ClassificationResult,
    DecisionRule,
    MeshResult,
    QKDSessionResult,
    ScoredCompound,
    ScreeningResult,
    SegmentationResult,
)


def _rng_for(seed: int, *parts: str) -> random.Random:
    """A generator keyed by the seed and the inputs, so results are stable."""
    digest = hashlib.sha256(":".join((str(seed), *parts)).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))  # noqa: S311 — fixtures, not cryptography


#: Used when a fake is handed a path with no image behind it.
DEFAULT_FAKE_SIZE = (256, 256)


class FakeSegmenter:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def segment(self, image_path: Path, *, out_dir: Path) -> SegmentationResult:
        """A deterministic ellipse, actually written to disk.

        It writes the file rather than only naming one because the UI is meant
        to be runnable without any model present: a fake that promises a mask
        and leaves nothing there would break the overlay in exactly the mode
        that exists to avoid needing models. The result is still labelled
        SYNTHETIC, so nothing can mistake it for a segmentation.
        """
        from PIL import Image, ImageDraw

        rng = _rng_for(self._seed, "segment", image_path.name)
        out_dir.mkdir(parents=True, exist_ok=True)
        mask_path = out_dir / "mask.png"

        # A fake must not require a real file: callers legitimately pass a
        # path that does not exist, which is much of the point of having one.
        try:
            with Image.open(image_path) as handle:
                width, height = handle.size
        except (FileNotFoundError, OSError):
            width, height = DEFAULT_FAKE_SIZE

        radius_x = max(4, int(width * rng.uniform(0.12, 0.22)))
        radius_y = max(4, int(height * rng.uniform(0.12, 0.22)))
        centre_x = int(width * rng.uniform(0.35, 0.65))
        centre_y = int(height * rng.uniform(0.35, 0.65))

        mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(mask).ellipse(
            [
                centre_x - radius_x,
                centre_y - radius_y,
                centre_x + radius_x,
                centre_y + radius_y,
            ],
            fill=255,
        )
        mask.save(mask_path)

        import math

        return SegmentationResult(
            mask_path=mask_path,
            area_px=int(math.pi * radius_x * radius_y),
            latency_ms=rng.uniform(80.0, 240.0),
            synthetic=True,
        )


class FakeClassifier:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def classify(self, image_path: Path, mask_path: Path | None) -> ClassificationResult:
        rng = _rng_for(self._seed, "classify", image_path.name)
        return ClassificationResult(
            label=rng.choice(["benign", "malignant", "normal"]),
            confidence=rng.uniform(0.55, 0.95),
            latency_ms=rng.uniform(4.0, 18.0),
            synthetic=True,
        )


class FakeRuleEngine:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def extract(self, features: dict[str, float]) -> list[DecisionRule]:
        rng = _rng_for(self._seed, "rules", *sorted(features))
        names = sorted(features) or ["echo_heterogeneity", "boundary_irregularity"]
        return [
            DecisionRule(
                expression=f"IF {names[i % len(names)]} > {rng.uniform(0.2, 0.8):.2f} "
                f"THEN elevated risk",
                support=rng.uniform(0.1, 0.6),
                fidelity=rng.uniform(0.85, 0.98),
                rank=i,
            )
            for i in range(3)
        ]

    def features_for(self, image_path: Path, mask_path: Path) -> dict[str, float]:
        """Fixed features, so a fake run is reproducible and obviously fake."""
        from modules.dendritic.features import FEATURE_NAMES

        rng = _rng_for(self._seed, "features", image_path.name, mask_path.name)
        return {name: round(rng.uniform(0.1, 0.9), 3) for name in FEATURE_NAMES}

    def holds(self, expression: str, features: dict[str, float]) -> bool:
        """The fake's rules are not real expressions, so none of them fires."""
        return False


class FakeQKD:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def exchange(
        self, *, distance_km: float, pulses: int, attack: str | None
    ) -> QKDSessionResult:
        rng = _rng_for(self._seed, "qkd", str(distance_km), str(attack))

        # Crude stand-ins with the right qualitative behaviour, so the UI and
        # tests exercise the correct branches before the real simulator lands.
        if attack == "intercept_resend":
            qber = rng.uniform(0.22, 0.27)  # IR drives QBER toward 0.25
            pns = False
        elif attack == "pns":
            qber = rng.uniform(0.01, 0.03)  # PNS introduces NO extra error
            pns = True  # caught by yield consistency instead
        else:
            qber = rng.uniform(0.005, 0.02)
            pns = False

        key_rate = max(0.0, 1e-4 * (1.0 - distance_km / 120.0) * (1.0 - qber * 9.0))
        aborted = key_rate <= 0.0 or pns

        if pns:
            reason = "decoy-state yield inconsistency (possible photon-number splitting)"
        elif key_rate <= 0.0:
            reason = "estimated secure key rate is non-positive"
        else:
            reason = None

        return QKDSessionResult(
            distance_km=distance_km,
            qber=qber,
            y1_lower=rng.uniform(1e-5, 1e-4),
            e1_upper=qber * rng.uniform(1.1, 1.4),
            key_rate=key_rate,
            pns_flagged=pns,
            aborted=aborted,
            abort_reason=reason,
            pulses=pulses,
        )


class FakeStrategy:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def aggregate(self, *, round_id: str, eve: bool) -> AggregationResult:
        rng = _rng_for(self._seed, "fedavg", round_id, str(eve))
        if eve:
            return AggregationResult(
                source="synthetic:fake-adapter",
                accepted_clients=0,
                rejected_clients=3,
                global_metric=None,
                rejected_reasons=["key exchange aborted"] * 3,
            )
        return AggregationResult(
            source="synthetic:fake-adapter",
            accepted_clients=3,
            rejected_clients=0,
            global_metric=rng.uniform(0.70, 0.80),
        )


class FakeScreener:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def screen(self, *, target: str, backend: str, top_k: int) -> ScreeningResult:
        rng = _rng_for(self._seed, "screen", target, backend)
        auc = rng.uniform(0.60, 0.78)
        compounds = [
            ScoredCompound(
                source_id=f"FAKE-{i:04d}",
                smiles="CCO",
                score=rng.uniform(0.0, 1.0),
                rank=i,
            )
            for i in range(top_k)
        ]
        compounds.sort(key=lambda c: c.score, reverse=True)
        return ScreeningResult(
            backend=backend,
            compounds=[
                ScoredCompound(c.source_id, c.smiles, c.score, i, None)
                for i, c in enumerate(compounds)
            ],
            roc_auc=auc,
            ci_low=auc - rng.uniform(0.04, 0.09),
            ci_high=auc + rng.uniform(0.04, 0.09),
            n_compounds=top_k,
            n_qubits=6 if backend == "qkernel" else None,
            circuit_depth=12 if backend == "qkernel" else None,
            wall_clock_s=rng.uniform(0.3, 3.0),
            synthetic=True,
            source="synthetic:fake-adapter",
            pca_explained_variance=None,
            enrichment_at_k=None,
        )


class FakeMesher:
    def __init__(self, seed: int) -> None:
        self._seed = seed

    def build(self, mask_path: Path, *, out_dir: Path, max_triangles: int) -> MeshResult:
        rng = _rng_for(self._seed, "mesh", mask_path.name)
        out_dir.mkdir(parents=True, exist_ok=True)
        return MeshResult(
            mesh_path=out_dir / "twin.glb",
            triangles=rng.randint(max_triangles // 3, max_triangles),
            bbox=(rng.uniform(5, 25), rng.uniform(5, 25), rng.uniform(5, 25)),
            pseudo_volume=True,
        )
