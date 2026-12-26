# Architecture

Status: **implemented.** The FastAPI application and the frontend both exist
and this document describes what runs, not what is planned. Sections that
describe a future table or endpoint say so explicitly at the point where they do
it.

---

## 1. Shape of the system

A **modular monolith**, not microservices. On a 3.69 GB machine, every extra
process is memory that the application does not get, and there is no concurrency
requirement that would justify the split.

```
C:\Users\Admin\Downloads\Q-DendriTwin\
├── backend/
│   ├── app/                     # web layer — knows HTTP, knows nothing about science
│   │   ├── main.py              # app factory, CORS, static mount, lifespan
│   │   ├── config.py            # pydantic-settings, reads .env
│   │   ├── logging.py           # structured JSON logging
│   │   ├── errors.py            # centralised exception handlers
│   │   ├── routers/             # scans, inference, federated, qkd, drugs, twin, health
│   │   ├── schemas/             # Pydantic models — the single source of API truth
│   │   ├── services/            # orchestration, job lifecycle, transactions
│   │   ├── adapters/            # one Protocol per scientific module + fakes
│   │   ├── db/                  # SQLAlchemy models, session, Alembic migrations
│   │   ├── jobs/                # single asyncio worker + job registry
│   │   └── telemetry/           # WebSocket hub, pub/sub, ring buffer
│   ├── modules/                 # pure science — no web imports, independently testable
│   │   ├── dendritic/
│   │   ├── quantum_qkd/
│   │   ├── federated/
│   │   ├── quantum_drug/
│   │   └── digital_twin/
│   └── tests/
├── frontend/
├── notebooks/                   # empty; see the note below
├── experiments/                 # experiment configs; outputs go to D:\qdt\runs
└── docs/
```

`notebooks/` is empty, and holds only a `.gitkeep` to keep the path in the
tree. It was intended for Colab and Kaggle training notebooks; training was
done with the scripts in `experiments/` instead, which are versioned, seeded
and runnable from `scripts/reproduce.ps1` in a way a notebook is not. The
directory is kept because the ONNX export path still assumes a GPU elsewhere,
and that is where such a notebook would go. Listed here as empty rather than
described as populated.


### The one hard rule

`modules/` never imports FastAPI. `app/` never imports torch at module scope.

This is what makes the split Python environments possible: the API layer runs in
`qdt-serve` (188 MB) without torch or RDKit present, loading heavy adapters lazily
or talking to artefacts on disk. It also means the science is testable without a
server, and the server is testable without models, using the `fake` adapters.

---

## 2. Adapter protocols

Each scientific module is reached through exactly one typed interface, with at
least two implementations: the real one and a clearly-labelled fake.

| Protocol | Real implementation | Fake |
|---|---|---|
| `SegmenterProtocol` | ONNX Runtime session | fixed mask from a fixture |
| `RuleEngineProtocol` | pruned dendritic head | canned rule set |
| `QKDProtocol` | decoy-state BB84 simulator | deterministic pass/abort |
| `StrategyProtocol` | Flower, else direct FedAvg (ADR-0005) | identity aggregation |
| `ScreenerProtocol` | PennyLane quantum kernel / sklearn RBF / Tanimoto, served from a recorded run (ADR-0020) | fixed ranking |
| `MesherProtocol` | marching cubes on pseudo-volume | unit cube |

Fakes exist so the full pipeline integration test runs in under five seconds with
no models present. **Fake data is always labelled as such in API responses and is
rendered with a visible badge in the UI**, so a demo can never look connected to a
real model when it is not.

---

## 3. Provenance as a type

Per ADR-0004 and `CLAUDE.md` §4, every quantitative value crossing the API
boundary carries its provenance.

