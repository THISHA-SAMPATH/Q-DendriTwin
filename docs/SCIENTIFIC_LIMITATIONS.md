# Scientific Limitations

This document exists so that no reader of this repository can mistake a
simulation for a measurement. It is maintained continuously, not written at the
end. Every limitation listed here is deliberate and known.

Status: **Milestone 0.** No experiments have been run. No results exist yet.
Every performance figure quoted anywhere in this repository is currently a
**target**, not an achievement.

---

## 1. Provenance vocabulary

Every quantitative value in the API, database, UI, charts and reports carries one
of these labels:

| Label | Meaning |
|---|---|
| `MEASURED` | Directly measured from a real source (e.g. a dataset image, a wall-clock timing on this machine). |
| `DERIVED` | Computed from measured or provided data (e.g. a Dice score, a radiomic feature). |
| `SIMULATED` | Produced by a simulation of a physical process (e.g. BB84 photon statistics). |
| `SYNTHETIC` | Artificially generated and not corresponding to any real measurement (e.g. tissue stiffness fields). |
| `ILLUSTRATIVE` | A visual or explanatory representation, not a quantitative result (e.g. the pseudo-volume mesh). |

This is enforced by type, not convention. See ADR-0004.

---

## 2. Module 1 — Dendritic Edge AI

- **No clinical validation.** Nothing in this project has been validated on
  patients, reviewed by a clinician, or approved for any clinical use. No output
  is a diagnosis.
- **Single-institution dataset.** BUSI is one dataset from one institution with
  one vendor's equipment. Results carry no external validity.
- **Small dataset.** 780 images total. Realistic segmentation performance is in
  the region of Dice 0.75–0.82, not 0.9+.
- **Known duplicates.** BUSI contains duplicate and near-duplicate images. A
  naive random split leaks data between train and test and silently inflates
  every metric. We deduplicate by perceptual hash before splitting and report the
  duplicate count. Any published BUSI number that does not mention this should be
  treated with suspicion, including our own earlier drafts.
- **Patient identifiers are largely unavailable** in BUSI, so true patient-level
  splitting cannot be guaranteed. This is stated rather than glossed.
- **The efficiency claim is relative, not absolute.** See ADR-0008: baselines are
  parameter-matched. The blueprint's ResNet-18 comparison is not a valid basis
  for a contribution claim.
- **Latency targets are being re-derived.** The blueprint's "< 30 ms CPU
  inference" assumed a 2022 10-core laptop CPU. This machine has a 2013 4-core
  desktop CPU. See ADR-0001.
- **Rule fidelity is an agreement rate**, measured between pruned Boolean rules
  and the unpruned network on held-out data. It is not evidence that the rules
  are clinically correct.

## 3. Module 2 — Quantum-Secured Federated Learning

- **This is a simulation. It provides no real cryptographic security.** The BB84
  protocol is simulated in software. No photons are involved. Nothing here
  protects any real communication channel. The key *bytes* come from the OS
  CSPRNG; what the simulation decides is **whether a key may exist and how long
  it is**, not one bit of its entropy.
- **No quantum state is represented anywhere in the module.** The attacks and the
  channel are models of what a receiver's counters would show, not simulations of
  quantum operations. This is why no state-vector simulator is needed and why
  `qiskit` is not a dependency, despite appearing in the blueprint's software
  list.
- **"Post-quantum" framing is about the protocol being modelled, not about this
  software.** AES-256-GCM already offers roughly 128-bit security against Grover's
  algorithm; the genuine post-quantum gap in real systems is in key exchange, and
  the practical answer there is a standardised KEM such as ML-KEM (FIPS 203), not
  QKD. This project models QKD for research interest, not as a security control.
- **PNS attacks do not raise QBER.** The blueprint's claim to the contrary is
  incorrect. See ADR-0006. We detect intercept-resend by QBER and PNS by
  decoy-state yield consistency, and we report them separately.
- **The 11% threshold is not our abort criterion.** We abort when the estimated
  secure key rate is non-positive. See ADR-0006.
