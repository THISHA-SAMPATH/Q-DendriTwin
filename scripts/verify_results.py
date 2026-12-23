"""Compare regenerated experiment results against the committed ones.

Re-running an experiment proves it still executes. It does not prove the
numbers in the documentation came from it, which is the claim a reader
actually cares about and the one this project makes repeatedly. This diffs a
freshly produced result against the committed file, field by field, so
"reproducible" is a checked statement rather than an assurance.

Timing fields are excluded because they are properties of the machine, not of
the result. Everything else must match to a tolerance tight enough that a
genuine change in an experiment's output cannot slip through: 1e-9 relative
for floats, exact for everything else.

Usage:

    python scripts/verify_results.py <committed.json> <regenerated.json>

Exit code 0 when they agree, 1 when they do not, and the differing paths are
printed.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

#: Properties of the run, not of the result.
IGNORE = {
    "wall_clock_s",
    "runtime_seconds",
    "train_minutes",
    "created_at",
    "latency_ms",
    "latency_ms_single_scan",
    "file_size_kb",
}

RELATIVE_TOLERANCE = 1e-9


def compare(a: object, b: object, path: str, out: list[str]) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            if key in IGNORE:
                continue
            if key not in a:
                out.append(f"{path}.{key}: only in regenerated")
            elif key not in b:
                out.append(f"{path}.{key}: only in committed")
            else:
                compare(a[key], b[key], f"{path}.{key}", out)
        return

    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} -> {len(b)}")
            return
        for index, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{path}[{index}]", out)
        return

    if isinstance(a, bool) or isinstance(b, bool):
        # Checked before the numeric branch: bool is a subclass of int, and
        # `True == 1` would otherwise pass silently.
        if a is not b:
            out.append(f"{path}: {a!r} -> {b!r}")
        return

    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        both_nan = math.isnan(float(a)) and math.isnan(float(b))
        close = math.isclose(float(a), float(b), rel_tol=RELATIVE_TOLERANCE, abs_tol=0.0)
        if not close and not both_nan:
            out.append(f"{path}: {a!r} -> {b!r}")
        return

    if a != b:
        out.append(f"{path}: {a!r} -> {b!r}")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    committed, regenerated = Path(sys.argv[1]), Path(sys.argv[2])
    if not committed.exists():
        print(f"  no committed baseline at {committed.name} -- nothing to compare")
        return 0

    differences: list[str] = []
    compare(
        json.loads(committed.read_text(encoding="utf-8")),
        json.loads(regenerated.read_text(encoding="utf-8")),
        committed.stem,
        differences,
    )

    if not differences:
        print(f"  OK  {committed.name} reproduces exactly")
        return 0

    print(f"  DIFFERS  {committed.name}: {len(differences)} field(s)")
    for line in differences[:20]:
        print(f"      {line}")
    if len(differences) > 20:
        print(f"      ... and {len(differences) - 20} more")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