```python
class Provenance(StrEnum):
    MEASURED = "measured"  # read directly from a real source
    DERIVED = "derived"  # computed from measured data
    SIMULATED = "simulated"  # output of a physical-process simulation
    SYNTHETIC = "synthetic"  # artificially generated, no real counterpart
    ILLUSTRATIVE = "illustrative"  # explanatory representation, not a result


class Quantity(BaseModel):
    value: float
    unit: str | None = None
    provenance: Provenance
    ci_low: float | None = None
    ci_high: float | None = None
    note: str | None = None
```

A contract test enumerates every numeric field in every response schema and fails
if one is not wrapped in `Quantity` or otherwise carrying provenance. The frontend
has a matching rule: a `Quantity` renders through one component, and that
component always draws the badge.

Every response additionally carries a run envelope:

```python
class RunMeta(BaseModel):
    run_id: str
    git_sha: str
    seed: int
    model_version: str | None
    created_at: datetime
```

So any screenshot traces back to a reproducible run.

---

## 4. Data flow

### Per-scan path

```
POST /scans (multipart)
   └─ store blob at D:\qdt\runs\{scan_id}\input.png, insert row, return scan_id

POST /scans/{id}/analyze
   └─ enqueue job → single asyncio worker
        ├─ segmenter   → mask.png            (DERIVED)
        ├─ radiomics   → features.json       (DERIVED)
        ├─ dendritic   → label, confidence   (DERIVED)
        ├─ rules       → rules.json          (DERIVED)
        └─ mesher      → twin.glb            (ILLUSTRATIVE)
   └─ progress over WebSocket; result at GET /scans/{id}/result
```

### Per-round path (separate lifecycle, not per scan)

```
POST /federated/rounds {clients, eve}
   └─ for each client, sequentially:
        ├─ QKD session → {qber, Y1_lower, e1_upper, key_rate}   (SIMULATED)
        ├─ if key_rate <= 0 or PNS yield check fails → ABORT, record reason
        └─ else AES-256-GCM(weights) → accepted
   └─ FedAvg over accepted updates → new global weights
   └─ telemetry streamed throughout
```

The 2.5-second end-to-end target applies to the per-scan path with federated and
screening results **cached**, not recomputed. Recomputing a decoy-state analysis
per scan would be wasteful and is not done.

---

## 5. API contract

```
GET    /health                                  → {status, version, git_sha}

POST   /scans                      multipart    → {scan_id, sha256}
GET    /scans/{id}                              → ScanMeta
POST   /scans/{id}/analyze                      → {job_id}
GET    /scans/{id}/result                       → DiagnosticResult
GET    /scans/{id}/mesh.glb                     → binary

GET    /jobs/{job_id}                           → {state, progress, error?}

POST   /qkd/sessions   {distance_km, mu_s, mu_d, pulses, attack}
                                                → QKDSession
GET    /qkd/keyrate-curve?d_min&d_max&steps     → [{distance_km, rate, qber}]

POST   /federated/rounds  {clients, epochs, eve}→ {round_id}
GET    /federated/rounds/{id}                   → FederatedRound
WS     /ws/telemetry                            → TelemetryEvent stream

POST   /drugs/screen  {target, backend, top_k}  → ScreeningResult
GET    /drugs/compare?target                    → {quantum: Metrics, classical: Metrics}

GET    /twin/{scan_id}/stiffness                → StiffnessField  (SYNTHETIC)
POST   /copilot/report  {scan_id}               → ClinicalReport
```

The TypeScript client is generated from FastAPI's OpenAPI schema with
`openapi-typescript`. Hand-written clients drift from the backend within a week,
so none is written by hand.

---

## 6. Persistence

SQLite with WAL mode, through SQLAlchemy. No Postgres: there is no concurrency
requirement and no memory to spare. `CLAUDE.md` §5 asks to avoid unnecessary
database infrastructure; SQLite is a single file with no server process, so it
does not introduce infrastructure.

**Migrations.** Alembic is pinned and takes over at Milestone 3, with the first
schema change. Milestone 2 uses `Base.metadata.create_all`: a migration tool
with nothing yet to migrate is ceremony, and a hand-written "initial" revision
that merely restates the models is a file to keep in step for no benefit.

