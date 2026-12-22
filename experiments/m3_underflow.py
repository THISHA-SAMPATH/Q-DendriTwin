"""Does the dendritic product underflow at pixel-level fan-in?

The project blueprint applies the dendritic neuron model directly to image
pixels. ADR-0007 rejects that on the grounds that a branch's output is a
product of sigmoids, so it decays geometrically with fan-in, and the gradient
with respect to every weight in the branch scales with that output.

This experiment measures the claim instead of asserting it. For a range of
input dimensions it reports branch activations, gradient magnitudes and whether
the model learns a task that depends on only two of its inputs.

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\m3_underflow.py

Writes `experiments/results/m3_underflow.json`. All data is SYNTHETIC.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from modules.dendritic.dnm import DendriticNeuron, DNMConfig

FAN_INS = (6, 12, 20, 50, 100, 200, 500)
SEED = 20261222
FP32_TINY = float(np.finfo(np.float32).tiny)
FP32_EPS = float(np.finfo(np.float32).eps)


def arithmetic_floor() -> list[dict[str, float]]:
    """The problem before any training: a product of n sigmoids at 0.5.

    No model is involved here. This is what the dendritic branch computes by
    construction, and it is why the input dimension matters.
    """
    rows = []
    for n in FAN_INS:
        product = 0.5**n
        rows.append(
            {
                "fan_in": n,
                "product_of_half": product,
                "representable_fp32": bool(product > FP32_TINY),
                "distinguishable_from_zero_fp32": bool(product > FP32_EPS * 1e-30),
            }
        )
    return rows


def make_task(n_features: int, n_samples: int, rng: np.random.Generator):
    """A task that depends on exactly two features, whatever the dimension.

    Every extra feature is pure nuisance. If the model cannot learn this, the
    failure is the architecture's, not the task's.
    """
    x = rng.uniform(0.0, 1.0, size=(n_samples, n_features))
    y = ((x[:, 0] > 0.6) & (x[:, 1] < 0.4)).astype(np.float64)
    return x, y


def run_one(n_features: int, soma: str) -> dict[str, object]:
    rng = np.random.default_rng(SEED)
    x_train, y_train = make_task(n_features, 600, rng)
    x_test, y_test = make_task(n_features, 400, rng)

    config = DNMConfig(
        n_features=n_features,
        n_branches=8,
        epochs=400,
        soma=soma,  # type: ignore[arg-type]
        seed=SEED,
    )
    model = DendriticNeuron(config)

    before = model.gradient_scale(x_train, y_train)
    started = time.perf_counter()
    history = model.fit(x_train, y_train)
    elapsed = time.perf_counter() - started

    accuracy = float((model.predict(x_test) == y_test).mean())
    base_rate = float(max(y_test.mean(), 1.0 - y_test.mean()))

    return {
        "fan_in": n_features,
        "soma": soma,
        "accuracy": accuracy,
        "base_rate": base_rate,
        "beats_base_rate": bool(accuracy > base_rate + 0.01),
        "loss_start": history[0]["loss"],
        "loss_end": history[-1]["loss"],
        "train_seconds": elapsed,
        "initial_gradients": before,
    }


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Arithmetic floor: product of n sigmoids each at 0.5")
    print(f"{'fan-in':>7}  {'0.5^n':>12}  {'fp32 normal?':>13}")
    floor = arithmetic_floor()
    for row in floor:
        print(
            f"{row['fan_in']:>7}  {row['product_of_half']:>12.3e}  "
            f"{row['representable_fp32']!s:>13}"
        )

    print("\nTrained models (task depends on 2 features, whatever the dimension)")
    header = (
        f"{'fan-in':>7} {'soma':>7} {'acc':>6} {'base':>6} {'learned':>8} "
        f"{'min Z':>11} {'grad max':>10} {'<fp32tiny':>10} {'secs':>6}"
    )
    print(header)

    runs = []
    for n_features in FAN_INS:
        for soma in ("linear", "log"):
            result = run_one(n_features, soma)
            runs.append(result)
            g = result["initial_gradients"]
            print(
                f"{result['fan_in']:>7} {soma:>7} {result['accuracy']:>6.3f} "
                f"{result['base_rate']:>6.3f} {result['beats_base_rate']!s:>8} "
                f"{g['min_branch_activation']:>11.2e} {g['grad_abs_max']:>10.2e} "
                f"{g['fraction_below_fp32_tiny']:>10.2f} {result['train_seconds']:>6.1f}"
            )

    payload = {
        "experiment": "m3_underflow",
        "provenance": "synthetic",
        "seed": SEED,
        "platform": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "processor": platform.processor(),
            "machine": platform.machine(),
        },
        "fp32_tiny": FP32_TINY,
        "arithmetic_floor": floor,
        "runs": runs,
    }
    path = out_dir / "m3_underflow.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
