# Project Status

**Last updated:** 2026-12-26
**Current milestone:** 8 — Final quality and research audit (**complete**).
Research extension **R1** complete; see `docs/RESEARCH_ROADMAP.md`.
**Next milestone:** none. All eight milestones are built; what remains are the
open items listed under "Known problems" and "Next actions", several of which
are the owner's to decide.

---

## 2026-12-26 — E24: the simulated partition is not a stand-in for a real one

**26 PASS · 19 FAIL · 0 not reconciled · 0 NOT TESTED, of 45.**

The federated module partitions one dataset with a Dirichlet draw at alpha 0.5,
which is the field's standard protocol and which several federated
breast-ultrasound papers name as their own largest limitation. A prior-art
search found no ultrasound study that splits real data by device, and none that
tests whether the simulation predicts what it stands in for. BUS-BRA records the
acquisition device per image, so E24 ran both on the same images at identical
client sizes.

**The partitions differ in kind, not degree, and in opposite directions.**

| | client distance | positive-rate spread |
|---|---|---|
| device (real scanners) | **2.4676** | 0.1507 |
| dirichlet (alpha 0.5) | 0.8689 | **0.9268** |
| iid | 0.6401 | 0.0111 |

Dirichlet manufactures severe label imbalance — two clients entirely malignant —
over feature distributions barely distinguishable from an IID split. Real
scanners give mild label imbalance over features **2.84x further apart**. No
real scanner in this dataset looks anything like a Dirichlet client.

**Claim 2.9 PASS** (2.84). **Claim 2.10 FAIL** — the dendritic gap between the
two partitions is 0.0338 against a 0.02 bar. **Claim 2.11 PASS** (1.063).

The sharpest form of the result is inside this project's own register. Claim 2.6
recorded federation as a **FAIL at 86.0%** of centralised skill, measured under a
Dirichlet partition. On BUS-BRA, at that same bar, the Dirichlet arm gives
**0.879** and also fails, while the real device arm gives **1.063** and passes —
same model, same budget, same test set, same client sizes. A result this project
published as a property of federation is, in part, a property of how the
federation was simulated. Claim 2.6's entry now says so (ADR-0080); the verdict
is not withdrawn, because it was correctly measured under its stated protocol.

Where the partition matters at all, simulation **over-states** the damage —
costing 12 points of skill where real devices cost none, and running three times
as seed-unstable. That is the opposite of the direction the field worries about.

Limits recorded with the result: four scanners at **one Brazilian institute** is
acquisition shift within a centre, not a multi-institutional federation; one
alpha; 5 seeds, so the nominal 1.063 is not a claim that federation beats
centralised; and a defect in E24's own pre-registration — claim 2.10 never named
which model family adjudicates it, and the two families disagree.