**Foreign keys are enforced explicitly.** SQLite ignores them unless
`PRAGMA foreign_keys=ON` is set per connection, so the cascade behaviour the
models declare would otherwise do nothing. `test_foreign_keys_are_enforced`
asserts the pragma is active.

Implemented in Milestone 2 (`backend/app/db/models.py`):

```
runs(id, git_sha, seed, adapters, app_version, model_version, note, created_at)
scans(id, sha256 UNIQUE, path, media_type, width, height, byte_size,
      source_dataset, created_at)
analyses(id, scan_id FK, run_id FK, label, confidence, dice, latency_ms,
         mask_path, mesh_path, adapters, created_at)
rules(id, analysis_id FK, expression, support, fidelity, rank)
```

`runs` was added during implementation: the reproducibility envelope the top
rail renders needs a row of its own rather than being denormalised across every
analysis. `analyses.adapters` records whether a fixture or a model produced the
result, without which the two are indistinguishable after the fact.

Planned, each arriving with its own milestone rather than being created
speculatively now:

```
qkd_sessions(id, distance_km, mu_s, mu_d, pulses, qber, y1_lower, e1_upper,
             key_rate, attack, decision, abort_reason, created_at)
fed_rounds(id, n_clients, eve, status, global_metric, created_at)
fed_updates(id, round_id, client_id, qkd_session_id, bytes, accepted, reason)
screenings(id, target, backend, roc_auc, ci_low, ci_high, n_compounds, seed)
compound_scores(id, screening_id, source_id, smiles, score, rank)
```

Large artefacts — masks, meshes, weights — live on disk under
`D:\qdt\runs\{id}\`. The database stores paths and hashes, never blobs.

---

## 7. Jobs and concurrency

A single in-process asyncio worker with an in-memory job registry. No Celery, no
Redis, no message broker. Each would cost hundreds of megabytes for a system that
runs one job at a time by design. Jobs are idempotent and keyed by scan id, so a
repeat request returns the existing job rather than starting a second one.

---

## 8. Frontend

React 18 + TypeScript + Vite, with the stack named in `CLAUDE.md` §6.

```
frontend/src/
├── app/            # router, providers, layout shell
├── features/
│   ├── diagnostics/    # upload, mask overlay, rule tree
│   ├── security/       # QBER, decoy stats, key rate, client status, Eve toggle
│   ├── twin/           # 3D viewport, overlays, measurements
│   ├── pharmacology/   # ranked compounds, quantum vs classical
│   └── copilot/        # structured report
├── components/
│   ├── ui/             # shadcn/ui primitives
│   └── provenance/     # Quantity renderer + badges — the only way a number renders
├── lib/                # generated API client, WS client, formatters
└── design/             # tokens, theme
```

Three.js is used through React Three Fiber and Drei. Imperative Three.js inside
React is a maintenance trap and is avoided.

Charts use Apache ECharts, per `CLAUDE.md` §6. ECharts `markArea` and `markLine`
cover the QBER threshold bands and abort markers that the security panel needs,
so no second charting library is introduced.

---

## 9. Configuration

`pydantic-settings`, reading `.env`, with `.env.example` committed and `.env`
ignored. Key settings:

| Setting | Default | Purpose |
|---|---|---|
| `QDT_DATA_ROOT` | `D:\qdt` | Datasets, runs, models |
| `QDT_DB_URL` | `sqlite:///{DATA_ROOT}/qdt.sqlite` | Metadata store |
| `QDT_MODEL_DIR` | `{DATA_ROOT}/models` | ONNX artefacts |
| `QDT_ADAPTERS` | `fake` | `fake` or `real` per module |
| `QDT_MAX_TRIANGLES` | `8000` | Mesh budget, lowered for HD 4600 |
| `QDT_LOG_LEVEL` | `INFO` | Structured logging level |

No secrets are required by the application. Nothing is hard-coded.

---

## 10. Deployment

