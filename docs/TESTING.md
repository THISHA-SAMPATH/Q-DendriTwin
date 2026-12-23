# Testing Strategy

Status: **implemented.** 631 tests in the serve environment, 346 in the
training environment and 128 on the front end. The two Python environments are
deliberately split (ADR-0002) and test different halves of the project, so both
must be run for full coverage.

Playwright was installed in Milestone 8 and runs separately, from `frontend/`:
`npm run test:e2e`. It drives the real browser against the real models, so it
is not part of `npm test`.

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

### 8. End-to-end tests (Playwright) — **installed, 21 tests**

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

### 9. Accessibility

`axe` run against the command-centre shell. Keyboard-only traversal of the 3D
viewport. Contrast verified against WCAG AA.

### 10. Performance gates

`pytest-benchmark` on CPU inference latency, and a frame-rate measurement for the
3D viewport. Because this machine is far slower than the blueprint assumed
(ADR-0001), these gates record measurements rather than asserting the blueprint's
original thresholds.

### 11. Scientific regression suite

A script asserting that headline metrics stay within tolerance bands, so a
refactor cannot silently degrade Dice or rule fidelity without failing.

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
