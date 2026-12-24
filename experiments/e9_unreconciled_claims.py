"""E9 -- resolve two claims the register left unreconciled.

Claims 2.5 and 2.7 sat at `not reconciled` with an em dash in the measured
column, which is the register's way of admitting nothing was run. Both are
cheap to measure, and a register entry that could have been resolved for the
cost of one script is worse than a FAIL: a FAIL is a result.

    2.5  the vacuum yield equals the dark-count rate
    2.7  peak resident memory stays below 3.0 GB

2.5 is a correctness property of the decoy-state simulator. Vacuum pulses carry
no photons, so every click on one is a detector dark count; if the vacuum yield
drifts from the configured dark-count rate, the two-decoy estimation that rests
on it is estimating the wrong thing.

It is checked **analytically**, across a range of configurations, because that
is where the claim lives: at intensity zero the gain reduces to `Y_0` exactly,
and an exact identity should be tested exactly. The first version of this
script tested it by sampling instead and reported agreement between 3.3e-06 and
1.0e-06 -- true within three standard errors, and meaningless, because at a
dark-count rate of 1e-06 those pulses were expected to produce **0.6 clicks**.
A test with no power that returns a pass is worse than no test. The sampled
figure is still reported below, as a consistency note, with the expected count
beside it so nobody mistakes it for evidence.

2.7 is a resource claim about this laptop. Measured with the Windows peak
working set, which is the high-water mark over the whole process and therefore
the figure the claim is about.

Usage:  python experiments/e9_unreconciled_claims.py
"""

from __future__ import annotations

import ctypes
import json
import math
import platform
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np

from modules.qkd.bb84 import run_session
from modules.qkd.channel import ChannelConfig, gain, yield_n

RESULTS = ROOT / "experiments" / "results"
SEED = 20261222
PULSES = 4_000_000
RSS_LIMIT_GB = 3.0


class _ProcessMemoryCounters(ctypes.Structure):
    """PROCESS_MEMORY_COUNTERS, enough of it to read the peak working set."""

    _fields_ = (
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    )


def peak_working_set_bytes() -> int | None:
    """This process's high-water resident memory, or None off Windows."""
    if platform.system() != "Windows":
        return None
    counters = _ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(_ProcessMemoryCounters)

    # The signatures are not optional. Without a HANDLE restype, ctypes
    # defaults to c_int and the pseudo-handle is truncated on 64-bit, so the
    # call fails and the first version of this script reported "not measured"
    # on the one platform where the counter exists.
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetCurrentProcess.argtypes = []
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_ProcessMemoryCounters),
        wintypes.DWORD,
    ]

    ok = psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    if not ok:
        return None
    return int(counters.PeakWorkingSetSize)