Local only, zero cloud cost.

- `scripts/dev.ps1` — uvicorn with reload, for backend work.
- `scripts/demo.ps1` — builds the frontend to static assets, mounts them on
  FastAPI, serves everything from one process on one port. This is the rehearsed
  demo configuration, because running Vite and Python together does not fit in
  3.69 GB.
- Training happens in Colab or Kaggle notebooks that write `.onnx` to Drive; the
  artefact is downloaded by hand into `D:\qdt\models\`. Weights are never
  committed. `models/MANIFEST.json` records sha256, source notebook and metrics.

---

## 11. Module boundaries

Each `modules/*` package:

- exposes exactly one entry point,
- accepts plain arrays and dataclasses, returns dataclasses,
- performs no I/O beyond explicitly passed paths,
- takes an injected RNG seed,
- imports no other module.

Cross-module data travels as serialised artefacts on disk, never as Python
imports. This keeps the environments genuinely independent and makes each module
reproducible on its own in a notebook.

## Module 1 over HTTP

```
multipart upload
  → app/uploads.py        format probe, byte cap, pixel cap, generated filename
  → UNetSegmenter         ONNX, CPU, 128×128 input
  → route                 mask moved to <run>/mask.png            (ADR-0027)
  → area_px == 0 ?
      yes → 200 outcome="no_lesion_localised", classification: null
      no  → DendriticModule.classify + features_for + holds
  → app/performance.py    measured Milestone 3 cohort, attached to every response
  → AnalysisData
```

Two properties are deliberate and are enforced by tests.

**An empty mask is an outcome, not a fault.** `classify()` raises on an all-zero
mask, and classifying a zero feature vector had previously produced a confident
`not_suspicious` at 0.744. The route returns **200** with
`outcome="no_lesion_localised"` and no classification at all, rather than a 5xx
(which would make a lesion-free scan indistinguishable from a broken server) or
a fabricated benign result. The note states that this is not evidence the scan
is normal.

**Rules are marked fired or not.** The rule engine falls back to its
highest-ranked rule when none fires. `holds()` was added to
`RuleEngineProtocol` so the route can tell the two apart and the UI can label a
default as context rather than as the reason for a result.

### Endpoints

| Method | Path | Notes |
|---|---|---|
| `POST` | `/api/diagnostics/analyse` | multipart `file`; 415 for a non-image, 413 for an oversized body or pixel count |
| `GET` | `/api/diagnostics/mask/{run_id}` | UUID-validated, path confined under the runs directory, `X-Content-Type-Options: nosniff` |

## Module 4 over HTTP

The twin is keyed on a **diagnostics run**, not on an upload of its own. That is
the integration the platform exists for: Module 1 segments a frame and writes a
mask into the run directory; Module 4 reconstructs from that exact artefact. A
twin accepting its own upload would be a fifth demonstration, and nothing would
tie the geometry on screen to the verdict beside it.

```
POST /diagnostics/analyse
   └─ runs/<scan-run>/{scan-<uuid>.png, mask.png}
                                │
GET /twin/<scan-run>            │
   └─ load_mask ────────────────┘            (the real artefact, not a copy)
        ├─ labels.components     4-connected regions, largest first
        ├─ outline.trace         Moore-neighbour, Jacob's stopping criterion
        ├─ outline.simplify      Ramer-Douglas-Peucker at tolerance t
        │     └─ budget loop: raise t until 4n-4 triangles fit max_triangles
        ├─ solid.ear_clip        triangulate each outline
        ├─ solid.extrude         slab, flat normals, boundary curvature
        └─ _normalise            pixels → centred world units, y up
   └─ Envelope[TwinData]         (ILLUSTRATIVE depth, DERIVED everything else)
   └─ runs/<scan-run>/twin-mesh.json   cached for the buffer fetch

GET /twin/<scan-run>/mesh
   └─ the cached buffers, built on demand if absent
```

| Endpoint | Returns | In `RESPONSE_MODELS` |
|---|---|---|
| `GET /api/twin/{run_id}` | `Envelope[TwinData]` | yes |
| `GET /api/twin/{run_id}/mesh` | vertex buffers, plain JSON | no — ADR-0028 |

Both paths validate `run_id` with `app.runs.is_run_id` before it reaches the
filesystem, and both resolve the candidate path and check it is inside
`runs_dir`. A run id is the only user-controlled part of either route.

### Why the meshing is hand-written

The serve environment carries NumPy and Pillow and nothing else (ADR-0002), so
`scipy.ndimage.label`, `skimage.measure.find_contours` and
`skimage.measure.approximate_polygon` are all unavailable, and installing
scikit-image for three functions would cost more than the module. Connected
components are a scanline union-find over the set pixels only; the rest is a few
hundred lines of NumPy. Measured on BUSI masks: 30–430 ms per scan, ear clipping
dominating.

### The triangle budget is the backend's job

The frontend caps the scene at `Settings.max_triangles` (8,000, ADR-0001), so
the backend has to honour it. The simplification tolerance is not a constant: it
is raised until the predicted triangle count fits, and the value that worked is
served to the client in pixels. Triangles are predicted from the outlines —
exactly `4n - 4` for an extruded ring of n vertices, two caps of `n - 2` plus n
quad walls — so the budget is checked before the quadratic ear clipper runs, not
after.

## Integration — what makes this a platform

Four modules reached through four endpoints are four demonstrations. Three
things make them one system, and all three arrived in Milestone 7.

### 1. The pipeline is recorded

```
POST /diagnostics/analyse
  ├─ store_image      → StoredImage (digest, media type, dimensions)
  ├─ record_scan      → scans row, deduplicated by SHA-256
  │                     (before any model runs: a failure is attributable
  │                      to a frame rather than to nothing at all)
  ├─ segment / classify / extract
  ├─ record_analysis  → analyses row (label, confidence, latency, mask_path)
  └─ record_rules     → rules rows

GET /twin/{run_id}
  └─ attach_mesh      → analyses.mesh_path

GET /session/{run_id}
  └─ reads those rows. No model, no checkpoint, no image.
```

`app/records.py` holds the writes, out of the routers for the same reason
`runs.py` is: a route should record an analysis, not know how one is stored.

`analyses.dice` stays null for an upload — there is no reference mask for a
frame a user supplies, and writing the checkpoint's held-out figure into a
per-scan row would turn a cohort statistic into a measurement of this case.

### 2. The report is a record, not a second opinion

`GET /session/{run_id}` recomputes nothing. If a figure is not in a row it is
not in the report, shown as not recorded rather than regenerated on the spot. A
test monkeypatches `build_twin` to raise and asserts the endpoint still returns
200 — the property is cheap to lose and invisible when lost.

A run analysed before this milestone has no rows, so its report is a 404 rather
than an empty document.

### 3. The links are stated

The blueprint draws a four-arrow chain. One arrow exists. `routers/session.LINKS`
holds each one with its real status and the reason, served on every report and
drawn in the UI beneath the four panels whose arrangement implies the chain.

This is served rather than documented because a document drifts: `/api/meta`
described the twin as planned, with a stiffness overlay it refuses to serve, for
the whole of Milestone 6 (ADR-0030). A claim that ships with the response and is
asserted by a test cannot drift silently.

| Endpoint | Returns | In `RESPONSE_MODELS` |
|---|---|---|
| `GET /api/session/{run_id}` | `Envelope[ReportData]` | yes |

### Module status has two sources, and exactly two

`REAL_AVAILABLE` answers "does a real adapter exist". `NON_ADAPTER_MODULES`
answers "is this implemented without one, and why" — Module 4 is, because
reconstruction has no heavy dependency to isolate, which is the only reason the
adapter layer exists (ADR-0002, ADR-0030). A module appears in exactly one, a
contract test enforces it, and a probe in neither raises rather than reading as
"planned".