- **The bounds are asymptotic even though the sampling is finite.** Sessions draw
  finite counts, so the estimator sees realistic fluctuation, but the GLLP and
  decoy bounds carry no failure-probability parameter and no concentration
  inequality. The 100% / 0% abort figures in `SECURITY_MODEL.md` §3.3 are
  **empirical frequencies over 1,400 simulated sessions**, not statistical
  guarantees. This is the largest remaining gap in Module 2.
- **The PNS attacker is idealised** — lossless forwarding and perfect quantum
  memory. That makes the attack stronger than any real adversary, which is the
  conservative direction for a security claim, but means her feasibility figures
  are optimistic.
- **Flower is not used.** It cannot be installed without downgrading this
  project's `cryptography`, `fastapi`, `protobuf` and `starlette` (ADR-0019), so
  FedAvg is implemented directly. `CLAUDE.md`'s stated stack is therefore not
  fully honoured, and no part of the platform claims to use Flower.
- **There is no network transport to secure.** All three "hospitals" run in one
  process; the "transmission" is a function call with an encrypt/decrypt pair
  around it. The AES-256-GCM layer, the replay binding and the abort gate are all
  real and tested, but they are not protecting a wire.
- **Client identity is not authenticated.** A client id is a label. Nothing stops
  a simulated hospital from claiming another's.
- **The dendritic model is too unstable at this data size for the federated
  comparison to resolve anything.** Its seed-to-seed spread (σ ≈ 0.14 AUC) is an
  order of magnitude larger than every federated effect measured, so no claim is
  made about federated dendritic performance beyond "not distinguishable".

## 4. Module 3 — Hybrid Quantum Molecular Screener

- **No quantum advantage is claimed, and none is possible here.** At 6–8 qubits
  the circuits are exactly classically simulable. See ADR-0009.
- **Kernel concentration is not a risk here; it is what happened.** Measured on
  250 real BACE compounds, the off-diagonal mean of the `ZZFeatureMap` kernel
  collapses as qubits are added — 0.351 at 2 qubits, 0.092 at 4, **0.022 at the
  blueprint's 6**, 0.007 at 8, against 0.004 for a pure identity matrix. On the
  *same* six features an RBF kernel sits at 0.347, and its top eigenvalue holds
  40% of the spectrum against the quantum kernel's 2.7%. The quantum Gram matrix
  has collapsed to near-identity, which an SVM cannot generalise from. This is
  the mechanism behind the accuracy gap in `EXPERIMENTS.md` M5.1, and it implies
  the blueprint's "6–8 qubits" range is already past the point of usefulness.
- **A ranking is not efficacy.** A compound appearing at the top of our ranked
  list is not a drug candidate, has not been tested, and should not be described
  as active against anything.
- **The ultrasound-to-target link is a declared assumption, not a prediction.**
  B-mode ultrasound contains no molecular information. Any mapping from an image
  classification to a molecular target in this project is a hard-coded lookup
  that we state explicitly.
- **The task is BACE-1 inhibition, not natural-product screening.** The
  blueprint asks for Kampo phytochemicals screened against a biomarker inferred
  from ultrasound. Neither half is buildable: no public labelled bioactivity set
  of Kampo compounds against one target exists at the scale a benchmark needs,
  and a B-mode image carries no molecular information to infer a target from.
  Module 3 uses MoleculeNet BACE-1 — 1,513 compounds with measured IC50 values
  against β-secretase 1 — so the science is real even though the compounds are
  not natural products and the target is unrelated to breast pathology
  (ADR-0023). The API refuses a request for any other target rather than
  answering it with BACE-1 numbers.
- **Dimensionality reduction loses most of the signal — measured, not assumed.**
  This section previously predicted "well under 15%" of variance retained.
  That estimate was pessimistic: PCA to 6 components retains **35.6%** of the
  variance of a 2,048-bit Morgan fingerprint on BACE. Two-thirds is still
  discarded, and the cost is visible in the results — the same classical
  machinery scores 0.845 on 6-D features against 0.880 on the raw fingerprint.
  The deeper objection stands: PCA assumes Euclidean geometry where
  fingerprints are naturally compared by Tanimoto, and the Tanimoto arm beats
  every compressed arm at every training size.

