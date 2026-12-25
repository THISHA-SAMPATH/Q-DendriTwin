"""What a reader actually waits for, the rest of it: end-to-end request latency.

E16 measured inference and said plainly what it left out: "HTTP parsing, the
upload itself, the database write and the browser ... The numbers here are a
floor on request latency, not an estimate of it." That floor has been the only
latency figure this project has. Nobody had measured the thing a person
actually waits through, so nobody could say whether inference was most of the
wait or a small part of it.

This experiment measures one `POST /api/diagnostics/analyse` from the client
side, against the running API with its real adapters, and splits it:

1. **Round trip.** `perf_counter` either side of the request, including the
   multipart upload and reading the whole response body. This is the wait.
2. **Reported inference.** `segmentation.latency_ms` and
   `classification.latency_ms`, taken from the response the server sent -- the
   same figures the UI displays, not a re-timing.
3. **Everything else**, by subtraction: multipart parsing, writing the scan to
   the run directory, the run record, mesh construction, response
   serialisation and loopback transport.

The third number is the point of the experiment. If it dominates, optimising
the model is wasted effort, and E16 already found the model to be a small
share of segmentation.

What this still does not measure: the browser's own time (parse, layout, first
paint of the viewport) and any real network. The client is on the same machine
as the server, so transport here is loopback and a deployed figure would be
larger by the round-trip time of whatever network sat between them.

**These numbers are machine-specific** and are excluded from `reprodiff
verify` for the same reason as E16 (ADR-0066).

Requires the API to be running with real adapters:
    QDT_ADAPTERS=real QDT_MODEL_DIR=D:/qdt/models \
        python -m uvicorn app.main:app --port 8000

Run:
    D:\\qdt\\envs\\qdt-serve\\Scripts\\python.exe experiments\\e18_request_latency.py
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BUSI = Path("D:/qdt/datasets/busi_raw")
SCANS = [
    BUSI / "malignant" / "malignant (1).png",
    BUSI / "benign" / "benign (1).png",
    BUSI / "malignant" / "malignant (2).png",
    BUSI / "benign" / "benign (2).png",
]


def cpu_name() -> str:
    """The CPU's brand string, so the figures can be attributed to a machine.

    The same helper as E16, for the same reason: `platform.processor()` returns
    a family/model/stepping string on Windows, and the brand string is the one a
    reader can compare their own hardware against.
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


def quantity(block: dict | None, key: str) -> float | None:
    """Pull a `Quantity`'s value, which is always `{value, unit, provenance, ...}`."""
    if not isinstance(block, dict):
        return None
    q = block.get(key)
    if isinstance(q, dict) and isinstance(q.get("value"), (int, float)):
        return float(q["value"])
    return None


def one_request(client: httpx.Client, url: str, scan: Path) -> dict:
    data = scan.read_bytes()
    started = time.perf_counter()
    response = client.post(
        url, files={"file": (scan.name, data, "image/png")}, timeout=120
    )
    #: Read the body before stopping the clock: a response that has not been
    #: read is not a response the caller can use.
    body = response.json()
    total_ms = (time.perf_counter() - started) * 1000.0

    payload = body.get("data", {})
    segment = quantity(payload.get("segmentation"), "latency_ms")
    classify = quantity(payload.get("classification"), "latency_ms")
    inference = (segment or 0.0) + (classify or 0.0)
    return {
        "scan": scan.name,
        "status": response.status_code,
        "outcome": payload.get("outcome"),
        "bytes_sent": len(data),
        "bytes_received": len(response.content),
        "total_ms": total_ms,
        "segmentation_ms": segment,
        "classification_ms": classify,
        "reported_inference_ms": inference,
        "everything_else_ms": total_ms - inference,
    }


def summarise(values: list[float]) -> dict:
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "median": statistics.median(ordered),
        "mean": statistics.fmean(ordered),
        "p95": ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))],
        "min": ordered[0],
        "max": ordered[-1],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--repeats", type=int, default=15)
    parser.add_argument(
        "--out", default=str(ROOT / "experiments" / "results" / "e18_request_latency.json")
    )
    args = parser.parse_args()

    url = f"{args.base_url}/api/diagnostics/analyse"
    scans = [s for s in SCANS if s.exists()]
    if not scans:
        print(f"no BUSI scans under {BUSI}; nothing to measure")
        return 2

    started = time.perf_counter()
    with httpx.Client() as client:
        health = client.get(f"{args.base_url}/api/health", timeout=30)
        health.raise_for_status()
        adapters = health.json().get("adapters")
        if adapters != "real":
            print(f"refusing to measure stub adapters (adapters={adapters!r})")
            return 2

        #: The first request through a fresh connection pays TCP setup and any
        #: lazily built server state. Recorded, then excluded from the steady
        #: state, the same way E16 separates cold start.
        first = one_request(client, url, scans[0])

        records = []
        for _ in range(args.repeats):
            for scan in scans:
                records.append(one_request(client, url, scan))

    bad = [r for r in records if r["status"] != 200]
    totals = [r["total_ms"] for r in records if r["status"] == 200]
    overheads = [r["everything_else_ms"] for r in records if r["status"] == 200]
    inferences = [r["reported_inference_ms"] for r in records if r["status"] == 200]

    payload = {
        "experiment": "e18_request_latency",
        "claim": "5.1",
        "machine": {
            "cpu": cpu_name(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "note": (
                "Client and server are the same machine, so transport is loopback. "
                "A deployed figure is larger by the network between them."
            ),
        },
        "configuration": {
            "base_url": args.base_url,
            "scans": [s.name for s in scans],
            "repeats": args.repeats,
            "requests": len(records),
        },
        "first_request": first,
        "steady_state_ms": {
            "round_trip": summarise(totals),
            "reported_inference": summarise(inferences),
            "everything_else": summarise(overheads),
        },
        "findings": {
            "median_round_trip_ms": statistics.median(totals),
            "median_inference_ms": statistics.median(inferences),
            "median_overhead_ms": statistics.median(overheads),
            "inference_share_of_request": statistics.median(inferences)
            / statistics.median(totals),
            "failed_requests": len(bad),
            "note": (
                "inference_share_of_request is how much of the wait is the two "
                "models. The remainder is multipart parsing, writing the scan to "
                "the run directory, the run record, mesh construction and response "
                "serialisation."
            ),
        },
        "runtime_seconds": time.perf_counter() - started,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    f = payload["findings"]
    s = payload["steady_state_ms"]
    print(f"{len(records)} requests over {len(scans)} scans on {cpu_name()}")
    print(f"  first request:   {first['total_ms']:.1f} ms")
    print(
        f"  round trip:      median {s['round_trip']['median']:.1f} ms, "
        f"p95 {s['round_trip']['p95']:.1f} ms, max {s['round_trip']['max']:.1f} ms"
    )
    print(f"  of which models: {f['median_inference_ms']:.1f} ms "
          f"({f['inference_share_of_request']:.0%})")
    print(f"  everything else: {f['median_overhead_ms']:.1f} ms")
    print(f"  failed:          {f['failed_requests']}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
