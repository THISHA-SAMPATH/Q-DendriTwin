# Testing Strategy

Status: **implemented.** Last run 2026-12-24, after the 3D and visual
milestones:

| Suite | Command | Result |
|---|---|---|
| Backend, serve env | `pytest` in `backend/` | **686 passed, 13 skipped** |
| Backend, training env | same, qdt-train interpreter | **378 passed, 1 skipped** |
| `reprodiff` | `pytest tools/reprodiff/tests/` | **111 passed** |
| Front end, unit | `npm test -- --run` | **248 passed**, 20 files |
| Front end, browser | `npm run test:e2e` | **82 passed** |

The two Python environments are deliberately split (ADR-0002) and test
different halves of the project, so both must be run for full coverage. The
skips are that split, not failures: each names the package it needs.

Playwright runs separately, from `frontend/`: `npm run test:e2e`. It drives the
real browser against the real API and the real models, so it is not part of
`npm test`.

---

## Principle

A milestone is not complete because code exists. It is complete when the code has
been run, its behaviour observed, and its results recorded. If a test fails, it
gets investigated and fixed, not hidden or skipped.

---

## Layers, in order of value

### 1. Mathematical invariants — the highest-value tests in this project

These catch the errors that actually matter here, the ones that would otherwise
survive into a result.

| Invariant | Module |
|---|---|
| Log-space dendritic computation equals the naive product within 1e-6 at small fan-in | 1 |
| No NaN or inf for extreme steepness `k` and saturated inputs | 1 |
| Pruning is idempotent: pruning twice equals pruning once | 1 |
| ONNX output matches PyTorch within 1e-4 | 1 |
| Full intercept-resend drives QBER to 0.25 ± 0.01 | 2 |
| **PNS leaves QBER statistically unchanged while tripping the yield check** | 2 |
| Vacuum-state yield equals the dark-count rate within sampling error | 2 |
| Secure key rate is monotonically non-increasing in distance | 2 |
| Key rate reaches zero at the expected breakdown distance | 2 |
| Decoy bounds reproduce a published reference figure (Ma et al. 2005) as a fixture | 2 |
| FedAvg of identical weights is the identity | 2 |
| Weighted averaging matches a hand-computed fixture | 2 |
| AES-256-GCM round trip recovers weights bit-exactly | 2 |
| Kernel matrix is PSD with unit diagonal | 3 |
| Kernel off-diagonal spread exceeds a stated concentration floor | 3 |
| Fingerprints are invariant to SMILES canonicalisation | 3 |
| Mesh triangle count stays within the configured budget | 4 |

The PNS test is the one that proves ADR-0006 was actually implemented rather than
merely documented.

### 2. Unit tests

Per module, seeded, on small fixtures. Target roughly 80% coverage on
`backend/modules/`. The web layer is not the coverage target; the science is.

### 3. Property-based tests (Hypothesis)

Mask-to-mesh-to-mask round trips, fingerprint invariances, encryption round
trips across random payload sizes.

### 4. Golden-file tests

Mesh triangle count and bounding box, the extracted rule set for a fixed scan,
and the key-rate curve to three decimals. These catch silent numerical drift from
refactors.

### 5. Contract tests

- Schemathesis against the generated OpenAPI schema.
- **A test that walks every response schema and fails if any numeric field lacks
  a provenance label.** This is what makes ADR-0004 real rather than aspirational.
- A test that the run envelope (`run_id`, `git_sha`, `seed`, `model_version`) is
  present on every result response.

### 6. Integration tests

The full pipeline against three committed sample scans using the `fake` adapters,
completing in under five seconds with no models present.

### 7. Frontend tests (Vitest)

Component tests for the provenance renderer, including the assertion that a
`Quantity` **cannot** render without its badge. Formatters, the WebSocket client,
and state reducers.

### 8. End-to-end tests (Playwright) — **implemented, 82 tests**

Installed in Milestone 8, two milestones after it was promised. Milestones 1 and
2 deferred it on the grounds that there was no end-to-end journey to test, which
was true then; Milestone 7 built the journey, and both this document and
`FRONTEND_ARCHITECTURE.md` said Playwright "arrives in Milestone 7". It did not.
That lapse is recorded rather than quietly dropped, and is what the
promise-expiry test in `test_documentation.py` now exists to catch.

Chromium only, which costs **1,016 MB** on disk -- a full browser plus a
headless shell. The app is one page with no browser-specific code, so a second
engine would buy little for another gigabyte.

`frontend/e2e/journey.spec.ts` drives the real browser against the real API with
`QDT_ADAPTERS=real` and the trained checkpoints. Two scans, chosen deliberately:

1. **`malignant (1)`**, which the segmenter localises -- the chain runs to the
   end, the twin reconstructs, and the report says *Analysed and reconstructed*
   and *1 of 4 links*.
2. **`malignant (10)`**, which it does not -- the report must say *Nothing
   localised*, show the verdict as absent rather than negative, and carry the
   sentence that an empty segmentation is not evidence that a scan is free of
   disease.

The second matters more. It is where an interface is tempted to round an absence
down to a reassurance, and where this platform's claim to honesty is either true
or it is not. A third test guards ADR-0032: no compound, rank or SMILES string
may appear in a scan's report.

**It earned its place on the first run.** It failed, and the failure was real:
the twin rendered 864 triangles while the report beside it still read *Analysed*
rather than *Analysed and reconstructed*. That is the Milestone 7 defect
returning, because the Milestone 7 fix -- invalidating the report when the twin
finished -- only narrowed the race instead of removing it. When the report's own
request is still in flight at that moment, its stale response lands afterwards
and wins. ADR-0035 has the fix: the reconstruction belongs in the query key, not
in an invalidation. Four consecutive clean runs since.

The dataset lives outside the repository (ADR-0003), so a clone without BUSI
skips these tests with a message naming the path rather than failing.

`frontend/e2e/eavesdropper.spec.ts` covers Module 2, and needs no scan: the
blueprint draws an arrow from the imaging modules to this one and no such arrow
is implemented (ADR-0032). Four attacks, each asserting a different thing:

| Attack | What must happen |
|---|---|
| **None**, 10 km | A key is established, and no abort reason is shown. The control. |
| **Intercept-resend** | Aborted, and the QBER panel is what fires. The case the blueprint describes correctly. |
| **Photon-number split** | Aborted as *QBER blind*, with the page stating that the QBER rule would have accepted the session. |
| **Beam-splitter** | A key is established and **no** rule fires. Indistinguishable from loss. |

The honest-channel case is not padding. Without it, "an attack causes an abort"
would also pass on an interface that aborted unconditionally, and the
beam-splitter case is what stops the suite from rewarding a panel that flags
every attack it is shown — a detection it cannot actually make.

The PNS case asserts on *which rule fired*, not on the abort. This is the one
clearly positive result the project has, and it contradicts the blueprint: the
blueprint says eavesdropping is caught because it elevates QBER above 11%, and
for photon-number splitting that is false. Eve keeps one photon from a
multi-photon pulse and introduces no errors, so QBER does not move. A test that
checked only for an abort would pass while the interface repeated the
blueprint's claim.

### 9. Accessibility — **implemented, 17 tests** (ADR-0063)

`e2e/accessibility.spec.ts`. `@axe-core/playwright` against the rendered page,
WCAG 2.1 A and AA, in both themes and in both the empty and populated states.

Result: **zero violations**. That is reported here with the evidence that it
is not a vacuous pass -- axe examined 31 rules over real content, including
contrast across 162 nodes, button names across 47 and `aria-hidden-focus`
across 66, with nothing returned as incomplete.

An automated pass is a floor. The same file also asserts what a scanner cannot
judge: landmark and heading structure, a visible focus ring at each of the
first 15 tab stops, one name per control across panels, and no horizontal
scroll at 375 / 414 / 768 / 1280px. Both defects Milestone G fixed were found
by hand, not by axe.

The 3D canvases are excluded from the scan by rule rather than by accident: a
WebGL canvas has no accessible content, and both viewports are `aria-hidden`
with the description in a `figcaption` beside them (ADR-0059, ADR-0061).

### 10. Performance gates — **implemented, 6 tests** (ADR-0064)

`e2e/performance.spec.ts`. Each test states the figure measured when it was
written, so a regression reads as a changed number rather than a vague
slowdown. Measured on Chromium on the development machine:

| Gate | Measured | Asserted |
|---|---|---|
| Frame time while orbiting | 16.7 ms median, 16.8 ms p95 | median < 34 ms |
| Draw calls | 2 | <= 8 |
| Triangles | 156-1,164 | <= 8,000, the figure the panel shows |
| GPU across 4 scans | flat: 2 geometries, 1 texture, 2 programs | unchanged |
| First load | 160 kB gzipped | not gated |

The assertions are deliberately looser than the measurements. A gate that goes
red on a loaded CI machine teaches people to ignore gates.

Two of these are about honesty rather than speed. The triangle budget is a
number the interface shows a reader, so it is tested like any other claim. The
GPU check guards a leak that is invisible by eye -- the picture stays correct
while buffers accumulate until the browser drops the context.