## 5. Module 4 — 3D Bio-Digital Twin

- **The 3D geometry is not anatomy.** It is a pseudo-volume extruded or revolved
  from a single 2D slice, labelled `ILLUSTRATIVE`. A 2D ultrasound image does not
  establish three-dimensional structure. See ADR-0010.
- **Stiffness overlays are synthetic.** BUSI is B-mode. Measuring tissue
  stiffness requires elastography, which this dataset does not contain. Stiffness
  fields are generated from literature per-class values and labelled `SYNTHETIC`.
- **No biomechanical validity.** No finite-element model here has been validated
  against physical measurement.
- **Volume and dimension readouts derive from the pseudo-volume** and inherit its
  provenance. They are not clinical measurements.

---

## 6. Reproducibility commitments

- Fixed random seeds, recorded per run.
- Dataset provenance, licence and preprocessing recorded in
  `docs/DATA_PROVENANCE.md`.
- Every API response carries `run_id`, `git_sha`, `seed` and `model_version`, so
  any screenshot traces back to a reproducible run.
- Claims are pre-registered in `docs/EXPERIMENTS.md` before experiments run, and
  outcomes recorded against them honestly, including failures.

---

## 7. What has actually been done so far

| Claim | Status |
|---|---|
| Backend environment installed and verified | **Implemented** (Milestone 0) |
| AES-256-GCM round trip | **Implemented** and smoke-tested |
| Everything else in this repository | **Planned** |

---

## Milestone 3 — what the dendritic module does and does not establish

### Established

- The dendritic neuron model is **implemented** and its analytic gradients are
  verified against finite differences to a relative tolerance of 1e-5 across
  every parameter.
- Boolean rules are extracted from the trained network with measured fidelity
  of **0.977 ± 0.019** on held-out synthetic data.
- The forward pass takes **0.085 ms** on this CPU; the full feature pipeline
  takes **31.6 ms** per 128x128 scan.
- The blueprint's pixel-level formulation **does not train** at fan-in 20 or
  above. This is measured, not argued (`experiments/m3_underflow.py`).

### Not established, and stated as such

- **No accuracy advantage.** On the project's own benchmark the dendritic model
  (0.654 ± 0.026) is beaten by logistic regression with 19 parameters
  (0.717) and by a parameter-matched MLP (0.752), and matched by a depth-3
  decision tree. The project makes no superiority claim. See ADR-0014.
- **Nothing about breast ultrasound.** Every figure comes from parametric
  phantoms. The generator encodes BI-RADS-flavoured distinctions drawn from
  descriptive literature, so a model trained on it has learned the generator's
  assumptions, not tissue.
- **No segmentation.** There is no segmentation network, so there are no Dice,
  IoU or HD95 figures, and the pipeline cannot run without a mask supplied from
  outside. The classifier raises rather than guessing one.
- **No ONNX export, no quantisation, no pruning-vs-accuracy curve.** All need
  PyTorch, which is not installed.
- **Feature scaling is calibrated to the phantom generator**, from the 1st and
  99th percentiles of 120 phantoms at a held-out seed. Every extracted rule
  threshold is therefore interpretable only relative to that generator until
  recalibrated on real data.
- **Rule fidelity is not clinical validity.** It measures agreement between the
  rule set and the network. A faithful explanation of a wrong model is still
  wrong.
- **The shipped checkpoint has rule fidelity 0.739**, below the 8-branch
  average, because the four-literal cap truncates its longer branches.
  Readability and faithfulness trade against each other.

### Known instability

The dendritic model is seed-sensitive. Across five seeds, test accuracy ranged
from 0.583 (base rate, a complete failure) to 0.683. One seed produced AUC
0.431 — below chance — under the final configuration. Any single-seed figure
from this model should be treated as unreliable; the shipped checkpoint's seed
was selected on the validation set for this reason.

---

