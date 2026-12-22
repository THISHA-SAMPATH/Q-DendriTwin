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
**Status:** Accepted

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
