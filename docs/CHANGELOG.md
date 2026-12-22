# Changelog

All notable changes to this project are recorded here, newest first.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

This project has not been released. Versions are milestone markers.

---

## [Unreleased] — Milestone 2: Backend foundation

### Added

- FastAPI application factory with a lifespan that initialises the database,
  creates the run directory and wires the adapter set. CORS restricted to the
  Vite dev origin; docs at `/api/docs`.
- `Provenance` and `Quantity` in `app/schemas/common.py`: the backend half of
  ADR-0004. `Quantity` cannot be constructed without a provenance label, and
  confidence-interval bounds must be paired and ordered.
- **The provenance contract test.** `tests/test_provenance_contract.py` walks
  every registered response model and fails on a bare numeric field. A second
  test fails if a route's response model is missing from `RESPONSE_MODELS`, so
  the contract cannot silently stop covering new endpoints.
- Settings via pydantic-settings, `QDT_`-prefixed, no secrets required.
- Structured logging with a per-request correlation id, returned as
  `X-Correlation-ID` and echoed when the client supplies one.
- Centralised error handling: one response shape, and a 500 that carries no
  stack trace, exception message or filesystem path.
- `GET /api/health`, `GET /api/ready` (database, data root, adapter checks) and
  `GET /api/meta` (the five-term vocabulary plus an honest per-module status).
- SQLAlchemy models for `runs`, `scans`, `analyses` and `rules`, with the
  SQLite foreign-key and WAL pragmas that the declared cascades depend on.
- Adapter protocols for all five module boundaries, plus deterministic fakes.
  Every fake marks its output synthetic.
- Cross-boundary test asserting the frontend's provenance enum matches the
  backend's, value for value.

### Decisions recorded here

- **`QDT_ADAPTERS=real` raises rather than falling back.** Requesting a real
  adapter that does not exist returns 503 with the list of missing modules. A
  silent substitution would leave a caller unable to tell a model result from a
  fixture, which is the failure this project most needs to avoid.
- **`Base.metadata.create_all` for now; Alembic in Milestone 3.** A migration
  tool with nothing yet to migrate is ceremony. The dependency is pinned and
  the switch happens with the first schema change.
- **Only four tables.** The QKD, federated and screening tables arrive with
  their own milestones rather than being speculated about now.

### Verified

- 56 tests pass; `ruff check` and `ruff format --check` both clean.
- Live server: health, readiness, meta, the 404 shape and `/api/docs` all
  correct, with `X-Correlation-ID` on every response.
- **Full frontend-to-backend path confirmed.** With both dev servers running,
  `GET http://localhost:5173/api/meta` returns the API's response through the
  Vite proxy.
- `git_sha` now resolves to a real commit, so the traceability envelope carries
  genuine provenance rather than `unknown`.

---

## [Unreleased] — Milestone 1: Design system and frontend foundation

### Verified

- **WebGL2 works on Intel HD Graphics 4600.** Measured in the browser:
  `WebGL 2.0 (OpenGL ES 3.0 Chromium)` through ANGLE/D3D11, max texture 16384.
  This was the largest open risk to Module 4 and it is resolved. The reduced
  render budget stands (8,000 triangles, no antialiasing, DPR 1) but the 3D
  panel is not blocked.

### Added

- Vite 8 + React 19 + TypeScript 7 frontend scaffold, with every package's
  compatibility checked before installation.
- Design tokens in `frontend/src/index.css`: dark-primary workspace theme, light
  printable report theme, forced light under `@media print`. Bridged into
  Tailwind 4 through `@theme inline`.
- Categorical series palette validated against this project's own surfaces with
  the dataviz validator — dark `#111A1D`: all checks pass; light `#FFFFFF`: no
  failures, four slots under 3:1 covered by the relief rule.
- `QuantityValue` and `ProvenanceBadge`: the provenance grammar, with the rule
  that a number without a valid provenance label throws in development and
  renders a visible defect marker in production.
- Component primitives: `Panel`, `Button`, `StatusPill`, `EmptyState`,
  `Skeleton`.
- Four-panel command centre, twin given the largest area, collapsing to one
  column with the twin first below 1280 px.
- `/design` route: component and token gallery, lazily loaded, the only route
  rendering numeric values and every one labelled synthetic.
- `docs/DESIGN.md`, `docs/PRODUCT.md`, `docs/FRONTEND_ARCHITECTURE.md`,
  `docs/COMPONENT_GUIDELINES.md`.
- `.claude/launch.json` defining the dev server.

### Fixed