## Milestone 3, part 2 — what real data changed

Part 1's figures came from a phantom generator written for this project. Part 2
re-ran everything on BUSI. **Where the two disagree, part 2 is the result.**

### Established on real data

- **A compact U-Net segments BUSI lesions at Dice 0.718 [0.665, 0.764]** on a
  deduplicated, leak-free test split, with no benign/malignant bias.
- **The ONNX export is numerically faithful** — zero disagreeing mask pixels out
  of 524,288 — and 3.48× faster than PyTorch on this CPU.
- **BUSI is 22.3% redundant**, and a naive split leaks 30.1% of the test set.
- **Annotation leakage is worth 16.3 accuracy points** on malignancy
  classification.
- **The pipeline runs end-to-end** on 125 of 129 held-out scans, refusing the
  other 4 rather than guessing.

### Not established, and now known not to be

- **"Explainable Boolean rules" does not hold on real data.** At a readable
  four literals per branch, the extracted rules agree with their own model on
  44.2% of cases — below the 67.4% a constant answer would achieve. Faithful
  rules exist (0.938) but run to a 14-literal conjunction. See ADR-0018.
- **The dendritic model has no measured advantage.** In the deployable
  condition it scores 0.792 against logistic regression's 0.798 and a depth-3
  tree's 0.791, with 289 parameters against 19. The 2.5-point spread across all
  four models is smaller than its own seed-to-seed variation (±0.029).
- **Part 1's claim that the dendritic model is "the weakest of four" does not
  replicate in the deployable condition.** It was the weakest on phantoms and on
  radiologist masks; with predicted masks the four models are indistinguishable.
  Both the earlier negative finding and this correction are reported.

### Specific dangers in the current state

1. **The segmenter invents lesions in healthy tissue.** Only 16 of 26 normal
   scans come back clean. The false regions are small (1.05% of image area on
   average) but this is the clinically dangerous direction of error, and the
   malignancy classifier is never shown normal scans at all — it is trained and
   evaluated only on cases that have a lesion. **The pipeline has no "no lesion
   present" output path**, so a normal scan with a spurious mask will be
   assigned a malignancy label.
2. **4 of 129 lesions are missed entirely.** These now raise instead of
   returning a confident benign call, but a raised error is not a clinical
   result either.
3. **8 BUSI duplicate groups carry inconsistent labels** — the same image appears
   as both benign and malignant. This caps achievable accuracy for every model
   and is a defect in the reference standard we cannot repair.
4. **One dataset, one centre.** BUSI is 780 images from a single institution
   acquired on specific equipment. Nothing here establishes behaviour on another
   scanner, another population, or another operator.
5. **HD95 is in resampled pixels, not millimetres.** No physical interpretation
   is available, because BUSI distributes no pixel spacing.
6. **Feature calibration is dataset-specific.** The ranges are measured from the
   BUSI training split and carried in the checkpoint. A model served against
   another dataset without recalibration will mis-scale every input.

### What would be needed to claim clinical relevance

External validation on a second dataset from a different centre, with
radiologist agreement measured on the same cases, prospective rather than
retrospective collection, pixel spacing so distances mean something, and a
"no lesion" path through the pipeline. None of that is in scope here, and
nothing in this repository should be read as progress toward it.

## Module 1 served over HTTP — what the panel does and does not claim

Wiring Module 1 to `POST /diagnostics/analyse` changed nothing about the
model. It did make three existing limitations visible to anyone who uses it,
which is the point of serving it at all.

### The model cannot report a normal scan

There is no "no lesion" class. Every scan produces a mask and a label. On a
BUSI `normal` frame — a scan containing no lesion — this checkpoint segments
2,332 px (0.87% of the frame) and classifies it **suspicious at 0.519**.

This is not an edge case found by searching; it is the first normal scan in the
dataset. Across held-out normal scans the segmenter marks **1.05%** of the
frame on average.

The panel therefore renders a standing notice directly beneath every verdict,
not behind a disclosure and not at the foot of a scrolling panel. A result from
this module is not evidence that a scan is normal, and a `suspicious` label on
a lesion-free scan is a false positive the model has no way to avoid.

