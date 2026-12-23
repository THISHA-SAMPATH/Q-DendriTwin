# Testing Strategy

Status: **implemented.** 631 tests in the serve environment, 346 in the
training environment and 128 on the front end. The two Python environments are
deliberately split (ADR-0002) and test different halves of the project, so both
must be run for full coverage.

Playwright is still not installed; see "End-to-end" below for the current
position, which changed in Milestone 8.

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

### 8. End-to-end tests (Playwright) — still not installed

**The original reason has expired and the decision is now open.**

Milestones 1 and 2 both deferred Playwright on the grounds that there was no
end-to-end journey to test — no backend, no data, no user path. That was true
then. Milestone 7 built the journey: upload a frame, get a classification and a
mask, reconstruct a twin from that mask, read a session report assembled from
the recorded rows. Both documents said Playwright "arrives in Milestone 7". It
did not, and that lapse is recorded here rather than quietly dropped.

What stands in its place today is a browser pass driven by hand at each
milestone, against the real segmenter: real BUSI frames including one where the
segmenter localises nothing, both themes, a 375px viewport, the console checked
for errors, and the accessibility tree read for heading order and unlabelled
controls. That has caught several real defects — a black viewport in the light
theme, a report contradicting the twin above it, a panel telling a user to
analyse the frame they had just analysed. It is not a regression suite: it
re-runs only when someone runs it.

The cost of closing the gap is roughly **400 MB of browser binaries** on a
machine with limited space on `C:`, which `CLAUDE.md` §12 makes the user's
decision rather than this project's. The two specs worth writing, if it is
installed:

1. Upload a scan, see a classification, a mask and a reconstructed twin.
2. Toggle the eavesdropper, see the round abort with a stated reason.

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
