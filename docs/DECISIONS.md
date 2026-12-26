# Architecture Decision Record

Each entry states the problem, the options considered, the decision, and the
rationale. Decisions are appended, never rewritten; a superseded decision is
marked and linked to its replacement.

---

## ADR-0001 — Hardware baseline is materially weaker than the blueprint assumed

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** `docs/Q-DendriTwin_Blueprint.pdf` and `CLAUDE.md` both plan around an
Intel Core i5-1235U with 8 GB RAM and Intel UHD graphics. Direct measurement of
the development machine found an Intel Core i5-4440 (2013, 4 cores) with
**3.69 GB** usable RAM and Intel HD Graphics 4600 on a 2016-era driver.

**Options.**
1. Proceed as written and discover the shortfall during Milestone 3–6.
2. Re-baseline every performance target against measured hardware now.
3. Ask the owner to upgrade hardware.

**Decision.** Option 2. All performance claims are re-derived from measured
hardware, and the affected targets in the blueprint are marked as **superseded**
rather than silently dropped.

**Consequences.**
- The blueprint's "< 30 ms CPU inference" target is not credible on Haswell. The
  target becomes "measure and report", with a provisional expectation of
  80–250 ms for a compact U-Net at 256x256. The efficiency claim must be stated
  as a *relative* improvement over a parameter-matched baseline on the same
  machine, which remains defensible.
- The blueprint's "total RAM below 5 GB during federated rounds" is impossible;
  the machine has 3.69 GB. Federated clients run strictly sequentially.
- Three.js performance on HD Graphics 4600 is a real risk and is verified early
  (Milestone 1) rather than at Milestone 6. Mesh budget provisionally drops from
  15,000 to ~8,000 triangles, antialiasing off, device pixel ratio capped at 1.
- Zero local training. Colab/Kaggle only.

---

## ADR-0002 — Use `venv` with Python 3.11, not Miniconda

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The blueprint recommends installing Miniconda natively on Windows.
Miniconda is not installed. The machine's default Python is 3.14.3, which has no
Windows wheels for PyTorch, ONNX Runtime, RDKit or PennyLane.

**Options.**
1. Install Miniconda as the blueprint says.
2. Use the already-installed Python 3.11.9 with standard-library `venv`.
3. Use `uv`.

**Decision.** Option 2.

**Rationale.** Miniconda would consume 0.5–3 GB on a `C:` drive with 14.8 GB free,
and its historical justification — RDKit being conda-only — no longer holds,
since RDKit has shipped pip wheels since 2022. `venv` adds no resident overhead
on a 3.69 GB machine. `uv` was rejected only to avoid introducing a tool the
project owner has not used; it remains a reasonable future swap.

**Consequences.** All Python invocations use `py -3.11` or a direct path to a
venv interpreter. Documented in `docs/DEVELOPMENT_SETUP.md`.

---

## ADR-0003 — Code on `C:`, environments and data on `D:`

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** `C:` has 14.8 GB free. Three scientific environments plus the BUSI
dataset plus model artefacts plus experiment outputs would plausibly exceed that
and leave Windows without headroom.

