"""Key rate versus distance for the decoy-state BB84 simulation.

Produces the curve the blueprint asks for (10-100 km) and extends it to the
cutoff, plus the optimal signal intensity at each distance.

Run:  python experiments/m4_keyrate.py
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from modules.qkd.channel import ChannelConfig, multiphoton_fraction
from modules.qkd.keyrate import analytic_rate, optimal_signal_intensity

RESULTS = REPO_ROOT / "experiments" / "results"
DISTANCES = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 125, 150, 175, 190, 200, 225, 250]


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    rows = []

    print(
        f"{'km':>5} {'eta':>10} {'Q_mu':>10} {'QBER':>7} {'Y1^L':>10} "
        f"{'e1^U':>7} {'R/pulse':>11} {'secure':>7}"
    )
    for distance in DISTANCES:
        config = ChannelConfig(distance_km=float(distance))
        estimate, rate = analytic_rate(config)
        rows.append(
            {
                "distance_km": distance,
                "transmittance": config.transmittance,
                "gain_signal": estimate.gain_signal,
                "qber": estimate.qber_signal,
                "y1_lower": estimate.y1_lower,
                "e1_upper": estimate.e1_upper,
                "key_rate_per_pulse": rate,
                "secure": rate > 0.0,
                "single_photon_fraction": estimate.single_photon_fraction,
            }
        )
        print(
            f"{distance:5d} {config.transmittance:10.3e} {estimate.gain_signal:10.3e} "
            f"{estimate.qber_signal:7.4f} {estimate.y1_lower:10.3e} "
            f"{estimate.e1_upper:7.4f} {rate:11.3e} {rate > 0.0!s:>7}"
        )

    # Where does the link die?
    cutoff = None
    for low, high in itertools.pairwise(rows):
        if low["secure"] and not high["secure"]:
            cutoff = (low["distance_km"], high["distance_km"])
            break

    print("\noptimal signal intensity:")
    optima = []
    for distance in (0, 25, 50, 75, 100, 150):
        config = ChannelConfig(distance_km=float(distance))
        mu, rate = optimal_signal_intensity(config)
        optima.append({"distance_km": distance, "optimal_mu": mu, "key_rate_per_pulse": rate})
        print(
            f"  {distance:3d} km: mu = {mu:.3f}  (R = {rate:.3e}, "
            f"multiphoton share {multiphoton_fraction(mu):.3f})"
        )

    payload = {
        "description": "GLLP key rate vs distance, two-decoy BB84 (mu=0.5, nu=0.1, vacuum)",
        "provenance": "SIMULATED",
        "channel": {
            "loss_db_per_km": 0.2,
            "detector_efficiency": 0.1,
            "dark_count_rate": 1e-6,
            "misalignment": 0.015,
            "error_correction_efficiency": 1.16,
        },
        "rows": rows,
        "cutoff_between_km": cutoff,
        "optimal_intensity": optima,
        "notes": [
            "The rate is computed from the channel model directly, with no "
            "sampling, so the curve shows the protocol's shape rather than "
            "finite-key statistics. experiments/m4_eve_detection.py samples.",
            "Y1^L sits a few percent below the true single-photon yield (eta) "
            "because the two-decoy bound is conservative by O(nu).",
        ],
    }
    if cutoff:
        payload["notes"].append(
            f"The link stops producing key between {cutoff[0]} and {cutoff[1]} km, "
            f"while QBER is still about "
            f"{next(r['qber'] for r in rows if r['distance_km'] == cutoff[1]):.1%} "
            f"-- below the blueprint's 11% abort threshold. The rate, not QBER, "
            f"is what detects this (ADR-0006)."
        )

    out = RESULTS / "m4_keyrate.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwrote {out.relative_to(REPO_ROOT)}")
    if cutoff:
        print(f"cutoff between {cutoff[0]} and {cutoff[1]} km")


if __name__ == "__main__":
    main()