- **Five `banner` landmarks** — every panel used a nested `<header>`, which
  Chrome exposes as `role="banner"`. Panels now use a `<div>`.
- **Missing `<h1>`** — the command centre had four `h2`s and no page heading.
- Units rendered flush against values (`780images`).
- The Security panel label truncated to `SECUR…` at 375 px; the hint now drops
  before the label does.
- `tsconfig.app.json` used `baseUrl`, removed in TypeScript 7.
- `vite.config.ts` used object-form `manualChunks`, no longer accepted by Vite 8.
- `Button.tsx` exported a non-component, breaking React Fast Refresh.

### Known issues

- Vitest has no setup file; `setupFiles` was removed from `vite.config.ts` to
  keep the config valid. Must be resolved before the first component test.
- `w3c-xmlserializer@6.0.0` requires Node `^24.15.0`; this machine has 24.14.0.
- Playwright deliberately not installed — no end-to-end journey exists yet.
- Design plugins offered in Milestone 0 remain uninstalled.

---

## [Unreleased] — Milestone 0: Environment, skills, and project foundation

### Added

- `README.md` with project overview, honest module table, architecture diagram,
  technology stack, installation and documentation index.
- `.gitignore` excluding datasets, model artefacts, run outputs, environments and
  secrets.
- `.claude/settings.json` with explicit deny rules for every Git write operation,
  reinforcing the sole-contributor rule at the tooling level. The file was
  previously zero bytes, which is invalid JSON.
- `docs/PROJECT_STATUS.md` — milestone board and current state.
- `docs/DEVELOPMENT_SETUP.md` — measured hardware, environment layout, setup and
  verification steps.
- `docs/ARCHITECTURE.md` — module boundaries, adapter protocols, API contract,
  persistence schema, configuration.
- `docs/DECISIONS.md` — ten architecture decision records.
- `docs/SCIENTIFIC_LIMITATIONS.md` — provenance vocabulary and per-module
  limitations.
- `docs/DATA_PROVENANCE.md` — dataset policy and planned entries.
- `docs/EXPERIMENTS.md` — pre-registered claims with empty result columns.
- `docs/TESTING.md` — eleven test layers and the eight per-milestone quality gates.
- `docs/DESIGN_SYSTEM.md` — Clinical Instrument direction and token brief.
- `docs/SECURITY_MODEL.md` — threat model and the simulation's boundaries.
- Python environment `qdt-serve` at `D:\qdt\envs\qdt-serve` (188 MB, Python
  3.11.9, 16 packages), import-verified.
- Workspace directories `D:\qdt\{envs,datasets,runs,models}`.

### Changed

- `docs/Q-DendriTwin_Blueprint.pdf.pdf` renamed to
  `docs/Q-DendriTwin_Blueprint.pdf`, matching the path `CLAUDE.md` already
  referenced.
- `CLAUDE..md` renamed to `CLAUDE.md` by the project owner.

### Scientific corrections to the originating blueprint

Recorded with reasoning in `docs/DECISIONS.md`:

- **ADR-0006** — Photon-number-splitting attacks do not raise QBER. The blueprint's
  stated detection mechanism could not fire on the attack it claims to detect.
  Replaced with two independent detectors, and the abort criterion changed from a
  fixed 11% QBER threshold to a non-positive estimated secure key rate.
- **ADR-0007** — Dendritic computation moved from pixel level to radiomic features.
  The branch-product operation underflows in fp32 at convolutional fan-in, which
  is a numerical impossibility rather than a tuning problem. The blueprint's own
  worked example already assumes the feature-level design.
- **ADR-0008** — Baselines must be parameter-matched. The ResNet-18 comparison is
  unfalsifiable, since any small U-Net beats it without dendritic computation.
- **ADR-0009** — Module 3 reframed as a benchmark. Quantum advantage is impossible
  at 6–8 qubits by construction.
- **ADR-0010** — 3D geometry labelled as a pseudo-volume. BUSI contains 2D slices
  and no elastography, so neither volumetric anatomy nor measured stiffness is
  available.

### Known issues

- Machine has **3.69 GB RAM** and a 2013 4-core CPU, against the blueprint's
  assumed 8 GB and 2022 10-core CPU. All performance targets re-baselined
  (ADR-0001).
- WebGL2 support on Intel HD Graphics 4600 with a 2016-era driver is unverified.
  Largest risk to Module 4; checked in Milestone 1.
- Design plugins offered but not yet installed; requires an owner click.
- `Impeccable` and `Taste` do not exist as installable packages.
- Module 3's prediction task remains undecided.
- Repository is not yet under Git.