`renderer.info` is reachable only through `lib/glProbe.ts`, a registry guarded
by `import.meta.env.DEV` and verified absent from `dist/`.

**CPU inference latency — measured, as E16 rather than `pytest-benchmark`.**
A benchmark plugin would have put a timing assertion in the unit suite, and a
timing assertion on a developer laptop is a flaky test. The measurement is a
recorded experiment instead: 40 scans x 5 repeats through both halves of
Module 1, median **16.3 ms** to segment and **66.9 ms** to segment and classify,
p95 **120.3 ms**. The network is **16%** of segmentation; the rest is image
handling and file writing. Full figures, the machine they came from and what
they exclude are in `docs/EXPERIMENTS.md`.

### 11. Scientific regression suite — **implemented as `reprodiff`**

Not the tolerance-band script this section originally described. `reprodiff
verify` re-runs each recorded experiment and compares the result to what is
committed, so a refactor cannot silently change a headline figure; `reprodiff
cite` walks every figure quoted in the documentation and fails if one does not
appear in the results it claims to come from. 78 cited figures, all verified.

---

## Quality gates per milestone

Every milestone must pass all eight before it is reported complete:

1. Relevant tests run and pass.
2. `ruff check` clean; TypeScript compiles with no errors.
3. Behaviour verified by actually running it, not by reading the code.
4. Logs inspected for warnings and errors.
5. No regressions in the scientific regression suite.
6. Documentation updated, including `PROJECT_STATUS.md`.
7. Limitations recorded in `SCIENTIFIC_LIMITATIONS.md`.
8. Exact results reported, including failures.

---

## Running the tests

Once the backend exists:

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -m pytest backend/tests -v
```

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -m ruff check backend
```

Expected: all tests pass, ruff reports no issues. Neither command currently has
anything to run.

---

## Milestone 2 — results as measured

Run on 2026-12-22 against Python 3.11.9 in `D:\qdt\envs\qdt-serve`.

| Command | Result |
|---|---|
| `python -m pytest` | **56 passed** in 1.26 s |
| `python -m ruff check .` | **All checks passed** (exit 0) |
| `python -m ruff format --check .` | **Clean** (exit 0) |

### What the 56 tests cover

| File | Tests | What it protects |
|---|---|---|
| `test_provenance_contract.py` | 8 | Every response model is walked for bare numeric fields; `Quantity` cannot be built without a provenance label |
| `test_meta_routes.py` | 11 | Health, readiness, the five-term vocabulary, no module overclaiming, the disclaimer, OpenAPI generation |
| `test_adapters.py` | 14 | Protocol conformance, seed determinism, everything a fake produces is marked synthetic, PNS physics |
| `test_db.py` | 8 | Foreign-key pragma, unique scan hash, cascade deletes, transaction rollback |
| `test_config.py` | 9 | Settings validation, path fallbacks, and the refusal to substitute a fake for a real adapter |
| `test_errors.py` | 5 | The error shape, correlation ids, and that a 500 leaks no internals |
| `test_frontend_parity.py` | 1 | The frontend's provenance enum matches the backend's, value for value |

### Two tests worth singling out

**`test_pns_is_flagged_without_raising_qber`** asserts, across four seeds, that a
photon-number-splitting attack is flagged *while QBER stays below 0.11*. It is a
direct guard against the blueprint's central scientific error (ADR-0006): a PNS
attacker forwards untouched photons and introduces no error, so detecting it by
QBER inverts the physics. If someone later "fixes" the simulator to raise QBER
under PNS, this test fails.

**`test_registry_covers_all_response_models`** walks the application's routes and
fails if a response model is not listed in `RESPONSE_MODELS`. Without it, the
contract test would silently stop covering new endpoints — which is the exact
failure mode it exists to prevent.

### The contract test caught something on its first run

`MetaResponse.modules.milestone` was a bare `int`. That is the intended
workflow: the test reported it, and the field was added to
`BARE_NUMERIC_ALLOWLIST` with a stated reason (a milestone number is a label,
not a measurement) rather than being wrapped in a `Quantity`. Every entry in
that allowlist is a deliberate, reviewable decision.

### Not covered yet

- **No frontend unit tests.** `src/test/setup.ts` was declined in Milestone 1 and
  `vite.config.ts` has no `setupFiles` entry, so Vitest cannot run component
  tests. Unresolved.
- **No Hypothesis property tests.** They arrive with the first real numerical
  module (Milestone 3), where there are invariants worth generating inputs for.
- **No Playwright.** The journey did not exist at Milestone 2. It does now, and the gap is open rather than deferred — see layer 8.
