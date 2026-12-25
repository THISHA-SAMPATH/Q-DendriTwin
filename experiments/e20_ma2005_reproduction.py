"""Does the key-rate simulation reproduce Ma et al. (2005)?

Claim 2.1 asks whether the decoy-state key rate lands "within an order of
magnitude of Ma et al. (2005)". It sat at NOT TESTED for an honest reason: the
curve had been reproduced in shape, but no reference values had been obtained,
and the project refused to guess at them.

Two things were in the way, and only one was real. The curve in the paper is a
figure, and digitising a 2005 figure by eye is not a measurement. But the paper
also states numbers **in its text and captions**, and those are quotable:

  Ma, Qi, Zhao & Lo, "Practical decoy state for quantum key distribution",
  Phys. Rev. A 72, 012326 (2005); arXiv:quant-ph/0503005v5.

  Table 1, GYS row: alpha = 0.21 dB/km, e_detector = 3.3%, Y0 = 1.7e-6,
  eta_Bob = 0.045, at 1550 nm. Section 3.6: f(e) = 1.22.

  Figure 2 caption: with mu = 0.48, nu1 = 0.05, nu2 = 0, the Vacuum+Weak decoy
  protocol reaches a maximal secure distance of **140.55 km**; the infinite
  decoy (perfect) case reaches **142.05 km**.

That is a reference value this simulation can be held against, because it is
the same protocol: two decoy states with the weaker one at vacuum, the
asymptotic GLLP rate, q = 1/2.

The comparison this experiment makes is therefore the maximal secure distance
under the paper's own parameters -- not the shape of a curve, and not any value
read off a plot. The project's own default parameters are run beside it to show
how much of the difference is physics and how much is a more optimistic
receiver.

What is **not** claimed: that the key rate at each distance matches the paper's
figure. Those values were never obtained and are not invented here.

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\e20_ma2005_reproduction.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from modules.qkd.channel import ChannelConfig
from modules.qkd.keyrate import analytic_rate

#: Table 1, GYS row, and f(e) from section 3.6. Nothing here is this project's
#: choice: every value is the paper's.
GYS = ChannelConfig(
    distance_km=0.0,
    loss_db_per_km=0.21,
    detector_efficiency=0.045,
    dark_count_rate=1.7e-6,
    misalignment=0.033,
    error_correction_efficiency=1.22,
)
#: Figure 2's Vacuum+Weak operating point.
PAPER_MU = 0.48
PAPER_NU = 0.05
#: Figure 2 caption, asymptotic Vacuum+Weak and infinite-decoy respectively.
PAPER_MAX_DISTANCE_KM = 140.55
PAPER_PERFECT_DECOY_KM = 142.05

CLAIM_RANGE_KM = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)


def max_secure_distance(
    config: ChannelConfig, *, mu: float, nu: float, resolution_km: float = 0.01
) -> float:
    """The longest distance at which the rate is still positive.

    Bisection rather than a scan: the rate crosses zero once and the crossing
    is what the paper reports to two decimal places, so a 1 km grid would not
    be comparable with it.
    """

    def rate_at(distance: float) -> float:
        _, rate = analytic_rate(replace(config, distance_km=distance), mu=mu, nu=nu)
        return rate

    if rate_at(0.0) <= 0.0:
        return 0.0
    low, high = 0.0, 10.0
    while rate_at(high) > 0.0:
        low, high = high, high * 2.0
        if high > 10_000.0:
            return float("inf")
    while high - low > resolution_km:
        middle = (low + high) / 2.0
        if rate_at(middle) > 0.0:
            low = middle
        else:
            high = middle
    return low


def curve(config: ChannelConfig, *, mu: float, nu: float) -> list[dict]:
    rows = []
    for distance in CLAIM_RANGE_KM:
        estimate, rate = analytic_rate(replace(config, distance_km=distance), mu=mu, nu=nu)
        rows.append(
            {
                "distance_km": distance,
                "key_rate_per_pulse": rate,
                "gain_signal": estimate.gain_signal,
                "qber_signal": estimate.qber_signal,
                "y1_lower": estimate.q1_lower,
                "e1_upper": estimate.e1_upper,
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default=str(ROOT / "experiments" / "results" / "e20_ma2005_reproduction.json"),
    )
    args = parser.parse_args()
    started = time.perf_counter()

    reproduction = max_secure_distance(GYS, mu=PAPER_MU, nu=PAPER_NU)
    ratio = reproduction / PAPER_MAX_DISTANCE_KM
    relative_error = abs(reproduction - PAPER_MAX_DISTANCE_KM) / PAPER_MAX_DISTANCE_KM

    defaults = ChannelConfig(distance_km=0.0)
    project_distance = max_secure_distance(defaults, mu=0.5, nu=0.1)

    print(f"Ma et al. (2005), Fig. 2, Vacuum+Weak: {PAPER_MAX_DISTANCE_KM:.2f} km")
    print(f"this simulation, same parameters:      {reproduction:.2f} km")
    print(f"  ratio {ratio:.4f}, relative error {relative_error:.2%}")
    print(f"this project's own defaults:           {project_distance:.2f} km")

    payload = {
        "experiment": "e20_ma2005_reproduction",
        "claim": "2.1",
        "provenance": "SIMULATED — a simulation compared against published simulated values",
        "reference": {
            "citation": (
                "X. Ma, B. Qi, Y. Zhao, H.-K. Lo, 'Practical decoy state for quantum "
                "key distribution', Phys. Rev. A 72, 012326 (2005); "
                "arXiv:quant-ph/0503005v5"
            ),
            "parameters_source": "Table 1, GYS row; f(e) from section 3.6",
            "max_distance_source": "Figure 2 caption",
            "vacuum_weak_max_distance_km": PAPER_MAX_DISTANCE_KM,
            "perfect_decoy_max_distance_km": PAPER_PERFECT_DECOY_KM,
            "mu": PAPER_MU,
            "nu1": PAPER_NU,
            "nu2": 0.0,
            "note": (
                "Values taken from the paper's text and figure captions, which are "
                "quotable. The key-rate curve itself was NOT digitised and no value "
                "is read off a plot."
            ),
        },
        "paper_parameters": {
            "loss_db_per_km": GYS.loss_db_per_km,
            "detector_efficiency": GYS.detector_efficiency,
            "dark_count_rate": GYS.dark_count_rate,
            "e_detector": GYS.misalignment,
            "error_correction_efficiency": GYS.error_correction_efficiency,
        },
        "findings": {
            "reproduced_max_distance_km": reproduction,
            "reference_max_distance_km": PAPER_MAX_DISTANCE_KM,
            "ratio_to_reference": ratio,
            "relative_error": relative_error,
            "within_order_of_magnitude": 0.1 <= ratio <= 10.0,
            "project_default_max_distance_km": project_distance,
        },
        "curve_under_paper_parameters": curve(GYS, mu=PAPER_MU, nu=PAPER_NU),
        "curve_under_project_defaults": curve(defaults, mu=0.5, nu=0.1),
        "runtime_seconds": time.perf_counter() - started,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"within an order of magnitude: {payload['findings']['within_order_of_magnitude']}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