### A confident classification often has no rule behind it

`extract()` returns the highest-ranked rule when none fires, so a caller that
does not check gets a default presented as an explanation. The response carries
`fired` per rule and `any_rule_fired` for the analysis; the UI marks a
non-firing rule as context and says in as many words that nothing explains the
result.

The first benign scan in the dataset is exactly this case: classified
`not_suspicious` at **0.998** with **no rule firing**.

### Per-rule support and fidelity were never measured

The shipped checkpoint has no evaluation set saved with it, so per-rule support
is `0.0` from `extract_rules`, and the metadata has no per-rule fidelity at
all. Both are now reported as **not measured** rather than as figures
(ADR-0026). The rule-set fidelity that *was* measured — **0.442** at four
literals — is reported in the cohort block instead, with the plain statement
that these rules reproduce fewer than half the network's decisions.

### Every result carries its cohort

A per-image confidence has no scale on its own. Each response embeds the
measured held-out figures for the checkpoint: accuracy **0.806 [0.736, 0.876]**
against a majority-class rate of **0.674**, ROC AUC **0.836**, mean Dice
**0.718** (the blueprint's 0.75 target was **not met**), and an empty-mask rate
of **3.1%** on scans that do contain a lesion.

These come from `m3_segmentation.json` and `m3_busi_checkpoint.json`. If those
files are absent the endpoint fails with `adapter_unavailable` rather than
substituting a number.

### Uploads are treated as hostile

The client filename is never used; files are stored as `scan-<uuid4>.<ext>`
from a server-side format probe. The declared content type is ignored. Byte
count and decoded pixel count are both capped, since a byte cap alone does not
bound memory. `GET /diagnostics/mask/{run_id}` requires a well-formed UUID and
confines the resolved path under the runs directory.

This is input hygiene for a research demonstration on one laptop. It is not an
assessment of the service as deployable software, and no such assessment has
been made.

## Module 4 served over HTTP — what the twin does and does not claim

The twin reconstructs geometry from the lesion mask a diagnostics run produced.
Everything below is a limitation of that geometry, in addition to every
limitation of the mask it is built from (§2), which it inherits in full.

### The third dimension is invented

A B-mode frame is one plane through the tissue. It constrains a lesion's extent
in two directions and carries **no information whatsoever** about the third. The
slab's thickness is therefore a drawing choice: 0.5 × the region's equivalent
diameter, `2·sqrt(area/π)`, in pixels. It is labelled `illustrative`, the rule
is served in the response, and the panel states it above the viewport rather
than below it.

This is not a volumetric reconstruction. It is not a measurement of a lesion's
shape in three dimensions. Nothing about the depth of the object on screen
corresponds to anything in the patient.

### The surface is not the mask

The outline is simplified so the mesh fits the 8,000-triangle budget (ADR-0001).
The tolerance actually used is served with every reconstruction and is a bound:
no vertex of the rendered surface lies further than that many pixels from the
traced mask boundary. On BUSI lesions it is 0.5 px and the resulting solid's
volume is within 1–6% of area × thickness, the deficit being the boundary that
simplification shaved off.

Holes in a mask are not traced. A hole in a B-mode segmentation usually means
the segmenter was unsure, not that there is a void, so the twin does not draw
one and claim it means something.

### Size on screen is not scale

The camera zooms to fill the viewport, because lesions range from under 1% to
around 35% of a frame's area and a fixed camera either loses the small ones or
crops the large ones. A region covering 0.6% of a scan and one covering 26%
therefore look alike. The frame outline is drawn for context but falls outside
the view for a small lesion, so the panel reports **share of frame** as a
figure. That figure, not the picture, is what distinguishes them.

### No stiffness or biomechanical overlay exists

B-mode carries no elastography, so there is no measurement from which to compute
one, and none is served. See ADR-0029. The blueprint asks for this and the
project is not delivering it, deliberately, because the only way to deliver it
would be to fabricate it.

What the surface *is* coloured by is boundary curvature — the turning angle per
pixel of the traced outline, in radians per pixel. That is derived from the real
mask. It is a property of the segmentation's margin, which is an approximation
of the lesion's margin, not of the lesion's margin itself.

### An empty twin is not a normal scan

Three distinct outcomes reach the panel and are shown differently:

| What happened | What the twin shows |
|---|---|
| No scan analysed | the idle empty state |
| Analysed; segmenter localised nothing | "Nothing localised to reconstruct", with the 3.1% held-out empty-mask rate |
| Analysed; every region below the 25 px floor | "Nothing to render", with the measurements |

None of the three is evidence that a scan is free of disease. On held-out scans
that **did** contain a lesion, the segmenter returned an empty mask 3.1% of the
time. On a BUSI *normal* scan — no lesion present — it paints a region anyway:
`normal (1)` yields a slab covering 0.87% of the frame, which the panel renders
and labels, beside a classification of `suspicious` at 0.519.

### Fragmentation is counted, not hidden

A U-Net mask is not guaranteed to be one blob. Regions below 25 px are treated
as speckle and not meshed, at most 8 regions are drawn, and the response reports
how many were found, how many were drawn, and the mask area that was found but
not rendered. Rendering only the largest piece silently would present a
fragmented segmentation as one clean finding.

## The platform as a whole — what the modules do and do not say to each other

Each module's own limitations are above. This section is about the limitation
that belongs to none of them individually and is the easiest to miss: **the
platform is not the pipeline the blueprint draws.**

### One of the four links exists

| Link | Status | What is actually true |
|---|---|---|
| Dendritic AI → Bio-digital twin | **Connected** | The twin is reconstructed from the mask that analysis produced — the same file on disk. |
| Dendritic AI → Federated / QKD | Not connected | The BB84 simulation reads no scan. No gradient from an uploaded frame has ever been transmitted. The federated round is served from a recorded run (ADR-0020). |
| Federated / QKD → Molecular screening | Not connected | The benchmark is a recorded comparison over a fixed compound set. It consumes nothing the simulation produces. |
| Dendritic AI → Molecular screening | Not connected, and not merely unbuilt | See below. |

### The screener and the scans are about different diseases

The molecular screener targets **BACE-1**, a β-secretase studied in
**Alzheimer's disease**. The scans are **breast ultrasound**. There is no
therapeutic relationship between the two.

This is worth stating plainly because the interface asserts otherwise without a
word of code: four panels sit side by side, a frame goes in at one end and
ranked compounds come out at the other. A reader forms the impression from the
arrangement, not from a claim anyone wrote.

**No compound this platform ranks is a candidate treatment for anything a scan
shows.** The session report therefore carries no compound at all — not a SMILES
string, not a score, not a rank — because stating the mismatch in prose while
rendering a ranking beside a lesion verdict would assert in layout what the
prose denies.

### What the session report is, and is not

`GET /api/session/{run_id}` is a record of what the platform wrote down for one
scan. It runs no model and recomputes nothing: a figure that was not recorded is
reported as not recorded.

It is **not** a clinical report, a second opinion, or a summary of evidence. It
contains no interpretation that the diagnostics panel does not already carry,
and inherits every limitation of the segmenter and classifier that produced the
figures in it (§2), including that the classifier has no "no lesion" output and
cannot report a scan as normal.

`analyses.dice` is deliberately null for an uploaded frame. There is no
radiologist mask for a scan a user supplies, so there is no agreement score for
it; the Dice the API reports is the checkpoint's held-out mean and belongs to
the cohort, not to this case.

### Deduplication is by content, and only for scans

Two uploads of the same bytes are one scan. This keeps the leakage story honest
— the same BUSI frame submitted twice under different names must not read as two
independent cases — but it defends against nothing subtler. A re-encoded,
cropped, or resized copy of the same image has a different digest and will be
recorded as a different scan.

Analyses are not deduplicated, deliberately: re-analysing one scan under a
different seed or adapter set is a different result and is recorded as one.