**Decision.** The Git repository stays at
`C:\Users\Admin\Downloads\Q-DendriTwin` and contains **code and documentation
only**. Environments, datasets, run outputs and model artefacts live under
`D:\qdt\` (139 GB free) and are excluded by `.gitignore`.

**Consequences.** Paths to data are configuration, not hard-coded. A
`QDT_DATA_ROOT` environment variable defaults to `D:\qdt` so another machine can
relocate it without code changes.

---

## ADR-0004 — Provenance is a type, not a convention

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** `CLAUDE.md` §4 and the owner's execution prompt §5 both require every
result to be labelled MEASURED / DERIVED / SIMULATED / SYNTHETIC / ILLUSTRATIVE.
Conventions of this kind decay under deadline pressure.

**Decision.** Provenance is a required field on every quantitative value crossing
the API boundary, enforced by a Pydantic base model and by a contract test that
fails if any numeric response field lacks it. The frontend refuses to render a
value without a provenance badge.

**Consequences.** Scientific honesty becomes a test failure rather than a matter
of discipline. Slightly more verbose schemas, which is an acceptable cost.

---

## ADR-0005 — Flower first, behind a strategy abstraction

**Date:** 2026-12-22
**Status:** Superseded by [ADR-0019](#adr-0019--flower-is-not-installable-in-this-stack-fedavg-implemented-directly)

**Problem.** `CLAUDE.md` names Flower for federated learning. Flower's simulation
engine depends on Ray, which is fragile on Windows and reserves memory this
machine does not have.

**Decision.** Federated aggregation sits behind a `StrategyProtocol`. Flower is
attempted first and its memory footprint measured. If it breaches the available
RAM, a direct FedAvg implementation (weighted state-dict averaging, roughly 50
lines) is substituted behind the same interface.

**Rationale.** Honours the stated stack, keeps a measured escape hatch, and does
not change the scientific content either way.

---

## ADR-0006 — PNS detection uses decoy-state statistics, not QBER

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The blueprint claims a photon-number-splitting attack is detected by
QBER rising above 11%. This is incorrect physics: a PNS attacker forwards
untouched photons and introduces **no** additional error. The blueprint's own
abort rule would therefore never fire on the attack it claims to detect.

**Decision.** Two independent detectors:

- **QBER monitor** detects intercept-resend (which does raise QBER, toward 25%
  for a full random-basis attack).
- **Decoy-state yield and gain consistency check** on the estimated single-photon
  yield `Y1` and phase error `e1` detects PNS.

The abort criterion is **estimated secure key rate R <= 0**, not a fixed 11%
QBER threshold. 11% is the Shor-Preskill bound for single-photon BB84 under
one-way post-processing and is not the correct abort condition for decoy-state
weak-coherent-pulse BB84, where the rate reaches zero at a lower QBER once
`f(E) ~ 1.16`, detector efficiency and dark counts are included.

**Consequences.** Module 2 reports IR detection and PNS detection separately.
Results are asymptotic; the absence of finite-key analysis is stated as a
limitation rather than hidden.

---

## ADR-0007 — Dendritic computation applies to features, not pixels

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The blueprint proposes a "Dendri-UNet" applying the dendritic neuron
model at pixel level. The dendritic branch layer multiplies sigmoid outputs along
a branch, `Z_j = prod_i Y_ij`. At convolutional fan-in this underflows: 100 inputs
at ~0.9 each gives ~2.6e-5, and 500 inputs gives ~1e-23. In fp32 the gradient
vanishes identically. This is a numerical impossibility, not a tuning problem.

**Decision.** Two stages:

- **Stage A — segmentation:** a compact conventional U-Net (depthwise-separable,
  target 0.3–1 M parameters) produces the lesion mask.
- **Stage B — classification and rules:** the dendritic model operates on 12–20
  radiomic features extracted from the mask, in log space
  (`log Z_j = sum_i log Y_ij`, with `Y` clamped), with branch fan-in capped.

**Rationale.** The blueprint's own worked example rule is
`IF echo-heterogeneity > t1 AND boundary-irregularity > t2 THEN high malignancy
risk` — a rule over radiomic features, not pixels. The blueprint already assumes
this design in its example and contradicts it in its architecture. Stage B is
where Boolean rule extraction is meaningful and where a clinician-auditable
claim survives scrutiny.

**Consequences.** The "dendritic" contribution is interpretability at matched
accuracy, benchmarked against a parameter-matched baseline, not a segmentation
accuracy claim.

---

## ADR-0008 — Baselines must be parameter-matched

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The blueprint benchmarks against ResNet-18 (~11 M parameters) and
targets ">= 70% fewer parameters". Any small U-Net achieves that with no
dendritic computation at all, making the claim unfalsifiable.

**Decision.** Every efficiency or accuracy claim is measured against a
**parameter-matched** conventional baseline trained with the same recipe, on the
same splits, on the same machine. ResNet-18 may appear as a reference point but
never as the basis of a contribution claim.

---

## ADR-0009 — Module 3 is a benchmark, not an advantage claim

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** At 6–8 qubits a quantum kernel circuit is exactly classically
simulable in microseconds, so quantum advantage is impossible by construction.
`ZZFeatureMap` kernels are additionally known to concentrate as width and depth
grow, collapsing toward a constant kernel.

**Decision.** Module 3 is framed as a controlled benchmark: *does a small quantum
kernel match a classical RBF kernel on small-data splits?* Both arms use
identical folds and a parameter-matched comparison. The kernel matrix spectrum
and off-diagonal spread are reported as concentration diagnostics. A tie or a
loss is an acceptable and publishable result.

**Open item.** The prediction target and endpoint are not yet chosen. See
`docs/EXPERIMENTS.md`. The ultrasound-to-molecular-target link is recorded as a
declared lookup assumption, never as an inference, because B-mode ultrasound
carries no molecular information.

---

## ADR-0010 — Pseudo-volume, not reconstruction

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The blueprint applies marching cubes to produce a 3D lesion mesh.
BUSI contains 2D single-slice B-mode images. There is no volume to run marching
cubes on, and no stiffness channel: stiffness requires elastography, a different
acquisition mode.

**Decision.** The 3D geometry is an explicitly labelled **pseudo-volume** derived
by extrusion or revolution of the 2D mask, carrying provenance `ILLUSTRATIVE`.
Stiffness overlays are `SYNTHETIC`, generated from literature per-class values,
and are never described as measured.

**Consequences.** The digital twin remains a legitimate visualisation and
integration achievement. It is not, and is never presented as, volumetric anatomy
or validated biomechanics.

---

## ADR-0011 — A missing real adapter raises; it never falls back to a fake

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The application ships fixture-backed adapters so the pipeline, the
tests and the interface can run before any model exists. The obvious convenience
is to fall back to them when a real model is absent — and that convenience is
exactly how a demonstration becomes dishonest. A caller that receives a fixture
result labelled as a model result has no way to detect the substitution, and
neither does a screenshot of the interface.

**Decision.** `QDT_ADAPTERS=real` with any module unimplemented raises
`AdapterUnavailableError` (HTTP 503) naming the missing modules. There is no
fallback path. `app.adapters.registry.REAL_AVAILABLE` is the single record of
which modules have real implementations, is updated as each milestone lands, and
is served through `/api/meta` so the interface states the truth from one source.

**Consequences.** Running with `real` before Milestone 6 fails loudly, which is
the intent. Two tests enforce it: `test_real_adapters_refuse_rather_than_fall_back`
and `test_no_module_claims_a_real_implementation_yet`. Every value a fake
produces is marked `synthetic=True`, which carries through to a SYNTHETIC
provenance label and a visible badge.

---

## ADR-0012 — Provenance is enforced by a contract test, not by convention

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** ADR-0004 requires every quantitative value to carry a provenance
label. A rule that is only written down decays: the tenth endpoint written under
deadline returns a bare float, nobody notices, and the guarantee is gone.

**Decision.** Two tests make the rule structural. `test_no_bare_numeric_fields`
recursively walks every model in `app.main.RESPONSE_MODELS` — through unions,
optionals, lists and nested models — and fails on any `int` or `float` not
wrapped in a `Quantity`. `test_registry_covers_all_response_models` inspects the
application's routes and fails if a response model is missing from that tuple,
so the first test cannot silently stop covering new endpoints.

Fields that are legitimately bare — identifiers, ordinal ranks, collection sizes
— live in `BARE_NUMERIC_ALLOWLIST` in `app/schemas/common.py`. Each entry is a
deliberate, reviewable decision with a comment giving the reason.

**Consequences.** Adding an endpoint that returns an unlabelled number fails the
build. The test earned its place on its first run by catching
`MetaResponse.modules.milestone`, which was resolved by an allowlist entry
rather than by a meaningless `Quantity` wrapper.

---

## ADR-0013 — The soma operates on log V, not V

**Date:** 2026-12-22
**Status:** Accepted
**Supersedes part of:** the blueprint's soma formulation

**Problem.** With the blueprint's soma, `O = sigmoid(k_s(V - theta))`, the
gradient of the loss with respect to a weight in branch j carries a factor of
`dV/dlogZ_j = Z_j`. Since `Z_j` is a product of sigmoids it decays
geometrically with fan-in, so the branch stops learning well before `Z_j`
becomes unrepresentable.

**Decision.** The soma may operate on `log V`:
`O = sigmoid(k_s(log V - log theta))`. Because log is monotone the decision
boundary is unchanged — this alters trainability, not expressiveness. The
gradient factor becomes `dlogV/dlogZ_j`, a softmax weight that stays O(1)
however small `Z_j` gets. The log form is the default.

**Evidence** (`experiments/m3_underflow.py` and a validation sweep, both
2026-12-22). At this project's operating point of 18 features, **every**
linear-soma configuration tried sat exactly at the base rate with AUC between
0.47 and 0.50 — chance. The log soma reached 0.633 accuracy / 0.675 AUC. On the
dimension sweep the linear soma stopped learning at fan-in 20 and its largest
weight gradient fell to exactly the L1 term; the log soma still trained at
fan-in 500, where the branch product underflows to 0.0 in float64.

**Consequences.** The linear form is kept and tested so the comparison can be
re-run rather than taken on trust. At 6 and 12 features it is slightly better
and much less hyperparameter-sensitive, so the log form's advantage is specific
to the fan-in regime this project uses. `test_linear_soma_gradient_vanishes_where_log_soma_does_not`
asserts the mechanism directly.

---

## ADR-0014 — Report the dendritic model's underperformance rather than tuning around it

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** On the project's own 18-feature benchmark the dendritic model is
the weakest of four models tested — beaten by logistic regression with 15×
fewer parameters, by a parameter-matched MLP, and matched by a depth-3 decision
tree that is its direct competitor on interpretability. This is on a task whose
label is a two-term DNF, which is the dendritic model's native function class,
so the benchmark is biased in its favour.

**Decision.** Report it. The project will not claim the dendritic model is more
accurate than a conventional baseline, and `docs/EXPERIMENTS.md` states the
comparison in full, including that the benchmark favours the model.

What the module does legitimately deliver: a working implementation of an
unusual architecture, Boolean rules extracted from the trained network at
**0.977 ± 0.019** fidelity on held-out data, a measured 0.085 ms forward pass,
and a reproducible benchmark that discriminates between models.

**Alternatives rejected.**

- *Tune until it wins.* Tuning on the test set is how a research claim becomes
  fiction. The validation sweep that was run moved accuracy by less than its own
  standard deviation.
- *Report only rule fidelity and omit the accuracy comparison.* The omission
  would be the misleading part; a reader's first question is what it costs.
- *Drop the baselines.* They are the only reason the number means anything.

**Consequences.** The honest open question is whether this holds on real data,
where the decision function is unknown. That requires BUSI, which is blocked on
an approval. Until then the module is "implemented and evaluated on synthetic
data", which is exactly where the five-label taxonomy puts it.

---

## ADR-0015 — Benchmark difficulty is a tested property

**Date:** 2026-12-22
**Status:** Accepted

**Problem.** The first phantom generator drew each class's parameters from
disjoint ranges. The resulting task was trivially separable: logistic regression
reached 1.000 accuracy and a depth-3 tree reached 0.994 from the single
condition `echo_mean <= 0.481`. Every model scored at ceiling, so the benchmark
could not discriminate between them, and a whole evaluation run was worthless.

A saturated benchmark is worse than no benchmark, because it produces
impressive numbers that mean nothing.

**Decision.** The generator builds its label from four independent binary
traits expressed through deliberately **overlapping** parameter ranges, and
benchmark difficulty is asserted in the test suite rather than assumed:
`test_no_single_feature_separates_the_classes` extracts all 18 features from 200
phantoms, sweeps 25 thresholds per feature, and fails if the best single-feature
accuracy exceeds 0.85. Currently the best reaches 0.695 against a base rate of
0.605.

**Consequences.** Any future change to the generator that makes the task easy
fails the build. The same check will be needed for real data, where the question
becomes whether a feature leaks the label through an acquisition artefact.

---

## ADR-0016 — BUSI is deduplicated by perceptual hash before any split

**Status:** Accepted (Milestone 3) · **Date:** 2026-12-22

### Context

BUSI is widely reported to contain duplicated and near-duplicated images. We
measured it: of 780 images, **174 (22.3%) are redundant**, and a naive random
60/20/20 split would place copies of **47 of 156 test images (30.1%)** into the
training set.

### Decision

Group near-duplicates with a 64-bit DCT perceptual hash at Hamming threshold 6,
assign **whole groups** to splits, and verify after every split that no group
straddles a boundary. `verify_no_group_leaks` raises rather than warns.

The threshold is deliberately conservative. A false merge costs a little
training data; a missed duplicate silently inflates every downstream figure.

### Consequences

- Our BUSI numbers are not comparable with published BUSI numbers that do not
  state a deduplication procedure. Most do not. We say so rather than claiming
  a favourable comparison.
- The mirror's own `splits/` CSVs are unused — a split with no stated
  deduplication cannot be assumed leak-free.
- 8 groups contain images labelled with two different classes. That is a defect
  in the reference standard and caps achievable accuracy.

### Alternatives rejected

- **Trusting the published splits.** Would have made the leak invisible.
- **Exact-hash deduplication only.** Finds 38 pairs; misses the 171
  near-duplicate pairs, which are the majority of the problem.

---

## ADR-0017 — Mask-derived features are reported separately from image-derived ones

**Status:** Accepted (Milestone 3) · **Date:** 2026-12-22

### Context

The first BUSI classification run produced logistic regression at 0.961
accuracy and 0.974 AUC, with the single feature `extent` reaching 0.940 AUC.
That is implausibly strong for malignancy classification, and the cause is
structural: six of the eighteen features (the `shape` group) are computed
**entirely from the lesion mask**. Evaluated with radiologist masks, they encode
an expert's assessment of the lesion made with the diagnosis known.

"Classify malignancy from a radiologist's contour" is a much easier task than
"classify malignancy from an ultrasound image", and only the second is what this
platform claims to do.

### Decision

Every BUSI classification result is reported under a named mask condition:

| Condition | Masks | Features | Status |
|---|---|---|---|
| A | Radiologist | all 18 | **Not reportable** as platform performance |
| B | Radiologist | 12, shape group removed | Leak reduced, not eliminated |
| C | U-Net predicted | all 18 | **The deployable figure** |

Condition C is the only one that may be presented as what the platform does.
A and B exist to quantify the leak: A minus C *is* the leak.

Condition B still leaks, and this is stated rather than glossed: the
radiologist's mask determines *where* intensity and margin features are
measured, even when its shape is not used directly.

### Consequences

- The headline accuracy drops substantially, which is correct.
- Every classification experiment costs three runs instead of one.
- Published BUSI figures that do not state their mask condition cannot be
  compared with ours, in either direction.

### Alternatives rejected

- **Reporting condition A as the result.** It is the best-looking number and it
  is not a measurement of the stated task.
- **Dropping the shape features entirely.** They are legitimate inputs once the
  mask is predicted rather than drawn; removing them would weaken condition C
  for no reason.

---

## ADR-0018 — Rule extraction defaults to uncapped, and the "explainable rules" claim is withdrawn

**Status:** Accepted (Milestone 3) · **Date:** 2026-12-22

### Context

The blueprint's Module 1 promises "explainable Boolean rules" from dendritic
pruning. On synthetic phantoms that held: 0.977 fidelity at 7.2 literals. On
real BUSI data with predicted masks it does not. Measured on the shipped
checkpoint over 129 held-out lesions:

| Literal cap | Total literals | Rule fidelity |
|---|---|---|
| 4 | 10 | **0.442** |
| 5 | 11 | 0.744 |
| 6 | 12 | 0.806 |
| None | 20 | **0.938** |

The test base rate is 0.674. At four literals per branch the rule set predicts
the model's own output **less often than a constant answer would**.

### Decision

1. The adapter's `max_literals` default changes from 4 to `None`. A long
   faithful rule can be audited; a short false one invites misplaced trust.
2. The claim "explainable Boolean rules" is **withdrawn** for real data. What
   the module provides is a *faithful symbolic transcription* of the network, at
   a length — a 14-literal conjunction for the dominant branch — that no
   clinician would call an explanation.
3. The fidelity figure is published next to every rule set, at the cap used.

### Consequences

- Module 1's interpretability claim is now: faithful, auditable, and **not
  concise**. That is a weaker claim than the blueprint's and it is the one the
  measurements support.
- The depth-3 decision tree remains the honest interpretability baseline. It
  scores 0.791 in condition C against the dendritic model's 0.792 — statistically
  identical — with 19 parameters against 289 and genuinely readable rules.
- Any future claim of concise explanation requires a different mechanism, not a
  tighter cap.

### Alternatives rejected

- **Keeping the cap at 4 and reporting the short rules.** They would be the
  headline artefact of the module and they do not describe it. This is the
  single most misleading thing available in Milestone 3.
- **Reporting phantom fidelity (0.977) as the module's figure.** It is real, and
  it is a property of a generator we wrote, not of ultrasound.
## ADR-0019 — Flower is not installable in this stack; FedAvg implemented directly

**Date:** 2026-12-22
**Status:** Accepted
**Supersedes:** ADR-0005

### Problem

`CLAUDE.md` names Flower for federated learning, and ADR-0005 committed to
attempting it first behind `StrategyProtocol`, with a direct FedAvg
implementation as a measured fallback if Flower's memory footprint breached the
available RAM.

Memory turned out not to be the binding constraint. Dependency pins are.

### Evidence

From `flwr` 1.47.0's own metadata, against this project's installed versions:

| Flower requires | Installed here | Verdict |
|---|---|---|
| `cryptography<51.0.0,>=50.0.0` | 51.0.1 | conflict |
| `fastapi<0.139.0,>=0.138.0` | 0.168.4 | conflict |
| `protobuf<7.0.0,>=5.28.0` | 7.37.1 | conflict |
| `starlette<1.4.0,>=1.3.1` | 1.11.2 | conflict |

`pip install --dry-run flwr` confirms it would **downgrade `cryptography` to
50.0.2** — the library this very milestone's AES-256-GCM depends on — along with
FastAPI, protobuf and starlette, and would pull in `mcp`, `uv`, `typer`, `rich`,
`prompt_toolkit`, `pywin32` and `pycryptodome`. The `simulation` extra
additionally pins `ray==2.56.0`.

### Decision

Implement FedAvg directly behind the existing `StrategyProtocol`. Do not install
Flower.

### Rationale

Downgrading the cryptography library in order to install a federated-learning
transport would trade a working, audited AES-256-GCM implementation for a
dependency that contributes no scientific content. FedAvg is weighted parameter
averaging; the implementation in `modules/federated/fedavg.py` is about 60 lines
and is covered by 40 tests. Flower's value is its transport, deployment tooling
and client management — none of which this project exercises, since all three
"hospitals" are simulated in one process.

### Consequences

- `CLAUDE.md`'s stated stack is not fully honoured, and this ADR is the record of
  why. The platform does not claim to use Flower anywhere.
- `StrategyProtocol` is unchanged, so a Flower transport can be substituted later
  in an isolated environment without touching the science.
- The implementation is ours, so its correctness is ours to demonstrate. See
  `tests/test_federated.py` and `experiments/m4_federated.py`.

### Alternatives rejected

- **Installing Flower and accepting the downgrades.** Rejected: it breaks the
  module's own cryptography.
- **A second virtual environment for Flower.** Viable, and still open if Flower
  is ever actually needed. Rejected for now because it would add a third
  environment (~400 MB) to serve a component with no scientific content, on a
  machine where disk is a measured constraint (ADR-0001).
- **Pinning the whole project down to Flower's ranges.** Rejected: it would
  regress FastAPI by 30 minor versions to accommodate a component that is not on
  the critical path.

---

## ADR-0020 — Federated aggregation is served from a recorded run, labelled as such

**Date:** 2026-12-22
**Status:** Accepted

### Problem

`StrategyProtocol.aggregate(round_id, eve)` has the shape of a request handler,
but one federated round retrains every client from scratch. The measured run in
`experiments/m4_federated.py` takes minutes. It cannot execute inside an HTTP
request.

Two tempting answers are both wrong:

1. Recompute a smaller version live, and let the API return numbers that do not
   match the published experiment.
2. Return the recorded figures and say nothing, presenting a recorded run as a
   live one.

### Decision

`AggregationResult` carries a required `source` field. The real adapter returns
`recorded:m4_federated.json` and reads the published run; the fake adapter
returns `synthetic:fake-adapter`. The field has no default, so a new call site
cannot omit it.

### Rationale

The distinction between a live computation and a recorded one is exactly the kind
of thing this project's provenance taxonomy exists to make unmissable, and a
required field is the only version of it that cannot be forgotten. Putting the
note in a free-text field, or in the documentation only, would leave the API
response itself ambiguous.

### Consequences

- The `strategy` module is listed as implemented and appears in
  `ARTEFACT_FREE_MODULES` with the reason, since its recording lives in the
  repository rather than the model directory.
- `/ready` does not check for the recording. A missing recording surfaces as a
  503 from the adapter with instructions to run the experiment, which is the
  behaviour ADR-0011 requires of every unavailable component.
- The frontend must render `source` wherever it shows aggregation figures.

---

## ADR-0021 — Validate and rename at the HTTP boundary, not at call sites

**Status:** Accepted (Milestone 4, frontend wiring)

**Context.** The backend speaks snake_case and emits every number as a
`Quantity`. The frontend speaks camelCase and refuses to render a number without
a provenance label. Something has to bridge the two. The obvious options were to
add a camelCase alias generator to `QDTModel`, or to destructure per call site.

**Decision.** Neither. A Zod schema per response type, applied in `lib/api.ts`,
which validates and renames in one step.

An alias generator would have changed the shape of every response in the
application, breaking the backend's own tests and the frontend parity test, to
solve a problem that exists in exactly one layer. Per-call-site renaming fails
quietly: `ci_low` becomes `undefined`, the confidence interval stops rendering,
and nothing anywhere reports an error.

Validating here also puts the provenance guarantee at the edge. `QuantityValue`
already throws on an unlabelled number, but it throws mid-render, naming a
component rather than a field. The boundary check names the field and shows the
reader that the API and the build are out of step.

**Consequences.** The schemas are hand-maintained until the generated OpenAPI
client lands in Milestone 6, so they can drift. The mitigation is that their
tests run against **real captured API responses** rather than hand-written
objects, so drift fails the suite rather than the page.

## ADR-0022 — Show both abort criteria, always

**Status:** Accepted (Milestone 4, frontend wiring)

**Context.** The blueprint specifies a QBER gauge with an 11% threshold band.
Milestone 4 measured that a photon-number-splitting attacker introduces no
errors at all: over 1,400 simulated sessions a QBER>11% rule caught **0%** of
them, while the decoy-state criterion caught **100%** (`docs/EXPERIMENTS.md`
M4.2). Building the specified gauge would render a successful attack as a
healthy link.

**Decision.** Every session reports both detectors side by side with which one
fired, plus an explicit `missed_by_qber_rule` flag, and the panel's status pill
reads "Aborted · QBER blind" when they disagree. The disagreement is the
headline, not a footnote.

This is a deliberate departure from the blueprint's UI specification, made
because the blueprint's underlying claim is wrong and was measured to be wrong.
It is recorded here rather than silently implemented, per ADR-0006.

**Consequences.** The panel is denser than a single gauge and needs more
vertical space than its grid cell gives it, so it scrolls internally. That is
the right trade: the one thing this module demonstrates is that QBER monitoring
alone is insufficient, and a UI that hid it would undercut the entire module.

## ADR-0023 — BACE-1, not Kampo phytochemicals

**Status:** Accepted (Milestone 5)

**Context.** The blueprint specifies screening "natural phytochemical compounds"
— Kampo medicines from PubChem/ChEMBL — against "detected pathology
biomarkers". Two problems made that unbuildable as written.

First, there is no public, curated, labelled bioactivity dataset of Kampo
phytochemicals against a single target at the scale a kernel benchmark needs.
Compound *libraries* exist; measured activity labels against one protein do not.
Without labels there is no ROC-AUC, no benchmark, and nothing to compare.

Second, the link the blueprint draws from Module 1 does not exist. A breast
ultrasound lesion mask carries no molecular information, so no inference from a
B-mode image can nominate a drug target. `SCIENTIFIC_LIMITATIONS.md` already
records that any such mapping in this project is a hard-coded lookup.

**Decision.** Use MoleculeNet's **BACE-1** dataset: 1,513 compounds with
measured IC50 values against β-secretase 1, a real target with a real assay. The
science is then honest even though the compounds are not natural products and
the target is unrelated to breast pathology.

**Consequences.** The "natural compound screening for detected pathology" story
is **not implemented and not claimed**. Module 3 demonstrates a quantum-versus-
classical kernel benchmark on a real bioactivity task, which is what the
blueprint's Phase 3 actually measures. The dashboard says which target the
numbers belong to, and `/api/screening/ranking` **refuses** a request for any
other target rather than answering it with BACE-1 numbers.

## ADR-0024 — Report the classical full-fingerprint baseline, which the blueprint omits

**Status:** Accepted (Milestone 5)

**Context.** The blueprint's benchmark is quantum kernel against RBF-SVM, both
on PCA-compressed features. Both arms are therefore handicapped by the same
lossy projection to six dimensions, which measurement shows retains only
**35.6%** of fingerprint variance. A comparison between two handicapped arms can
report a respectable-looking score while a trivial classical baseline does
better — and the reader has no way to know.

**Decision.** Run four arms, not two. `tanimoto` and `linear` use all 2,048 bits
with no compression, and the API serves all four from `/screening/benchmark`.

**Consequences.** The headline is less flattering and more useful: the quantum
kernel reaches 0.790 at full data where Tanimoto on raw fingerprints reaches
0.880, so the compression the qubit budget forces costs more than the kernel
choice does. This is the result, not a footnote to it.

## ADR-0025 — Compute the fidelity kernel as a matrix product

**Status:** Accepted (Milestone 5)

**Context.** The fidelity kernel K(x,y) = |⟨φ(y)|φ(x)⟩|² is defined pairwise,
and the textbook evaluation runs one circuit per pair: ~1.1 million circuits for
1,500 compounds, several hours on this machine.

**Decision.** Evaluate one circuit per *molecule*, stack the statevectors, and
take |ΨΨ†|². O(n) circuit evaluations instead of O(n²); 13 s instead of hours.
`verify_against_circuits` checks the result against the pairwise construction on
random pairs and agrees to **9.0e-17**.

**Consequences.** This is not only an optimisation; it is the clearest statement
of the method's limits, and the module's docstring says so. The shortcut works
because a 6-qubit state is 64 complex numbers. A real device could not provide
it — not because the computation is hard, but because hardware does not expose
amplitudes. Nothing in Module 3 is classically intractable, and nothing in it
should be read as evidence of quantum capability.

## ADR-0026 — A `Quantity` may have no value, and says why

**Status:** accepted · Milestone 5 (diagnostics wiring)

### Context

Wiring Module 1's endpoints surfaced two figures that were being reported as
measurements but were not:

* **Per-rule support** came back as exactly `0.0` for every rule. The dendritic
  adapter calls `extract_rules` with an empty evaluation array, because no
  evaluation set was saved alongside the checkpoint. The adapter's own comment
  already said this means "not measured here, not never fires" — but the API
  emitted `0.0` with the note *"share of training cases the rule covers"*,
  which states the opposite of the truth.
* **Per-rule fidelity** came back as `NaN`, because the checkpoint metadata has
  no `rule_fidelity` key. `QDTModel` sets `ser_json_inf_nan="null"`, so this
  already reached clients as `null` despite `value: float` — the declared type
  was untrue at the wire boundary, and the frontend's `z.number()` rejected the
  real response.

ADR-0004 makes provenance a type so that no number reaches a reader without a
label. It had no way to express the state *"there is no number"*, so unmeasured
values were being smuggled through as zeros and NaNs.

### Decision

`Quantity.value` is `float | None`. A quantity with no value **must** carry a
note saying why — enforced by a model validator on the backend and a `refine`
on the frontend schema, so `null` can never be mistaken for a bug.

`Quantity.unmeasured(why=...)` is the constructor. `QuantityValue`, the single
renderer, prints `not measured` with the explanation as its tooltip and
screen-reader text; `asPercent` returns the same string rather than `NaN%`.

The `quantitySchema` duplicated across three features moved to
`src/types/quantity.ts`, since this change had to be made in three places.

### Consequences

* "Not measured" and "measured as zero" are now different things on screen.
  Two of Module 1's rule figures read `not measured`, which is what they are.
* Every call site that assumed a number had to be revisited; TypeScript found
  all of them. Where a figure is structural rather than optional (a benchmark
  AUC, a QBER curve point), `requireValue` throws instead of substituting.
* The declared backend type now matches what the wire has always carried.

### Alternatives rejected

* **Allowlist `support` and `fidelity` as bare floats.** Keeps the fabricated
  `0.0` on screen. The problem was never the type, it was the number.
* **Omit the fields when unmeasured.** A missing field is indistinguishable
  from a client that forgot to read it, and says nothing about why.
* **Fix the checkpoint to carry per-rule metrics.** Worth doing, and recorded
  as remaining work — but the API must be honest about artefacts as they are,
  not only about ones that have been improved.

## ADR-0027 — The route owns the mask path; the adapter does not

**Status:** accepted · Milestone 5 (diagnostics wiring)

### Context

`GET /diagnostics/mask/{run_id}` first resolved `runs/<run_id>/mask.png`. The
`UNetSegmenter` writes `<image-stem>_mask.png`; only `FakeSegmenter` writes
`mask.png`. The endpoint therefore worked under fakes and 404'd under the real
adapter — the configuration the project actually ships.

`FakeSegmenter` also returned a `mask_path` without creating the file, so fake
mode advertised a URL that could never resolve.

### Decision

The route moves the produced mask to one canonical name per run (`MASK_NAME`)
and serves that, so the URL contract holds for any adapter. `mask_url` is
`null` unless the file exists on disk. `FakeSegmenter` now writes a real
ellipse mask, still labelled `synthetic`, so fake mode works end to end.

### Consequences

* Adapters choose their own filenames; the HTTP contract does not depend on it.
* Fake mode renders a mask overlay, which is the mode that exists so the UI can
  run without model artefacts.

## ADR-0028 — Vertex buffers are served outside the provenance contract

**Status:** accepted · Milestone 6 (3D bio-digital twin)

### Context

ADR-0004 requires every number crossing the API boundary to be wrapped in a
`Quantity` carrying a provenance label, enforced by a contract test that walks
each registered response model. A mesh is tens of thousands of floats. Wrapping
each one is absurd; shipping them as bare floats inside a registered response
model fails the build, correctly.

### Decision

Twin geometry is served by two endpoints. `GET /twin/{run_id}` returns an
`Envelope[TwinData]` — counts, tolerance, extrusion depth, what was dropped —
and is registered in `RESPONSE_MODELS` like every other payload.
`GET /twin/{run_id}/mesh` returns the buffers as a plain JSON document with no
`response_model`, and so is outside the contract.

The split is justified by what the contract is *for*. It exists so that no
reader can mistake where a number came from. A reader never reads a vertex
coordinate; they read the object it draws, and the provenance of that object —
`illustrative`, with the extrusion depth labelled and its rule spelled out —
is declared in the envelope, which is where a reader will actually see it.

### Consequences

* The buffers are validated by shape instead: the client schema rejects an index
  that points past the end of the positions, a normal or curvature value missing
  for a vertex, and indices that do not come in threes. None of those is a type
  error, and WebGL raises on none of them — it draws nothing, or a spike to the
  origin, and reports only that an attribute is out of range.
* A future endpoint could use "it is just a buffer" to smuggle unlabelled
  figures past the contract. The rule to apply is the one above: if a reader
  would read the number, it is a quantity.

### Rejected alternatives

* **Allowlist the array fields.** `BARE_NUMERIC_ALLOWLIST` is for a field whose
  label is carried by a sibling, as `features` is. A geometry buffer is not that
  — it is not a measurement at all.
* **Inline the buffers in the envelope.** Every reconstruction would then
  download the full mesh, including the scans that have no geometry to show.

## ADR-0029 — No stiffness field is served, and the response says why

**Status:** accepted · Milestone 6 (3D bio-digital twin)

### Context

The blueprint specifies "simulated biomechanical overlays" for Module 4, and the
architecture sketched `GET /twin/{scan_id}/stiffness → StiffnessField
(SYNTHETIC)`.

B-mode ultrasound carries no elastography. There is no measurement in the input
from which tissue stiffness could be computed, estimated, or even bounded. Any
field produced would be a plausible-looking picture with nothing behind it,
drawn over a lesion outline, in a clinical-looking interface. Labelling it
`synthetic` would not fix that: a reader sees a stiffness map on a lesion long
before they read a badge, and CLAUDE.md §4 forbids fabricating results.

### Decision

No stiffness endpoint and no stiffness field. `TwinData.stiffness` is a
sentence saying that none is served and why, carried in the response rather than
left in a document nobody opens, and asserted by a test so it cannot quietly be
replaced with a number.

The surface is coloured by **boundary curvature** instead — the turning angle
per pixel of the traced outline. That is `derived`, not synthetic: it is
computed from the real segmentation mask, and margin irregularity is a genuine
feature of a lesion and one the dendritic rules are written over.

This is a deliberate, recorded deviation from the blueprint, not an omission.

### Consequences

* Module 4 does not deliver the blueprint's overlay. `PROJECT_STATUS.md` and
  `SCIENTIFIC_LIMITATIONS.md` say so plainly rather than counting it as done.
* If elastography data is ever available, a stiffness field becomes a real
  feature with a real provenance. Nothing here blocks that.
* Curvature varies across the *sides* of the slab only; the flat faces take the
  region's mean. A face has no boundary, so interpolating boundary values across
  one draws the ear clipper's fan — a picture of the triangulation presented as
  though it were structure in the tissue. That was visible on screen before it
  was fixed.

## ADR-0030 — Module 4 has no adapter, and the registry says which modules do not

**Status:** accepted · Milestone 7 (end-to-end integration)

### Context

Every scientific module is reached through an adapter protocol (ADR-0002,
ADR-0011). The reason is dependency isolation: the serve environment carries
neither torch nor rdkit nor pennylane, so a protocol plus a real implementation
loaded elsewhere is what lets the API start at all.

A `MesherProtocol` was declared with the others, before Module 4 existed. It
returned a `MeshResult` holding a `.glb` path, a triangle count and a bounding
box, and `FakeMesher` produced one with a random triangle count and a path to a
file it never wrote.

Milestone 6 implemented the mesher in pure NumPy and Pillow, inside the serve
environment, returning regions, per-vertex curvature, a simplification
tolerance and a build time — none of which `MeshResult` could carry. The router
called `app.mesh.build_twin` directly, and the adapter slot stayed empty.

The cost of leaving it was not cosmetic. `REAL_AVAILABLE["mesher"]` was still
`False`, so `/api/meta` reported the bio-digital twin as **planned, with a
synthetic stiffness overlay**, for the whole of Milestone 6 — while the module
was serving reconstructions and explicitly refusing to serve stiffness
(ADR-0029). A test in `test_config.py` asserted the same falsehood.

### Decision

Module 4 has no adapter, and the project says so in a place that is checked.

* `MesherProtocol`, `MeshResult` and `FakeMesher` are deleted. A protocol that
  isolates nothing is indirection, and one whose return type cannot carry the
  module's actual output forces the router to either discard figures or bypass
  it — which is what happened.
* `routers/meta.NON_ADAPTER_MODULES` records each implemented module that has
  no adapter, with the reason. `/api/meta` consults it alongside
  `REAL_AVAILABLE`.
* An unknown probe raises rather than reading as "planned". Silently reporting
  PLANNED is precisely how the twin came to be described as unimplemented while
  it was serving requests.
* A contract test asserts every module appears in exactly one of the two maps.

### Consequences

* The rule for a new module is now explicit: an adapter when it needs a
  dependency the serve environment does not have, and an entry in
  `NON_ADAPTER_MODULES` with a reason when it does not.
* `Unavailable` keeps its test even though every adapter-backed module is now
  implemented. Retiring it at the moment the last real adapter landed would
  withdraw the guarantee just before the next unimplemented module needs it.

## ADR-0031 — The pipeline is recorded, and the report is read back rather than recomputed

**Status:** accepted · Milestone 7 (end-to-end integration)

### Context

`scans`, `analyses` and `rules` were designed in Milestone 2, documented in
`ARCHITECTURE.md` section 6, unit-tested in `test_db.py` — and never written to
by the application. Every endpoint created a `runs` row and put its real output
on disk, so the database recorded that something had happened and nothing about
what. `scans.sha256` is unique and the model's docstring promised that
re-uploading the same bytes returns the existing scan; nothing implemented it.
`analyses.mesh_path` existed and was never set, so no row connected a
reconstruction to the scan it came from.

A platform whose four modules share a database none of them writes to is four
demonstrations with a schema attached.

### Decision

The pipeline writes itself down, and `GET /session/{run_id}` reads it back.

* `app/records.py` holds the writes, out of the routers for the same reason
  `runs.py` is: a route should record an analysis, not know how one is stored.
* The scan is recorded **before** any model runs, so a failure is attributable
  to a frame rather than to nothing at all.
* Scans are deduplicated by digest. This is not primarily about disk: the same
  BUSI frame uploaded twice under different names must not read as two
  independent cases. Analyses are *not* deduplicated — re-analysing under a
  different seed or adapter set is a different result.
* `analyses.dice` stays null for an upload. There is no reference mask for a
  frame a user supplies, and writing the checkpoint's held-out figure into a
  per-scan row would turn a cohort statistic into a measurement of this case.
* The report runs no model, loads no checkpoint and opens no image. If a figure
  is not in a row, it is not in the report — which is what separates a record
  from a second opinion. A test monkeypatches `build_twin` to raise and asserts
  the report still returns 200.

### Consequences

* A run analysed before this milestone has no rows, so its report is a 404 and
  the panel says why rather than showing an empty document.
* No schema change was needed, so Alembic is still not required. The first real
  migration remains the trigger for introducing it.
* Reconstruction is a write as far as the report is concerned: the twin query
  invalidates the report's cache. Without it the report sat on its own
  `staleTime: Infinity` entry and told the reader no reconstruction had been
  requested, directly beneath the reconstruction.

## ADR-0032 — The platform states which of the blueprint's links are real

**Status:** accepted · Milestone 7 (end-to-end integration)

### Context

The blueprint draws Q-DendriTwin as a chain:

    Ultrasound -> Dendritic AI -> Federated/QKD -> Molecular screening -> Twin

Four modules are implemented and each is honest about its own results. The
chain is not. Of its four arrows exactly one exists — the mask a diagnostics
run produces is genuinely the twin's input. The QKD simulation reads no scan
and transmits no gradient from one. The screening benchmark is a recorded
comparison over a fixed compound set and consumes nothing either module makes.

The last arrow is worse than unimplemented. The screener targets **BACE-1**, a
beta-secretase studied in Alzheimer's disease; the scans are **breast
ultrasound**. There is no therapeutic relationship between them, so no ranking
this platform produces is a candidate treatment for anything a scan shows.

And the interface asserts the chain anyway, without a word of code: four panels
side by side, a frame going in at one end and ranked compounds coming out at
the other. A reader forms the impression from the arrangement.

### Decision

Each arrow is served as data — source, target, `connected` or `not_connected`,
and the reason — on every session report, and drawn in the UI beneath the
arrangement it corrects.

* The severed links are drawn, not omitted. Rendering only the real one would
  be accurate and useless: a reader who has seen the blueprint would assume the
  rest were merely undrawn.
* Status is never carried by colour alone. A severed link is dashed, captioned
  "No link", and states its reason in text.
* **The report carries no compound at all** — no SMILES, no score, no rank.
  Stating the mismatch in prose while rendering a ranking beside a lesion
  verdict would assert in layout what the prose denies. Tests on both sides of
  the boundary assert the absence by field name.

### Consequences

* The platform integrates the modules it can and refuses to imply the rest.
  Milestone 7 does not deliver the blueprint's pipeline, and says so.
* If a link is ever genuinely built, its entry changes to `connected` with a
  reason, and the tests asserting "exactly one connected" must be updated
  deliberately rather than drifting.
* The wording is in one place (`routers/session.LINKS`) and served, rather than
  described in a document and left to drift — which is exactly what happened to
  the twin's entry in `/api/meta` between Milestones 6 and 7.

## ADR-0033 — Documentation claims are tested, not trusted

**Status:** accepted · Milestone 8 (final quality and research audit)

### Context

Milestone 7 found `/api/meta` describing the bio-digital twin as *planned, with
a synthetic stiffness overlay*, for an entire milestone — while the module was
serving reconstructions and explicitly refusing to serve stiffness.

Milestone 8's audit found the same failure, larger. The README — the first thing
any reader sees — announced:

> **Status: Milestone 0 of 8 — foundation.** No application code, no models, and
> no experimental results exist yet.

over a project with seven milestones built, three trained artefacts and a full
set of recorded experiments. It also said the platform was "not yet runnable",
that testing was "not yet applicable", listed two dependencies that were never
installed, and drew an architecture diagram of a pipeline that ADR-0032 had
established does not exist. Four further documents were frozen at the milestone
that wrote them, and two promised Playwright "arrives in Milestone 7" — a
promise that lapsed in silence.

Every one of these sentences was true when written. Prose does not fail when it
goes stale, so nothing announced the drift. In a project whose entire claim to
credibility is that it describes itself accurately, this is not a tidiness
problem.

### Decision

`backend/tests/test_documentation.py` checks the documentation the way the
provenance contract checks response models.

It asserts that:

* no document claims the project is unbuilt ("no application code", "not yet a
  Git repository", "no test suite exists yet");
* no document promises something for a milestone that has already passed — a
  promise may be *withdrawn*, but not left standing as a future fact;
* every module `/api/meta` serves is named in the README;
* the README does not present uninstalled dependencies as part of the stack;
* the README still states the platform is not a pipeline — the claim from
  ADR-0032 and the easiest to lose;
* every `ADR-NNNN` cited anywhere in the code, tests or docs resolves to a real
  heading in this file, and the numbering is contiguous.

The current milestone is read from the board in `PROJECT_STATUS.md` rather than
hard-coded, so this file does not itself become something that needs updating
every milestone — which is the failure it exists to catch.

### Consequences

* These tests cannot check that a sentence is *true*. They check that a document
  has not been left behind by the code it describes, which is the failure that
  actually occurred, twice.
* Wording and tone are deliberately not asserted. A test that fails because a
  paragraph was rephrased teaches people to edit the test.
* `CHANGELOG.md`, `DECISIONS.md` and `EXPERIMENTS.md` are exempt. They are
  append-only records: "not yet implemented" in a Milestone 2 entry is a true
  statement about Milestone 2, and rewriting it would falsify the record.
* A quoted promise is treated as a citation, not a claim, so a lapse can be
  recorded honestly by quoting it. The Playwright entry does exactly this.

## ADR-0034 — The dataset digest is recorded, and the licence position is stated as unverified

**Status:** accepted · Milestone 8 (final quality and research audit)

### Context

BUSI is the only real data in this project. Every measured figure — accuracy,
Dice, rule fidelity, the federated AUC — comes from it. Its provenance entry in
`DATA_PROVENANCE.md` read, five milestones after the data was downloaded and
trained on:

| Licence | **NOT YET VERIFIED.** To be read and recorded before download. |
| Retrieved | — |
| SHA-256 | — |

Datasets live outside the repository (ADR-0003), so nothing in Git pins what a
given machine actually holds either.

Two things then emerged on inspection. The copy in use is not the publisher's
archive but a third-party redistribution, which declares CC BY 4.0 in its own
metadata — and whose citation block asks users to cite *the redistributor*,
never mentioning Al-Dhabyani et al. at all. CC BY 4.0 requires attribution to
the original authors, so that instruction is not one to follow.

### Decision

* A **manifest digest** is recorded: SHA-256 over every file's
  repository-relative path and bytes, in sorted path order, produced by
  `tools/dataset_digest.py`. The path is included deliberately — two datasets
  holding identical images under different names are not the same dataset.
* The **measured** contents are recorded against the published description. They
  match exactly (437 / 210 / 133), and the 18 extra mask files are the
  documented multi-mask cases.
* The **licence position is stated as it actually is**: the redistribution
  declares CC BY 4.0; the original publisher's terms have *not* been verified; a
  search of the publication record did not surface an explicit statement. This
  is recorded as unverified rather than resolved by assumption.
* The project **cites the original publication**, not the redistributor.

### Consequences

* The position is adequate for a local research demonstration and is **not**
  adequate for redistribution. Publishing any derived artefact — a checkpoint, a
  figure, a paper, a public repository — requires reading the publisher's terms
  first. This is an open item in `PROJECT_STATUS.md` with an owner, not a
  footnote.
* Asserting "BUSI is CC BY 4.0" from memory would have been the easy resolution
  and would have been a fabricated provenance claim about the one dataset the
  project's every result depends on.

## ADR-0035 — Derived server state goes in the query key, not in an invalidation

**Status:** accepted · Milestone 8 (end-to-end tests)

### Context

The session report is assembled from the `analyses` row. Building a twin
*writes* to that row — it is what sets `analyses.mesh_path`. The report is
therefore not immutable, but it was cached as though it were, with
`staleTime: Infinity` and a docstring asserting it was "assembled from rows that
do not change once written".

Milestone 7 found the consequence on screen: *"No reconstruction has been
requested for this scan"*, rendered directly beneath the reconstruction. The fix
was to invalidate `['report', runId]` when the twin finished.

The end-to-end suite failed on that fix the first time it ran. The twin rendered
864 triangles and the report still read **Analysed**, not *Analysed and
reconstructed*, for the full twenty-second timeout.

The invalidation was never a fix, only a narrowing. It assumes the report's
fetch has already settled when the twin finishes. When the report's request is
still in flight at that moment — it reads several tables, so it is often the
slower of the two — the invalidation marks a query that is about to be
overwritten by its own stale response. The stale answer lands last and wins.

### Decision

Whether a reconstruction exists is part of the report's **query key**, not a
trigger to invalidate it. `useTwin` announces the reconstruction through
`RunContext`; `ReportPanel` reads it and passes it to `useReport`, which keys on
`['report', runId, reconstructed]`.

A report before a reconstruction and a report after one are two genuinely
different answers from the server, so they are two different queries. There is
no ordering left to get wrong.

### Consequences

* Two cache entries per run instead of one. That is the correct model, not an
  overhead: the second is a different question.
* `RunContext` now carries both directions of the Module 1 ↔ Module 4 seam —
  what Module 4 can reconstruct from, and what it has reconstructed.
* The general lesson: `staleTime: Infinity` is a claim that the server's answer
  cannot change. Where the page itself causes the change, an invalidation races
  the fetch it means to correct, and only the key removes the race.
* This was found by the end-to-end layer on its first run, by nothing else, and
  after the same defect had already been "fixed" once. It is the argument for
  the layer, made at its own expense.

## ADR-0036 — The pre-registration register is reconciled, and the reconciliation is tested

**Status:** accepted · Research extension R1

### Context

`EXPERIMENTS.md` opens by stating its own protocol:

> Claims are **pre-registered here before the experiment runs**, and outcomes are
> recorded against them afterwards, including failures.

The first half was honoured. The second was not. For five milestones the file
said **"Status: no experiments have been run. Every row below is a target"**
while fifteen experiments were run and written up three hundred lines below it,
and all 22 registered claims kept `—` in their Result and Verdict columns.

The Module 3 register was worse than empty: it declared the module *blocked
pending a chosen prediction task* long after BACE-1 had been chosen, run, and
reported.

This is the same drift ADR-0033 was written for, in the one file where it costs
most. Pre-registration without outcome reporting is not a weaker form of rigour;
it is the specific practice that makes selective reporting invisible, because a
reader cannot tell an untested claim from a failed one. The documentation tests
did not catch it because `EXPERIMENTS.md` is exempt from them as an append-only
record (ADR-0033), which was the right call for the narrative sections and the
wrong one for the register.

### Decision

* The register tables stay **unedited** — they are the claims as written before
  anything ran, and rewriting them would destroy the thing that makes
  pre-registration worth doing.
* Outcomes are reported in a separate **Outcome reconciliation** section, with
  every figure read from `experiments/results/*.json` rather than retyped from
  prose.
* Four categories, not two: `PASS`, `FAIL`, `NOT TESTED`, and **`not
  reconciled`** — a claim whose experiment ran but whose target and measurement
  cannot be compared as written. Collapsing that fourth case into any of the
  other three would be a false report. Claim 2.6 is the clearest instance: the
  target is in Dice and the experiment measured AUC.
* A test asserts that every registered claim appears in the reconciliation with
  one of those four verdicts, so the register cannot silently empty again.

### Consequences

* The honest tally is **8 PASS, 4 FAIL, 2 NOT TESTED, 8 not reconciled** of 22.
  Eight unreconciled claims is a worse result than this project would like to
  report, and reporting it is the point.
* Four of the five claims carrying the blueprint's central premises — 1.2, 1.3,
  1.5 and 3.3 — are FAIL. Stating that in one table, rather than leaving it to
  be assembled from nine separate narrative sections, is what makes the result
  reviewable.
* Closing the eight unreconciled claims is tracked work, not a documentation
  chore: each needs either a measurement or an explicit withdrawal.

## ADR-0037 — The literature check, and what it cost

**Status:** accepted · Research extension R2

### Context

This project ran for eight milestones and fifteen experiments with **no
related-work section anywhere**. Not a thin one — none. Every finding was
assessed against the blueprint and against its own controls, and never against
what was already known.

The check was finally run in R2. Two findings this repository had called
publishable are already in the literature:

* **BUSI duplicates and cross-class label conflicts.** Four independent sources
  report them, three of them reporting the *same* count of 8 conflicting
  groups that this project measured. One quantifies the leakage inflation at
  0.019–0.026 macro-AUC.
* **Quantum kernels losing to tuned classical baselines.** Established across 9,
  58 and dozens of datasets, with the concentration mechanism given a theory
  paper (Thanasilp et al., arXiv 2208.11060).

### Decision

* `docs/RESEARCH_ROADMAP.md` opens with a **Prior work** section, and both
  findings are re-labelled **replications** rather than contributions.
* Independent agreement is recorded as what it is — evidence the method is
  sound — and explicitly not as novelty.
* The project's own description is corrected to "an implementation study in
  which four pre-registered premises were tested against matched controls and
  all four failed, two of them reproducing published results".

### Consequences

* **The cost of checking late is the whole claim.** Had the literature been read
  at Milestone 3, Module 1's and Module 3's experiments would have been designed
  to extend known results rather than to rediscover them, at the same compute
  cost and with a real contribution at the end.
* One narrow claim survives, and only because R2 measured something the
  published audits did not: leakage inflation is **capacity-dependent**, running
  from 0.000 for an 18-feature logistic regression to 0.072 for 1-NN on pixels
  *within the same dataset*. The published figure is a single per-dataset
  number. If that holds for deep models, the field's summary statistic is the
  wrong shape.
* A related-work check is now the **first** step of any further experiment here,
  not the last. This ADR exists so the order is not repeated.

---

## ADR-0038 — The last open claim is closed, against this project's interest

**Date:** 2026-12-23
**Status:** Accepted
**Supersedes the open conditional in:** ADR-0037

### Context

ADR-0037 ended on a conditional. R2 had measured leakage inflation on BUSI
ranging from 0.000 (18-feature logistic regression) to 0.072 (1-NN on raw
pixels), where the published audits report a single per-dataset figure of
0.019–0.026. That ADR recorded: *"If that holds for deep models, the field's
summary statistic is the wrong shape."*

That conditional was the only unclaimed finding left in the project. It was
also the only thing standing between this work and the conclusion that every
empirical result here reproduces or confirms someone else's.

### Decision

Test it, on the model class the published figure is actually quoted about, and
record whatever comes back.

R3 (`experiments/r3_deep_leakage.py`) trained a 285,569-parameter CNN at 64×64
over 30 paired seeds. A validity check came first: mean train ROC-AUC 0.9994
confirms the network memorises, which is the precondition for the experiment to
mean anything.

**Result: inflation +0.0218, 95% BCa [+0.0053, +0.0372],** *d_z* 0.477,
Wilcoxon p = 0.0155, naive higher in 20 of 30 seeds.

### Consequences

* **The conditional fails.** +0.022 sits in the middle of the published
  0.019–0.026. The audits are **confirmed, not corrected**. ADR-0037's
  surviving claim is withdrawn.
* **The capacity framing in ADR-0037 was wrong**, and that error is this
  project's own. The CNN (+0.022) lands *below* 5-NN (+0.030) despite having
  285k parameters against zero. The axis is not capacity; it is how directly a
  model can match a test image to a stored one. Pixel-space nearest-neighbour
  does that most literally.
* **What survives is narrow and is recorded as such:** inflation spans
  0.000–0.072 across model classes on one dataset, which a single figure does
  not express. That is a refinement of someone else's result — a dataset-card
  note, not a paper.
* **No unclaimed finding remains in this project.** Every empirical result
  either reproduces or confirms published work. Three experiments were run
  specifically to overturn that conclusion and none did.
* **A pre-registration for R3 was drafted and abandoned**, deliberately. A
  2-seed timing probe had already been run to size the job, so a dated document
  claiming the predictions were registered beforehand would have been
  backdating them; a disclosure line in the body does not repair that. The
  predictions were stated in conversation before the run instead, and all three
  held, including the one that capped the contribution. A register that is
  sometimes backdated is worth less than no register.

---

## ADR-0039 — The command centre grid starts at the viewport height, never equals it

**Date:** 2026-12-23
**Status:** Accepted

### Context

An Impeccable design critique, run as two isolated assessments, independently
found the same defect from two directions. Verified directly afterwards: at
1280x800 with a scan analysed, the command centre's computed
`grid-template-rows` was **`0px 0px 780.062px`**.

All four module panels had **zero height**, the page did not scroll, and the
product rendered as the session report alone.

The cause was a pair of reasonable decisions that were wrong together. The grid
carried `h-full`, pinning it to the viewport. The third row was `auto`, because
the report is prose and should not scroll inside a fraction of the screen —
that reasoning was sound and is preserved. But a viewport-height grid has to
find the report's ~780px somewhere, and the two `minmax(0, Nfr)` rows have a
floor of zero, so they paid the whole bill. The `min-h-64` / `min-h-80` floors
on each panel were explicitly cancelled by `xl:min-h-0`.

It appeared **only after a scan had been analysed**. Empty, the layout was
correct at every size, which is why it survived eight milestones and a
nine-test end-to-end suite: every existing test asserted content, never
geometry. 1280x800 and 1440x900 are the two commonest laptop sizes, so the
primary audience — a reviewer opening this on their own machine — was the group
most likely to see nothing.

### Decision

`min-h-full`, never `h-full`: the grid starts at the viewport height and grows
past it, and `main` scrolls. Both module rows are bounded at **both** ends,
`minmax(22rem, 34rem)` and `minmax(26rem, 38rem)`.

The floor is what the report can never take back. The ceiling matters too: an
unbounded `1fr` in a grid with no definite height resolves to the tallest
panel's full content — measured at 1047px per row, giving a 2906px page — which
fixes the defect by abolishing the dashboard. Bounding both ends keeps four
panels legible together and still lets the report be prose.

Panel wrappers carry real floors (`xl:min-h-[22rem]`, `xl:min-h-[26rem]`) rather
than `xl:min-h-0`.

### Consequences

* Measured after the fix, 1280x800: rows `544px 608px 780px`; panel bodies show
  503–567px of content where they showed **24px** before. 1440x900 and
  1920x1080 give the same 544/608. Mobile is unchanged: one column, auto rows,
  no horizontal overflow.
* The page now scrolls at 1280x800 (1964px). That is a deliberate trade: the
  command centre is no longer guaranteed to be one screen, because at 800px it
  never honestly was.
* `frontend/e2e/layout.spec.ts` asserts a 340px floor for all four panels at
  three sizes, and that each heading can be scrolled into view. **The test was
  verified against the defect**: with the old classes restored all four cases
  fail, and they pass with the fix. A regression test that has never seen the
  bug is an assumption.
* The wider lesson is the gap this exposed, not the CSS. 1,149 tests asserted
  what the interface *said* and none asserted what it *looked like*, so a state
  in which the product was invisible was fully green.

---

## ADR-0040 — The key-rate curve names its channel, because it can only ever be the honest one

**Date:** 2026-12-23
**Status:** Accepted

### Context

The Impeccable critique found a contradiction inside the panel that carries
this platform's central argument. With a photon-number-splitting attack
selected, the Security panel's header read `Aborted · QBER blind` above the
session's own QBER, while roughly 200px below, a caption read *"QBER is still
only 6.9%"* — a number belonging to a different channel entirely.

The curve query was keyed on `maxDistanceKm` alone and so never refetched, but
refetching was never the fix. `ChannelConfig` carries distance, loss, detector
efficiency, dark counts, misalignment and error-correction inefficiency. **It
has no attacker in it.** `analytic_rate` computes the protocol's shape with no
sampling, deliberately, because a curve built from sampled sessions would be
dominated by finite-key noise at these rates (`security.py`, `key_rate_curve`).

So the curve is the honest channel and cannot be made into anything else
without inventing physics the module does not model. The science was right.
The interface simply did not say which channel the reader was looking at.

That makes this worse than an ordinary labelling bug. ADR-0004 commits the
platform to provenance as a type, enforced by a Pydantic wrapper, a contract
test and a single renderer. The one number on screen with no scope attached was
inside the panel arguing that every number has one.

### Decision

Say what the curve is, in three places, strongest first.

1. **The heading** — `Key rate · distance · honest channel`. Always, not only
   under attack: a reader who arrives at the chart first must not have to find
   the caption to learn what channel it describes.
2. **A correction above the chart**, shown only when the executed session used
   an attack: *"This curve is not the session you just ran."* It names the
   attack that was actually run, taken from the session result rather than the
   dropdown, so changing the dropdown after a run cannot relabel it. It sits
   **above** the figure, matching the benchmark panel's conclusion-then-chart
   pattern; below the chart it fell under the panel's scroll fold.
3. **The caption**, rescoped to *"With no eavesdropper, the link stops
   producing key between 175 and 190 km…"*, so the 6.9% can no longer be read
   as the session's.

The chart also marks the executed session's distance with a dotted rule
labelled `session`, opposite the `cutoff` label so the two never collide — the
reader can at least locate their own run on the axis they chose.

The correction appears **only** when a session ran under attack. Showing it
always would add a fifth standing caveat to a panel the same critique faulted
for restating the same warning three to five times, and would train the reader
to skip it.

### Consequences

* Verified against a real PNS session at 150 km. The panel now reads: header
  `Aborted · QBER blind`, heading `KEY RATE · DISTANCE · HONEST CHANNEL`, the
  correction naming the photon-number-split session, then the chart, then the
  rescoped caption. Measured: correction at 29px, figure at 109px.
* `frontend/e2e/security-curve.spec.ts` holds four tests, including one that
  asserts the correction's box sits above the figure's. **Verified against the
  defect**: with the heading, correction and caption scope removed, three fail;
  the fourth is the negative control and passes in both states, which is what a
  negative control is for.
* The curve query is still keyed on distance alone. That is now correct rather
  than merely tolerated: the response genuinely does not depend on the attack,
  and ADR-0040 is the reason it does not need to.
* What this does **not** do is show the attacked channel's own key-rate curve.
  That would need an attacker in the analytic model, which is real physics work
  and is not claimed here. The attack remains visible only in the session
  result, and the panel now says so in as many words.

---

## ADR-0041 — A scroll container is focusable while it scrolls, and only while it scrolls

**Date:** 2026-12-23
**Status:** Accepted

### Context

The Impeccable critique found seven `overflow: auto` containers with
`tabindex: null`. A `div` that scrolls takes the mouse wheel and ignores the
keyboard, and nothing inside these particular containers is focusable unless
the content happens to hold a control, so everything below the fold could not
be reached without a pointer at all.

The panels are deliberately capped in height (ADR-0039), which makes the hidden
fraction large rather than incidental. Measured at 1280x800 with a scan loaded:
the diagnostics body showed 503px of 962px, molecular screening hid 460px, the
ranked-candidates table hid 540px. Between a half and three quarters of every
panel was pointer-only.

This fails WCAG 2.1.1 (Keyboard). It is also the second half of ADR-0039's
defect: at 1280x800 a keyboard user could reach none of the four modules —
the panels had no height, and what height they had was unreachable.

### Decision

`tabindex="0"` on the scroll container. The browser then gives arrow keys,
Page Up/Down, Home and End for free; no key handler is written or needed.

The decision worth recording is the word **while**. The attribute is applied
only when the element actually overflows, through `lib/useScrollable.ts`, which
measures on resize (`ResizeObserver` on the element *and* its first child,
since a container's own box does not change when its contents grow) and on
content change (`MutationObserver`). A tab stop that cannot scroll is a dead
stop: it costs a keypress and does nothing. Five of them in a row would be the
same species of noise the same critique faulted this interface for elsewhere,
and the empty states are common — three of the nine containers do not overflow
on a freshly loaded page.

Three further choices:

* **`role="group"`, not `role="region"`.** A region is a landmark. Five more
  landmarks would bury the three the page actually has.
* **Named `"<panel>, scrollable"`**, so focus announces what was reached and
  why it is focusable, rather than an anonymous group.
* **No local focus ring.** The first implementation added
  `focus-visible:-outline-offset-2` per element; the global `:focus-visible` in
  `index.css` already gives every element the house ring, won on specificity,
  and the local override would only have made these containers inconsistent
  with every other control. It was removed.

`<main>` takes the ref and the `tabIndex` but **not** the hook's role: it is
the `main` landmark and must stay one.

### Consequences

* Verified with real keypresses, not `element.focus()`. A programmatic focus
  would pass against a build where Tab never arrives, which is the bug. Tab
  reaches `Security, scrollable` in natural order; `End` scrolls it to its
  maximum; `Home` returns it to 0; `:focus-visible` matches with a 2px solid
  accent outline.
* Measured on a loaded page: nine containers, nine consistent — every one that
  scrolls is focusable and named, the one that does not is neither.
* The dynamic path works: diagnostics and twin start non-focusable on an empty
  page and become focusable when a scan produces content, which is the
  `MutationObserver` doing its job.
* `frontend/e2e/keyboard.spec.ts` asserts the biconditional in both
  directions, that Tab and End actually work, that the ring is visible, and
  that none of these became landmarks. **Verified against the defect**: with
  the hook detached from the panel body, three of the four fail.
* jsdom has neither observer and reports `scrollHeight` as 0, so the hook
  feature-detects and the unit suite sees a non-overflowing container. This is
  a browser behaviour and the browser tests are what cover it.

---

## ADR-0042 — Contrast is a token contract, and the contract is tested

**Date:** 2026-12-23
**Status:** Accepted

### Context

The Impeccable critique reported `--qdt-ink-3` at 4.20:1 on surface-1 and
3.91:1 on surface-2, failing WCAG AA on 69 elements. The token's own comment
read `4.20:1 tertiary — large text only`, so the value was not an accident: it
was a contract. The contract was simply not kept. `text-ink-3` is used for 11px
body copy throughout, and the elements it failed on include **every
scientific-integrity disclaimer** and the accuracy confidence interval
`[0.736 – 0.876]`. The sentences that most need reading were the hardest to
read, in a platform whose argument is that it tells you what it does not know.

Measuring every token against every surface, rather than only the pair that was
reported, found something worse that no screenshot would show. **The light
theme declares the status washes but never the status colours.** It therefore
inherited the dark theme's, and amber tuned for a near-black panel was landing
on white:

| light theme | measured | required |
|---|---|---|
| `--qdt-warning` on white | **1.82:1** | 4.5:1 |
| `--qdt-serious` on white | **2.46:1** | 4.5:1 |
| `--qdt-good` on white | **3.03:1** | 4.5:1 |
| `--qdt-critical` on white | **4.41:1** | 4.5:1 |

Assessment B measured the dark theme only, which is why this was not in the
report. The light theme is the *report* theme — the one a reader switches to in
order to print or to read the thing carefully.

`--qdt-critical` also failed in the dark theme at 4.00:1 on surface-1 and
3.65:1 on its own wash, which is where `StatusPill` always paints it.

### Decision

Raise the failing tokens, keeping each one's hue and saturation and walking
only its lightness until it clears 4.5:1 against **the worst surface it can
land on** — which for every status colour is its own wash, since the wash
lightens the surface beneath it.

| token | theme | was | now | worst case |
|---|---|---|---|---|
| `--qdt-ink-3` | dark | `#6b7f85` | `#7e9297` | 4.58:1 |
| `--qdt-critical` | dark | `#dc3c3d` | `#e46667` | 4.55:1 |
| `--qdt-ink-3` | light | `#5c7076` | `#5a6d73` | 4.58:1 |
| `--qdt-good` | light | *inherited* | `#006c10` | 5.63:1 |
| `--qdt-warning` | light | *inherited* | `#8d6202` | 4.57:1 |
| `--qdt-serious` | light | *inherited* | `#b7450f` | 4.57:1 |
| `--qdt-critical` | light | *inherited* | `#cd2526` | 4.56:1 |

The light `good` value was already implied by the wash sitting under it
(`rgba(0, 108, 16, 0.10)`), which is evidence the light status palette was
intended and simply never written.

`--qdt-ink-3`'s contract changes with it: no longer "large text only", which
was unenforceable and unenforced, but AA at any size.

No component changed. Every status colour is painted as `text-<status>` on its
own wash; none is used as a solid fill under `--qdt-ink-inverse`, so raising
them was safe to do at the token layer alone.

### Consequences

* `src/design/contrast.test.ts` asserts the contract where it is made: it
  parses `index.css`, **models the light theme's inheritance of the dark one**
  — without that it cannot see this bug at all — and checks every text token
  against every surface and every status colour against its own wash. 20 cases.
  **Verified against both defects**: restoring the old `ink-3` fails with
  `dark: --qdt-ink-3 on --qdt-surface-1 is 4.20:1`; deleting the light status
  colours fails with `the light theme must declare --qdt-good, not inherit the
  dark one`.
* Verified in the browser as well as in the tokens, since tokens are not
  pixels: a walker over all ~1,240 elements computing each one's effective
  background through its translucent ancestors reports **0 failures in both
  themes** with a scan loaded. The walker was itself checked by raising the
  threshold to an impossible 9:1, where it reports 431.
* A first browser run reported 5 light-theme failures painted in the *dark*
  theme's ink. They were measured inside the 150ms `color` transition the theme
  toggle animates. Re-measured after settling: 0. Worth recording because an
  automated contrast audit that samples during a theme change will lie.
* The light theme now looks different, and that is the point: amber at 1.82:1
  was not a style, it was unreadable text.
* AA, not AAA. 4.5:1 is the commitment; the measured values sit just above it
  by construction rather than comfortably above it.

---

## ADR-0043 — An arrow can be real and still have carried nothing

**Date:** 2026-12-23
**Status:** Accepted

### Context

`PipelineLink.status` had two values, and its own docstring already said what
they meant:

> A link is `connected` only when the source module's output for *this scan*
> is genuinely the input to the target.

`_links()` ignored that. It returned a module-level constant, so the arrow from
the dendritic segmenter to the twin was reported `connected` on every report
ever served, with the detail *"The twin **is** reconstructed from the mask this
analysis produced — the same file on disk, not a copy or a re-run."*

On a scan where the segmenter localised nothing, that sentence was false. The
report asserted a mask that did not exist, directly above a twin panel
correctly reporting `No geometry · there is no mask to reconstruct from`. It
was also false, more mildly, on every analysed scan before the twin was
actually built — which is the default state of every report, since the twin is
built on demand.

This is the worst place in the platform for a false claim. Three of the
blueprint's four arrows do not exist, and this component's entire purpose is to
say so; the fourth arrow is the only thing the report asserts, and therefore
the only claim that can discredit it. The one honest claim became, in the one
state where it mattered, the one false one.

The same error was captured in `report-analysed.json`, a fixture with outcome
`analysed` and the twin arrow `connected`, so the frontend tests asserted the
bug was correct.

### Decision

Three states, because two conflated two different facts — *does this arrow
exist* and *did it carry anything here*:

| status | meaning | line |
|---|---|---|
| `connected` | the source's output for this scan is the target's input, now | solid, accent |
| `available` | the arrow is implemented; nothing crossed it in this session | dotted, ink-2 |
| `not_connected` | there is no such relationship | dashed, ink-3 |

The twin arrow resolves against the report's outcome: `reconstructed` →
`connected`, `analysed` → `available` ("Real, and not exercised here"),
`no_lesion_localised` → `available` ("Real, and there was nothing to carry").
The other three arrows are unconditional — nothing a scan does can connect
them — so they stay a constant and the twin arrow moved out of it.

The no-mask wording does **not** repeat the segmenter's 3.1% empty-mask rate.
The first draft did, on the grounds that this is a second place a reader could
read an empty result as a clean scan -- and an existing end-to-end test caught
it, because the phrase then appeared twice in one report. The twin's own note
sits directly above this section and already carries the caveat, so the link
points at it instead. Repeating it would have added a fifth standing disclaimer
to a report the same critique already faulted for restating one caveat three to
five times.

Two choices worth recording:

* **`available` is grouped with `connected`, not with `not_connected`.** The
  fact a reader of this report most needs is that the arrow is real. Rendering
  it like "no relationship" would destroy the one distinction the component
  exists to draw.
* **The footer now reports two numbers, not one.** It read "{connected} of 4
  links are implemented", which conflated a property of the platform with a
  property of the session. Counting only `connected` would say "0 of 4
  implemented" on a no-lesion scan and understate the platform exactly as badly
  as the old text overstated it. It now reads "1 of 4 links are implemented,
  and none carried data in this session".

### Consequences

* Verified end to end against the real models, not a stub: analysing
  `malignant (10).png`, on which the segmenter localises nothing, returns
  `outcome: no_lesion_localised`, `status: available`, and a detail beginning
  "Real, and there was nothing to carry."
* `TestTheTwinArrowResolvesAgainstTheOutcome` tests the mapping directly, with
  no scan involved. The integration tests can only exercise whichever outcome
  the stub frame produces, and the outcome that carried the bug is the one they
  skip — so the regression had to be covered somewhere it cannot hide behind a
  fixture.
* `PipelineDiagram.test.tsx` covers the rendering, including that the three
  states have three different line treatments, so the distinction survives
  greyscale, colour blindness and a printout.
* **Verified against the defect at both layers.** Restoring the constant fails
  three backend tests; restoring the two-way render fails two frontend tests.
* `test_frontend_parity.py` now also checks `LINK_STATES` against
  `PipelineLink.status`, for the same reason it already checked the provenance
  enum: these are the values the interface uses to make claims, and drift
  between them mislabels data.
* The stale fixture was corrected. A fixture that encodes a bug makes every
  test reading it an assertion that the bug is correct.

---

## ADR-0044 — Every figure names the model that produced it, and the rail names whose run it shows

**Date:** 2026-12-23
**Status:** Accepted

### Context

The Impeccable critique reported the provenance rail as wrong in two ways:
`MODEL` read `—` after a successful scan, and `RUN` was silently reassigned by
whichever module published last. Both were real, and tracing them found a third
that was worse.

**`MODEL —` was not a display bug.** `/api/diagnostics/analyse` created its run
row before touching the segmenter — the run id is what names the directory it
segments into — and never came back to fill the field in. Every analysis the
platform has ever served recorded `model_version: null`. The rail reads that
field, so the one question a provenance rail exists to answer was unanswered in
the state where a reader would ask it. The route already computed the model
version two hundred lines later for the segmentation payload; it simply never
put it on the run.

**`RUN` reassignment is by design**, and the design is defensible: the rail
answers "what produced what is on screen", and the last module to compute is
the one that produced the newest thing on screen. What was not defensible was
being silent about it. The id changed whenever another panel recomputed, with
nothing saying which panel that was.

**The third, found while fixing the first two:** `ClassificationData` carried
no model version at all. The segmentation beside it had always named its model.
So the platform's most consequential figure — the verdict and its confidence,
`Suspicious 0.662` — was the one figure with no model attached to it anywhere
in the response, the database, or the interface.

### Decision

* `runs.record_model_version(session, run, version)` lets a route name its
  model once it has used it, updating the row and returning an updated
  `RunMeta`. The diagnostics route calls it immediately after segmenting.
* `ClassificationData.model_version` is required, and the verdict renders it
  directly beneath the number it produced — not only on the rail, because the
  rail shows whichever module published last. On a session where the security
  panel has since run, the rail's model is not the one that produced that
  verdict. The figure carries its own provenance, which is what ADR-0004
  commits this platform to.
* `publishRun(run, source)` carries a `RunSource`, and the rail's run field is
  labelled `Run · Diagnostics` or `Run · Security` rather than a bare `Run`.
  Last-write-wins is only honest if the rail says whose write won.
* The model field gets the hover treatment the run id already had. Versions
  carry what they were trained on, so they run long —
  `unet-v1-busi-deduplicated-train-split` is 37 characters. Measured in the
  browser: it needs 266px and is **not** truncated at 1280px or above; at
  768px, the narrowest width where the rail's fields are shown at all, 208px
  of it is visible (78%). Below that the fields are hidden entirely, so the
  hover is insurance for one narrow band rather than the common case.

An em dash in `MODEL` now means one thing — nothing has run — where it used to
mean that *or* "a run that did not record its model", and the second was the
common case.

### Consequences

* Verified against the live API with real adapters: `run.model_version` is
  `unet-v1-busi-deduplicated-train-split` where it was `null`,
  `classification.model_version` is `dnm-v1-busi-predicted-masks` where the
  field did not exist, and the two are correctly different models.
* Confirmed in the browser against the running app, which is what the earlier
  round could not do: with a no-lesion scan the rail read `Run · Diagnostics`
  and `unet-v1-busi-deduplicated-train-split`, the report's twin arrow
  rendered `REAL · UNUSED HERE`, and after a QKD session the rail moved to
  `Run · Security` and `bb84-decoy-v1` while the verdict on screen went on
  naming `dnm-v1-busi-predicted-masks`. That last pair is the whole point: the
  rail had moved on, and the figure had not lost its provenance.
* `TopRail.test.tsx` and `TestEveryFigureNamesTheModelThatProducedIt` cover
  both. **Verified against the defects**: removing the `record_model_version`
  call fails the backend test; removing the source from the rail's label fails
  two frontend tests.
* The test asserting the segmenter's and classifier's versions differ skips
  under stub adapters, which report `unknown` for both. That is a property of
  the real models, not of the contract, and asserting it under stubs would be
  asserting something the run cannot know.
* Three diagnostics fixtures gained `model_version`. The frontend schema is
  strict, so it rejected them until they did — which is the behaviour that
  schema was written for.
* The rail still shows one run among four modules. That is now stated rather
  than hidden, but it is not solved: a reader wanting the security run while
  the diagnostics panel published last must read it from that panel. Solving
  it properly means four rails or a run picker, and neither is worth the space
  on a 48px rail.

---

## ADR-0045 — The provenance grammar gets a key, and the print stylesheet gets a way in

**Date:** 2026-12-23
**Status:** Accepted

### Context

Two of the critique's P1 findings turned out to share a cause: a facility was
built and then left unreachable.

**The provenance grammar had no key.** ADR-0004 makes provenance a type — five
labels, encoded by border style and texture rather than hue so they survive
greyscale and colour-blindness. On screen a reader met `DERIV`, `SIM`, `SYNTH`
and a hatched border with nowhere to look them up. The meanings lived in a
`title` attribute: invisible on touch, unreachable by keyboard in most
browsers, and absent from paper. The most distinctive thing this platform does
was also the least legible thing in it.

**The print stylesheet could not be reached**, and was half-built besides.
There was no print control anywhere in the application. Worse, `.qdt-no-print`
was declared and never applied to a single element, so nothing was actually
excluded; and the block set its tokens on `:root`, which the light theme's
`:root[data-theme="light"]` out-specifies — printing from the light theme kept
the light surfaces instead of the white ones the block asks for.

### Decision

* A `ProvenanceLegend` in the rail, opened on demand so it costs no dashboard
  space. It **renders the real `ProvenanceBadge`** rather than restating its
  classes: a legend that copies the styles it documents is a second source of
  truth, and starts lying the first time the badge changes. It also iterates
  `PROVENANCE` rather than listing five entries, so a sixth label cannot be
  added without a line appearing here.
* `measured` is listed despite having no badge. Its absence is the signal —
  the baseline the other four deviate from — and four present badges cannot
  teach a reader what a missing one means.
* A print control in the rail, and the stylesheet repaired: selector raised to
  `:root[data-theme]` so it wins in both themes; `.qdt-no-print` actually
  applied to the rail chrome, the Clear-scan control and the upload dropzone;
  scroll containers expanded, because on paper a scroller prints as a cropped
  window of itself with nothing to show the reader that anything was cut;
  `break-inside: avoid` on sections so a panel does not lose the heading that
  says what its numbers are; and link URLs printed after their text.
* A Clear-scan control. Once a scan was analysed the application held it until
  the tab was reloaded, and reloading discards the security and pharmacology
  panels, which had nothing to do with the mistake.
* Hover states on the three `<select>`s in the session controls — the only
  interactive controls in the application with none, so they read as a static
  readout rather than as the parameters of the session about to be run.

### Consequences

* Verified in the browser: the key opens from the rail and renders all five
  rows with their real treatments; the print block's five rules are present in
  the parsed stylesheet and `:root[data-theme]` matches in both themes; nine
  scroll containers are covered by the expansion rule.
* `ProvenanceLegend.test.tsx` pins the two properties that keep the key honest
  — that it covers every label `PROVENANCE` declares, and that the hatch and
  dotted treatments present in the dialog come from the badge component rather
  than from a restatement of it.
* **Not verified:** the rasterised printed page. The print rules, their
  selectors and their targets were checked in the live DOM, but no PDF was
  produced and compared, so page-break behaviour on real paper is reasoned
  about rather than measured.

---

## ADR-0046 — BUS-BRA as the external validation set, and proving it is external

**Date:** 2026-12-23
**Status:** Accepted

### Context

Every result in this project rests on one dataset from one centre. "Does it
generalise?" is the first question a reviewer asks, and the honest answer was
"unknown". An external set was the highest-value addition available.

### Decision

**BUS-BRA** (Gómez-Flores, Gregorio-Calas & Coelho de Albuquerque Pereira,
*Medical Physics* 51:3110–3123, 2024; DOI 10.1002/mp.16812), from Zenodo
record 10.5281/zenodo.8231412.

Why it, over the alternatives considered:

| | images / patients | licence | access |
|---|---|---|---|
| **BUS-BRA** | 1,875 / 1,064 | CC BY 4.0, verified on the Zenodo record | direct, 133.9 MB |
| BrEaST-Lesions-USG | 256 patients | CC BY 4.0 reported, not confirmed at TCIA | TCIA |
| BUS-UCLM | 683 / **38** | version-dependent; v1 CC BY-NC 3.0 | Mendeley |
| BUSI (incumbent) | 780 | **still unverified** | — |

BUS-UCLM's 38 patients are too few to validate against whatever the image
count. BrEaST is sound but smaller, and its licence could not be confirmed at
the distributor. BUS-BRA is the largest, has the clearest provenance, and adds
what BUSI lacks: biopsy-proven histology, BI-RADS categories, patient ids, and
**the scanner model per image**, which makes per-device generalisation
reportable rather than a confound.

Integrity verified on download: MD5 `1f8b2be6476d58fc97bfb5e5a1ea9bab` matches
the record; 1,875 images and 1,875 masks with zero orphans in either direction
and zero metadata rows missing from disk.

Two licence statements exist and are not identical — the Zenodo record says
CC BY 4.0, the bundled `LICENSE.txt` is an MIT-style grant with a citation
requirement. Both permit use with attribution, so neither blocks this, but the
discrepancy is recorded rather than smoothed over. **This is still better
established than BUSI's licence, which remains unverified at the publisher.**

### Proving it is external — `experiments/r4_dataset_overlap.py`

Validating on a set that shares images with training data is not validation.
Given this project's own finding that BUSI is 22.3% internally redundant,
assuming a second dataset's independence was not available.

Three stages, because the first two were not enough:

1. **dHash** over all 1,462,500 cross-dataset pairs, same hash and same
   near-duplicate band (Hamming ≤ 10) E3 used within BUSI. Flagged 10 pairs,
   closest at 8.
2. **Normalised cross-correlation**, calibrated in the same run at both ends.
   A first version used the maximum of 400 sampled unrelated pairs as the
   cutoff and declared a pair at 0.603 a duplicate because that sampled
   maximum was 0.595. The maximum of a sample grows with sample size, so that
   rule turned a coin-flip into a finding. Replacing it with a measured
   duplicate band — real images rescaled and perturbed as another pipeline
   would — gave 0 duplicates, **and showed the two bands overlap**
   (unrelated reaches 0.729; synthetic duplicates fall to 0.559). The script
   records `stage_2_is_decisive: false`. It narrowed 1.46M pairs to 10; it
   could not adjudicate those 10.
3. **Looking at them.** Ten pairs is tractable, and a contact sheet
   (`results/r4_overlap_pairs.png`) is reproducible. None is the same image.
   The BUS-BRA frames carry burned-in Portuguese annotation (`MAMA DIR.`,
   `MAMA ESQ.`) absent from every BUSI frame, and cluster at ~277×350 against
   BUSI's ~550×490.

**Conclusion: disjoint.** The within-BUSI band does not transfer across
datasets — on ultrasound the hash's bits are highly dependent, so unrelated
frames collide at small Hamming distances.

### Consequences

* An external validation run is now possible and is **not yet done**. No claim
  about generalisation is supported by anything in this ADR.
* The class balance differs sharply: BUS-BRA is 32.4% malignant against the
  67.4% malignant base rate of the deduplicated BUSI condition. Threshold-
  dependent metrics are therefore not directly comparable across the two;
  AUC and Dice are.
* The stage-2 lesson generalises: a perceptual-hash threshold calibrated on
  one corpus is not a measuring instrument on another until recalibrated, and
  when its calibration bands overlap it is not one at all.

---

## ADR-0047 — External validation: Dice falls to 0.578, and the failure is bimodal

**Date:** 2026-12-23
**Status:** Accepted

### Context

Every segmentation figure in this project came from BUSI. ADR-0046 established
BUS-BRA as a genuinely disjoint external set. `r5_external_validation.py` runs
the shipped ONNX model over all 1,875 BUS-BRA images.

Nothing was trained, tuned or selected on BUS-BRA. The threshold is 0.6, the
value chosen on BUSI's validation split, carried over unchanged — re-tuning it
would have turned a held-out set into a development set. ONNX rather than torch
because `m3_onnx.json` records parity at 0 disagreeing mask pixels of 524,288,
and it is the artefact the application actually serves.

### Result

| | BUSI (internal test) | BUS-BRA (external) |
|---|---|---|
| n | 129 lesion scans | 1,875 |
| **Dice mean** | **0.7183** [0.6653, 0.7640] | **0.5777** [0.5624, 0.5933] |
| Dice median | 0.8194 | 0.7224 |
| IoU mean | 0.6186 | 0.4790 [0.4646, 0.4933] |
| **Lesion missed entirely** | **3.1%** (4/129) | **11.3%** (212/1875) |

**Δ Dice = −0.1406.** The intervals do not overlap, so the drop is not a
sampling artefact.

### What the mean hides

The mean and the median are 0.14 apart, and the distribution
(`results/r5_dice_distribution.png`) is **bimodal**: a spike at zero, a nearly
empty middle, and a healthy mode near 0.85.

* Dice = 0 (complete failure): **14.7%** (275 images)
* Dice < 0.2: 22.1%
* Dice > 0.8: **38.1%**

**The model does not degrade gracefully on unseen data. It either localises the
lesion roughly as well as it does on BUSI, or it misses it completely.** The
median falls only −0.097 while the mean falls −0.141; roughly a third of the
headline drop is the increased rate of outright misses, not worse boundaries.

That reframes the deficiency. This is not "the model is somewhat worse
elsewhere" — it is "the model fails outright on about one external scan in
seven, and is otherwise serviceable."

### It is not a single bad scanner

| Device | n | Dice |
|---|---|---|
| GE Logiq 7 | 902 | 0.5755 [0.5535, 0.5974] |
| GE Logiq 5 | 809 | 0.5894 [0.5651, 0.6116] |
| Toshiba Aplio 300 | 139 | 0.5409 [0.4807, 0.5989] |
| U-Systems | 25 | 0.4871 [0.3436, 0.6339] |

Three of the four overlap heavily; U-Systems is lower but n = 25 and its
interval spans 0.29. The drop is a domain shift across the whole dataset, not
one device's artefact — which is the more honest and the less convenient
reading, since it cannot be excluded as a hardware quirk.

Pathology makes no difference either (benign 0.5779, malignant 0.5774).
BI-RADS 5 is worst at 0.5287 [0.4815, 0.5770], the only subgroup clearly below
the rest; the most suspicious lesions are the hardest, which is the wrong way
round for a diagnostic aid.

### Consequences

* **The headline claim changes.** "Dice 0.72" is a BUSI-internal figure and
  must be reported as such. The external figure is 0.578, and both belong in
  any description of this model.
* Candidate mechanisms, none tested here: BUS-BRA frames are ~277×350 against
  BUSI's ~550×490, so the fixed 128×128 resize samples them differently; and
  they carry burned-in annotation and calipers (`MAMA DIR.`, `MAMA ESQ.`) that
  BUSI frames lack, which are bright structures the model never saw in
  training. Naming them is not evidence for them.
* The 11.3% miss rate matters more than the Dice, because the application
  already warns that an empty mask is not evidence of a normal scan (ADR-0043).
  That warning is now carrying three and a half times more weight on external
  data than its BUSI-derived 3.1% suggests.
* No fine-tuning was attempted. Doing so would make BUS-BRA a training set and
  cost the only external measurement this project has.

---

## ADR-0048 — The external drop is a real domain shift, not a harder sample

**Date:** 2026-12-23
**Status:** Accepted

### Context

ADR-0047 measured the drop (Dice 0.718 → 0.578, outright misses 3.1% → 11.3%)
and offered two candidate mechanisms without testing either. The question that
decides what the drop *means* was still open:

> Is the model worse on BUS-BRA's images, or does BUS-BRA simply contain more
> of the images that were always hard?

A composition effect would mean BUSI was an easy sample and the model has not
degraded. A generalisation failure would mean the domain shift is real. Leaving
it untested leaves the flattering reading available by default, so
`r6_failure_analysis.py` tests it: the same model, threshold and preprocessing,
over BUSI's **test** split and all of BUS-BRA, stratified by lesion area with
the cut points fixed on BUSI's quartiles so a stratum means the same thing in
both columns.

### The composition explanation is not merely unsupported — it is contradicted

| factor (median) | BUSI test | BUS-BRA |
|---|---|---|
| lesion area fraction | 0.0547 | **0.0621** |
| lesion contrast | −0.0888 | −0.0834 |
| bright burned-in pixels | 0.0013 | **0.0001** |

BUS-BRA's lesions are **larger**, and only 16.3% of its images fall in BUSI's
smallest-lesion quartile against BUSI's 24.8%. On the one axis that most
strongly predicts failure, BUS-BRA is the *easier* dataset — and the model
still does much worse on it.

### Stratified failure rate, with intervals

| lesion area | BUSI | BUS-BRA | separated? |
|---|---|---|---|
| [0.0000, 0.0253) | 2/32 — 6.3% [1.7, 20.2] | **94/305 — 30.8% [25.9, 36.2]** | **yes** |
| [0.0253, 0.0547) | 5/32 — 15.6% [6.9, 31.8] | 106/548 — 19.3% [16.3, 22.9] | no |
| [0.0547, 0.1090) | 2/32 — 6.3% [1.7, 20.2] | 47/496 — 9.5% [7.2, 12.4] | no |
| [0.1090, 1.0000) | 0/33 — 0% [0, 10.4] | 28/526 — 5.3% [3.7, 7.6] | no |

Wilson intervals, because a BUSI stratum holds ~32 images and "6.3%" is two
events; the normal approximation is useless at those counts and undefined at
the zero-event stratum.

**The excess failure is concentrated in — and statistically established only
for — the smallest-lesion stratum**, where BUS-BRA fails about five times as
often. The other three strata point the same way but their intervals overlap.
They are **underpowered, which is not the same as equal**, and the table says
so rather than letting a ratio imply more than 32 images can support.

### Within BUS-BRA, what separates a failure from a success

| median | failures (n=275) | successes (n=1,600) |
|---|---|---|
| lesion area fraction | 0.0351 | 0.0715 |
| lesion contrast | −0.0559 | −0.0875 |
| bright pixels | 0.0000 | 0.0002 |

Failures are on lesions roughly half the size with substantially weaker
contrast. Of the 275, **212 predicted nothing at all** and 63 predicted
something in the wrong place.

### What this refutes, including my own hypothesis

ADR-0047 proposed burned-in annotation (callipers, `MAMA DIR.`) as a candidate.
**It is refuted.** Failures carry slightly *less* bright content than successes
(median 0.0000 against 0.0002), and BUS-BRA has fewer near-white pixels than
BUSI at the median. The hypothesis was reasonable and it is wrong.

### Consequences

* **This is a genuine generalisation failure.** The model is worse on another
  centre's images at matched lesion difficulty; it is not being handed a harder
  sample. That is the finding to report.
* Lesion size and contrast are confirmed as *within-dataset* difficulty
  modulators, but they do **not** explain the dataset-level gap, since BUS-BRA
  is easier on both. **The cause of the shift remains unidentified.** Remaining
  candidates — speckle statistics, gain and depth settings, scanner
  point-spread differences, vendor preprocessing — are untested, and naming
  them here is not evidence for them either.
* The practical consequence is sharp: on an unseen scanner the model's
  dominant failure is silence. 212 of 1,875 external images produced an empty
  mask, and the application's existing warning that an empty mask is not
  evidence of a normal scan is what stands between that and a false reassurance.

---

## ADR-0049 — Prior-art check on R4–R6: the transfer finding is a replication

**Date:** 2026-12-23
**Status:** Accepted

### Context

ADR-0037 records this project's worst process error: treating the blueprint as
a specification rather than as a hypothesis with a prior-art question attached,
so that two experiments turned out to be replications discovered only
afterwards.

R4–R6 were about to repeat it. The external-validation result had been measured
and written up, the README had been rewritten to lead with it, and **no
literature search had been run.** This ADR is that search, performed before the
work was presented as new rather than after.

### What the literature already contains

**The duplication.** The public BUSI dataset card documents ~235 duplicated
images (~19%) and **eight lesions appearing in both the benign and malignant
folders**. This project independently measured 174 redundant of 780 (22.3%) and
**eight groups spanning classes** — the same striking detail, found the hard
way. A separate curation effort removed 330 duplicates to produce a 450-image
"Curated BUSI". A 2026 paper reports that under a plain image-level random
split ~32.5% of BUSI test images have a duplicate or same-patient image in
training, against the 47 images (~30% of a 155-image test split) this project
measured.

**The leakage effect on segmentation.** Monte-Carlo-dropout work on BUSI
reports 5-fold Dice of 0.7512 on the full set against 0.7144–0.7211 on
deduplicated subsets, attributing the gap to fold leakage — the same effect
this project measured on classification.

**The transfer failure.** Cross-dataset breast-ultrasound degradation is
extensively documented. A YOLO benchmark reports drops of ≥0.20 Dice under
cross-database evaluation; multi-task work reports BUSI→UDIAT 0.826 against
UDIAT→BUSI 0.691, and a five-dataset benchmark spanning BUSI, BUS-BRA,
BUS-UCLM and BrEaST treats cross-dataset testing as the more informative
evaluation. The drop this project measured is squarely inside that range.

### Decision

The README now states plainly that all three results are replications, and
`docs/EXPERIMENTS.md`'s standard — "that is the only claim here the literature
does not already contain, and it is a refinement, not a finding" — is applied
to R4–R6 as it was to R2.

**What survives the search:**

1. **The model-class spread of leakage inflation** (0.000 to 0.072), against a
   single published range that one architecture class sits in the middle of.
   Already claimed narrowly in EXPERIMENTS.md; unchanged.
2. **Separating composition from generalisation** (ADR-0048). The literature
   reports that transfer fails. The search found no equivalent analysis showing
   the target set is *easier* on the factor that predicts failure and that the
   model is still worse within matched difficulty strata, which is what rules
   out "BUSI was simply an easy sample".
3. **The shape of the failure** — bimodal, dominated by empty predictions
   (11.3% against 3.1%), rather than a uniform decline in boundary quality.

### Consequences

* **The project claims no discovery.** Three independent replications and three
  refinements, each stated as such. Anyone presenting this must say
  "replication" before being asked.
* The replications are not worthless. Independently reproducing a published
  duplication count, down to the eight cross-class groups, on a different
  hash and a different protocol, is corroboration — it is simply not novelty,
  and the distinction is the whole point of this register.
* **The process error is now twice-recorded.** ADR-0037 identified it; R4–R6
  repeated it under the same conditions, and it was caught only because the
  work was being prepared for presentation. The lesson that did not take the
  first time is that the search belongs *before* the experiment, not before
  the talk.
* Sources are listed in `docs/EXPERIMENTS.md` under the R4–R6 entries.

---

## ADR-0050 — The third survivor does not survive either, and the field is saturated

**Date:** 2026-12-23
**Status:** Accepted — supersedes claim 3 of ADR-0049

### Context

ADR-0049 listed three things surviving the prior-art search. A second search,
run while looking for an open problem to pursue next, retires one of them and
materially weakens the case for pursuing this area at all.

### Claim 3 is retired

ADR-0049 claimed "the shape of the failure — silence rather than degradation"
as a refinement the literature did not contain.

**It does.** [Cross-Dataset Evaluation of the Lightweight YOLO Family for
Breast Ultrasound Lesion Segmentation](https://doi.org/10.3390/ndt4030028)
decomposes cross-dataset loss into detection and delineation components,
reports detection-adjusted overlap separately, and concludes that **domain
shift hurts detection more than boundary quality on lesions that were found** —
the same conclusion this project reached from the empty-mask rate, reported
more rigorously, on BUS-BRA. It states explicitly that aggregate metrics cannot
show whether degradation comes from detection or delineation.

Its measured drops moving to an external corpus: ~42% mask mAP, ~30% recall,
~34% detection-adjusted Dice.

### What is left

One item, narrower than before: **separating composition from generalisation by
stratification** (ADR-0048). The YOLO paper establishes *where* the loss lands;
it does not ask whether the target set was simply harder. The nearest published
work, [Causal Attribution of Model Performance Gaps](https://arxiv.org/abs/2512.09094),
answers a related question with a causal graph and Shapley values over
mechanisms — heavier machinery and stronger assumptions than a stratified
comparison. That is a thin slice, and it is a methods note at best.

### The finding that actually matters here

**Four candidate contributions, four prior-art searches, four already in the
literature** — the duplication, the leakage effect, the transfer failure, and
now the failure's shape. Each took a single search to retire. Two of them were
written up in this repository as findings before anyone looked.

That pattern is itself the result: **breast-ultrasound segmentation is a
saturated, fast-moving, well-resourced area**, and the probability that a
single student on a CPU-only laptop finds an open problem in it that survives
one search is low. Continuing to hunt there is not a plan.

### Consequences

* The README's "what is actually new" list drops to one item and says so.
* **No further gap-hunting in BUS segmentation.** If this project is to carry a
  contribution, the candidate is its research *infrastructure* — provenance
  enforced as a type, a claim register that records failures, and a
  reproduce-and-diff harness that checks the documented numbers against
  regenerated ones. Those address a real and poorly served problem (published
  figures not being traceable to the code that produced them) and they are the
  parts of this repository with no equivalent found in any search so far. That
  is a software and research-practice contribution, not a medical-imaging one,
  and it should be claimed as such or not at all.

  A search for prior art on that angle found provenance-capture tooling
  (MLProvLab, ProvBook, mlflow2prov, yProv4ML) that records *what ran*, and a
  2026 position paper — [Computer Science Conferences Should Require
  Nonrepudiable Experimental Results](https://arxiv.org/pdf/2605.08586) —
  arguing that artifact evaluation checks whether code runs, **not whether it
  produced the reported numbers**, and calling for attestations binding results
  to the computation. No tool was found doing the narrow thing
  `scripts/verify_results.py` does: diff a paper's committed figures against
  regenerated ones. The idea is therefore published as a *proposal*; this
  repository holds a small working instance of it. An existence proof, not an
  invention, and it must be claimed that way.
* The process lesson from ADR-0037 is now recorded for the third time. It is
  no longer a lapse; it is a standing requirement: **search before measuring,
  not before presenting.**

---

## ADR-0051 — The verifier becomes a tool, and gains the half that was missing

**Date:** 2026-12-23
**Status:** Accepted

### Context

ADR-0050 concluded that this project's research contribution is retired and
that its remaining candidate is its verification machinery. A candidate that
lives as a 120-line script with the project's own paths baked into it is not a
candidate. It was also only half the check.

### What was missing

`scripts/verify_results.py` compared a regenerated result against the committed
one. That answers "does the code still produce this file?" It does not answer
"is the number in the README the number the code produced?", and the second is
the question a reader actually has. A figure is typed into prose once and then
outlives several revisions of the experiment behind it. This project twice
published a claim it had to retract (ADR-0049, ADR-0050) and a re-run check
would have caught neither.

### Decision

`tools/reprodiff`: a dependency-free package, Python 3.11 standard library
only, with two commands.

* `verify` — re-run each declared experiment, diff the fresh result against the
  committed one.
* `cite` — resolve each declared citation (`document`, `source`, `path`,
  `display`) and require the rendered text to be present in the document.

What is checked is declared in `reprodiff.toml` at the project root, not in
code: the tool knows nothing about Q-DendriTwin, and a reader can see what is
verified without reading Python. `scripts/reproduce.ps1` is now a thin wrapper
and `scripts/verify_results.py` is deleted.

### Two things the tests found that the script got wrong

1. **A non-writing experiment passed.** If an experiment silently stopped
   writing one of its outputs, the committed file was still sitting there and
   was compared against itself — a pass, in exactly the case the tool exists to
   catch. Outputs are now deleted after being stashed, so the fresh result must
   be a file the experiment actually wrote.
2. **Negative list indices were refused.** The bounds check allowed them and
   the path grammar did not, so `dice_ci[-1]` — the natural way to cite a
   confidence interval's upper bound — failed. Fixed in the grammar.

### State

101 tests. The restore is the safety-critical part, not the comparison: a
broken restore corrupts the thing being checked, so `TestPreserved` covers
overwrite, delete, exception mid-run, files that did not exist, and name
collisions between experiments. Verified end to end on this project: 5 of 5
experiments reproduce, 13 of 13 cited figures hold, and the negative control
(falsifying one README figure) is caught with exit 1.

### Consequences

* **The honest claim is bounded**, and `tools/reprodiff/README.md` bounds it in
  a Non-goals section: this is not tamper-evidence, it does not verify the
  environment, it does not find figures in prose by itself, and it cannot tell
  you how many figures are undeclared and therefore unchecked. It is the cheap
  version of what [nonrepudiable experimental
  results](https://arxiv.org/pdf/2605.08586) calls for, not a substitute.
* 13 citations are declared. Every other figure in the documentation is
  unchecked, and the tool cannot say how many that is — a real limitation, not
  a to-do that can be quietly closed.
* The package is self-contained and can be lifted into its own repository
  without touching this one.

---

## ADR-0052 — BUSI's licence resolves, and a published letter lists defects this project never accounted for

**Date:** 2026-12-24
**Status:** Accepted

### Context

Two open items were closed by one search: the BUSI licence, unverified at the
publisher since ADR-0034, and the question of who else had found the
duplication. Both answers arrived together, and the second is far more
consequential than the first.

### The licence resolves

The BUSI data article — Al-Dhabyani, Gomaa, Khaled & Fahmy, *Dataset of breast
ultrasound images*, Data in Brief 2020;28:104863, DOI
10.1016/j.dib.2019.104863 — is published open access by Elsevier **under CC BY
4.0**, stated in the article's own header. ADR-0034 refused to assert this from
memory, which was correct; it is now verified at the publisher rather than at a
mirror.

**The mirrors disagree with each other and with the publisher.** The Kaggle
copy is labelled CC0 / public domain; the Hugging Face copy this project uses
is labelled CC BY 4.0. A mirror's label is not a licence. The publisher's terms
govern, so **CC BY 4.0 with attribution** is the position, and the open item in
`PROJECT_STATUS.md` is closed on that basis.

### The letter, which matters more

[Pawłowska A, Karwat P, Żołek N. *Letter to the Editor. Re: Dataset of breast
ultrasound images…* Data in Brief 2023;48:109247](https://pmc.ncbi.nlm.nih.gov/articles/PMC10293973/)
(DOI 10.1016/j.dib.2023.109247, PMID 37383756) audits BUSI image by image. It
is the primary source for the duplication finding — ADR-0049 cited only a
dataset card, which cites this. **Sixth prior-art hit; ADR-0050's conclusion
stands and hardens.**

It reports, in the collection of 780:

| defect | count | share |
|---|---|---|
| copies of other images | **155** | 19% |
| **axilla, not breast** | **70** | >8% |
| questionable class label | at least 19 | >2% |
| containing a biopsy needle | at least 7 | — |
| carrying text, overlay, measurement, doppler or pictogram marks | 529 affected rows tabulated | — |

It also reports **eight benign–malignant cross-class cases** — the figure this
project measured independently as "8 groups span classes" — and visible
disagreement between the ground-truth masks of images that are copies of each
other. Its conclusion: removing the listed inaccuracies leaves **at most 529
images**, and **399** once annotated images are excluded too.

### What this costs this project

Three of those defects were never accounted for here, and the first is not
cosmetic:

1. **70 axilla images.** The segmenter and the classifier were trained and
   evaluated on a dataset in which more than 8% of frames are **not breast
   tissue**. Every Module 1 figure in this repository — Dice 0.718, the
   external 0.578, the dendritic comparison, the rule fidelity — was computed
   over data containing them. None of those numbers is retracted, because the
   letter does not make them wrong; it makes them figures about a dirtier
   dataset than this project said it was using.
2. **At least 19 questionable labels**, in a classification task whose measured
   accuracy is 0.806 against a 0.674 base rate. Nineteen of 780 is inside the
   margin this project reports.
3. **Mask disagreement between duplicate pairs**, which bears directly on the
   deduplication work: the project treated a duplicate group as one lesion with
   one truth, and the letter shows the truths within a group differ.

This project's own deduplication measured 174 redundant of 780 (22.3%) by
perceptual hash against the letter's 155 (19%) by geometric-transform matching.
Different methods, same order, and the letter's is the more careful.

### Decision

* **Document the defects; do not quietly re-run.** Re-training on the letter's
  529- or 399-image subset would change every Module 1 figure in this
  repository and every document that quotes one. That is a real piece of work,
  it is scoped in `PROJECT_STATUS.md`, and it is **not** done. Claiming the
  current numbers were computed on clean data would be the fabrication; saying
  which defects they contain is the honest alternative available today.
* **Cite the letter as the primary source** for the duplication finding in
  `docs/EXPERIMENTS.md` and ADR-0049, in place of the dataset card.
* **Record what has not been checked**: the letter's supplementary CSV
  (Mendeley Data, DOI 10.17632/k8t3gnx9h6.1) maps every flagged image to its
  original filename. It has not been downloaded, so this project cannot
  currently say which of its own 780 files are the 70 axilla frames, and
  therefore cannot quantify their effect. That is the next step, not a
  conclusion.

### Consequences

* `docs/DATA_PROVENANCE.md` and the API's own note must stop implying the
  dataset is merely small and single-centre. It is also **known-dirty, in
  print, since 2023**.
* The honest framing of this project's deduplication work weakens again: it
  independently reproduced part of a published audit it had not read, using a
  blunter method, and missed the defects that audit considered worth listing
  alongside the duplicates.
* **Searching before measuring would have found this letter in one query.** It
  is linked from the dataset card the project already used. That is the third
  distinct occasion this lesson has been recorded (ADR-0037, ADR-0049,
  ADR-0050) and the first on which it cost the project a data-quality problem
  rather than only a novelty claim.

---

## ADR-0053 — The published defects mapped onto our own files, and the residual leakage that found

**Date:** 2026-12-24
**Status:** Accepted

### Context

ADR-0052 recorded that BUSI carries defects published in 2023 and that none of
them were excluded here. It could not say *which* of this project's 780 files
were affected, because the supplementary CSV had not been downloaded. "Trained
on a dataset with known defects" is a weaker and less useful statement than one
that counts them, and the gap was listed as the most consequential open item.

The CSV (Mendeley 10.17632/k8t3gnx9h6.1, SHA-256 `e3c2abc0…74a4`) has now been
downloaded and joined onto the split record in
`experiments/e10_busi_defect_mapping.py`.

### The join is verified, not assumed

A mis-parse here would produce confident numbers about the wrong files, so the
experiment proves its own fidelity before reporting anything:

- **All 780 names match.** The audit covers the whole dataset and every name
  resolves to one of this project's files, so the two file sets have not
  drifted.
- **Table 3 of the letter is reproduced cell by cell** — all twelve, plus the
  529 remaining. That required discovering the letter's accounting rule: its
  categories are *disjoint*, in the precedence axilla > needle > multiclass >
  duplicate. This is why the letter's headline "155 copies" is smaller than
  the 193 images that are in fact redundant copies: an image that is both a
  duplicate and an axilla frame is counted only once, under axilla. Both
  figures are now reported, each labelled with its definition.

The experiment raises `SystemExit` rather than writing a result if either check
fails.

### What is affected, and where it landed

| As published | n | train | val | test |
|---|---|---|---|---|
| duplicate | 155 | 93 | 31 | 31 |
| axilla | 70 | 52 | 11 | 7 |
| multiclass | 19 | 15 | 2 | 2 |
| needle | 7 | 3 | 2 | 2 |

Counting with overlap instead, 193 images are redundant copies, 96 carry a
clinical objection and 235 carry a burned-in annotation. **Applying the
letter's exclusions would leave 529 images, 306 of them in this project's
training set — 65.2% of what the served checkpoint actually learned from.**

Seven axilla frames, two needle images and two questionable labels sit in the
held-out test set, so a part of every reported test figure was computed on
images that are not what they claim to be.

### The finding that matters: the group-aware split leaked anyway

This project splits group-aware, using its own `dct-phash-64` duplicate groups
at Hamming threshold 6, precisely so that a duplicate cannot sit on both sides
of the train/test boundary (ADR-0046). Measured against the manual audit, that
detector achieves **100.0% precision and 91.3% recall**: every pair it flagged
is a real duplicate, and it missed 30 images the audit caught.

The misses are not harmless. **Three audit duplicate groups span this
project's train and test sets** — `malignant (39)`/`(42)`, `(98)`/`(99)` and
`(128)`/`(129)` — because the detector that defined the groups never saw those
pairs, so the protection did not apply to them. Seven groups span some split
boundary; three span the one that matters.

**Consequence: the held-out figures in this project were computed on a test
set in which 3 of 155 images (1.9%) have a near-duplicate in training.** The
effect is small and is almost certainly smaller than the ±0.05 confidence
interval on Dice, but it is real, it was not known when those figures were
reported, and it is exactly the contamination this project criticised the
benchmark for. Nothing has been re-run or re-split: the figures stand as
reported with this caveat attached to them, because silently re-running an
experiment after seeing its flaw is how a result gets laundered.

### Consequences

- The project can now state precisely what it trained on, instead of gesturing
  at a published correction.
- A genuine methods note falls out of it, and unlike the four retired
  candidates this one survives because it is a measurement nobody else could
  make: **perceptual hashing at this threshold recovers 91.3% of an expert
  manual duplicate audit with no false positives** — useful to anyone
  deduplicating a medical imaging benchmark, and a calibration of the method
  this project already relied on.
- It is also a limit on that method. 91.3% recall sounds strong until it puts
  three near-duplicate pairs across the boundary it was deployed to protect.
  An automated detector is a filter, not a guarantee, and a group-aware split
  is only as good as the groups.
- Re-training on the 529-image clean subset is the obvious next experiment. It
  is not done here: it would change the served checkpoint, and the point of
  this ADR is to record what the existing figures rest on.

---

## ADR-0054 — Retraining on the clean subset: data quality helps, and the obvious comparison would have lied

**Date:** 2026-12-24
**Status:** Accepted

### Context

ADR-0053 counted what BUSI's published defects cost this project: 52 axilla
frames in the training set, 155 duplicates across the collection, and three
audit duplicate groups straddling its own train/test boundary. The obvious
next step is to retrain on the subset the 2023 letter would keep and see
whether the model improves.

The obvious next step is also a trap. The clean subset is the *smaller*
subset — 318 training images against 469 — so a straight comparison against
the existing model confounds data quality with data quantity, and either
outcome would be unsupported. A worse clean model would not show that cleaning
hurts; a better one would not show that cleaning helps.

### Design

Three arms, scored on the **same 105 clean, group-disjoint test images**:

| Arm | Training set | Role |
|---|---|---|
| `clean` | 318, audit exclusions applied | the treatment |
| `control` | **318**, drawn unfiltered (115 defective) | isolates quality from quantity |
| `served` | 469, unfiltered | reference, not a control |

`clean` against `control` is the comparison that means anything: identical
training-set size, identical held-out images, differing only in which images.
Differences are paired per image with a bootstrap interval and an exact
Wilcoxon signed-rank test.

Splits group on the **union** of this project's `dct-phash-64` groups and the
audit's duplicate groups. Using either alone is what let three pairs through in
ADR-0053: the hash missed them, and the audit does not cover near-duplicates
the hash catches. Merging collapsed 606 phash groups to 587 — the audit's own
count.

### The served arm is contaminated, and the experiment now says so itself

The served checkpoint scores **0.7859** on this test set, far above either
trained arm. That number is worthless: its training split was drawn before this
test set existed, so nothing ever stopped them overlapping, and it in fact
**trained on 64 of the 105 images it was scored on**. What looks like the best
model is a model reciting.

This was caught by checking, not by foresight — the arm was built and run
before anyone asked whether its training set intersected the new test set.
`e12_clean_vs_dirty.py` now takes each arm's training manifest, computes that
intersection, prints `CONTAMINATED` beside any arm with a non-empty one, and
**refuses to compute a comparison against it**, recording the refusal and its
reason in the result. The protection is in the tool rather than in a reviewer's
memory, which is the only place it is reliable.

It is worth keeping as a measurement in its own right: a model evaluated 61% on
its own training images scores 0.095 Dice above an honestly held-out model
trained on the same kind of data. That is the size of the effect this project
has been criticising BUSI for, reproduced inside its own results.

### Result

**Cleaning the data helps, with size held constant:**

| Arm | Dice on the shared test set |
|---|---|
| `clean` | 0.6912 [0.6336, 0.7447] |
| `control` | 0.6582 [0.5980, 0.7136] |

`clean − control` = **+0.0329** [+0.0046, +0.0648], Wilcoxon *p* = 0.030,
better on 53 of 105 images and worse on 35.

The interval excludes zero, so the effect is real at this sample size, and it
is small: about a third of the 0.095 that contamination alone was worth on the
served arm. Removing 36% of the training images as defective buys back 0.033
Dice. That is a worthwhile trade for honesty and a poor one for accuracy, and
both halves of that sentence are the finding.

### Consequences

- **The served checkpoint is unchanged.** `m3_segment.py` gained `--manifest`,
  `--checkpoint`, `--out`, `--experiment`, `--trained-on` and `--dataset-note`,
  all defaulting to its previous behaviour, so the arms train to
  `D:/qdt/models/arms/` and every existing cited figure still stands. Swapping
  the served model is a separate decision and is not taken here.
- **The 0.718 headline is not comparable to any number in this ADR.** It was
  measured on the old 155-image test set, which contained duplicates of its own
  training images. The clean arm's 0.691 is measured on a test set built to
  exclude exactly that. Lower is not worse; it is honest.
- The clean test set is 105 images against 155, so intervals here are wider. A
  true difference smaller than about 0.03 would not be detected, and this ADR
  says "not detected at this sample size" rather than "no difference".
- Both arms were trained once, at one seed. A seed sweep would narrow the
  interval on the +0.0329 and is not run; the paired design already removes the
  largest source of variance, which is the test images themselves.

---

## ADR-0055 — Serving the clean-subset pipeline as v2, and why it is a pipeline rather than a file

**Date:** 2026-12-24
**Status:** Accepted

### Context

ADR-0054 trained a segmenter on the subset of BUSI that survives the 2023
audit, and showed that cleaning the data is worth +0.0329 Dice with
training-set size held constant. The decision taken here is to put that model
in front of the application.

### It is not a file swap

The classifier is trained on **the segmenter's own predicted masks** —
condition C of ADR-0017, chosen because that is what the deployed pipeline
actually supplies. Its feature scaling is calibrated against the mask
distribution one specific U-Net produces. Pointing the application at a new
segmenter while keeping the old classifier would leave the classifier
correctly loaded, raising no error, and quietly wrong: its inputs would have
shifted underneath its calibration.

So four artefacts move together, and all four were rebuilt from the clean arm:

1. `unet_busi_v2.onnx` and its sidecar — exported from the clean checkpoint.
2. `e13_ablation_v2.json` — condition-C calibration recomputed against the
   clean segmenter's masks on the clean split.
3. `dendritic_rules_v2.npz` — the classifier retrained on those masks.
4. The application pointed at (1) and (3) together.

### What the v2 pipeline measures

| | v1 | v2 |
|---|---|---|
| segmentation Dice | 0.718 on the old test set | 0.6912 on the clean one |
| classification accuracy | 0.806 [0.736, 0.876] | **0.890 [0.824, 0.945]** |
| ROC AUC | — | 0.954 |
| rules served | 1 | 2 |
| uncapped rule fidelity | 0.938 | **1.000** (19 literals) |

**These columns are not directly comparable and the table should not be read
as a win.** v1's figures were measured on a test set that contained
near-duplicates of its own training images (ADR-0053: 1.9% leaked, and for the
105-image clean test set the v1 segmenter had trained on 64 of them). v2's were
measured on a test set built from merged phash-and-audit groups, which it
genuinely held out.

What can honestly be said is narrower and still sufficient: **v2 scores 0.890
on the 91 lesion-bearing scans of a test set it did not see, where v1 scored
0.806 on one partly made of its own training data.** The more trustworthy number is also the higher one. The
two test sets differ in difficulty in ways not measured here — removing axilla
frames and needle images changes the mix — so the gap itself is not an effect
size.

### Reversible by configuration, not by editing code

`segmenter_name` and `classifier_name` are now settings with the `QDT_` prefix,
defaulting to the v2 artefacts. Serving v1 again needs no code change:

```powershell
$env:QDT_SEGMENTER_NAME="unet_busi_v1.onnx" ; $env:QDT_CLASSIFIER_NAME="dendritic_rules_v1.npz"
```

`/ready` resolves the artefact list from those settings per request. Frozen as
a literal it reported the v1 filenames as present while the application loaded
v2 ones — a readiness check unable to see what it was checking.

Every v1 artefact remains on disk. Nothing was overwritten.

### Consequences

- **Every figure in this repository attributed to the served model now
  describes v1, not what is served.** They are not deleted or silently
  rewritten: ADR-0053 and ADR-0054 explain why v1's numbers are flattered, and
  the documents now say which model each figure belongs to.
- The experiment scripts `m3_segment.py`, `m3_onnx_export.py`,
  `m3_busi_ablation.py` and `m3_busi_checkpoint.py` gained arguments for their
  inputs and outputs, every one defaulting to the previous behaviour, so each
  still reproduces its committed result when run with no flags.
- `m3_onnx_export.py` also writes a parity record, which the first v2 export
  overwrote with v2's numbers before that path was parameterised. It was
  regenerated from the v1 checkpoint; only its latency figures differ from the
  committed version, and latency is already in reprodiff's ignore list as a
  property of the machine.
- v2 is trained on 318 images against v1's 469. It is the better-evidenced
  model, not the better-resourced one, and the honest summary of this project's
  Module 1 remains that it is a research demonstration trained on one public
  dataset from one centre.

---

## ADR-0056 — The clean-subset advantage reverses under domain shift, and ADR-0055 was decided on the wrong evidence

**Date:** 2026-12-24
**Status:** Accepted — supersedes the serving decision in ADR-0055

### What was tested

ADR-0055 served the clean-subset pipeline and recorded, as the most
informative experiment left in Module 1, that it had never been tested on
another centre. That test has now been run: both checkpoints over the same
1,875 BUS-BRA images, at threshold 0.6 for both — selected on BUSI validation
and carried over unchanged, never re-tuned on BUS-BRA.

### Result

Paired on the image, v2 minus v1:

| | external Dice | lesion missed entirely |
|---|---|---|
| v1 (469 images, unfiltered) | 0.5777 | 11.31% |
| **v2 (318 images, clean) — served** | **0.5145** | **14.83%** |
| difference | **−0.0632** [−0.0756, −0.0506], p < 1e-6 | +3.5 points |

1,051 images worse, 651 better, 173 tied. **The model this project chose to
serve is the worst of the two on the only measurement that speaks to
generalisation.**

### The decomposition, which is the actual finding

v1 and v2 differ in two ways at once — cleanliness *and* training-set size
(469 against 318) — so the paragraph above cannot attribute the drop. The
size-matched control from ADR-0054 separates them. All three were run over the
same external images:

| arm | train | external Dice | missed entirely |
|---|---|---|---|
| v1 | 469, unfiltered | 0.5777 | 11.31% |
| **control** | **318, unfiltered** | **0.6165** | **4.69%** |
| clean (v2) | 318, clean | 0.5145 | 14.83% |

**Cleanliness at fixed size — clean minus control: −0.1020
[−0.1138, −0.0903], Wilcoxon p < 1e-6, 1,111 worse / 646 better.** Removing the
defects published in 2023 costs a tenth of a Dice point on another centre's
scans and **triples** the rate at which the lesion is missed outright, from
4.69% to 14.83%.

On held-out BUSI the same comparison gains **+0.0329** (ADR-0054). **The sign
reverses and the magnitude triples.** A result measured inside one dataset said
cleaning the data helps; measured across centres it says the opposite, by three
times as much.

### What this probably means, stated as a hypothesis and not a finding

The excluded images are not noise drawn at random. They are axilla frames,
needle images and atypical or questionably labelled lesions — disproportionately
the *hard and unusual* part of the distribution. Removing them narrows the
training distribution toward canonical BUSI appearance, which is exactly the
thing that does not transfer. On this reading the defects were acting as
accidental augmentation, and the audit's exclusions, which are correct as
dataset criticism, are harmful as a training recipe.

This is untested. It predicts that excluding duplicates alone (a genuine leakage
fix) should not hurt transfer, while excluding axilla and atypical frames
should. Separating those two is the obvious next experiment and has not been
run.

### Threats to this conclusion, not dismissed

- **The threshold is shared but may not suit both models.** 0.6 was selected on
  each model's own BUSI validation split. v2's higher empty rate could partly be
  a model whose probabilities sit lower meeting a threshold that is too high for
  it on external data. Re-tuning on BUS-BRA would destroy the held-out property
  and has not been done; this caveat therefore stands unresolved.
- **control versus v1 is confounded** (+0.0388 [+0.0265, +0.0516]). Those two
  differ in size, split and seed at once, so the fact that 318 unfiltered
  images beat 469 is suggestive — plausibly because v1's extra images are
  largely duplicates, adding overfitting pressure and no information — but it is
  not a controlled result and is not claimed as one.
- **One external dataset, one seed per arm.** The clean-versus-control contrast
  is properly controlled for size, split and protocol, but a seed sweep would
  narrow it and has not been run.

### Consequence for what is served

ADR-0055 chose v2 on internal evidence, having stated plainly that external
evidence did not exist. It now does, and it points the other way. The serving
decision is therefore reopened rather than defended: **the project's own
criterion — that external generalisation is what matters for a diagnostic
tool — selects against the model currently in front of the application.**

The swap was built to be reversible by configuration for exactly this reason
(ADR-0055), so acting on this costs nothing but a decision:

```powershell
$env:QDT_SEGMENTER_NAME="unet_busi_v1.onnx" ; $env:QDT_CLASSIFIER_NAME="dendritic_rules_v1.npz"
```

What this episode records, and the reason it is written down rather than
quietly corrected: **a model was promoted on an internal improvement that did
not survive contact with another centre.** That is the single most common way a
medical-imaging result fails to replicate, this project reproduced it on
itself in one afternoon, and the only reason it was caught is that the external
test was run before the result was presented rather than after.

---

## ADR-0057 — Reverting to v1, and what the round trip cost

**Date:** 2026-12-24
**Status:** Accepted — reverses the serving change in ADR-0055

### Decision

The application serves `unet_busi_v1.onnx` and `dendritic_rules_v1.npz` again.
ADR-0055 put the clean-subset pipeline in front of it; ADR-0056 measured that
pipeline on another centre and found it worse than what it replaced. The model
that generalises less badly is served, and neither generalises well.

The change is two default strings, because ADR-0055 made the artefact names
configuration rather than code. That decision was made to keep the swap
reversible and it is the only reason correcting this took a line instead of a
retraining run.

### What is served is not what scores best internally

| | held-out BUSI | BUS-BRA |
|---|---|---|
| **v1 — served** | 0.718 Dice, 0.806 accuracy | **0.5777** |
| v2 — withdrawn | 0.6912 Dice, 0.890 accuracy | 0.5145 |
| control — not built | 0.6582 Dice | **0.6165** |

v1's internal figures are the best of the three and the least trustworthy:
they were measured on a split with three duplicate groups straddling it
(ADR-0053), so 1.9% of that test set has a near-copy in training. **The served
model is therefore the one with the flattered internal numbers and the better
external ones.** Both statements are kept in the interface rather than
reconciled, because the honest summary is that the two measurements disagree
about which model is better and the external one is the one that matters.

### The control arm is probably the best model and is not served

On external transfer the control beats both (0.6165) and misses the lesion
outright least often (4.69% against v1's 11.31%). It is leakage-free and its
internal figure was measured on the honest clean test set. It is not served
because it needs a classifier built against its own predicted masks, and
because the comparison that puts it above v1 is confounded by size, split and
seed at once (ADR-0056). Serving a model on a confounded comparison is the same
mistake as ADR-0055 with a different sign, so it waits for a controlled result.

### What this round trip actually produced

Nothing shipped and two things were learned, which is a fair trade:

1. **Cleaning a dataset's published defects can make a model generalise worse.**
   Measured, size-controlled, and the opposite of what this project assumed
   (ADR-0056). This is a finding, not a setback.
2. **An internal improvement is not evidence for a serving decision.** ADR-0055
   recorded that external evidence did not exist and promoted the model anyway,
   on a +0.0329 internal gain that turned out to be −0.1020 externally. The
   order was wrong: the external test cost 26 seconds and should have run
   before the swap, not after it.

The e2e fixture for the unlocalisable scan has also been moved to an image both
checkpoints miss. It was pinned to v1's failure, chased v2's, and will now
survive a swap in either direction — a test that encodes one model's weakness
breaks every time the model improves.

### Consequence

- `QDT_SEGMENTER_NAME` / `QDT_CLASSIFIER_NAME` still select either pipeline; all
  v1 and v2 artefacts remain on disk.
- Every figure attributed to the served model in this repository describes v1
  again, and the interface says so.
- The open question is no longer "is the clean model better" but **"which
  exclusions hurt"** — duplicates are a genuine leakage fix and should be
  harmless, while axilla and atypical frames are the suspected cause. That
  experiment is specified in ADR-0056 and has not been run.

---

## ADR-0058 — The reconstruction fills enclosed holes, and now says so

**Date:** 2026-12-24
**Status:** Accepted

### Context

Auditing the mesh pipeline against the twin directive's degenerate-input list
turned up a case no test covered: a region with **enclosed background** — an
anechoic centre, as a cyst segments. `trace` follows outer contours only and
`ear_clip` triangulates a ring as a simple polygon, so the hole is filled and
the surface shows solid tissue where the mask says there is none.

Demonstrated rather than reasoned about: a synthetic annulus of 596 mask
pixels triangulates to 740 px², against 793 px² for the filled disc. The hole
is gone.

This matters because **solid against cystic is a primary discriminator in
breast ultrasound reporting**. Filling a cyst is a misrepresentation of the
finding, not a simplification of its shape.

### How much it actually matters here, measured

| masks | affected | worst case |
|---|---|---|
| BUSI ground truth, benign | 11 of 437 (2.5%) | **0.1%** of cross-section |
| BUSI ground truth, malignant | 17 of 210 (8.1%) | 0.0% |
| **served model's predictions** | **6 of 78 (7.7%)** | **0.2%** of cross-section |

**The defect is real and its magnitude on this dataset is negligible.** These
are one- and two-pixel pinholes — annotation noise and threshold speckle — not
annotated cyst centres. BUSI's masks are hand-drawn solid outlines; nobody
marked a fluid-filled middle. No scan in this dataset is materially
misdrawn.

It is recorded anyway, for two reasons. A dataset whose annotations *do* mark
anechoic centres would hit this immediately and silently. And a figure of 0.2%
is only reassuring because it was measured; before this audit the number was
unknown, and "the geometry looks right" was carrying it.

### Decision

Count holes, disclose them, do not pretend to render them.

`RegionsData` gains `holes_found`, `holes_area` and a `holes_note` stating
plainly what the surface does with them — carried in the response rather than
left in a document, for the same reason the stiffness sentence is (ADR-0029).
Rendering them properly needs triangulation of a polygon with holes, which this
pipeline does not do and which is not worth building for a 0.2% effect.

Holes inside regions dropped below the size floor are not counted: the surface
does not render those, so it does not misrepresent them.

### Implementation note worth keeping

The first version flood-filled the background inward from the frame border in a
Python loop. Correct, and it cost **153 ms on a 598×449 mask — 31% of the whole
twin build**. Rewritten to label the background and discard border-touching
components, then cropped to the region's own bounding box and padded with one
ring of background, it costs **25 ms, 6.9% of the build**. The crop is what did
it: only a region's own bounding box can contain a hole of that region, so
labelling the rest of the frame was pure waste.

Padding with background is what keeps "touches the border" meaning "reaches the
outside" after cropping.

### Consequences

* 10 new tests, including one that asserts the surface *does* overstate a ring.
  If hole-aware triangulation is ever written that test fails, which is the
  correct signal: fix the note, keep the count.
* `holes_found` is reported for every twin, zero included, so a solid lesion
  says so rather than being silent.
* The twin build got measurably faster as a side effect of making it honest.

---

## ADR-0059 — The twin viewport becomes a workspace, and the presets are an accessibility fix

**Date:** 2026-12-24
**Status:** Accepted

### Context

The viewport drew geometry and allowed orbit, zoom and nothing else. Its own
source carried the admission: *"OrbitControls is a pointer interaction, so the
view cannot be rotated from the keyboard."* Stated honestly and left standing.

### Decision

A control strip above the canvas: four camera presets, wireframe, frame-outline
visibility, an opacity slider, reset, expand, and click-to-select on a region
with an inspector beneath.

**The presets are the keyboard route.** A preset is a button, so it is
focusable, pressable with Enter, and announces its state with `aria-pressed`.
That turns "the view cannot be changed from the keyboard" into "the view can be
changed from the keyboard, to four useful positions" — which is a larger gain
than the convenience of a shortcut to a side view.

### Choices that are about honesty rather than ergonomics

* **The default stays three-quarter.** Face-on, the slab could pass for a
  photograph of a lesion, which is the single most misleading thing this
  viewport could show. `front` is available and is not the default. A test
  asserts this, because it is the kind of default that gets "tidied" later.
* **Side view earns its place** by making the invented thickness unmistakable:
  edge-on, the object is visibly a slab, and no caption works as hard.
* **Selection dims the others rather than tinting the chosen one.** The surface
  colour *is* the curvature scale — the one quantitative thing this viewport
  encodes — and overpainting it to signal a UI state would destroy a reading to
  carry a highlight.
* **Opacity cannot reach zero.** At zero the lesion disappears while every
  figure beside it still says the geometry is drawn. The floor is 0.15.
* **The inspector reports pixels and counts, never millimetres.** BUSI ships no
  pixel spacing, so no physical area can be derived; the panel says that rather
  than printing a plausible number with an invented unit.

### Controls in the panel surface, not floating on the canvas

Overlaid controls have to fight the scene for contrast, and the usual remedy is
a translucent blurred pill — the glassmorphism the design direction rules out.
A strip in the panel's own surface needs no scrim, reads in both themes, and
does not cover the geometry it exists to change.

### A crash found by looking at the console

`CAMERA_PRESETS[preset].direction` returns `undefined` for an unknown name, and
reading through it throws *inside* the react-three-fiber render loop, which
unmounts the canvas: the entire viewport blanks because one control held a
stale value. Seen for real during a hot reload. Resolved through
`presetDirection`, which falls back to the default. A persisted or
URL-supplied view would have reached the same state with no dev server
involved.

### Consequences

* 19 unit tests on the state machine, 7 browser tests on the wiring. The split
  is deliberate: jsdom has no WebGL context, so the viewer never mounts there
  and the unit tests can only cover logic kept outside it.
* `prefers-reduced-motion` is answered by `shouldAnimateCamera`, in place for
  the animated transitions Milestone F will add. Today every camera move is
  instant, so there is nothing yet for it to suppress — it is wired and
  tested rather than claimed to be doing work.
* Still missing, and not claimed: the source image beside the reconstruction,
  contextual annotations in the scene, and lighting controls.

---

## ADR-0060 — The source frame sits beside the reconstruction, and it is the uploaded bytes

**Date:** 2026-12-24
**Status:** Accepted

### Context

Module 4's viewport showed generated geometry with nothing on screen to check it
against. Every number beside it — surface error, triangles, curvature — describes
the *geometry*, not its agreement with the scan. A reader was being asked to
accept a shape on the platform's word.

The caption said the depth was invented, which is true and was never the weak
point. The weak point was the outline: traced, simplified, triangulated, and
presented without the grey it came from.

### Decision

The ultrasound frame is drawn beside the viewport, with this run's predicted mask
over it and a toggle to lift the mask off.

**The bytes are the reader's own file**, carried through `ScanState.sourceUrl` as
a local object URL, not re-fetched from the API. A re-encode of their image is a
different thing to be judging a boundary against. This matches the reasoning
already in `ScanView` and makes it apply where the claim is largest.

**The mask lifts off.** An outline that is always on is an outline nobody checks,
and here the reader is being asked to accept a shape rather than a figure. With
the overlay off they can see the hypoechoic region and judge the boundary for
themselves.

### Why `ScanState` and not a new endpoint

The seam between Module 1 and Module 4 already exists and already carries exactly
this: what the segmenter produced for the twin to reconstruct from. Adding
`sourceUrl` and `maskUrl` to it keeps one answer to "what is this twin built
from". A second endpoint serving the stored scan would have introduced a second
answer that could disagree with the first.

`maskUrl` is typed non-null on the `ready` variant, because `ready` *means* a mask
was written. The type carries the invariant so the twin never re-checks what the
state already promises.

### An ordering that is now load-bearing

`DiagnosticsPanel.pick` publishes `{ status: 'none' }` before revoking the object
URL. That was incidental; with the twin reading the same URL it is required.
Reversed, the twin holds a revoked blob for one render and shows a broken image
exactly where the source frame belongs. Both ends now say so in a comment, and an
end-to-end test asserts the `src` is still a `blob:` URL.

### Proportion

The viewport keeps the room; the frame is a narrow column beside it, stacking
below on a narrow screen. Equal halves would read as two renderings of equal
standing, and they are not: one is measured, the other is generated from it.

### Consequences

* 4 new browser tests (15 on this panel, 32 in the suite). One asserts the source
  is a blob rather than a fetched path, which is the part most likely to be
  "simplified" later into a re-fetch.
* The `no_mask` state carries `sourceUrl` but does not yet render it. Showing a
  reader the frame their scan produced nothing from is worth doing and is not
  done.

---

## ADR-0061 — Molecular structures are computed offline and drawn as what they are

**Date:** 2026-12-24
**Status:** Accepted

### Context

Module 3 ranked compounds and showed them as a table of SMILES strings. The
SMILES is the real structure, but ninety characters of it is not something a
reader can look at and judge. The module needed to draw molecules.

### Where the coordinates come from, and why not elsewhere

Three options were available.

**Compute per request with RDKit.** Rejected: RDKit is not in the serving
environment (ADR-0002), and putting it there to embed a molecule inside an HTTP
handler repeats the mistake the recorded screening run already avoids.

**Parse SMILES and lay it out in the browser.** Rejected, and this is the
important one: it means writing a chemistry toolkit in TypeScript, and a parser
bug does not produce a visible error. It produces a *different molecule*, drawn
confidently. "Do not invent molecular structures" is not satisfied by code that
only invents them sometimes.

**Embed once, offline, record the result.** Chosen. `experiments/m6_conformers.py`
runs in the training environment, embeds all 56 compounds across the three
rankings with ETKDGv3, relaxes with MMFF94, and records coordinates and bonds.
All 56 embedded and all converged. The run is registered with reprodiff and a
rerun is byte-identical.

### What a conformer in this file is, and is not

One low-energy conformer from a force field. Not a crystal structure, not an
NMR ensemble, not a docked pose — **nothing in this project has ever been docked
against BACE1 or any other protein**, and a 3D molecule shown beside a named
protein target invites exactly that reading. The API says so on every structure,
and a test asserts the word "docked" appears in the note.

Coordinates are labelled as computed. Atoms and bonds are not ours: they are the
structure recorded in the source dataset, unaltered.

### Drawing decisions that carry meaning

* **CPK colouring, not the house palette.** Oxygen red and nitrogen blue are a
  century of convention. Recolouring them to harmonise with a teal interface
  would make the structure less legible to the only people qualified to check
  it. This is the one place in the product where the design system yields.
* **Selection grows the atom rather than recolouring it**, for the same reason
  the twin dims instead of tinting: the colour already says which element this
  is, and overwriting that to carry a UI state destroys the reading.
* **Higher bond orders are drawn thicker, not as parallel sticks.** Parallel
  sticks need a reference plane per bond that the structure does not specify.
  Aromatic bonds sit between single and double, which is what an aromatic bond
  is, rather than being rounded to either.
* **Hydrogens are omitted**, as is conventional, and the panel says so. The
  heavy-atom skeleton is complete.
* **Descriptors are DERIVED and carry units only where units exist.** cLogP is a
  log ratio and donor counts are counts; inventing units for them would be the
  error ADR-0059 refuses in Module 4.

### Instanced meshes, because of the hardware

A 53-atom molecule is 110 meshes drawn naively. Grouped into one instanced mesh
per element plus one for all bonds, it is seven draw calls. On the Intel
integrated graphics this project targets that is the difference between a still
viewport and a warm laptop. `placeBond` returns null for a zero-length bond
rather than a NaN direction: a NaN in an instanced transform removes the *entire*
mesh, so one malformed bond would make every stick in the molecule disappear.

### Motion

The turntable is off until pressed and stoppable with the same control. There is
deliberately no `prefers-reduced-motion` check: that setting governs motion a
reader did not ask for, and nothing in this viewport moves until they ask.
Overriding an explicit press with a general preference is the wrong way round.
Nothing else in the module animates.

### Consequences

* 22 unit tests on the geometry, 12 API tests, 11 browser tests.
* `experiments/results/m6_conformers.json` is 259 KB and fetched per compound on
  selection, not with the ranking: 25 structures to draw one is a quarter
  megabyte a reader who opens none should not pay.
* The structure closes when the kernel changes, because each arm ranks a
  different top-25 and a molecule with no row above it has nothing explaining
  why it is on screen.
* Not done: comparing two structures side by side, which Part 4 of the directive
  asks for.

---

## ADR-0062 — The federated run is replayed; the quantum channel is not animated

**Date:** 2026-12-24
**Status:** Accepted

### Context

The directive asks for federated learning and QKD animations. Module 2 had
neither, and the obvious thing to build — photons crossing a channel, packets
flying between nodes — is exactly what the same directive warns against:
animation added to make a screen look busy.

So the question was not "what can be animated" but "what does the recording
actually contain that a still panel cannot show".

### What the recording contains

Fifteen rounds per condition. The panel showed one number from the last of
them. The rounds hold the thing the experiment was built to measure:

| | honest | attacked |
|---|---|---|
| clients accepted each round | 3 | 2 |
| hospital-B | accepted | **refused, every round** |
| bytes per round | 504 | **336** |
| global AUC, round 1 → 15 | 0.8385 → 0.8529 | 0.8301 → 0.8396 |

The payload figure is the part worth having. 336 is exactly two thirds of 504:
the record's own evidence that the gate **withheld** an update rather than
flagging one and passing it on anyway. No prose makes that as plainly as the
number falling by one client's share.

### Decision

Replay the recorded rounds. A new `/federated/progression` endpoint serves the
whole run; the panel steps through it with play, pause, reset and a round
slider. Each client is a row, and an update marker travels its wire only when
that client's update actually crossed. **hospital-B's wire stays empty.**

### Who is refused, and how that is decided

Matched by the name the record's reason string begins with ("hospital-B: refusing
to derive a key from an aborted session..."). Not by position, not by assuming
the attacked client is always the second one.

When a refusal cannot be attributed to a known client, the count is still
reported as unattributed rather than dropped. A round that refused somebody must
never draw as though everyone got through — that is the one failure here that
would look like a working animation.

Client names are parsed from the run's partition description, the only place
they exist. Parsing prose is fragile, so a failure returns no names and the
drawing numbers the clients instead. "Client 2" is honest about knowing only the
count; "hospital-B" when the record never said so is not.

### The quantum channel is deliberately not animated

There is no channel. The BB84 here is a statistical simulation (ADR-0019), and
drawing light in flight between two stations would suggest hardware that does
not exist. The temptation is real enough that a browser test asserts no such
markers appear in the QKD section.

What *is* animated is a decision the simulation genuinely made: a 400 ms sweep
when the gate refuses to derive a key. That CSS had been written in an earlier
milestone and never wired to anything — it is now, and a test asserts it stays
away when a session succeeds, because a failure animation on a successful run is
worse than no animation at all.

### Motion is CSS, not JavaScript

The travelling marker is a transform animation the compositor runs for free.
Driving it from a frame loop would add per-frame work for something the browser
already does, and would need its own `prefers-reduced-motion` handling instead
of inheriting the rule the stylesheet already has. React state changes once per
round, never per frame.

Under a reduced-motion request the marker is **removed rather than frozen** —
the blanket rule in `index.css` collapses animations to nothing, which would
otherwise park it at the start of the wire as a stray dot. It carries nothing
the row does not say in words.

The replay itself is left running on request. Same reasoning as ADR-0061: it
never starts on its own and stops when you press pause, so suppressing
something explicitly pressed would be the wrong way round.

### Consequences

* 15 unit tests on the attribution logic, 16 browser tests including two that
  run under `reducedMotion: 'reduce'`.
* A shared `useReducedMotion` hook, subscribing rather than reading once: the
  setting can change while the page is open.
* `FederatedReplay` is keyed by condition, so switching arms restarts the run.
  Resuming the attacked run at round 11 because the honest one happened to be
  there compares nothing with nothing.
* The segmentation animation Part 5 also asks for is **not** done.

---

## ADR-0063 — One name per control, and the rail gives way before the controls do

**Date:** 2026-12-24
**Status:** Accepted

### Context

Milestone G is the accessibility and visual refinement pass. An automated audit
was added (`@axe-core/playwright`, dev dependency, 3.4 MB) and the result is
worth stating plainly because it is unusual: **zero violations** across WCAG
2.1 A and AA, in both themes, in the empty and populated states.

That is not a vacuous pass. Axe examined real content — 31 rules, contrast
across 162 nodes, button names across 47, `aria-hidden-focus` across 66 — and
returned nothing incomplete. The earlier critique milestones did their job.

An automated pass is a floor, not a verdict. The two defects found here were
both found by hand.

### Finding 1 — one mask, two names

The diagnostics view and the twin's source frame show the same predicted mask
from the same run. They called the control "Show predicted mask" and "Mask
overlay".

The overlay itself had been copied too: the same opacity, the same blend mode
and the same `sepia(1) saturate(6) hue-rotate(120deg)` tint chain, written out
twice. That is how two views of one mask end up disagreeing about what it looks
like — someone adjusts the tint where they are working and never learns there
is a second copy.

Both now come from `components/MaskOverlay.tsx`. The name is **"Show predicted
mask"** in both places: it says what the control does, and it says the boundary
is the model's guess rather than a radiologist's tracing, which the directive
asks for wherever a prediction could be mistaken for ground truth.

The two views keep **separate state**. Turning the mask off in diagnostics must
not blank it in the twin, where it is the evidence the reconstruction was
traced from. Shared component, shared vocabulary, independent controls.

### Finding 2 — the page scrolled sideways on a phone

At 375px the header ran **58px past the viewport** and put the whole document
into horizontal scroll. TypeScript compiled, 248 unit tests passed, 59 browser
tests passed, and the application was awkward to use with one thumb. Exactly
the class of defect the directive means by "do not stop when the build
succeeds".

Fixed by measuring rather than guessing, in four passes: the brand block was
147px, the control cluster 288px, against 359px of usable width.

What gave way, in order of how little it costs:

1. **The provenance button's label** collapses to its icon below 640px. The
   words stay in the DOM as screen-reader text, so the button is still called
   "Provenance key" at both widths — a screen reader hears the same thing;
   only the pixels differ. An `aria-label` would have worked and could drift
   from the visible label; `sr-only` text cannot.
2. **Rail padding and gap** tighten (`px-2`/`gap-2` below 640px).
3. **"Clinical Instrument"**, the widest single item at 118px, is hidden below
   640px. It is a tagline; the four controls beside it are function.

What did **not** give way: the API status pill. Its own contract says a status
never renders icon-only, because meaning must never be carried by hue alone.
Collapsing it to a coloured dot would have saved 78px and quietly bypassed a
documented decision to buy back layout.

### Consequences

* `e2e/accessibility.spec.ts`: 17 tests — axe in both themes and both states,
  landmark and heading structure, focus rings across the first 15 tab stops,
  the vocabulary assertions, and no-sideways-scroll at 375 / 414 / 768 / 1280,
  plus the populated state at 375.
* A test asserts the brand and the full label **return** at 1280, so the narrow
  layout cannot quietly become the only layout.
* The full tab order was walked: 44+ stops, every one focusable with a visible
  ring, none off-screen, panels reached in reading order.
* `@axe-core/playwright` is dev-only and never ships.

### Not done

* Tabbing past the ranked-candidates table costs 25 stops, one per compound.
  Not a violation, and the panel is a named landmark so assistive technology
  can skip it, but a keyboard-only sighted user cannot. A skip link would fix
  it and is not built.

---

## ADR-0064 — A failing GPU must not take the application with it

**Date:** 2026-12-24
**Status:** Accepted

### Context

Milestone H is performance. The directive's instruction was to measure rather
than assume, so this records numbers, and the one defect the numbers found.

### What was measured, and found healthy

**Bundle.** 160 kB gzipped on first load. three.js (943 kB raw / 249 kB gzip)
and the ECharts canvas renderer (532 kB / 180 kB) are already split out and
load only when a 3D view or a chart mounts. `react-router` looked like dead
weight for a single-screen application and is not: it serves `/` and `/design`.

**GPU lifetime.** Across four consecutive scans the twin holds a flat 2
geometries, 1 texture, 2 programs, with the JS heap flat at 117 MB. Triangle
counts vary with the lesion (156 / 324 / 864 / 1,164), which is the geometry
tracking the mask rather than accumulating. Nothing leaks. This was worth
checking rather than assuming: r3f disposes what it creates declaratively, and
this scene builds its geometry by hand.

**Frame cost.** Orbiting the twin: **16.7 ms median**, 16.8 ms at p95, one
frame over 33 ms in 162 — 60fps on the integrated-graphics target, in **2 draw
calls**.

**The triangle budget.** The panel tells the reader "≤ 8,000 triangles". That
is a claim on screen, so it now has a test. Measured worst case: 1,164.

### The defect: the whole page went blank without WebGL

With WebGL unavailable, `THREE.WebGLRenderer: Error creating WebGL context`
escaped as a React render error. Nothing caught it, so the entire tree
unmounted: **zero landmarks, an empty `<main>`**.

Not a broken viewport — no diagnosis, no security panel, no molecular results,
on a machine perfectly capable of showing all three. The target is an 8GB
laptop on Intel integrated graphics, where a blocklisted driver, a remote
session or an exhausted context pool is ordinary. The application was one GPU
failure away from a blank page.

React Three Fiber's own `fallback` prop does not cover this. It renders when
the Canvas reports itself unsupported; a renderer that *throws* mid-creation is
a different path, and only an error boundary catches a throw. The prop was
there, it looked like the fallback was handled, and it was not.

### Decision

`ViewportBoundary` wraps both 3D viewports. On failure each renders text that
says why the picture is missing and points at the figures, which are unchanged.

This costs a reader nothing, and that is by design rather than by luck: the 3D
views are illustrative (ADR-0029) and every number they stand for is printed
beside them. The geometry was never the only way to read a result — but that
only holds if the text survives the picture failing.

The boundary logs rather than swallows. A reader seeing the fallback deserves a
developer able to find out why.

### Reading `renderer.info` at all

The counts above live in `renderer.info`, which r3f keeps in React state where
a test cannot reach it. `lib/glProbe.ts` is the smallest thing that exposes it:
a registry written on the Canvas's `onCreated` and cleared on unmount, so a
disposed viewport does not read as a live one holding nothing.

It is guarded by `import.meta.env.DEV` and **verified absent from the
production bundle** — `__qdtGL` occurs zero times in `dist/`. The only
production weight added by this milestone is the error boundary itself, 0.8 kB.

### Consequences

* `e2e/performance.spec.ts`: 6 tests. Each states the figure measured when it
  was written, so a regression reads as a changed number rather than a vague
  slowdown.
* The frame-budget assertions are deliberately looser than the measurement
  (median < 34 ms against 16.7 ms observed) — a loaded CI machine must not
  produce a red build that means nothing.
* 82 browser tests now, up from 59 at the start of Milestone F.

### Not done

* The molecular viewport's geometry count varies with the molecule (4–6) and
  was not pinned to a budget; unlike the twin's, no number on screen promises
  one.
* Nothing was measured on real integrated-graphics hardware. These figures come
  from Chromium on this machine, which is the honest limit of the claim.

---

## ADR-0065 — Animate the threshold, not the result

**Date:** 2026-12-24
**Status:** Accepted

### Context

Part 5 of the directive asks for a segmentation animation. The obvious reading
is a mask fading in over the scan, which would be decoration: the result is
already on screen and nothing about its arrival is informative.

The audit found something better. The segmenter computes a probability for
every pixel and discards it on the next line:

```python
probability = 1.0 / (1.0 + np.exp(-logits))
mask_small = (probability > self._threshold).astype(np.uint8) * 255
```

From that point the mask looks exactly as certain as a hand tracing. It is
not, and that is the one thing in Module 1 a still picture cannot show.

### Decision

Animate the **parameter**, not the result. The probability map is served and a
reader can sweep the threshold, watching the boundary move.

### Why this is faithful rather than merely plausible

The server thresholds at model resolution and only then scales up with
nearest-neighbour. The sweep does the same operation, in the same order, in
the same 8-bit units. At the trained threshold the drawing **is** the served
mask, pixel for pixel, and `test_thresholding_the_map_reproduces_the_served_mask`
asserts exact equality rather than a tolerance.

This matters more than it might seem. A sweep that merely resembled the mask
would be worse than no sweep at all: a reader would have two boundaries on
screen and no way to tell which one the result came from.

Consequently the map is served at model resolution, not upscaled. Upscaling
first would smooth values the model never produced.

### What measuring it changed

The first version disabled the sweep when the mask barely moved, on the view
that an animation showing nothing is worse than a sentence. A throwaway script
over 11 scans put the ratio of area at 0.25 to area at 0.75 between 1.09 and
1.25, so **every scan would have been called confident** and the feature would
never have run.

The cutoff was removed, and the measurement was then done properly over all
647 BUSI lesion scans as experiment E15:

| ratio of area at 0.25 to area at 0.75 | |
|---|---|
| median | **1.180** |
| p05 – p95 | 1.077 – 2.015 |
| max | 13.455 |
| nothing survives 0.75 | 13 scans |

The 11-scan sample had missed the tail entirely. One scan in twenty roughly
doubles, and on 13 scans the mask disappears above 0.75. Had the copy shipped
as first written — "saturated, so the boundary is stable" — it would have said
that on a scan whose mask had just doubled in front of the reader. The panel
now reads the per-scan figure and says one of three things instead.

The saturation is real at the median: half the scans have under 2.5% of their
pixels undecided between 0.1 and 0.9. But it is a median, not a guarantee, and
the panel states the figure for the scan on screen rather than a claim about
the dataset.

E15 also answered the question that could have embarrassed the project. Mean
Dice at the trained 0.60 is **0.7552**; the best threshold on this set, 0.40,
scores **0.7576**. The trained choice costs **0.0024** Dice, which is noise,
and every threshold from 0.15 to 0.75 scores within 0.006 of the best. The
threshold is not where this model's error lives — on BUS-BRA the same model
loses 0.14 Dice (ADR-0057), and E15 shows that failure is not threshold
choice.

So the measured figure leads and the animation serves it. The control stays
enabled so a reader can check the claim instead of taking it on trust.

The trained threshold is **0.60**, not the 0.5 a reader would assume. That
alone is worth surfacing.

### Consequences

* `GET /api/diagnostics/probability/{run_id}`, an 8-bit greyscale PNG at
  128×128, about 16 kB per run.
* `SegmentationData` gains `probability_url` and `threshold`, null together.
  The fake adapter infers nothing, so it reports null rather than a plausible
  gradient — a fabricated model output is the one thing this project must not
  produce, and a test asserts the null.
* The two file routes now share one path-traversal guard. It was duplicated;
  two copies are two chances for one to be weakened without the other.
* 16 unit tests on the thresholding arithmetic, 10 backend, 8 browser.
* The sweep steps 0.05–0.95 rather than 0–1: a linear sweep over the full
  range spends most of its time where nothing changes.
* It stops at the end rather than looping. There is nothing periodic about a
  threshold, and a loop invites watching rather than reading.

### Not done

* The dataset-level summary is committed as E15 and checked by `reprodiff`,
  but the interface shows only the per-scan figure; a reader cannot see where
  the scan in front of them sits in that distribution.
* `sensitivity()` is computed on the model-resolution map, so it is a property
  of the probability surface rather than of the final mask's pixel count.

---

## ADR-0066 — A timing is a measurement of a machine, not of the code

**Date:** 2026-12-24
**Status:** Accepted

### Context

`docs/TESTING.md` promised `pytest-benchmark` on CPU inference latency across
several revisions and never delivered it. Two single-sample figures existed
(claim 1.6, 2.46 ms for the ONNX model on one scan; claim 5.1, 111 ms observed
on one run), which is enough to show the order of magnitude and not enough to
say anything about a pipeline: no distribution, no tail, and no attribution of
the cost to a stage. The project's central resource claim — that this
architecture runs on modest CPU-only hardware — was therefore supported by two
anecdotes.

Two things had to be decided to close it: where the measurement lives, and
what reproducibility can mean for a number that depends on the machine.

### Decision 1 — a recorded experiment, not a benchmark plugin

`pytest-benchmark` would have put a timing assertion in the unit suite. A
timing assertion on a developer laptop running a browser and a dev server is a
flaky test, and a flaky test in a suite that is otherwise green teaches people
to ignore red.

E16 is a recorded experiment instead. It is run deliberately, its output is
committed, and nothing in CI goes red because a background process stole a
core.

### Decision 2 — verify the shape, not the stopwatch

`reprodiff verify` compares fields at a relative tolerance of 1e-9. No timing
survives that, so E16 declares `ignore_paths` over every timing field.

This makes E16's verification weaker than every other experiment's, and the
manifest says so in a comment rather than letting a green tick imply more than
it proves. What verification still establishes for E16:

* the script runs to completion against the real adapters;
* it still writes the structure the documents read figures out of;
* the machine block has not changed, so the committed figures still belong to
  the environment they were measured in — a Python or onnxruntime upgrade
  fails verification, which is correct, because it means the numbers are
  stale;
* the classifier still refuses exactly 5 of the 40 sampled scans. That is a
  property of the model, not of the clock, and it is checked.

The alternative — leaving E16 out of `reprodiff` entirely — would have meant a
script nothing ever ran again.

### What the measurement found

| stage | median | p95 |
|---|---|---|
| segmentation | 16.3 ms | 44.9 ms |
| of which the model | 2.6 ms | 8.1 ms |
| classification | 48.9 ms | 81.5 ms |
| both | 66.9 ms | 120.3 ms |

**The model is 16% of segmentation.** This contradicts the natural assumption
and it changes what optimisation would be worth doing: pruning or quantising
the U-Net, which the blueprint anticipates as the performance lever for
Module 1, would buy a few milliseconds of a 67 ms pipeline. The cost is image
decoding, resizing, mask upscaling and writing two PNGs, and the single most
expensive stage is radiomic feature extraction in the classifier.

No optimisation is warranted. 67 ms is below the threshold where an interface
feels delayed, and recording that it was measured rather than assumed is the
point.

### Consequences

* The figures are a **floor** on request latency: HTTP, the upload, the SQLite
  write and the browser are excluded, and the write-up says so rather than
  presenting an inference time as a response time.
* They were measured on a 2014 quad-core desktop with 3.69 GB of RAM, not on
  the 8 GB laptop that `CLAUDE.md` section 5 describes. The result file records
  the machine and states the mismatch; a figure attributed to the wrong
  hardware is worse than no figure.

  Corrected 2026-12-25: this bullet used to say "not on the 8 GB laptop **with
  integrated graphics**". The machine has integrated graphics, and they are the
  Intel HD 4600 the project targets (ADR-0069, E17). E16 measures CPU inference
  and never touches the GPU, so nothing in its numbers changes; the phrasing
  claimed a gap that was not there. The CPU and memory mismatch is real and
  stands.
* Session creation ranged from 112 ms to 384 ms across runs with the OS file
  cache cold or warm, so it is reported as an order of magnitude, not a value.

### Not done

* No measurement on the target laptop class, which is the machine the claim is
  actually about.
* End-to-end request latency, which is what a user waits for, is still
  unmeasured.
* Module 2, Module 3 and the browser rendering path are not covered here; the
  rendering figures live in ADR-0064.

---

## ADR-0067 — reprodiff is Apache-2.0, and the licence text is downloaded, not typed

**Date:** 2026-12-25
**Status:** Accepted

### Context

JOSS requires an OSI-approved licence, and `reprodiff` had none — nor does the
repository it currently lives in. The owner chose **Apache License 2.0**.

### Decision

`tools/reprodiff/LICENSE` is the canonical Apache 2.0 text, fetched from
`https://www.apache.org/licenses/LICENSE-2.0.txt` (11,358 bytes) and copied
unmodified, including the appendix placeholders the Apache Software Foundation
ships. `NOTICE` carries the copyright line, which section 4(d) requires
derivative works to reproduce.

The text was downloaded rather than written out. A licence reproduced from
memory can be subtly wrong, and a subtly wrong licence is worse than none: it
reads as though terms were chosen when they were only misremembered. This is
the same rule the rest of the project applies to figures.

### Why Apache-2.0 rather than MIT

The owner's call. The practical difference is that Apache 2.0 grants patent
rights explicitly and requires derivative works to state what they changed,
which suits a tool whose whole subject is attribution of results to the thing
that produced them.

### Consequences

* `pyproject.toml` declares the SPDX expression `license = "Apache-2.0"` with
  `license-files`, and carries **no** `License ::` classifier: PEP 639 tools
  reject both together, so its absence is deliberate.
* Apache 2.0 conventionally puts a short header in each source file. None were
  added — the files are unmarked, and a reader of a single file cannot see the
  terms. Worth doing before release.

### Not done

* The host repository is still unlicensed. Every claim about reuse of this
  research project, as opposed to the tool, is therefore undefined, and that is
  a separate decision for the owner.
* Dependency licences are not audited. The tool has no runtime dependencies,
  so this is currently vacuous, which is one more reason to keep it that way.

---

## ADR-0068 — Licensed for use, not opened for contribution

**Date:** 2026-12-25
**Status:** Accepted

### Context

ADR-0067 put `reprodiff` under Apache-2.0 to satisfy JOSS, and a
`CONTRIBUTING.md` was written alongside it because JOSS requires community
guidelines covering contribution, issue reporting and support.

The owner does not want a project that anyone contributes to.

### Decision

Apache-2.0 is retained. `CONTRIBUTING.md` is deleted, and the README states
plainly that this is not a community project and that pull requests are not
solicited. Every source file now carries the Apache header, so the terms are
visible in each file rather than only in `LICENSE`.

### What this does and does not change

Apache-2.0 is an open-source licence, and keeping it means **anyone may use,
modify, fork and redistribute the tool, with attribution**. What has been
removed is an invitation to contribute, which is a separate thing from the
permission to use. Nobody gains or loses a right here; the author simply does
not undertake to review anyone's changes.

Restricting *use* would require a different licence — source-available rather
than open-source — which would put the tool outside OSI approval entirely. That
was not asked for and has not been done.

### Consequence for JOSS — this closes that route as it stands

JOSS requires community guidelines for contributing, reporting issues and
seeking support. Deleting `CONTRIBUTING.md` removes a stated submission
requirement, so the paper drafted in `tools/reprodiff/paper/` cannot be
submitted as the repository now stands. The paper, its verified bibliography
and the CI matrix are kept: they cost nothing to retain and the decision is
reversible by restoring one file.

The owner is aware of this trade and chose it. It is recorded here rather than
worked around, because a submission that quietly omitted a requirement would
waste a reviewer's time.

### Not done

* The ORCID and affiliation in `paper/paper.md` are still placeholders. The
  copyright owner is filled in: `Thisha Sampath`, in the 13 source headers,
  `NOTICE`, `pyproject.toml` and `paper/paper.md`.
* The host repository is still unlicensed (ADR-0067).

**Updated 2026-12-25.** The `Homepage` and `Issues` TODOs are filled, and the
package was built and installed for the first time, which until now had never
been done — `qdt-serve` has no `hatchling`, so nothing in this repository could
have caught a broken build.

It was not broken. In an isolated build environment `python -m build` produces
`reprodiff-0.1.0.tar.gz` and `reprodiff-0.1.0-py3-none-any.whl`; the wheel
installs into a clean virtual environment, the `reprodiff` console script
resolves, and the installed copy runs `cite` against this repository and checks
all 112 figures — so the packaged module set is complete and not merely
importable. `LICENSE` and `NOTICE` both ship under `dist-info/licenses/`, and
the metadata carries the Apache-2.0 SPDX expression with no runtime
dependencies, which was the point of declaring none.

`.github/workflows/reprodiff.yml` was also run step by step by hand, because it
has never run on GitHub: the `.github/` directory is still untracked, so no
push has ever triggered it. Install, `ruff check`, `ruff format --check`,
`pytest tests/` (111 passed) and the console-script smoke test all pass.

**What that does not cover.** The matrix names Python 3.11, 3.12 and 3.13 on
both `ubuntu-latest` and `windows-latest`. Only **3.11 on Windows** exists on
this machine, so five of the six cells are unverified, and the Linux cells are
the ones most likely to find something, since the tool's path and encoding
handling was written on Windows. The first real run of this workflow will be
the first time those cells execute.

## ADR-0069 — Light the 3D viewports for colour, not for brightness

**Date:** 2026-12-25
**Status:** Accepted

### Context

Both 3D viewports encode information in colour. The twin's surface carries the
curvature ramp, the one quantitative thing that viewport shows, with a CSS
legend beside it naming the ends. The molecule viewer uses CPK element colour,
which is how an oxygen is told from a nitrogen.

Both looked washed out, and a first guess blamed React Three Fiber's default
ACES Filmic tone mapping: a photographic curve applied to a false-colour
scientific render, where the legend beside it is CSS and no curve touches it.

### What measuring it showed

The guess was wrong, and an arithmetic error made it look right. Applying the
ACES fit to the ramp's sRGB hex values predicted that the high end would leave
the legend at `#a0d8e4` and reach the screen as `#788f94`. Three applies tone
mapping to linear radiance before the sRGB encode, not to the encoded value, so
that calculation described nothing.

Measured instead on a real scan, reading the drawing buffer back with the tone
mapping toggled on the identical scene:

| tone mapping | brightest lit pixel | peak luma |
| --- | --- | --- |
| ACES Filmic (the default) | `#a7b7ba` | 180 |
| none | `#94a9ad` | 165 |

Against a legend high end of `#a0d8e4`, ACES is the *closer* of the two. Turning
it off would have moved the surface further from its own legend while claiming
to fix exactly that. It stays on.

The real cause was the lighting. Ambient light adds the same quantity to every
channel of every face, which is flat white, so a high ambient term carries any
hue towards grey. Sweeping the rig on the same scan, with no pixel clipped at
any setting:

| ambient / key / fill | mean saturation | mean luma |
| --- | --- | --- |
| 0.55 / 1.5 / 0.35 (before) | 0.189 | 160 |
| 0.25 / 1.10 / 0.28 | 0.244 | 127 |
| 0.20 / 1.30 / 0.25 | 0.236 | 133 |
| **0.12 / 1.55 / 0.30 (chosen)** | **0.229** | **138** |
| 0.35 / 0.78 / 0.22 | 0.254 | 119 |

Saturation and luminance trade off monotonically: there is no setting that is
both brighter and more saturated than another. `0.12 / 1.55 / 0.30` keeps most
of the brightness for a fifth more chroma, and the flat facets separate, since
shading now comes from the key light rather than being filled in by ambient.

The molecule viewer's rig summed to 3.7 at the lit face (ambient 1.5, key 2.2,
fill 0.7), which took the CPK colours most of the way to white — oxygen read as
pale salmon rather than red. It is now 0.35 / 1.5 / 0.4, keeping slightly more
ambient than the twin because a sphere's terminator goes dead black without it.

### Decision

Tone mapping stays at the ACES Filmic default in both viewports, with the
measurement recorded in a comment beside it so the same wrong fix is not
attempted again. The twin is lit 0.12 / 1.55 / 0.30 and the molecule viewer
0.35 / 1.5 / 0.4.

### Consequences

The twin's surface is about 22 luma points darker on average and a fifth more
saturated; the curvature ramp and the CPK colours both read closer to the
values they encode. Nothing about the geometry, the ramp, the legend or any
reported figure changed: this is a lighting change only.

### A second rewrite that was reverted

The same pass rewrote the federated replay's travelling marker from an animated
`left` to `transform: translateX(100%)`, on the usual ground that transforms are
composited and `left` is not.

It was wrong, and the end-to-end suite caught it. A percentage translate
resolves against the element's own width, so covering the wire needs a
full-width element moved by 100% of itself, which finishes one wire-width to
the right of where it started. Wrapping it in `overflow: hidden` hides the
escape but does not shrink the box: `getBoundingClientRect` still reports it,
and `accessibility.spec.ts` flagged an element past the viewport edge at 414px
and 768px. The failure was intermittent -- it depended on where the 900ms
animation sat when the assertion ran -- which made it look like flake rather
than the real layout bug it was.

Reverted to `left`. Three six-pixel absolutely positioned dots, animated once
per round change, are not what the no-layout-animation rule defends against.
The bar beside them, which transitioned `height` on every frame for three
clients at once, is, and that fix stands.

### Not done

* The rig was chosen on one scan. A lesion whose curvature is uniformly low
  sits at the ramp's dim end, where the saturation gain will be smaller.
* Measured on this development desktop, not on the Intel HD 4600 target named
  in `CLAUDE.md` §5. Lighting changes cost no additional draw calls, so the
  frame budget should be unaffected, but that is reasoning rather than a
  measurement.

  **Corrected 2026-12-25.** The second clause was wrong, and so is the same
  caveat where it appears in E16, ADR-0066 and `PROJECT_STATUS.md`. Nobody had
  asked the machine what GPU it has. It is an `Intel(R) HD Graphics 4600`,
  driver 20.19.15.4835 -- the exact adapter the target names -- reached through
  `ANGLE (Intel, ... Direct3D11)`. What remains true is narrower: this is a
  desktop i5-4440 with 3.69 GB of RAM, not the 8 GB laptop `CLAUDE.md` §5
  describes, so the CPU and memory side of the target is still unmeasured. The
  GPU side is not: E17 measures it directly, and the frame budget above is
  unaffected, now as a measurement rather than as reasoning.

---

## ADR-0070 — Give the molecular viewport the triangle budget it was said to have

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.

### Context

`MoleculeViewer.tsx` carried a comment stating that its atoms were tessellated
"enough to read as round ... and no more", and that "the whole molecule stays
under the same budget Module 4 works to" -- the twin's 8,000 triangles. The
twin has had that budget, a panel subtitle promising it to the reader, and an
end-to-end test asserting it since Module 4. The molecular viewport had the
sentence and neither of the other two.

The sentence was false. A three.js sphere at w×h segments is 2·w·(h−1)
triangles, so at 16×12 each atom was 352, and a capped 8-segment cylinder is 32
per bond. BACE_45, the first compound in the ranking, has 40 heavy atoms and 44
bonds: 14,080 + 1,408 = 15,488. `renderer.info` reports exactly that, through
the same dev-only registry the twin's test reads. Nearly twice the budget the
comment claimed, in the one place nobody had instrumented.

### Decision

Spheres drop to 12×8 (168 triangles) and bond cylinders to 6 segments with
`openEnded: true` (12 triangles, down from 32). Bond caps are drawn inside the
atom spheres, where no camera position can see them, so removing them costs
nothing visible. 40·168 + 44·12 = **7,248**, measured, inside the budget.

`performance.spec.ts` now asserts that budget and the draw-call count for the
molecular viewport, so the claim on the page is a tested claim in both
viewports rather than in one.

### Why not raise the budget instead

That was the alternative: 8,000 is Module 4's number, chosen for the twin's
lesion mesh, and nothing says a molecule must share it. But the budget exists
because the project targets integrated graphics, the two viewports can be open
at once, and a ranked set contains conformers larger than BACE_45 -- triangle
count grows linearly with atoms and bonds, so the first compound is not the
worst case. Keeping one number for both viewports also keeps one sentence true
for a reader. The tessellation was not carrying any of the quality the comment
claimed for it: at the size an atom is drawn, 12×8 and 16×12 are not
distinguishable, which was checked on screen before the change was kept.

### What this did not do

It did not fix a frame-rate problem, and an earlier draft of this entry said it
did. A sample of the molecular viewport had read 33.3ms and 29.9 FPS, under the
30 FPS line claim 4.2 draws. That sample was taken with the browser pane hidden
and at a canvas 2.4× the area of the controlled runs, and it did not reproduce
once either condition was fixed: at 1920×1080 on the real adapter the viewport
holds 16.7ms with nothing dropped, as E17 records. Triangle count is reported
by `renderer.info` and no timing condition affects it, so the over-budget
finding stands on its own; the frame-rate story did not, and is not claimed.

---

## ADR-0071 — Keep the branch product, and publish what it costs

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.

### Context

E19 removed each of the dendritic model's three compartments at matched
parameter count. The synaptic gate earns its place: without saturation the
model falls to 0.4454 test AUC, worse than guessing. The membrane sum is not
distinguishable from zero. The dendritic branch product — the soft AND that the
word *dendritic* refers to, and the thing this project is named after — is
**worse than its absence**. Replacing `z_j = Π_i y_ij` with `z_j = mean_i y_ij`
raises test AUC from 0.6859 to 0.8197 and tuned balanced accuracy from 0.6808
to 0.7334, paired over eight seeds, with a bootstrap interval on the difference
that excludes zero.

This is not an isolated reading. Claim 1.4 already records that a
parameter-matched MLP beats the dendritic head, 0.752 against 0.654. E19
identifies which compartment is responsible.

### The decision

Keep the product. Serve the architecture as it is, and record the price in the
claims ledger and in E19 rather than anywhere softer.

### Why not take the accuracy

Because the product is not paying for accuracy; it is paying for the
explanation, and the explanation is the thing this module is for.
`extract_rules` reads each branch as a conjunction of Boolean literals, which is
only meaningful because a branch fires when **all** of its synapses do. Replace
the product with a mean and a branch becomes "these features are high on
average", which is not a rule, cannot be written as one, and cannot be checked
for fidelity against the network. Claims 1.5 and 1.6 — the rule set, its size,
its fidelity — are claims about the product. Taking the 0.13 AUC means deleting
them.

So the choice is not "a better model or a worse one". It is a readable model at
0.686 AUC or an unreadable one at 0.820, and a diagnostic aid that cannot say
why it said anything is the wrong trade for this project, whose stated purpose
is explainable dendritic inference.

### Why not hide it

The alternative considered and rejected: leave claim 1.7 at NOT TESTED, where
it had sat since the ledger was written, and let the ablation that varies the
input continue to stand in for an ablation of the architecture. Nobody would
have noticed.

A project that reports an architecture's cost against its own premise is worth
more than one that reports 39 greens. The number is in the ledger as a FAIL, in
E19 with its method, and here.

### What would change this decision

* A rule-extraction method that reads a non-conjunctive branch. If a mean-branch
  model could be made to yield checkable rules, the product would be paying for
  nothing and should go.
* The same ablation on another feature set or another cohort reversing the sign.
  E19 is 125 test scans on one representation, and says so.
* A hyperparameter sweep per arm. `k_syn`, `k_soma` and the learning rate were
  tuned for the full architecture and inherited unchanged; the comparison is at
  the served configuration, not at each arm's best.

---

## ADR-0072 — Restate claim 2.6 in the metric its experiment can report, and keep the bar

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.

### Context

Claim 2.6 reads "federated reaches ≥ 90% of centralised **Dice**". The
experiment behind it, `m4_federated.py`, federates the **dendritic label
classifier** over non-IID BUSI shards and reports **ROC AUC**. Dice is a
region-overlap score between two masks; the federated experiment produces no
masks. The claim was not merely unreconciled with its evidence, it named a
quantity the experiment cannot produce, and it sat at NOT TESTED for that
reason.

Nothing federates the segmenter. Making the claim true as written would mean
building federated U-Net training, which is not what Module 2 was scoped to do
and is not what any of its other claims describe.

### The decision

Read claim 2.6 as what it was evidently drafted to ask — *does federation cost
much?* — and evaluate it in the metric the federated experiment legitimately
reports, with the **90% threshold unchanged**.

Restating a metric after seeing the result is the move that destroys a claims
ledger, so the boundary matters: the threshold is not touched, the experiment is
not re-run, and the arithmetic is on figures already committed. What changes is
only the name of the quantity, from one that cannot exist for this task to the
one the experiment measures.

### How the threshold translates, which decides the verdict

A ratio bar is not metric-independent, because the two metrics have different
floors. Dice is 0 when two masks do not overlap. AUC is **0.5** when a ranker
has no skill. "90% of centralised" against a floor of 0 is a much stronger
requirement than the same words against a floor of 0.5.

Both readings, dendritic model, central against FedAvg non-IID:

| reading | arithmetic | result | verdict |
|---|---|---|---|
| raw ratio | 0.7021 / 0.7349 | **95.5%** | passes |
| skill above chance | (0.7021 − 0.5) / (0.7349 − 0.5) | **86.0%** | fails |

The faithful translation is the second. A bar written against Dice's zero floor
means "keeps 90% of the performance it had", and the analogue of *no
performance* is 0.5 for AUC, not 0. Taking the raw ratio would import a 0.5
free allowance that the original claim never granted.

**Claim 2.6 is therefore FAIL at 86.0% against a 90% bar.** The raw reading is
recorded beside it so a reader can see that the verdict turns on the floor and
not on a close call, and can disagree with the translation on the open figures.

### What else the same numbers show

* The logistic control clears the bar on either reading (101.5% raw, 103.7%
  above chance) — FedAvg over three non-IID shards costs it nothing measurable.
  Federation is not what is hurting the dendritic model.
* The dendritic arms are unstable in a way the logistic arms are not: standard
  deviation across seeds of **0.1435** centralised and **0.1298** federated,
  against 0.0002 and 0.0000 for logistic. A 0.033 AUC gap between arms with
  that much seed variance is weak evidence on its own, which is why the cost of
  federation is reported as a measured difference and not as a precise price.
  ADR-0054's seed sweep is the experiment that would settle it, and it has not
  been run.

---

## ADR-0073 — Compare two candidates on what compares, and refuse the rest

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.

### Context

Part 4 of the 3D directive asked for side-by-side comparison of two molecular
structures. It was the last unbuilt item in the directive and had been open
since the 3D report listed it (§6).

The obvious build is the wrong one. Two molecules side by side invites
superposition — align them, overlay the scaffolds, colour the difference — and
that is exactly what this record cannot support. Each conformer in
`m6_conformers.json` was embedded and relaxed **independently** from its own
SMILES by RDKit. The two coordinate sets share no frame of reference. Aligning
them would require a common reference, and inventing one would produce the most
persuasive and least honest picture in the project.

### Decision

Build the comparison from the things that genuinely compare, and say on screen
what does not.

**Compares.** Descriptors, because they are deterministic functions of each
structure computed by the same RDKit version. Composition and bonding, read off
the structures. Scores and ranks, *within one ranking* — both come from one
backend on one run, so the margin between them is that model's own ordering.

**Does not compare.** Coordinates. Nothing superposes, aligns or overlays the
two drawings, and the note under them says why.

Three consequences fall out of that boundary:

1. **A pair is only a pair within one arm.** Switching the backend clears it,
   as it already cleared a single open structure. Two margins from two
   different models side by side would read as a comparison and be none.
2. **A pair never outlives its ranking.** Both halves are resolved by lookup
   against the top-25 on screen, not stored as rows. If either id is not in the
   current ranking there is no pair.
3. **The difference column carries no provenance badge.** It is computed in the
   browser as right minus left. Every other number in the panel is a
   `Quantity` the API sent with its provenance (ADR-0004); rendering a
   client-side subtraction as one would claim the API measured something it
   never sent. The column header says where it comes from instead, and a
   difference across mismatched units is refused outright rather than
   subtracted anyway.

### The ordering verdict

The comparison's real content is not the two pictures. It is one sentence:
whether the model's ordering of the pair agrees with the measured activity
labels. In the served quantum ranking, `BACE_979` sits at rank 7 and is a
measured **inactive**, while `BACE_664` at rank 8 is a measured **active** — a
miss a reader can check, stated in words rather than left in two columns of a
table.

Only that one arrangement counts as a disagreement. Ranking one active above
another is not an error, it is unjudged, and a pair with any unlabelled
compound cannot be scored at all. Both rules are tested, because a view that
cried "wrong" on an unjudged pair would be inventing a failure, which is the
same sin as hiding one.

### Where the compare control lives

On the open structure's header, not on the table rows. A control per row would
have added 25 tab stops to a table that had just been given a skip link for
having too many, and comparing is something a reader decides *after* opening
one structure.

### Measured

Both viewports live, on the Intel HD 4600, pane composited, DPR 1:

| | triangles | draw calls | canvas |
|---|---|---|---|
| left (`BACE_45`, 40 heavy atoms) | 7,248 | 4 | 255 × 222 |
| right (`BACE_979`) | 5,796 | 5 | 255 × 222 |

**16.70 ms median, p95 16.9 ms, 0 of 76 frames over 33.4 ms, 59.9 FPS**, while
orbiting one of the two.

Each viewport stays inside the 8,000-triangle budget ADR-0070 set, which is a
per-viewport budget. And the pair costs no more fragments than the single view
did: 2 × 255 × 222 is 113,220 pixels, exactly the 510 × 222 E17 measured for
one viewport at 16.70 ms.

Neither molecule spins. Two turntables would be two animated contexts on an
integrated-graphics target, and a moving object is the hardest thing to compare
against another.

### What this did not do

The measurement above is at 255 × 222 per canvas, which is the largest I could
get with the browser pane composited — showing the pane narrows the layout, and
a hidden pane throttles `requestAnimationFrame` to 1 Hz, which is the trap E17
already recorded. A full-width desktop would give larger canvases and more
fragments per frame. Triangle counts and draw calls do not depend on size; the
frame time does.

It also found and fixed a defect in the dev-only GL registry: both viewers
registered under the key `molecule`, so the second overwrote the first and
whichever unmounted first unregistered the survivor. The viewer now takes a
`probeId`. Nothing about the shipped application depended on this — the
registry is dropped from production builds — but every measurement of two
viewports would have been wrong.

No similarity metric is computed. Tanimoto over fingerprints would be a real
and useful number, and the API does not send fingerprints; computing one from
the drawn structure would be a different quantity wearing the same name.

---

## ADR-0074 — Label regions in the scene, and refuse the lighting that flatters

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.
**Builds on:** ADR-0029 (no invented tissue properties), ADR-0069 (the measured
lighting).

### Context

Part 3B of the 3D directive: in-scene annotations and lighting controls. The
last item of the directive still unbuilt, and the last entry in the 3D report's
known gaps.

### What a label is allowed to say

Two things: which region it is, and its area **in pixels**.

That is the whole of what the record holds about a region that can be put
beside the shape. `RegionInspector` already set this discipline and the labels
inherit it: BUSI ships pixels, not millimetres, so an area in mm² would need a
pixel spacing nobody recorded, and a plausible number with an invented unit is
worse than no number at all. No depth either — the entire third dimension of
this geometry was added by the extrusion.

The anchor is the **mean of the region's vertices**, not the centre of its
bounding box. For a crescent-shaped region the box centre lands in the
concavity, outside the solid, and a label floating beside the shape it names
reads as pointing at something else. The vertex mean is pulled towards where
the surface is. It locates a label in a drawing and is not a measurement of
anything.

Labels are **off by default**. A label draws on top of the geometry whatever
its depth, so with several regions they would be the first thing a reader sees
and the shape the second.

### The lighting control is a checking tool, not a look

Two presets, and the second is the point:

| | ambient | key | fill |
|---|---|---|---|
| `key` — the measured default (ADR-0069) | 0.12 | 1.55 | 0.3 |
| `flat` | 1.0 | 0 | 0 |

With no directional light there is no shading. Every piece of relief a reader
thought they saw either survives as a change in the curvature ramp's colour, in
which case it is data, or disappears, in which case it was the lighting. That
is the same affordance as the mask toggle in the diagnostics panel: a way to
check a picture rather than a way to improve it.

**There is deliberately no raking or grazing preset.** A low-angle key makes
relief look deeper than it is, and the depth here is the extrusion's invention
(ADR-0029). A control whose purpose is to exaggerate the dimension that was
invented is the one control this viewer should not have. Both a unit test and
an end-to-end test assert that the preset list stays at two, because this is
exactly the kind of thing added later as a nicety.

### drei's `<Html>` does not work here, and is not needed

The obvious implementation anchors each label with `<Html>` from
`@react-three/drei`. It fails under React 19 in this project: the container
mounts in the DOM with nothing inside it, and the console carries *"Attempted
to synchronously unmount a root while React was already rendering."* `Html`
mounts a second React root per label; this one unmounts it mid-render.

The labels are now ordinary DOM in the viewer's own container, positioned by
projecting each centroid through the camera on each rendered frame and writing
a `transform`. No second root, no new dependency, and nothing goes through
React state — at 60 Hz with the camera moving, a per-frame `setState` would
re-render the whole viewport to move a label a few pixels.

Two things fall out of that choice, both improvements:

1. **The labels are keyboard-reachable.** They sit outside the canvas's
   `aria-hidden` wrapper, and each selects the region it names. OrbitControls
   is pointer-only, so before this the regions could only be selected by
   clicking the geometry — a limitation `TwinViewer` has carried in a comment
   since it was written.
2. The canvas renders on demand, so turning labels on does not by itself
   produce a frame. The projector places them once on mount and calls
   `invalidate()`, or they would sit at their initial position until the reader
   happened to move the camera.

### Measured

On the Intel HD 4600, labels on, camera moving, DPR 1, pane composited, canvas
224 × 222:

**16.70 ms median, p95 16.8, max 16.9, 0 of 78 frames over 33.4 ms, 59.9 FPS.**
**864 triangles, 2 draw calls** — unchanged, because the labels are DOM and
cost no geometry. Claims 4.1 and 4.2 both continue to hold with labels on.

### What this did not do

The flat-lighting claim is an implementation fact, not a measurement: the
preset sets the key and fill to zero, which a unit test asserts. I could not
measure the resulting shading, because the canvas runs without
`preserveDrawingBuffer` and reads back black, and I did not turn that on just
to produce a number. Comparing the two presets by eye on a real scan, the
tonal gradient across the extruded edge goes and the curvature colour stays,
which is what the preset is for — but that is an observation, not a figure.

The behind-the-camera branch (a label whose anchor projects past the near
plane is hidden rather than mirrored to the wrong side of the screen) is
written and untested. With panning disabled the lesion stays centred, so it is
only reachable by dollying through the geometry.

Labels do not avoid one another. With several regions whose centroids project
close together the labels can overlap. BUSI scans in this set reconstruct to
one region, so this has not been seen; it is a real limit, not a solved
problem.

---

## ADR-0075 — An overview page in front of the instrument, and what it is allowed to say

**Date:** 2026-12-25. **Status:** accepted. **Supersedes:** nothing.
**Builds on:** ADR-0004 (provenance as a type), ADR-0069 (the measured lighting).

### Context

Until now the root route was the Command Centre. A reader arrived at a dense
dark dashboard with no idea what the project was, and the README was the only
place that explained it. The brief asked for an editorial landing page in a
specific visual direction, shown by reference: warm paper, serif display,
generous space, large pictures.

### The instrument is not restyled

`/` is the overview page; the Command Centre moved to `/command`. The
instrument keeps the Clinical Instrument direction unchanged, because dark is
the correct viewing condition for medical imagery and that has not stopped
being true. The two surfaces are different because they do different jobs: one
is read by someone deciding whether to care, the other is worked in.

Thirty-seven end-to-end navigations moved with the route, plus the design
reference's back-link.

### Where the colour comes from

The brief pinned cream and serif. What keeps the page this project's rather
than a template is that its palette is not a taste decision:

* The anchor is **#0F4C5C** — the platform's own brand teal, the same value the
  instrument's light theme already uses for its accent.
* The drawing colour is **#A7B7BA**, the measured brightest lit pixel of the
  twin's surface under ACES tone mapping, recorded in ADR-0069.

The page is coloured in the product's own measurements. Notably **not** used: a
terracotta or warm-clay accent, which is the reflex pairing for a cream page
and would have said nothing about this project.

### What the page is allowed to claim

Every figure is copied from the claim register, and the failures are quoted
beside the passes — the hero sentence ends "Fifteen of them fail", and the
summary reads "24 pass, 15 fail" rather than leading with the passes. The three
screenshots are of the running application on real BUSI data, regenerated by
`frontend/scripts/capture-shots.mjs`, not mockups. There is no invented metric,
no testimonial and no logo wall, because none exists to show.

**This is enforced, not promised.** `test_documentation.py` now parses the
page's claim table and fails the build if a verdict it shows disagrees with
EXPERIMENTS.md, or if the tally drifts from the register's own. Verified by
flipping a FAIL to a PASS and confirming both assertions fire. The register is
the source; the page is a view of it.

For the same reason the footer carries no count of tests or decision records.
Those drift within a working day, and the page that argues for honest reporting
is the worst place to keep a stale figure.

### The hero figure

One dendritic neuron, drawn as the model computes: twelve synapses feed three
branches, each branch takes the product of its own four synapses, and the soma
sums the branches. The animation carries that meaning rather than decorating
it — a branch conducts only once all four of its synapses are lit, which is
what a product of gated inputs does. It is captioned as a diagram of the
architecture, not as measured data.

It is the only animated thing on the page. With `prefers-reduced-motion` set
every element rests in its finished state — branches drawn, soma lit — rather
than freezing at whatever the first frame held, which an end-to-end test
asserts.

### Measured

* **Entry bundle cut from 557.66 kB to 328.34 kB** (168 → 104 kB gzipped) by
  splitting the Command Centre out behind `lazy`. A reader was downloading the
  whole workspace to read a page about it; the overview route now carries none
  of it.
* No horizontal overflow at 375, 768, 1280 or 1920 px. Zero console errors at
  any of them.
* Every focus stop draws a 2 px ring.
* The headline, its sentence and the primary action are all above the fold at
  1280 × 800, asserted end to end.

### A contrast error this found

The first draft of `landing.css` annotated `--ink-3` as "4.6:1 — the floor for
small text". Computed against both paper surfaces it is **3.37:1** on the band,
which fails AA at the size captions are set, and the comment asserting
otherwise is how such a thing survives review. The token is now **#50666B**
(4.88:1 worst case). The sequence markers, which had been set in `--sage` at
**1.80:1**, now use it too: they carry the order of the pipeline, so they are
information, not decoration. `--sage` is confined to the dendrite's strokes,
which the figure's caption describes in words.

Every ratio in that file is now computed and quoted worst-case rather than
estimated.

### What this did not do

The page is not responsive-tested below 375 px, and it has no dark mode — it is
paper, and the instrument beside it is the dark surface. The screenshots are
committed as PNGs at 2× rather than being generated at build time; regenerating
them needs the API and the dev server running, which `capture-shots.mjs`
assumes rather than checks.

---

## ADR-0076 — The instrument moves to paper, and the imagery does not

**Date:** 2026-12-25. **Status:** accepted.
**Amends:** ADR-0069 (the measured lighting), and the Clinical Instrument
direction's "dark is the primary theme" in DESIGN.md.
**Builds on:** ADR-0075 (the overview page).

### Context

ADR-0075 put an editorial paper page in front of a dark instrument. Clicking
through from one to the other was a jolt: two surfaces that plainly did not
belong to the same product. Asked to choose, the user asked for the instrument
to match.

The objection to that is real and was put before the decision was made: dark is
the correct viewing condition for B-mode ultrasound, which is why the dark
theme existed. The resolution is to notice that the objection is about the
imagery, not about the chrome.

### The well

**Everything a reader *reads* is paper. Everything a reader *looks at* stays
dark.** The scan, the predicted mask, the 3D geometry, the molecules and the
curvature key sit in `--qdt-well` (#0a1113), which is dark under both themes —
a dark plate set into a paper panel, which is what instrument software and
radiology viewers have always done.

Two things follow from it:

1. **The twin's ramp no longer follows the page theme.** It is pinned to
   `WELL_THEME`, and `CurvatureLegend` reads the same constant. ADR-0069's
   measurements were taken against this exact dark surface, so they are
   preserved rather than invalidated — and a pale key can no longer end up
   beside a dark-ramp object, which is the failure ADR-0069 was written about.
2. **The legend's gradient bar is drawn on the well too.** Those are the
   geometry's own colours, and the irregular end is the accent mixed better
   than half way to white; on paper it would be a pale smear. A key that is
   legible but is no longer the colours it describes is worse than no key.

`@media print` does **not** whiten the well. A canvas has already rasterised
its colours by the time print styles apply, so a white plate under dark-ramp
geometry would print bright teal on white. The well prints as what it is: a
figure, like a photograph in a paper.

### Five tokens that failed, and why

The paper theme is the former light theme, rethemed from white to warm
off-white. **Every ratio was recomputed against this theme's worst surface
(`--qdt-surface-3`, #dfdace) rather than against white**, and five tokens that
cleared 4.5:1 on white did not clear it here:

| token | was | on #dfdace | now | now |
|---|---|---|---|---|
| `--qdt-accent-hover` | #17788f | 3.66 | **#14667a** | 4.69 |
| `--qdt-warning` | #8d6202 | 3.88 | **#7d5702** | 4.65 |
| `--qdt-serious` | #b7450f | 3.89 | **#a23d0d** | 4.69 |
| `--qdt-critical` | #cd2526 | 3.87 | **#b72122** | 4.63 |
| `--qdt-ink-3` | #5a6d73 | 3.89 | **#506166** | 4.64 |

Each was walked down in lightness at its own hue until it passed. Tuning a
palette for white and then warming the paper underneath it is exactly how a
theme fails quietly, and it is the second time in two days this project has
found a contrast comment that was simply wrong (the first was in ADR-0075).

The categorical series palette needed no change: re-validated against #f4f1ea
with the dataviz validator, **no check fails**, and the same four slots sit
below 3:1 as on white — the documented relief rule, which the chart components
already satisfy with direct labels and a table view.

### Tracked capitals are gone

`.qdt-label` was 11px tracked capitals, in 64 places. It is now the body face,
sentence case, untracked, and a panel's own name uses `.qdt-panel-title` in
Newsreader — the overview page's display face. Headings only; nothing in a
table, a control or a figure is set in a serif.

Every source string was already sentence case, so this was one rule rather than
64 edits. This reverses DESIGN.md's standing exception permitting all-caps
letterspaced text for panel labels.

### Verified

* **axe, WCAG 2.1 AA, on the whole command centre, in *both* themes** — zero
  violations. The second scan used to be "the light report theme" and is now
  the dark workspace, since paper is the default: whichever theme is not on
  screen is the one a contrast regression hides in.
* The unit contrast suite checks every ink, accent and status token against
  every surface in both themes, and now also checks `--qdt-well-ink` against
  the well and asserts the well is dark. 291 unit tests.
* 110 end-to-end, 700 backend, production build clean.
* The theme toggle was exercised with a scan loaded: tokens flip, the ECharts
  canvases re-render, and the geometry is untouched because it never followed
  the page theme.

### A bug this found in the test suite

`contrast.test.ts` split the stylesheet into its two themes by searching for
the literal string `--qdt-plane:        #f6f8f8`. Retheming the paper surfaces
moved that marker to -1, and the test's own guard caught it — without the
guard, both themes would have silently collapsed into the dark one and every
assertion would have passed against the wrong palette. It now splits on the
selector `:root[data-theme="light"]`, which is what it always meant.

### What this did not do

The dark workspace theme is unchanged and still one click away; this moves
which theme is the default, not which exist. `ramp.ts` keeps its light-surface
branch, which is now exercised only by its own tests, because nothing draws on
a light plate any more — kept as a tested pure function rather than deleted,
but it is unreachable from the running application and should be read that way.

No clinical reading was validated on either surface. The claim here is that the
imagery keeps the viewing condition it had, not that either chrome is better
for reading a scan — nobody has tested that, and this project does not have the
radiologists to test it with.

---

## ADR-0077 — The repository is licensed, and CI runs what it honestly can

**Date:** 2026-12-25. **Status:** accepted.
**Closes:** the open licence question left by ADR-0067.

### The licence

ADR-0067 licensed `tools/reprodiff/` and noted that the repository containing
it had no licence at all. That stayed open for two days. Without a `LICENSE`
file the default is exclusive copyright: a reader who likes the work and checks
cannot legally use, copy or build on any of it. For a project whose purpose is
to be read and assessed, that is a self-inflicted wound.

The root is now **Apache-2.0**, matching reprodiff so the two do not diverge.
The text is the canonical one, byte-identical to `tools/reprodiff/LICENSE`
(verified with `cmp`), with the ASF's placeholders left in the appendix as
Apache intends; `NOTICE` carries the real copyright line.

A licence grants use. It does not invite contributions, and ADR-0068's decision
that this is not an open-contribution project is unchanged — `NOTICE` says so
explicitly, because the two are routinely confused.

### CI, and what it deliberately does not run

Only `reprodiff` had a workflow. The other 991 tests ran on one laptop and
nowhere else, which is the condition where a suite quietly stops being true.
`.github/workflows/ci.yml` now runs, on every push:

* **backend** — install `requirements.txt` (the serving environment only; the
  training environment pulls torch and the API never needs it, ADR-0002),
  `ruff check`, `ruff format --check`, `pytest`.
* **frontend** — `npm ci`, `tsc -b`, `oxlint`, the unit suite, the production
  build.

**There is no end-to-end job, and that is a decision rather than an omission.**
Six of the twelve Playwright specs upload a real BUSI frame and assert on what
the trained models return. The dataset is not redistributable and the
checkpoints are large binaries, so neither is in the repository. The layer
could be made to run against the fake adapters, and it would then be a green
tick on the one suite whose entire purpose is to check the real pipeline — the
exact substitution of a signal for its appearance this project exists to avoid.

The honest cost is stated rather than hidden: **a frontend regression can reach
`main` unless the end-to-end suite is run locally first.** That is a worse
position than a project that can run everything in CI, and it is the position
the data licence puts this project in.

`playwright.config.ts` no longer hardcodes the interpreter: `QDT_PYTHON`,
`QDT_ADAPTERS` and `QDT_MODEL_DIR` are overridable, defaulting to this
machine's values. The layer is now portable to any machine that has the data,
which is the most that can be done without the data.

### Two defects this found

Writing the workflow ran `ruff` over the backend for the first time since the
landing page landed, and it failed: an `E501` and an unformatted block, both in
the register cross-check appended to `test_documentation.py` earlier the same
day. The frontend gates had been run; the backend linter had not. A gate that
is only run sometimes is a gate that is not run — which is the argument for
this workflow, made by its own construction.

### Verified

`ruff check` and `ruff format --check` clean over 104 files; the backend suite
exits 0 from `backend/` as the workflow invokes it; `tsc`, `oxlint`, 291 unit
tests and the production build all pass as the frontend job runs them. The
workflow YAML parses and declares the two jobs.

**Not verified: the workflow has never executed on GitHub.** Nothing here
proves a clean Linux install resolves `requirements.txt`, or that the runner's
Node 24 matches this machine's. The first run is the test of that, and it may
fail on something this check cannot see.

---

## ADR-0078 — The soma threshold is parameterised logarithmically

**Status:** accepted · **Date:** 2026-12-25 · **Supersedes nothing. Qualifies
ADR-0071.**

### Context

E21 was registered to test whether gradient descent, rather than the
architecture, was the reason a dendritic neuron loses to its own ablations at
higher fan-in. Claims 1.9 to 1.11 were written before the run, on a stated
mechanism: a branch is a product of its synapses, so the gradient to each
synapse is proportional to that product, which decays geometrically with
fan-in.

**The first measurement refuted it.** Across fan-in 4 to 64 the median branch
output falls from 8.6e-05 to 7.8e-75 — 70 orders of magnitude, as
`m3_underflow` predicted — and the median `|dL/dw|` does not fall at all,
staying between 0.045 and 0.135. The forward pass is computed in log space and
the soma normalises the branch weight by `log v`, so the decay cancels before
it reaches a synapse. Whoever wrote that forward pass defended against exactly
this, and the defence holds.

### What is actually wrong

Three lines in `dnm.py`:

```
soma_pre  = k_soma * (log v - log theta)
grad_theta = -(d_pre * k_soma / theta).sum()
theta      = clip(theta + velocity_theta, 1e-6, n_branches)
```

`log v` falls about linearly with fan-in, so the threshold that puts the soma
anywhere near its active region decays exponentially (E22, measured):

| fan-in | median `log v` | output dynamic range | `theta` needed | under the 1e-6 floor? |
|---|---|---|---|---|
| 4 | -2.06 | 9.0e-01 | 1.3e-01 | reachable |
| 8 | -7.64 | 7.2e-01 | 4.8e-04 | reachable |
| 16 | -25.48 | **1.3e-06** | 8.6e-12 | **below** |
| 32 | -68.75 | 1.0e-19 | 1.4e-30 | **below** |
| 64 | -144.51 | 1.0e-38 | 1.7e-63 | **below** |

By 16 inputs the output has no dynamic range left: every sample receives the
same answer. The clip floor of 1e-6 is already above what 16 inputs need, so
the viable region is not merely hard to reach, it is excluded. And because the
gradient divides by `theta`, a step toward the floor explodes as it approaches
it and pins it there.

### Decision

`DNMConfig.log_theta` takes the step on `log theta` instead, where the chain
rule cancels the division exactly. **It defaults to off**, so every result
recorded before this ADR reproduces unchanged.

### Measured effect (E22, conjunction task, fan-in the only variable)

| fan-in | linear | logarithmic | change |
|---|---|---|---|
| 4 | 0.767 | 0.942 | +0.174 |
| 8 | 0.947 | 0.948 | +0.001 |
| 16 | 0.914 | 0.950 | +0.037 |
| 32 | **0.689** | **0.952** | **+0.263** |
| 64 | 0.611 | 0.793 | +0.182 |

The logarithmic step holds about 0.95 to fan-in 32, where the linear step has
collapsed to 0.689.

**It does not work by reaching a tiny threshold.** The final `theta` is of
order 0.04 to 1.0, not 1e-30. Freed from the exploding step, the network
instead adapts `w` and `q` to keep `log v` in range. The defect was the
conditioning of the update, not the reachability of a value — a correction to
the mechanism stated above, made by the data.

### What this does *not* overturn

ADR-0071 recorded that removing the branch product **raises** AUC. On 30 real
features (Breast Cancer Wisconsin, 5 seeds) that penalty is:

| | `full` | `sum-branch` | penalty |
|---|---|---|---|
| linear `theta` | 0.764 ± 0.097 | 0.980 ± 0.009 | **+0.215** |
| logarithmic `theta` | 0.832 ± 0.199 | 0.980 ± 0.008 | **+0.148** |

The fix recovers 0.067 of the 0.215 — about a third. **Two thirds survive**,
and `full`'s variance more than doubles (±0.097 to ±0.199), so it is less bad
on average and less stable. ADR-0071 stands; part of what it measured was this
defect, and most of it was not.

### Consequence for claims 1.9 to 1.11

1.11 is **FAIL** — refuted by its own measurement, which is the outcome
pre-registration exists to make possible. 1.9 is **FAIL**.

1.10 is now also **FAIL**, and it is the one that matters for this ADR. E21
finished on 2026-12-26 and tested the hypothesis directly: if the backward pass
were the obstacle, a gradient-free optimiser should not share it. It shares it
and then some — the evolutionary arm gains **+0.334** from removing the branch
product at fan-in 32 where the gradient arm gains −0.028, and **+0.480** against
+0.280 on Breast Cancer Wisconsin. The sign is reversed from the prediction.

This **confirms the correction recorded above rather than undermining it**. The
same run measured the objective landscape at fan-in 32 as perfectly flat — loss
standard deviation 0.0000, 100% of sampled parameter sets giving a constant
output — and the full arm scores exactly 0.500 ± 0.000, chance, because its
predictions have no spread. The failure is in the forward pass, before any
optimiser is involved, which is precisely what the soma parameterisation defect
predicts. The evolutionary arm is not simply weak: at the same budget it scores
1.000 ± 0.000 at fan-in 4 and 8, beating the gradient arm outright. It loses
only where the forward pass has already died.

So the architecture is not hard to train by gradient descent. Above roughly 16
inputs, as built, it is hard to train **at all**.

## ADR-0079 — The overview page leads with measured geometry, not a rendering

**Status:** accepted · 2026-12-26

### Context

The page was asked to take two reference designs: a biotech landing page that
opens on a large, soft-lit cell, and a precision-medicine page built on warm
paper with a row of big numerals, colour-blocked bands and a molecular
structure. The project's own direction (ADR-0075) is already the warm-paper
half of that, so the gap was the 3D: the page argued for a platform that
reconstructs lesions and screens compounds, and showed a schematic diagram and
two flat screenshots.

The reference pages solve this with stock renders — a glowing cell, a tumbling
ribbon. Those are illustrations of a category, not of a product, and this
project cannot ship one: a decorative cell on the page that argues for honest
reporting would be the exact failure the register exists to catch.

### Decision

Both 3D objects on the page are **endpoint responses saved verbatim**.

- The hero is `GET /api/twin/{run_id}/mesh` for BUSI `malignant (1).png`:
  864 triangles, 1,302 vertices, 69,526 px of lesion, segmented by the shipped
  U-Net and reconstructed by `build_twin`.
- The screening figure is `GET /api/screening/molecule/BACE_45`: 40 heavy
  atoms, 44 bonds, the compound the quantum kernel ranked first.

Both are parsed on the page by the **same strict schemas the live application
uses** (`meshSchema`, `moleculeEnvelope`) and drawn by the same geometry
functions, so the page cannot render either differently from the instrument,
and a half-written asset blanks the figure instead of drawing a corrupted one.
`landingAssets.test.ts` asserts every figure in the captions against the
shipped files, so regenerating an asset from a different scan or compound
fails the build rather than leaving a caption describing something else.

The numeral row takes the reference's form and refuses its content. Of its four
figures two are failures — 17 claims failed, and held-out Dice is 0.718 against
the 0.75 this project set itself — because a row of flattering numbers is the
one thing this page cannot do and remain what it claims to be. For the same
reason the single full-bleed colour block is spent on **What this is not**
rather than on a call to action.

### What this cost, and what was found doing it

Three defects, all of which had survived the existing gates:

1. **The hero prose was stale.** It read "Thirty-nine claims are registered …
   Fifteen of them fail" while the register said 42 and 17. The tally test
   checks the figures `24 pass, 17 fail` and `of 42 registered claims`; it
   never read the sentence above them. The e2e spec asserted the same two stale
   numbers, and e2e does not run in CI (ADR-0077), so nothing caught it.
2. **A contrast failure in both viewports.** The hint over the molecule and
   twin canvases used `--qdt-ink-3`, a token tuned for the page background, on
   the near-black `well`. In dark theme that is 5.85:1 and passes; in **light**
   it is 2.94:1 and fails AA at 10px. `--qdt-well-ink-2` is the token for that
   surface and gives 7.68:1 in both. Fixed in `MoleculeViewer` and `TwinViewer`.
3. **A near-miss on the tally itself.** Counting the register's rows to build
   the per-module table, a pattern of `\d+\.\d+` skipped claim `1.2b` and
   made the tally look like an off-by-one. It is not — 42 and 17 are correct.
   The register already records this exact trap from a previous occurrence, and
   `test_documentation.py` already accepts a letter suffix. Recorded here
   because the counting pattern is the thing that keeps being wrong, and the
   second person to count these rows should expect it.

### Consequences

- **One context draws at a time — but two exist.** Each stage fetches nothing
  until it is near the viewport and sets `frameloop` to `never` once scrolled
  away. Measured on the real adapter (E23): the hero drew **0 frames across
  165 sampled ticks** while scrolled away. The context itself is *retained*,
  not released, so a reader who has scrolled the whole page holds two live
  WebGL contexts. An earlier draft of this ADR said "one context on the page
  at a time", which was wrong: idling a renderer is not disposing it.
- Both objects turn by themselves, so each carries a visible pause control
  (WCAG 2.2.2) and starts stopped under `prefers-reduced-motion`.
- The lesion is lit by a **raking** key at a summed intensity of 1.95. The
  first attempt summed 3.15 with a frontal key, which is the error ADR-0069
  records against the molecule viewer: ACES carries the lit face toward white,
  the curvature ramp stops being readable, and the caption's claim that the
  surface colour *is* curvature stops being true on screen.
- The camera fits the **smaller** of the horizontal and vertical half-angles,
  read from the renderer. Fitting the vertical alone cropped the lesion on a
  375px stage, where the stage is taller than it is wide.
- The diagram the page used to open with now sits beside the per-module table,
  where it illustrates the module with the weakest record (4 of 12) rather than
  introducing the project.

---

## ADR-0080 — The simulated partition is not a stand-in for a real one

**Status:** Accepted. **Date:** 2026-12-26. **Supersedes nothing.**
**Relates to:** ADR-0072 (claim 2.6), ADR-0002, ADR-0053.

### Context

The federated module partitions one dataset with `dirichlet_partition` at
alpha 0.5. That is the field's standard protocol, and several federated
breast-ultrasound papers name it as their own largest limitation: a Dirichlet
draw over labels cannot reproduce scanner artefacts, population differences or
annotator variability. A prior-art search found no ultrasound study that splits
real data by device, and none that tests whether the simulation predicts what
it stands in for. BUS-BRA records the acquisition device per image, so the test
is possible on the same images.

### Decision

Keep `dirichlet_partition` as the project's simulation tool, and **stop
treating a Dirichlet result as an estimate of a real-partition result**. Every
federated number this project reports must name its partitioning protocol, and
claim 2.6's FAIL is now annotated with the protocol it was measured under.

### Why

E24 measured both on BUS-BRA at identical client sizes. The partitions differ
in kind, not degree, and in opposite directions:

| | client distance | positive-rate spread |
| --- | --- | --- |
| device (real) | **2.4676** | 0.1507 |
| dirichlet (alpha 0.5) | 0.8689 | **0.9268** |

Dirichlet manufactures extreme label imbalance over near-IID features. Real
scanners give mild label imbalance over features 2.84x further apart. The
consequence, for the non-convex model where partitioning matters at all:

| | dendritic skill vs centralised |
| --- | --- |
| device | **1.063** |
| dirichlet | **0.879** |

Claim 2.6 recorded federation as a FAIL at 86.0% of centralised skill. On
BUS-BRA the Dirichlet arm reproduces that failure at 0.879 and the real device
arm passes at 1.063 — same model, same budget, same test set, same client
sizes. The protocol, not the federation, carries a large part of that verdict.
Claim 2.10 is therefore recorded **FAIL**: simulation did not predict reality.

### Consequences

* Claim 2.6's entry and `PROJECT_STATUS.md` now state that its FAIL was
  measured under a Dirichlet partition, with E24's contrast beside it. The
  verdict is not withdrawn: it was correctly measured under its stated
  protocol, and re-running M4 on a real partition is separate work.
* `e24_real_vs_simulated_skew.py` carries a `size_matched_partition` that forces
  client sizes while varying only the skew. A plain Dirichlet draw sets sizes
  *and* ratios, so any comparison against it confounds quantity skew with label
  skew. Future partition comparisons should use the size-matched form.
* The honest limit is recorded everywhere this appears: four scanners at **one
  Brazilian institute** is acquisition shift within a centre, not a
  multi-institutional federation, and must never be described as one.
* A defect in the pre-registration is recorded with the result: claim 2.10 did
  not name which model family adjudicates it, and the two disagree. Later
  claims name the deciding arm.