def vacuum_yield() -> dict[str, object]:
    """Claim 2.5: does a vacuum pulse click at exactly the dark-count rate?"""
    # The identity, over configurations that differ in every term it involves.
    configurations = [
        ChannelConfig(),
        ChannelConfig(dark_count_rate=1e-5, distance_km=10.0),
        ChannelConfig(dark_count_rate=5e-7, distance_km=120.0),
        ChannelConfig(dark_count_rate=1e-3, detector_efficiency=0.25),
        ChannelConfig(dark_count_rate=0.0),
    ]
    exact: list[dict[str, object]] = []
    for config in configurations:
        expected = config.dark_count_rate
        exact.append(
            {
                "dark_count_rate": expected,
                "distance_km": config.distance_km,
                "gain_at_zero_intensity": gain(0.0, config),
                "yield_of_zero_photons": yield_n(0, config),
                "yield_is_exact": yield_n(0, config) == expected,
                "gain_absolute_error": abs(gain(0.0, config) - expected),
                "gain_agrees_to_rounding": math.isclose(
                    gain(0.0, config), expected, rel_tol=1e-9, abs_tol=1e-15
                ),
            }
        )
    # `yield_n` returns Y_0 bit-for-bit. `gain` does not, and the reason is
    # worth recording rather than hiding behind a tolerance: it computes
    # `y0 + 1 - exp(-eta*mu)`, and adding 1 to a value near 1e-06 and then
    # subtracting 1 discards the low bits. The residue is ~1e-16 absolute --
    # ten orders of magnitude below anything this simulation reports, so the
    # claim holds -- but the stable form is `-math.expm1(-eta*mu)`, which would
    # remove it entirely.
    yields_exact = all(row["yield_is_exact"] for row in exact)
    gains_round = all(row["gain_agrees_to_rounding"] for row in exact)
    worst = max(float(row["gain_absolute_error"]) for row in exact)
    identity_holds = yields_exact and gains_round

    # The sampled figure, reported with its own power so it cannot be mistaken
    # for evidence either way.
    config = ChannelConfig()
    result = run_session(config, pulses=PULSES, seed=SEED)
    counts = result.counts if hasattr(result, "counts") else dict(result)
    pulses = int(counts["vacuum_pulses"])
    clicks = int(counts["vacuum_clicks"])
    observed = clicks / pulses if pulses else math.nan
    expected_clicks = pulses * config.dark_count_rate

    return {
        "claim": "2.5 -- vacuum yield equals the dark-count rate",
        "verdict": "holds" if identity_holds else "DOES NOT HOLD",
        "tested": "analytically, at intensity zero, over 5 configurations",
        "identity_holds_in_every_configuration": bool(identity_holds),
        "yield_n_is_exact_in_every_configuration": bool(yields_exact),
        "gain_agrees_to_rounding_in_every_configuration": bool(gains_round),
        "worst_gain_absolute_error": worst,
        "gain_rounding_note": (
            "gain() computes y0 + 1 - exp(-eta*mu); adding 1 to a value near "
            "1e-06 and subtracting it again discards the low bits, leaving "
            f"up to {worst:.2e} absolute. yield_n() returns Y_0 bit-for-bit. "
            "The stable form for gain is -math.expm1(-eta*mu), which would "
            "remove the residue; it is reported rather than silently fixed "
            "because changing the simulator would change every committed "
            "QKD result."
        ),
        "configurations": exact,
        "sampled_consistency_note": {
            "vacuum_pulses": pulses,
            "vacuum_clicks": clicks,
            "observed_yield": observed,
            "expected_clicks_at_this_rate": expected_clicks,
            "is_this_informative": bool(expected_clicks >= 10),
            "why": (
                f"{expected_clicks:.1f} clicks were expected, so this sample "
                "cannot distinguish the dark-count rate from several multiples "
                "of it. It is reported for completeness, not as evidence. "
                "About 1e9 pulses would be needed to make it informative."
            ),
        },
        "note": (
            "Vacuum pulses carry no photons, so every click is a dark count. "
            "At intensity zero the gain expression reduces to Y_0 identically, "
            "which is why this is checked as an identity rather than sampled."
        ),
    }


def memory_ceiling() -> dict[str, object]:
    """Claim 2.7: does peak resident memory stay below 3.0 GB?"""
    # Touch the heaviest thing this environment does -- a full session over
    # four million pulses -- so the high-water mark is not measured on an idle
    # interpreter.
    started = time.monotonic()
    run_session(ChannelConfig(), pulses=PULSES, seed=SEED)
    peak = peak_working_set_bytes()
    elapsed = time.monotonic() - started

    if peak is None:
        return {
            "claim": "2.7 -- peak resident memory below 3.0 GB",
            "measured": False,
            "reason": f"peak working set is a Windows counter; this is {platform.system()}",
        }

    peak_gb = peak / (1024**3)
    return {
        "claim": "2.7 -- peak resident memory below 3.0 GB",
        "measured": True,
        "peak_working_set_gb": peak_gb,
        "limit_gb": RSS_LIMIT_GB,
        "within_limit": bool(peak_gb < RSS_LIMIT_GB),
        "headroom_gb": RSS_LIMIT_GB - peak_gb,
        "measured_during": f"one {PULSES:,}-pulse decoy-state session",
        "seconds": elapsed,
        "note": (
            "The high-water mark of this process, which is what the claim is "
            "about. It is not the whole platform: the training environment "
            "loads torch and is measured separately, and the browser is not "
            "counted at all."
        ),
    }


def main() -> int:
    payload = {
        "experiment": "e9_unreconciled_claims",
        "provenance": "measured",
        "question": "Can claims 2.5 and 2.7 be resolved rather than left unreconciled?",
        "seed": SEED,
        "platform": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "system": platform.system(),
        },
        "vacuum_yield": vacuum_yield(),
        "memory_ceiling": memory_ceiling(),
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / "e9_unreconciled_claims.json"
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")

    vac = payload["vacuum_yield"]
    mem = payload["memory_ceiling"]
    print(f"2.5  vacuum yield identity: {vac['verdict']} ({vac['tested']})")
    if mem["measured"]:
        print(
            f"2.7  peak working set {mem['peak_working_set_gb']:.3f} GB of "
            f"{mem['limit_gb']:.1f} GB -- "
            f"{'within limit' if mem['within_limit'] else 'OVER LIMIT'}"
        )
    else:
        print(f"2.7  not measured: {mem['reason']}")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
