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