A fourth stale-prose defect was found by looking at the rendered page rather
than the tests: three spelled-out counts on the overview page ("Six of the
forty-two", one of them still "thirty-nine") had drifted, because the tally test
checks the figures and never the sentences beside them.
`test_the_overview_page_spells_its_counts_consistently` now checks the prose,
and was mutation-tested to confirm it fails when a count goes stale.

---

## 2026-12-26 — E21 closes the dendritic question; the overview page leads with measured geometry

**24 PASS · 18 FAIL · 0 not reconciled · 3 NOT TESTED, of 45.** The three
untested claims are **pre-registered and not yet run** (2.9–2.11, E24), which
is a different thing from the four that sat untested in December with no
experiment behind them.

**E21 refuted claim 1.10, with the sign reversed.** The gradient-free arm gains
**+0.334** from removing the branch product at fan-in 32, where the gradient
arm gains −0.028; on Breast Cancer Wisconsin's 30 real features it gains
**+0.480** against +0.280. Part B explains it: at fan-in 32 the objective
landscape is perfectly flat — loss sd 0.0000, 100% of sampled parameter sets
giving a constant output — and the full arm scores **exactly 0.500**, chance,
because its predictions have no spread at all. The obstacle is the forward
pass, not the gradient, which is what ADR-0078 found at the soma. So the
architecture is not hard to train *by gradient descent*: above roughly 16
inputs, as built, it is hard to train **at all**.

The optimiser was not starved into that result. At the same budget it scores
1.000 ± 0.000 at fan-in 4 and 8 and 0.965 on wine, beating the gradient arm's
0.767, 0.947 and 0.795. The run was trimmed from a projected ~14 h to 51 m by
dropping fan-in 64 and the `digits` dataset, after a first launch spent 7 h 54 m
and wrote nothing — buffered output, lost on stop — so **no result from it was
ever seen** before the cut. Claim 1.10 is therefore a statement about fan-in 4
to 32, and `docs/EXPERIMENTS.md` says so.

**The overview page was rebuilt around two real 3D objects (ADR-0079).** Both
are endpoint responses saved verbatim rather than models made for the page: a
BUSI lesion at 864 triangles over 69,526 px, and the compound the quantum
kernel ranked first at 40 heavy atoms. They parse through the instrument's own
schemas and draw through its own geometry functions, so the page cannot render
either differently from the application.

**E23 measured what that costs**, on the adapter the project names rather than
Playwright's software rasteriser: **16.70 ms median for both stages, 0 of 165
frames over 33.4 ms, 59.9 FPS**, and **0 frames drawn while scrolled away**. It
also corrected the ADR that prompted it — two WebGL contexts are *retained*,
not one, because `frameloop="never"` stops a renderer drawing without disposing
it.

Three defects surfaced on the way, all pre-existing:

* The hero read "Thirty-nine claims … Fifteen of them fail" against a register
  saying 42 and 17. The tally test checks the figures below that sentence and
  never the sentence; the e2e spec asserted the same stale numbers, and e2e
  does not run in CI (ADR-0077).
* The hint over the molecule and twin canvases used `--qdt-ink-3`, a token
  tuned for the page background, on the near-black well: 5.85:1 in dark theme
  and passing, **2.94:1 in light and failing AA** at 10 px.
* A row-counting pattern that skips claim ids with a letter suffix made the
  tally look off by one. It was not.

---

## 2026-12-25 — the claim register is fully evaluated

**24 PASS · 15 FAIL · 0 not reconciled · 0 NOT TESTED, of 39.** Every
registered claim now has a measured outcome. The four that had never been
tested were closed by four new experiments — two as passes, two as failures,
and none by moving a threshold.

| claim | closed by | outcome |
|---|---|---|
| 4.2 — ≥ 30 FPS on Intel HD 4600 | **E17** | **PASS** — 16.70 ms median, 0 of 97 frames over 33.4 ms, on the named adapter |
| 2.1 — within an order of magnitude of Ma et al. (2005) | **E20** | **PASS** — 140.62 km against the paper's 140.55 km, 0.05% error |
| 1.7 — each dendritic compartment contributes | **E19** | **FAIL** — one of three does |
| 2.6 — federated ≥ 90% of centralised | ADR-0072 | **FAIL** — 86.0% of skill above chance |

Three things are worth keeping from how they closed.

**E19 is the significant one.** Removing each compartment at matched parameter
count shows the synaptic gate carrying the model (0.4454 AUC without it) and
the **dendritic branch product being worse than its absence** — 0.6859 AUC with
it, 0.8197 without. The compartment the project is named after costs accuracy
and buys the rule extraction. ADR-0071 keeps it and publishes the price.

**Two of the four were blocked by nothing.** Claim 4.2 names the Intel HD 4600
and this machine *is* an Intel HD 4600 — a fact recorded in this very document
under Milestone 1 since the WebGL check, and never connected to the claim.
Claim 2.1 was thought to need a figure digitised; the paper states its
parameters in a table and its maximal distance in a caption, both quotable. A
register entry can sit unevaluated because of an obstacle nobody re-examined.

**One measurement was nearly reported wrongly.** A first reading of the
molecular viewport gave 29.9 FPS, under claim 4.2's line. It was taken with the
browser pane hidden and at a different canvas size and did not reproduce.
E17 records it as not reproduced rather than quietly dropping it. What *was*
real, because `renderer.info` does not depend on timing: that viewport drew
15,488 triangles against a source comment claiming it stayed inside the twin's
8,000 budget. It is 7,248 now, and tested (ADR-0070).

Also closed: `reprodiff` builds, installs and runs as a wheel for the first
time, and its CI workflow was executed step by step by hand (Python 3.11 on
Windows only — five of its six matrix cells are still unverified). A
`RELATED_WORK.md` now exists, with the project positioned against the
literature of each module it touches.

---

## Milestone board

| # | Milestone | Status |
|---|---|---|
| 0 | Environment, skills, project foundation | **Complete** |
| 1 | Design system and frontend foundation | **Complete** |
| 2 | Backend foundation | **Complete** |
| 3 | Dendritic Edge AI | **Complete** — served over HTTP and wired to the panel |
| 4 | Federated learning and simulated QKD | **Complete** |
| 5 | Molecular screener | **Complete** |
| 6 | 3D bio-digital twin | **Complete** — served over HTTP and wired to the panel; no stiffness overlay (ADR-0029) |
| 7 | End-to-end integration | **Complete** — pipeline recorded, session report served; 1 of the blueprint's 4 module links is real (ADR-0032) |
| 8 | Final quality and research audit | **Complete** — documentation claims tested (ADR-0033), dataset provenance recorded (ADR-0034), Playwright installed and a report/twin race fixed (ADR-0035) |

---

## Milestone 4 — detail

### The headline result

**The blueprint's central security claim is wrong, and now measured to be
wrong.** The blueprint states a "100% session abort rate when simulated
intercept-resend or Photon-Number-Splitting attacks elevate QBER above 11%".
Over 1,400 simulated sessions:

| Attack | Mean QBER | Abort under QBER > 11% | Abort under R ≤ 0 |
|---|---|---|---|
| none (honest) | 0.0150 | 0% | 0% |
| intercept-resend | 0.2575 | **100%** | **100%** |
| **photon-number-splitting** | **0.0150** | **0%** | **100%** |
| beam-splitter (control) | 0.0153 | 0% | 0% |

PNS leaves QBER identical to the honest channel to four decimal places, because
Eve introduces no errors — that is what the attack *is*. A QBER-only abort rule
catches none of it. The decoy-state key-rate criterion catches all of it. This
was predicted in ADR-0006 during the Milestone 0 audit and is now demonstrated
rather than asserted.

There is a second case the 11% rule gets wrong with no attacker present: this
channel stops producing secret key between **175 and 190 km**, where QBER is
still about **6.9%**. The threshold is wrong in both directions — it misses a
real attack and it passes a dead link.

### What is implemented

| Component | Status |
|---|---|
| Decoy-state BB84 channel model (Ma et al. 2005) | Implemented, 27 tests |
| Two-decoy estimation of Y₁ᴸ and e₁ᵁ | Implemented, verified tight to O(ν), 31 tests |
| GLLP secure key rate | Implemented |
| Four eavesdropper models | Implemented, 36 tests |
| Session sampling, sifting, abort decision | Implemented, 39 tests |
| AES-256-GCM envelope with replay binding | Implemented (library primitives only) |
| Non-IID Dirichlet partitioning | Implemented, 44 tests |
| FedAvg + branch alignment | Implemented |
| QKD-gated federated orchestrator | Implemented |
| HTTP endpoints (3) | Implemented, 39 tests |

**No new dependency was installed.** `cryptography` 51.0.1 was already present.

### What the federated results show

Everything measurable, and the honest reading of it:

- FedAvg on an IID split reproduces centralised training to three decimals
  (0.840 vs 0.840) — a correctness check, exactly as convex theory predicts.
- Federating cost **nothing measurable**: 0.840 [0.764, 0.906] centralised
  against 0.853 [0.778, 0.913] federated non-IID.
- Excluding an entire hospital — the one holding **72% of malignant cases** —
  cost **0.014 AUC**, also nothing measurable. The gate demonstrably *functions*;
  the low cost should not be generalised beyond a 19-parameter convex model.
- **Branch alignment is a no-op** and the permutation concern was overstated.
  Measured branch similarity is +0.9321 both as given and best-matched, because
  FedAvg re-synchronises clients every round. The module docstring was corrected
  to match the measurement.
- The dendritic model's seed variance (σ ≈ 0.14 AUC) swamps every federated
  effect, so **no claim is made** about federated dendritic performance.

### What is not done

- **Only one of the four panels is wired.** The security panel runs real
  sessions against the API. Module 3 now has endpoints too, but the pharmacology
  panel still renders its empty state, as do diagnostics and the twin. Module 1
  still has no endpoints, so the segmenter is reachable only from Python.
- **No finite-key analysis.** The bounds are asymptotic even though the sampling
  is finite. The abort figures are empirical frequencies, not guarantees.
- **Flower is not used** (ADR-0019) and cannot be installed without downgrading
  this project's cryptography library.

---

## Milestone 1 — detail

### The headline result

**WebGL2 works on this machine.** This was the single largest technical risk to
Module 4 and it is now resolved. Measured in the browser:

```
WebGL 2.0 (OpenGL ES 3.0 Chromium)
ANGLE (Intel, Intel(R) HD Graphics 4600 (0x00000412) Direct3D11 vs_5_0 ps_5_0, D3D11)
MAX_TEXTURE_SIZE 16384 · devicePixelRatio 1
```

The 3D bio-digital twin is viable on this hardware. The reduced budget stands
(8,000 triangles, antialiasing off, DPR capped at 1), but the panel is not
blocked.

### Done

- **Vite + React 19 + TypeScript 7 scaffold**, with compatibility checked against
  every package *before* installing.
- **Design tokens implemented** in `src/index.css`, dark-primary with a light
  printable report theme, bridged into Tailwind 4 via `@theme inline`.
- **Series palette validated against this project's own surfaces**, not the
  library defaults. Dark: all checks pass. Light: no failures, four slots under
  3:1 covered by the documented relief rule.
- **Provenance renderer built and enforced.** `QuantityValue` is the only path
  by which a number renders; a value without a valid provenance label throws in
  development.
- **Component primitives**: Panel, Button, StatusPill, EmptyState, Skeleton.
- **Four-panel command centre** with the twin given the largest area, collapsing
  to a single column with the twin first below 1280 px.
- **Design reference route** at `/design`, lazily loaded, the only route that
  renders numeric values and every one of them labelled synthetic.
- **Two accessibility defects found in the browser and fixed** — see below.
- **Four frontend documents written**: `DESIGN.md`, `PRODUCT.md`,
  `FRONTEND_ARCHITECTURE.md`, `COMPONENT_GUIDELINES.md`.

### Accessibility defects found and fixed

Found by auditing the running page, not by reading the code:

1. **Five `banner` landmarks.** Every panel used a nested `<header>`, which
   Chrome exposes as `role="banner"`. A page may have exactly one. Panels now
   use a `<div>`.
2. **No `<h1>`.** The command centre had four `h2`s and no page heading. A
   visually-hidden `h1` now names the page and states that it is a research
   demonstration, not a medical device.

Also fixed from visual inspection: units were rendering flush against values
(`780images`), and the Security panel label truncated to `SECUR…` at 375 px.

### Not done in Milestone 1

- **Playwright not installed** (resolved in Milestone 8). There was no journey to test at Milestone 1.
  There is now, and it was still not installed at Milestone 7 as promised — the
  gap is recorded as open in `docs/TESTING.md` layer 8 and the ~400 MB install
  is the user's decision.
- **No component tests written.** The shared Vitest setup file was declined
  during this milestone, so `vite.config.ts` currently has no `setupFiles` entry.
  This needs resolving before the first test — see "Known problems".
- **ECharts and Three.js installed but not imported.** They belong to the panels
  that need them (Milestones 4 and 6).

---

## Milestone 2 — detail

### What the milestone actually delivers

An API layer that enforces the project's integrity rules in code rather than in
prose, and that knows nothing about science: the web layer imports no torch, no
RDKit and no PennyLane, which is why `D:\qdt\envs\qdt-serve` is **202 MB**
rather than several gigabytes (ADR-0002).

### Done

- **FastAPI application factory** with a lifespan that initialises the engine,
  creates the run directory, wires the adapter set and logs a warning when the
  fakes are in use.
- **`Quantity` and `Provenance`** — the backend half of ADR-0004. A `Quantity`
  cannot be constructed without a provenance label; interval bounds must be
  paired and ordered.
- **The provenance contract test.** It walks every registered response model
  looking for bare numeric fields, and a companion test fails if a route's
  response model is missing from `RESPONSE_MODELS`.
- **Configuration** via pydantic-settings, `QDT_`-prefixed, no secrets needed.
- **Structured logging** with a per-request correlation id, returned on every
  response and echoed when the client supplies one.
- **Error handling** with one response shape and a 500 that leaks nothing.
- **Three endpoints**: `/api/health`, `/api/ready`, `/api/meta`.
- **Four tables** — `runs`, `scans`, `analyses`, `rules` — with the SQLite
  pragmas the declared cascades depend on.
- **Adapter protocols for all five module boundaries**, plus deterministic fakes.

### Three decisions worth stating

1. **`QDT_ADAPTERS=real` raises rather than falling back.** Requesting an
   adapter that does not exist returns 503 naming the missing modules. A silent
   fallback would leave a caller unable to tell a model result from a fixture.
2. **`create_all` now, Alembic in Milestone 3.** A migration tool with nothing
   to migrate is ceremony. The dependency is pinned; the switch happens with the
   first schema change.
3. **Only four tables.** The QKD, federated and screening tables arrive with
   their own milestones rather than being speculated about now.

### Files created in Milestone 2

| File | Purpose |
|---|---|
| `backend/pyproject.toml` | Ruff and pytest configuration |
| `backend/app/main.py` | Application factory, correlation middleware |
| `backend/app/config.py` | Settings, adapter selection, git SHA |
| `backend/app/logging_setup.py` | Console and JSON formatters |
| `backend/app/errors.py` | Exception hierarchy and handlers |
| `backend/app/schemas/common.py` | `Provenance`, `Quantity`, `RunMeta`, `Envelope` |
| `backend/app/schemas/meta.py` | Health, readiness and metadata models |
| `backend/app/routers/meta.py` | The three endpoints |
| `backend/app/db/models.py` | `runs`, `scans`, `analyses`, `rules` |
| `backend/app/db/session.py` | Engine, pragmas, transaction scope |
| `backend/app/adapters/protocols.py` | The five module boundaries |
| `backend/app/adapters/fakes.py` | Deterministic fixture adapters |
| `backend/app/adapters/registry.py` | Adapter selection, no silent fallback |
| `backend/tests/` (7 files) | 56 tests |

Modified: `.env.example` (added `QDT_LOG_JSON`), `docs/TESTING.md`,
`docs/CHANGELOG.md`, this file. Removed: three `.gitkeep` placeholders now that
the directories hold real files.

### Tests executed, with actual results

| Check | Result |
|---|---|
| `python -m pytest` | **56 passed** in 1.26 s |
| `python -m ruff check .` | **All checks passed** (exit 0) |
| `python -m ruff format --check .` | **Clean** (exit 0) |
| Live `GET /api/health` | 200, correct version and adapter set |
| Live `GET /api/ready` | 200, all three checks pass |
| Live `GET /api/meta` | 200, five terms, every module `planned` |
| Live 404 | Correct error shape with a correlation id |
| Live `/api/docs` | 200 |
| CORS preflight from `http://localhost:5173` | Correct allow-origin and headers |
| **Frontend proxy end to end** | **`GET localhost:5173/api/meta` returns the API response** |

The contract test caught a real violation on its first run
(`MetaResponse.modules.milestone` was a bare `int`), which was resolved by
adding the field to `BARE_NUMERIC_ALLOWLIST` with a stated reason.

### Research standing

R1–R3 settled the project's research position. The 32-seed rerun fixed an
under-powered statistical report (Holm-corrected Wilcoxon p = 1.2e-08, where
8 seeds could not go below 0.117). A literature check found that both headline
results were already published. R3 then tested the one remaining opening — a
285k-parameter CNN, 30 paired seeds, inflation +0.0218 [+0.0053, +0.0372] —
and confirmed the published 0.019–0.026 range rather than correcting it.

**No unclaimed finding remains.** See `docs/RESEARCH_ROADMAP.md` and ADR-0038.

---

## Known problems after Milestone 2

1. **Vitest still has no setup file.** Unchanged from Milestone 1 and still
   unresolved. No frontend component tests can run.
2. **`starlette.testclient` deprecation warning** — it recommends `httpx2`. One
   warning, no failures. Worth revisiting when the ecosystem settles.
3. **Alembic is installed but unused** until Milestone 3.
4. **No authentication, no rate limiting, no upload size enforcement.** The
   application binds to `127.0.0.1` and is not intended for network exposure.
   Upload limits land with the first upload endpoint in Milestone 3.
5. **Free RAM measured at 0.26–0.41 GB.** Both dev servers do run together, but
   the machine swaps.

---

## Milestone 3 — detail

### Status: complete

PyTorch and BUSI were approved on 2026-12-22 and the blocked work is done.
Both dependencies landed on `D:` — the training environment is 938 MB, the
serving environment 329 MB, and `C:` was never touched. The real-data results
revise several findings from the synthetic phase; see the detail below and
`docs/EXPERIMENTS.md` part 2.

### Done

- The dendritic neuron model, in NumPy, computed entirely in log space.
  Analytic gradients verified against finite differences at rel 1e-5 for every
  parameter in both soma forms.
- 18 radiomic features from NumPy and Pillow only, each scaled by a fixed
  documented range so extracted rule thresholds remain readable.
- Pruning and Boolean rule extraction, with five synapse states including an
  explicit `UNRESOLVED` that is reported rather than silently dropped.
- A phantom generator whose label is a two-term DNF over overlapping traits,
  with benchmark difficulty asserted in the test suite.
- Three parameter-matched baselines, including the depth-3 decision tree that
  competes directly on interpretability.
- Metrics with bootstrap confidence intervals.
- Real classifier and rule-engine adapters, serving from a checkpoint that
  records its own training provenance.
- 86 new tests (158 total), ruff clean.

### The headline finding is negative

On the project's own 18-feature benchmark, **the dendritic model is the weakest
of the four models tested**:

| model | parameters | accuracy | ROC AUC |
|---|---|---|---|
| MLP | 281 | **0.752 ± 0.008** | **0.842** |
| Logistic regression | **19** | 0.717 | 0.794 |
| Decision tree (depth 3) | 22 | 0.656 | 0.694 |
| Dendritic | 289 | 0.654 ± 0.026 | 0.702 |

It is beaten by logistic regression with 15× fewer parameters, and this is on a
task whose label is in its native function class. It is reported rather than
tuned around (ADR-0014). What the module does deliver is Boolean rules at
**0.977 ± 0.019** fidelity and a 0.085 ms forward pass.

### The architecture finding is positive

The blueprint's pixel-level formulation **does not train** at fan-in 20 or
above: its largest weight gradient falls to exactly the L1 term, meaning the
data gradient has vanished. The log-space soma trains at fan-in 500, where the
branch product underflows to 0.0 in float64. ADR-0007 is confirmed, and the
failure arrives far earlier than the audit estimated.

### Four real bugs found and fixed

1. **GLCM contrast was identically zero on every input** — the offset slicing
   produced mismatched shapes and silently skipped all four offsets. One of
   eighteen features carried no information at all.
2. **`compression` could exceed 1.0** — dead-branch synapses double-counted.
3. **Rule extraction returned nothing with no evaluation data** — a support
   filter dropped every non-tautology branch, which broke the real adapter.
4. **The shipped checkpoint was trained on a stale seed** from a sweep at a
   different `k_soma`; under the final configuration it scored 0.431 AUC, below
   chance. Seed selection now happens on the validation set.

### Measured latency on this CPU

| stage | time |
|---|---|
| Feature extraction (18 features, 128×128) | 31.6 ms |
| Dendritic forward pass | 0.085 ms |
| **Total per scan** | **31.6 ms** |

The model is not the cost — feature extraction is, by a factor of 370. Both
figures exclude segmentation, which does not exist.

### Files created

`backend/modules/dendritic/`: `dnm.py`, `rules.py`, `features.py`,
`synthetic.py`, `baselines.py`, `metrics.py`, `checkpoint.py`.
`backend/app/adapters/dendritic.py`.
`backend/tests/`: `test_dnm.py`, `test_dendritic_rules.py`, `test_features.py`,
`test_baselines.py`, `test_metrics.py`, `test_synthetic_phantoms.py`,
`test_dendritic_adapter.py`.
`experiments/`: `m3_underflow.py`, `m3_dendritic.py`, `m3_train_checkpoint.py`,
plus `results/*.json`.

Modified: `backend/app/adapters/registry.py` (the `Unavailable` stub),
`backend/app/routers/meta.py`, `backend/tests/test_adapters.py`,
`backend/tests/test_config.py`, `backend/pyproject.toml`, and five documents.

Artefact: `D:\qdt\models\dendritic_rules_v1.npz` (3.9 KB), outside the repo.

### Tests executed

| Check | Result |
|---|---|
| `python -m pytest` | **158 passed** in 14.7 s |
| `python -m ruff check .` | **All checks passed** |
| `python -m ruff format --check .` | **42 files already formatted** |
| `experiments/m3_underflow.py` | Completed, 14 training runs |
| `experiments/m3_dendritic.py` | Completed, 20 training runs |
| Real adapter, live | Loads checkpoint, serves 2 rules, refuses unavailable modules |

### Known problems after Milestone 3

1. **The dendritic model is seed-sensitive.** Test accuracy across five seeds
   ranged 0.583 (base rate — total failure) to 0.683, and one seed produced AUC
   0.431 under the final configuration. No single-seed figure from it is
   reliable.
2. **No segmentation**, so the pipeline needs a mask from outside. The
   classifier raises rather than guessing.
3. **Feature ranges are calibrated to the phantom generator** and will need
   recalibrating for real data.
4. **The shipped checkpoint's rule fidelity is 0.739**, below the 8-branch
   average, because the four-literal cap truncates its branches.
5. **Vitest setup still unresolved** — carried from Milestone 1.
6. Feature extraction at 31.6 ms dominates inference by 370×; it is pure NumPy
   and has not been optimised.

---

## Milestone 3, part 2 — real data

### The deployable numbers

| Stage | Measured |
|---|---|
| Segmentation Dice (129 held-out BUSI lesions) | **0.718 [0.665, 0.764]** |
| Segmentation Dice (1,875 external BUS-BRA images, ADR-0047) | **0.578 [0.562, 0.593]** |
| Lesion missed entirely — BUSI vs external | **3.1%** vs **11.3%** |
| Segmentation IoU | 0.619 [0.567, 0.665] |
| HD95, median | 9.58 px at 128×128 (no mm conversion exists) |
| Malignancy accuracy, shipped checkpoint | **0.806 [0.736, 0.876]**, base rate 0.674 |
| Malignancy AUC | 0.836 |
| Rule fidelity, uncapped | 0.938 |
| End-to-end, per scan | ONNX segment 2.5 ms + features ~32 ms + dendritic 0.085 ms |
| Scans classified | 125 / 129 (4 refused on empty masks) |

### Four findings that changed the plan

1. **BUSI is 22.3% redundant** and a naive split leaks 30.1% of the test set.
   Everything here uses grouped, verified, leak-free splits (ADR-0016).
2. **Annotation leakage is worth 16.3 accuracy points.** Six of eighteen
   features come from the mask alone; with radiologist masks they encode a
   human's diagnosis. Only predicted-mask figures are reportable (ADR-0017).
3. **The "explainable Boolean rules" claim is withdrawn.** Readable rules have
   0.442 fidelity — worse than a constant answer; faithful rules run to 14
   literals (ADR-0018).
4. **The dendritic model has no measured advantage and no measured
   disadvantage** on the deployable task: 0.792 against logistic regression's
   0.798, with 15× the parameters. Part 1's stronger negative finding did not
   replicate once the features carried realistic noise.

### Dependencies installed

| Package | Version | Where | Size |
|---|---|---|---|
| torch (CPU) | 2.9.1+cpu | `D:\qdt\envs\qdt-train` | — |
| onnx | 1.20.0 | qdt-train | — |
| onnxruntime | 1.24.1 | **both** | 15 MB in qdt-serve |
| scikit-image / scipy | 0.26.0 / 1.17.1 | qdt-train | — |
| huggingface_hub | 1.3.0 | qdt-train | — |
| pytest | 9.2.0 | qdt-train | — |
| **qdt-train total** | | | **938 MB** |
| **qdt-serve total** | | | **329 MB** (was 202) |

Nothing was installed on `C:`, which still has 16.4 GB free. BUSI is 260 MB at
`D:\qdt\datasets\busi_raw`.

### Known problems after part 2

1. **The segmenter invents lesions in healthy tissue** — only 16 of 26 normal
   scans come back clean. The pipeline has **no "no lesion present" path**, so a
   normal scan with a spurious mask gets a malignancy label. This is the most
   serious open issue in Module 1.
2. **4 of 129 lesions are missed entirely**; the classifier raises rather than
   guessing, but an error is not a clinical result.
3. **8 BUSI duplicate groups carry inconsistent labels.** Unrepairable here, and
   it caps every model's achievable accuracy.
4. One dataset, one centre, retrospective, no pixel spacing.
5. Feature extraction at ~32 ms still dominates inference, now 13× the ONNX
   segmenter's 2.5 ms.
6. **Vitest setup still unresolved** — carried from Milestone 1, now the oldest
   open item in the project.

---

## Skills

### Active in this session

`artifact-design`, `dataviz`, `natural-writing`, `code-review`,
`security-review`, `simplify`.

The `dataviz` skill was used for Milestone 1: its palette validator produced the
contrast and colour-blindness results recorded in `docs/DESIGN.md` §3.

### Requested tools: what was found

| Requested | Finding |
|---|---|
| `Impeccable` | Not in the official plugin marketplace. **Later installed** from `pbakaus/impeccable` (Apache-2.0) and vendored at `.claude/skills/impeccable/`: the written guidance is usable, its launcher commands are not. |
| `Taste` | **Does not exist.** No legitimate compatible package found. |
| Animation / Motion skills | No dedicated skill. Covered by `artifact-design` and the `frontend-design` plugin. |
| Refactoring UI guidance | Not packaged. Closest equivalent is `design-system` in Anthropic's `Design` plugin. |

### Offered but **not installed**

A plugin card was presented in Milestone 0 with `frontend-design` (Anthropic),
`Design` (Anthropic), and `A11y Enforcer`. `ListPlugins` confirms **none were
installed** — the card needs a click from the project owner. Milestone 1 design
decisions were therefore made with `artifact-design` and `dataviz` plus the
Refactoring UI principles applied directly.

---

## Files created or modified in Milestone 1

**Frontend source** (all new unless noted):

| File | Purpose |
|---|---|
| `frontend/src/index.css` | All design tokens, base styles, provenance hatch, abort sweep |
| `frontend/src/types/provenance.ts` | Provenance enum and `Quantity` type, mirrors the backend |
| `frontend/src/lib/utils.ts` | `cn()`, number and percentage formatting |
| `frontend/src/design/tokens.ts` | Tokens readable from JS, series palette, render budget |
| `frontend/src/components/provenance/QuantityValue.tsx` | The only way a number renders |
| `frontend/src/components/provenance/ProvenanceBadge.tsx` | The five badge treatments |
| `frontend/src/components/ui/Panel.tsx` | Command-centre panel |
| `frontend/src/components/ui/Button.tsx` | Button component |
| `frontend/src/components/ui/buttonVariants.ts` | Button cva variants, split out for Fast Refresh |
| `frontend/src/components/ui/StatusPill.tsx` | Security/safety status, icon + label always |
| `frontend/src/components/ui/EmptyState.tsx` | The honest default for every panel |
| `frontend/src/components/ui/Skeleton.tsx` | Loading placeholders |
| `frontend/src/app/CommandCentre.tsx` | Four-panel grid |
| `frontend/src/app/TopRail.tsx` | Traceability rail, theme toggle |
| `frontend/src/app/DesignReference.tsx` | `/design` gallery |
| `frontend/src/features/diagnostics/DiagnosticsPanel.tsx` | M3 placeholder, empty state |
| `frontend/src/features/security/SecurityPanel.tsx` | M4, wired to the API |
| `frontend/src/features/twin/` | M6 — panel, viewer, legend, stats, schemas |
| `frontend/src/features/pharmacology/PharmacologyPanel.tsx` | M5 placeholder, empty state |
| `frontend/src/App.tsx` | Modified — providers, routing |
| `frontend/src/main.tsx` | Modified — entry point |
| `frontend/index.html` | Modified — fonts, metadata, `lang`, noscript |
| `frontend/vite.config.ts` | Modified — Tailwind, alias, proxy, chunks, Vitest |
| `frontend/tsconfig.app.json` | Modified — strict mode, path alias, TS 7 fixes |
| `frontend/package.json` | Modified — dependencies |

Removed: `frontend/src/App.css`, `frontend/src/assets/` (scaffold defaults).

**Documentation:**

| File | Action |
|---|---|
| `docs/DESIGN.md` | Created |
| `docs/PRODUCT.md` | Created |
| `docs/FRONTEND_ARCHITECTURE.md` | Created |
| `docs/COMPONENT_GUIDELINES.md` | Created |
| `docs/PROJECT_STATUS.md` | Updated |
| `docs/CHANGELOG.md` | Updated |
| `.claude/launch.json` | Created — dev server definition |

---

## Dependencies installed

**Runtime** (17): react 19.3.1, react-dom 19.3.1, @tanstack/react-query 5.108.9,
react-router-dom 7.18.8, zod 4.6.7, react-hook-form 7.94.0,
@hookform/resolvers 7.0.25, echarts 6.1.0, echarts-for-react 3.1.0,
three 0.188.0, @react-three/fiber 9.8.2, @react-three/drei 10.7.9,
lucide-react 1.95.0, motion 15.0.3, clsx 2.1.1, tailwind-merge 3.7.3,
class-variance-authority 0.7.1.

**Development** (15): vite 8.4.5, typescript 7.1.2, tailwindcss 4.3.5,
@tailwindcss/vite 4.3.5, @vitejs/plugin-react 6.3.1, vitest 5.1.2, jsdom 31.3.0,
@testing-library/react 16.3.3, @testing-library/jest-dom 6.9.1,
@testing-library/user-event 14.6.15, oxlint 1.98.0, @types/react 19.3.4,
@types/react-dom 19.3.0, @types/three 0.188.0, @types/node 26.6.12.

`node_modules`: **428 MB**, on `C:` (npm does not support relocating it cleanly).
No CUDA. No Docker. No paid services.

---

## Tests executed, with actual results

| Check | Result |
|---|---|
| `tsc -b` type check | **PASS** (exit 0) |
| `oxlint` | **PASS** (exit 0, no warnings) |
| `vite build` production build | **PASS** (exit 0, built in 1.83 s) |
| Browser rendering at 1440×900 | **PASS** — four-panel grid, rows 345 px / 483 px as designed |
| Browser rendering at 1024×768 | **PASS** — single column, twin first |
| Browser rendering at 375×812 | **PASS** — no horizontal overflow |
| Console errors | **PASS** — none (only Vite connect and React DevTools notices) |
| WebGL2 availability | **PASS** — WebGL 2.0 via ANGLE/D3D11 |
| Accessibility audit | **PASS after two fixes** — one banner, one `main`, four labelled regions, correct heading order, every control named, no unlabelled SVG, `lang="en"` |

Bundle: `index.js` 331 kB (105 kB gzip), `index.css` 23.6 kB (5.7 kB gzip),
`DesignReference.js` 8.7 kB (3.2 kB gzip).

**No component test suite was run, because none exists yet.**

---

## Known problems

1. **Vitest has no setup file.** `src/test/setup.ts` — registering jest-dom
   matchers and jsdom shims for `matchMedia` and `ResizeObserver` — was declined
   during this milestone, and the `setupFiles` entry was removed from
   `vite.config.ts` to keep the config valid. It must be resolved before the
   first component test, including the one that asserts `QuantityValue` cannot
   render without its badge.
2. **Node version warning.** `w3c-xmlserializer@6.0.0` (a jsdom transitive
   dependency) requires Node `^22.22.2 || ^24.15.0 || >=26`. This machine has
   24.14.0. Harmless today but it may surface once tests run; a Node patch
   upgrade would clear it.
3. **3.69 GB RAM.** Unchanged and still dominant. Do not run the Vite dev server
   and a Python process at the same time.
4. **Design plugins still not installed.** The card from Milestone 0 is
   unanswered.
5. **npm install failed once** with `ECONNRESET` partway through, leaving the
   runtime dependencies missing. Retried in smaller batches and succeeded.
   `fetch-retries` is now set to 5 for this project.
6. ~~Two of four panels are wired.~~ **Resolved.** All five panels read from
   the API as of Milestone 7: diagnostics, security, twin, pharmacology and the
   session report.
7. **The quantum kernel does not work, and that is the finding.** It won 6 of
   480 paired comparisons on BACE-1 over 32 splits (the 8-seed run reported a
   clean 0 of 120; that sweep was partly small-sample luck — see R1). Module 3 is complete as a *benchmark*; it
   does not provide a useful screening method, and the platform should not be
   described as if it does.
8. **A partial experiment run overwrote the published result once.** Caught by
   file size, not by a check. `m5_kernels.py` now writes a shortened run to a
   separate path; no other experiment script has that guard yet.
9. ~~Not yet a Git repository.~~ **Resolved.** `main`, 8 commits, owner-only
   writes.
10. ~~**The BUSI licence is unverified at the publisher.**~~ **Resolved
    (ADR-0052).** The data article is published open access under **CC BY 4.0**,
    verified at the publisher. Redistribution is permitted **with attribution**.
    Note the mirrors disagree: the Kaggle copy says CC0, the Hugging Face copy
    says CC BY 4.0, and a mirror's label is not a licence — the publisher's
    terms govern. See `docs/DATA_PROVENANCE.md`.
11. **BUSI has defects published in 2023 that this project has not excluded.**
    [Pawłowska, Karwat & Żołek, Data in Brief 48:109247](https://pmc.ncbi.nlm.nih.gov/articles/PMC10293973/)
    reports 155 duplicates, **70 axilla frames rather than breast**, at least 19
    questionable class labels and 7 images containing biopsy needles, in the
    collection of 780. Every Module 1 figure here was computed over data
    containing all of them. **The supplementary CSV has now been downloaded
    and mapped** (ADR-0053): all 780 names join, the letter's Table 3 is
    reproduced cell by cell, and 52 of the 70 axilla frames sit in this
    project's training set with 7 more in the held-out test set. Applying
    every exclusion would keep 529 images and 65.2% of the training set.
    **The re-training has now been done** (ADR-0054): against a size-matched
    control trained on unfiltered images, cleaning the data is worth +0.0329
    Dice [+0.0046, +0.0648], p = 0.030. The served checkpoint is unchanged —
    swapping it is a separate decision, still open, and the clean arm is not
    obviously the better model to serve.
11. ~~**Playwright is still not installed.**~~ **Resolved in Milestone 8.**
    Installed two milestones after it was promised; 9 end-to-end tests, Chromium
    only, 1,016 MB on `C:`. It found a real defect on its first run (ADR-0035).
    Both journeys are covered: diagnostics through to the session report, and
    the eavesdropper across four attacks.

---

## Next actions

1. ~~Owner: commit the research work (R1–R3).~~ **Done.** Everything through
   the overview redesign and E23 is committed; the working tree was clean at
   `07595c2`.
2. ~~Owner: download the Pawłowska et al. supplementary CSV and map it.~~
   **Resolved (ADR-0053).** Done as `experiments/e10_busi_defect_mapping.py`;
   it reproduces the letter's Table 3 before reporting, and found residual
   leakage across this project's own train/test boundary. The next step it
   leaves is **re-training on the 529-image clean subset**, which is a
   re-training and not a measurement, so it is the owner's call. The
   licence question it replaces is closed: CC BY 4.0 with attribution
   (ADR-0052).
3. Optional: `npx playwright uninstall --all` reclaims 1,016 MB on `C:` if the
   space is needed. Nothing but `npm run test:e2e` depends on it.
4. Owner: decide on the Vitest setup file, still blocking jest-dom matchers in
   frontend component tests. Oldest open item in the project.
5. Owner: delete `D:\qdt_write_test.txt` and `E:\qdt_write_test.txt`, which
   could not be removed from the drive roots.
5a. ~~The repository has no licence.~~ **Resolved (ADR-0077).** Apache-2.0 at
   the root, matching `tools/reprodiff/`.
5b. ~~CI covers only `reprodiff`.~~ **Resolved (ADR-0077)**, partially and
   knowingly: the backend and frontend jobs run on every push; there is no
   end-to-end job, because six of its twelve specs need BUSI frames that are
   not redistributable. A frontend regression can therefore reach `main`
   unless the end-to-end suite is run locally first.
6. Deferred: a "no lesion present" path through Module 1, which the
   normal-scan false positives make necessary before any clinical framing.
7. Deferred: re-export the dendritic checkpoint with an evaluation set
   so per-rule support and fidelity become measurable (ADR-0026).

---

## Milestone 5 — detail

### What was built

| Component | State |
|---|---|
| BACE-1 loading and label audit | Implemented, 1,513 compounds |
| Morgan fingerprints + PCA | Implemented, retained variance measured (35.6%) |
| Scaffold and grouped-random splits | Implemented |
| ZZFeatureMap fidelity kernel | Implemented, 6 qubits, verified to 9e-17 |
| Classical controls (RBF, Tanimoto, linear) | Implemented |
| Four-arm benchmark, 8 seeds × 5 sizes | Run, 333 s, 160 records |
| Kernel concentration diagnostic | Implemented and measured |
| `/api/screening/ranking`, `/api/screening/benchmark` | Implemented, serving recorded results |
| Pharmacology panel | Wired to both endpoints |

### The headline, stated plainly

The quantum kernel lost **120 of 120** paired comparisons against three
classical controls, across five training-set sizes and eight splits.
**Superseded by R1:** a 32-seed rerun gives 6 quantum wins of 480. The
conclusion is unchanged and the statistics are far stronger, but the clean
sweep was partly small-sample luck. The Milestone 5 record below is kept as it
was written. The
deficit is largest at the smallest training set (−0.114 vs RBF at n = 50,
narrowing to −0.056 at full data), which is the opposite of the blueprint's
small-data premise. The mechanism is measured, not guessed: at six qubits the
kernel's off-diagonal mean is 0.022 against 0.004 for a pure identity matrix,
while an RBF kernel on the *same* six features sits at 0.347.

Module 3 is therefore complete as a **benchmark**. It is not a working screening
method, and nothing in the platform should imply otherwise.

### Tests

| Suite | Result |
|---|---|
| `qdt-serve` | 497 passed, 10 skipped |
| `qdt-train` | 304 passed |
| Frontend (Vitest) | 43 passed |
| `ruff check` + `format --check` | Clean, 99 files |
| `tsc -b`, `oxlint`, `npm run build` | Clean |

67 of the backend tests are new in this milestone, plus 29 route tests.

### Disk

`qdt-train` grew 989 MB → 1.3 GB (rdkit, pennylane, pennylane-lightning,
scikit-learn). BACE-1 adds 3.9 MB at `D:\qdt\datasets\bace_raw`.

---

## Milestone 6 — detail

Module 4 had no code at all and the Twin panel rendered an empty state. This
milestone built the reconstruction, two endpoints and the viewport, keyed on a
diagnostics run so Module 1 feeds Module 4.

### Done

- **Mask-to-solid reconstruction** in pure NumPy and Pillow: connected
  components, Moore-neighbour boundary tracing, Ramer-Douglas-Peucker
  simplification, ear clipping, extrusion with flat normals and per-vertex
  boundary curvature. Honours the 8,000-triangle budget by raising the
  tolerance until the predicted count fits, and reports the tolerance used.
- **Two endpoints**, `GET /twin/{run_id}` and `GET /twin/{run_id}/mesh`, the
  second outside the provenance contract by ADR-0028 and validated by shape
  instead.
- **The viewport**, lazily loaded, `frameloop="demand"`, antialiasing off and
  DPR capped at 1 per ADR-0001, with aspect-aware camera framing that fits the
  enclosing sphere so a rotated lesion does not overflow.
- **The Module 1 → Module 4 seam** as a three-state value, so "the segmenter
  found nothing" and "nothing analysed" are different states on screen.

### Verified

| Check | Result |
|---|---|
| Backend, serve environment | **599 passed**, 10 skipped |
| Backend, training environment | **346 passed** |
| Frontend | **118 passed** (10 files) |
| `ruff check` / `ruff format --check` | clean, 112 files |
| `tsc -b`, `oxlint`, `vite build` | clean |
| `dist/index.html` | **no `modulepreload`** — Three.js is off first paint |
| Browser, real segmenter | malignant, benign, normal, empty-mask, light and dark themes, mobile 375 (no overflow), zero console errors |

Geometry invariants are asserted rather than eyeballed: signed volume against
area × thickness (0.85–1.02 on every real BUSI mask tested), triangle areas
against polygon area, stored normals against winding, and simplified vertices
against the tolerance the API reports.

### Known problems

- **No stiffness or biomechanical overlay**, deliberately — see ADR-0029 and
  `SCIENTIFIC_LIMITATIONS.md`. The blueprint asks for one and this is a recorded
  deviation, not an oversight.
- **The viewport cannot be rotated from the keyboard.** OrbitControls is a
  pointer interaction. The figcaption and `TwinStats` carry the same content.
- **Reconstruction takes 30–430 ms** on BUSI masks, ear clipping dominating. A
  pathological mask with eight large regions would be slower; the triangle
  budget bounds it but does not make it fast.
- **Three QKD tests failed once** during a full run earlier in the project and
  did not reproduce for the rest of Milestone 6. *Diagnosed and fixed in
  Milestone 7: a per-process hash salt in the adapter's seed — see below.*

---

## Milestone 7 — detail

The four modules each worked. What was missing was everything between them.

### What the audit found

Three defects, none of which any module's own tests could have caught:

1. **The database was never written to.** `scans`, `analyses` and `rules` were
   designed in Milestone 2, documented in `ARCHITECTURE.md` §6 and unit-tested
   in `test_db.py`. No endpoint had ever inserted a row. `scans.sha256` is
   unique and the model promised that re-uploading the same bytes returns the
   existing scan; nothing implemented it. `analyses.mesh_path` was never set, so
   nothing connected a reconstruction to its scan.
2. **`/api/meta` described the twin as planned, with a synthetic stiffness
   overlay, for the whole of Milestone 6** — while it was serving
   reconstructions and explicitly refusing to serve stiffness. An adapter slot
   declared before Module 4 existed stayed empty, and `REAL_AVAILABLE` therefore
   read `False`. A test asserted the same falsehood.
3. **The interface asserted a pipeline nobody had claimed in code.** Four panels
   side by side, a frame going in at one end and ranked BACE-1 compounds coming
   out at the other — beside a breast-lesion verdict.

### Done

- **The pipeline records itself** (ADR-0031): scans deduplicated by digest and
  written before any model runs, analyses and rules recorded, the mesh linked
  back to its analysis.
- **`GET /api/session/{run_id}`** — a report assembled from those rows and
  nothing else, asserted by a test that makes `build_twin` raise.
- **Module links served as data** (ADR-0032), with the severed ones drawn rather
  than omitted, and the BACE-1 / breast-ultrasound mismatch named in the
  response. The report carries no compound at all.
- **The dead mesher adapter removed** and `NON_ADAPTER_MODULES` added, with an
  unknown probe now raising instead of reading as "planned" (ADR-0030).

### Verified

| Check | Result |
|---|---|
| Backend, serve environment | **631 passed**, 11 skipped (8 consecutive clean runs) |
| Backend, training environment | **346 passed** |
| Frontend | **128 passed** (11 files) |
| `ruff check` / `ruff format --check` | clean |
| `tsc -b`, `oxlint`, `vite build` | clean |
| Browser, real segmenter | `malignant (1)` through to a reconstructed report; `malignant (10)` (segmenter localises nothing) through to a no-mask report; both themes; mobile 375 with no overflow; zero console errors |
| Report accessibility | h2 → h3, semantic list, every link status stated in text, no unlabelled controls |

### Known problems

- **The blueprint's pipeline is not delivered**, deliberately. Three of its four
  arrows describe relationships that do not exist. This is recorded, served and
  drawn rather than quietly left unbuilt — but it is a deviation from the
  blueprint and should be read as one.
- **A run analysed before this milestone has no rows**, so its report is a 404.
  The panel says why.
- **Deduplication is by exact bytes.** A re-encoded, cropped or resized copy of
  the same frame is recorded as a different scan.
### The intermittent QKD failure is explained and fixed

Carried as "unexplained" since Milestone 4. The adapter derived its seed with
`hash(str(attack))`, and Python salts string hashing per process, so every
restart produced different figures for the same request — contradicting the
reproducibility the route docstring promises. At 200 km the GLLP key rate sits
just below zero, so an unlucky draw occasionally yielded a positive rate and no
abort, failing `test_a_distant_link_fails_below_the_qber_threshold` about one
run in five. The salt is now `zlib.crc32` and the derived seeds are pinned by a
test; eight consecutive full runs are clean.

---

## Milestone 8 — detail

An audit of what the project says about itself against what it does.

### What the audit found

The defect Milestone 7 found in `/api/meta` turned out to be the smaller
instance of a general one.

1. **The README described Milestone 0.** "No application code, no models, and no
   experimental results exist yet" — over seven built milestones. It also
   claimed the platform was not runnable, listed two dependencies that were
   never installed (Flower, shadcn/ui), and drew the four-module pipeline that
   ADR-0032 had just established does not exist.
2. **Four documents were frozen** at the milestone that wrote them.
3. **A promise lapsed in silence:** Playwright "arrives in Milestone 7", in two
   documents. It did not.
4. **The dataset provenance record was empty** — no licence, no retrieval date,
   no hash — for the only real data in the project.
5. The two chart canvases were not `aria-hidden` while the twin's was.

### Done

- The README rewritten to lead with the project's actual findings, which are
  mostly negative or below target.
- Four stale status headers corrected; the known-problems and next-actions lists
  brought up to date.
- **Documentation claims are now tested** (ADR-0033) — the generalisation of the
  Milestone 7 fix. 13 tests covering unbuilt-project claims, lapsed milestone
  promises, uninstalled dependencies, the not-a-pipeline claim, and ADR
  reference resolution.
- **Dataset provenance recorded** (ADR-0034) with a reproducible manifest digest
  and an honestly unverified licence position.
- The Playwright gap recorded as open, with its cost, rather than deferred
  again.

### Verified

| Check | Result |
|---|---|
| Backend, serve environment | **644 passed**, 11 skipped |
| Backend, training environment | **358 passed**, 1 skipped |
| Frontend | **128 passed** |
| `ruff check` / `format --check` | clean, 119 files |
| `tsc -b`, `oxlint`, `vite build` | clean; no `modulepreload` |
| ADR references | 34 defined, all referenced, all resolve, contiguous |
| Secrets / CORS / `.gitignore` | no hardcoded secrets; `.env` ignored with `.env.example` exception; CORS origin-restricted, credentials off |
| Accessibility, populated page | one `h1`, no heading-level jumps, `lang="en"`, zero unlabelled controls, zero images without `alt`, all three tables have headers, all three canvases `aria-hidden` behind `figcaption` + table view |
| Dataset digest | `tools/dataset_digest.py` reproduces the recorded SHA-256 |

### Known problems

- **BUSI has published defects this project has not excluded** — 155
  duplicates, 70 axilla frames, 19 questionable labels (ADR-0052). Now counted
  file by file (ADR-0053): 52 axilla frames in training, 7 in test, and 65.2%
  of the training set surviving the letter's exclusions. It does not make any
  figure here wrong; it makes every Module 1 figure a measurement over a
  dirtier dataset than this project previously said it was using.
- **The held-out split has residual leakage.** Three duplicate groups the 2023
  audit found, and this project's perceptual hashing missed, span train and
  test — 1.9% of the test set has a near-copy in training (ADR-0053). The
  effect is well inside the confidence interval on Dice, but it is real and
  was not known when those figures were reported.
- ~~**Which checkpoint to serve is now an open decision.**~~ **Resolved
  (ADR-0055):** the clean-subset pipeline is served as v2 — segmenter,
  condition-C calibration and classifier rebuilt together, because the
  classifier is trained on the segmenter's own predicted masks and a partial
  swap would have left it miscalibrated without raising an error. v1 remains on
  disk, and `QDT_SEGMENTER_NAME` / `QDT_CLASSIFIER_NAME` switch back without a
  code change.
- ~~**The served model has never been externally validated.**~~ **Done, and it
  changed the answer (ADR-0056).** v2 transfers *worse* than the model it
  replaced: external Dice 0.5145 against 0.5777, paired over the same 1,875
  BUS-BRA images, p < 1e-6. At matched training-set size, removing the
  published defects costs −0.1020 externally against +0.0329 on held-out BUSI.
- ~~**Which checkpoint to serve is reopened.**~~ **Resolved (ADR-0057):**
  reverted to v1, the better of the two externally. v2 remains on disk and
  either can be selected by environment variable.
- **The control arm is probably the best model and is not served.** On external
  transfer the ranking is control (0.6165) > v1 (0.5777) > v2 (0.5145), and the
  control misses the lesion outright least often (4.69% against v1's 11.31%).
  It is leakage-free and honestly measured. It is not served because it needs a
  classifier built against its own masks, and because the comparison putting it
  above v1 is confounded by size, split and seed at once — serving on a
  confounded comparison is ADR-0055's mistake with the sign flipped.
- **The open question is which exclusions hurt, not whether cleaning helps.**
  Duplicates are a genuine leakage fix and should be harmless; axilla and
  atypical frames are the suspected cause of the transfer loss. Separating them
  is specified in ADR-0056 and not run.
- **Cleaning the data did not fix the abstain failure.** v2 still invents a
  mask on 6 of 14 healthy scans. Overlap improved and false-positive *area*
  fell five-fold, but the rate did not — evidence that the missing "no lesion"
  path is architectural, not a data-quality artefact.
- ~~**The BUSI licence is unverified at the publisher.**~~ **Resolved:** CC BY
  4.0, verified at the publisher; redistribution permitted with attribution.
- ~~**Playwright is still not installed.**~~ **Resolved.** Installed in
  Milestone 8; 9 end-to-end tests run with `npm run test:e2e` — the diagnostics
  journey and the eavesdropper journey. It cost 1,016 MB on `C:` and found a
  real defect on its first run (ADR-0035).
- **The documentation tests cannot check that a sentence is true**, only that a
  document has not been left behind. A confidently wrong claim written today
  would pass.
- Everything carried from earlier milestones remains: no "no lesion" path
  through Module 1, no finite-key analysis in Module 2, no per-rule support or
  fidelity in the dendritic checkpoint (ADR-0026), and the blueprint's pipeline
  deliberately not delivered (ADR-0032).

### Module 3 — molecular structures (ADR-0061, 2026-12-24)

Compounds are drawn as ball-and-stick from recorded conformers, with atom
selection, composition, and computed descriptors.

- **Open:** no side-by-side comparison of two structures, which Part 4 of the
  UI directive asks for.
- **Covered:** conformers are regenerated by rerunning `m6_conformers.py`. If a
  rescreen ever ranked a compound outside the recorded 56 its structure button
  would 404, so `test_every_ranked_compound_can_be_drawn` walks every arm's
  whole ranking and asserts each one is drawable. A stale conformer file fails
  the suite rather than surfacing as a dead control.

---

## 3D twin and advanced visual experience — complete (2026-12-24)

Milestones A–I of the execution directive, Parts 3–7. Full report with every
measurement: [`3D_VISUAL_REPORT.md`](3D_VISUAL_REPORT.md).

### Where this leaves the platform

All four modules now have an interface that shows what the recording actually
contains rather than a summary of it. The twin is a workspace with the source
frame beside it; molecular candidates can be inspected as structures; the
federated run replays its 15 rounds instead of showing one number.

### What the milestones found, as opposed to built

Three defects, none of which a build or a type-check would have caught:

1. **The mesher silently filled enclosed holes.** Real data in the mask,
   removed by the picture. Measured prevalence 2.5–8.1% of BUSI masks and 7.7%
   of the served model's predictions; magnitude negligible (≤0.2% of
   cross-section). Disclosed rather than quietly fixed.
2. **A failing GPU blanked the whole application.** Not the viewport — the
   page. The Canvas had a `fallback` prop, which made it look handled; that
   prop does not catch a throw.
3. **The top rail scrolled the page sideways on a phone**, by 58px.

### Honest status of the claims

Unchanged by this work, and worth restating because 3D makes claims feel more
real than they are:

* The reconstruction is an extruded 2D mask. It is not volumetric imaging.
* No stiffness, stress or strain is computed or displayed (ADR-0029 retained).
* Molecular geometry is a computed conformer, not a measured structure, and
  ranking establishes nothing about efficacy.
* The BB84 is a statistical simulation. There is no quantum channel, which is
  why none is drawn.

### Open

Listed in full in §6 of the report, where every closed item says what closed
it. **All eight are now closed**, and with Part 3B the 3D directive has no
unbuilt item left.

What remains open in the 3D viewer is smaller than a gap and recorded where it
belongs: labels do not avoid one another when two regions project close
together (ADR-0074), and OrbitControls is still pointer-only for rotation,
though every region can now be selected from the keyboard through its label.

Closed since the report: the segmentation animation (ADR-0065, E15), CPU
inference latency (E16, ADR-0066), end-to-end request latency (E18), the
frame budget on the real adapter (E17), the molecular triangle budget
(ADR-0070), the skip link past the ranked-candidates table, the `no_mask`
state's unrendered source frame, side-by-side molecular comparison
(ADR-0073), and in-scene annotations with lighting controls (ADR-0074).

Added after the report: an overview page at `/`, with the Command Centre moved
to `/command` and loaded lazily (ADR-0075). It explains the project on a paper
surface of its own and quotes the claim register — failures included — with a
test that fails the build if the page and the register disagree. The instrument
itself is unchanged.

Open in the overview page, recorded rather than left to be found: it has no
dark mode, it is not tested below 375 px, and its three screenshots are
committed PNGs that `frontend/scripts/capture-shots.mjs` regenerates from the
running application rather than being built from it.

The instrument then moved onto the same paper (ADR-0076), so the two halves of
the project read as one. The imagery did not move: the scan, the mask, the
geometry and the molecules sit in a dark well under both themes, because dark
is the viewing condition those need and the chrome changing did not change
that. Five colour tokens that cleared AA on white failed on warm paper and were
each corrected; axe reports zero WCAG 2.1 AA violations across the command
centre in both themes.

Not claimed: no clinical reading has been validated on either surface. The
claim is that the imagery keeps the viewing condition it had.
