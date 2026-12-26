# Experiments

Claims are **pre-registered here before the experiment runs**, and outcomes are
recorded against them afterwards, including failures. A claim whose result is
never filled in is a claim that was not tested.

Status: **15 experiments have been run** (E1–E9, M4.1–M4.4, M5.1–M5.2, R1).
The tables immediately below are the *register* — the claims and targets as
written before anything ran, left unedited. Outcomes are reported against them
in **[Outcome reconciliation](#outcome-reconciliation)**, which is the honest
place to read what happened.

A register whose result column is never filled in is worthless, and this one sat
empty for five milestones while the experiments it describes were being run and
written up three hundred lines further down. That gap is itself recorded, in
ADR-0036.

---

## How to read this file

| Column | Meaning |
|---|---|
| Claim | Stated before running anything |
| Target | The number we said we would hit |
| Result | What actually happened; `—` means not yet run |
| Verdict | `PASS`, `FAIL`, `PARTIAL`, or `—` |

A `FAIL` stays in this file. It is not deleted or rewritten.

---

## Module 1 — Dendritic Edge AI

| # | Claim | Target | Result | Verdict |
|---|---|---|---|---|
| 1.1 | BUSI duplicates are found and excluded before splitting | duplicate count reported; zero perceptual-hash collisions across split boundaries | — | — |
| 1.2 | Compact U-Net segments lesions | Dice ≥ 0.75 on held-out | — | — |
| 1.3 | Dendritic head matches a **parameter-matched** baseline | within 2 points of baseline F1 | — | — |
| 1.4 | Pruned Boolean rules agree with the network | fidelity ≥ 0.90 on held-out | — | — |
| 1.5 | Rule set is small enough to read | ≤ 8 rules covering ≥ 80% of cases | — | — |
| 1.6 | CPU inference latency on **this** machine | measure and report; no target asserted in advance (ADR-0001) | — | — |
| 1.7 | Each dendritic compartment contributes | ablation of synaptic gate / branch product / membrane sum each degrades performance measurably | — | — |
| 1.8 | ONNX export is faithful | max abs difference vs PyTorch < 1e-4 | — | — |
| 1.9 | The harm from the branch product **scales with fan-in** | under gradient training, the AUC gained by replacing the branch product with a mean grows monotonically with the number of features, across at least 4 of 5 fan-in points | — | — |
| 1.10 | Gradients, not the architecture, are the obstacle | under **gradient-free** training the same substitution gains no more than 0.05 AUC at the largest fan-in, where gradient training gains more | — | — |
| 1.11 | The gradient reaching a synapse decays with fan-in | median \|∂L/∂w\| at initialisation falls by at least one order of magnitude from the smallest to the largest fan-in | — | — |

**1.9 to 1.11 were registered before E21 was run**, on 2026-12-25, with the
trainer already written and tested (`test_evolutionary.py`) and no results in
hand. They exist because 1.7 produced a finding nobody predicted — removing the
branch product *improves* AUC — and a finding nobody predicted is the kind most
easily explained after the fact. The mechanism below is stated in advance so it
can fail.

The reasoning: a branch's output is a product of its synapses, so
`∂L/∂w` for every synapse in a branch is proportional to that product, which
decays geometrically with fan-in (`m3_underflow`: 9.5e-07 at 20 synapses,
8.9e-16 at 50). The forward pass survives this because it is computed in log
space; the backward pass cannot. If that is the whole story, a gradient-free
optimiser should not share the problem — which is what 1.10 tests, and what
would distinguish "this architecture is bad" from "this architecture cannot be
trained this way".

**What would falsify the hypothesis**: 1.9 failing (the harm does not grow with
fan-in) would mean the BUSI and breast-cancer results are task artefacts.
1.10 failing — the substitution helping just as much without gradients — would
mean the branch product is a poor component regardless of optimiser, which is a
*stronger* claim about the architecture and a weaker one about this project's
training. Either outcome gets recorded.

**Budget cut, 2026-12-26, recorded before any result was seen.** The first E21
launch ran 7h54m without finishing and wrote nothing — its output was buffered
to a file and lost when the run was stopped, so *no result from it was ever
observed*. The evolutionary trainer costs about `parameters^1.75`: measured on
this machine at 10.7 s for 33 parameters and 34.9 s for 65, fan-in 64 (513
parameters) projected at 2.2 h and the `digits` dataset (64 features, 1797
samples) at 9.9 h, together about 70% of the experiment. Both were removed.
What was deliberately **not** cut is the per-run optimiser budget (popsize 8,
maxiter 60, scaled with dimension): starving the optimiser would make the
gradient-free arm underperform for a reason unrelated to the hypothesis, and
since 1.10 passes when that arm gains little, a thin budget would manufacture
its own confirmation. **Claim 1.10 is therefore evaluated over fan-in 4 to 32**
(33 to 257 parameters) and its "largest fan-in" means 32, not 64; the claim is
silent about 64. The run also records `de_converged` per run, so an
under-trained evolutionary arm is visible in the results rather than hidden.

Notes:

- The blueprint's "< 30 ms CPU inference" and "≥ 70% fewer parameters than
  ResNet-18" targets are **superseded**. See ADR-0001 and ADR-0008. The first
  assumed a 2022 10-core laptop CPU; this machine has a 2013 4-core desktop CPU.
  The second uses a baseline that any small U-Net beats without any dendritic
  computation, making it unfalsifiable.

## Module 2 — Federated learning and simulated QKD

| # | Claim | Target | Result | Verdict |
|---|---|---|---|---|
| 2.1 | Decoy-state key rate reproduces published results | within an order of magnitude of Ma et al. (2005) reference curve over 10–100 km | — | — |
| 2.2 | Intercept-resend is detected by QBER | QBER → 0.25 ± 0.01 under full random-basis IR | — | — |
| 2.3 | **PNS is detected without a QBER rise** | QBER statistically unchanged; `Y1` / `e1` consistency check trips (ADR-0006) | — | — |
| 2.4 | Abort criterion is key-rate based | 100% of sessions with estimated `R ≤ 0` abort, and the reason is recorded | — | — |
| 2.5 | Vacuum-state yield equals the dark-count rate | within sampling error | — | — |
| 2.6 | Federated training converges | federated reaches ≥ 90% of centralised Dice | — | — |
| 2.7 | Federated round fits in available RAM | peak RSS measured and reported; target below 3.0 GB | — | — |
| 2.8 | Encrypted updates round-trip | AES-256-GCM decrypt recovers weights bit-exactly | — | — |
| 2.9 | **A device partition of BUS-BRA is more heterogeneous than a size-matched Dirichlet one** | mean pairwise client distance in the 18 condition-C features at least 1.5x the Dirichlet partition's, same client sizes, same seeds | — | — |
| 2.10 | **Dirichlet label skew predicts the federated cost of real acquisition skew** | federated AUC differs by at most 0.02 between the size-matched Dirichlet partition and the real device partition | — | — |
| 2.11 | Federation over the real device partition clears the same bar claim 2.6 used | federated AUC at least 90% of centralised skill above chance, the floor-preserving reading of ADR-0072 | — | — |

Notes:

- Results are asymptotic. No finite-key analysis is implemented, so 2.4 is a
  statement about the asymptotic regime, not a statistical guarantee.
- 2.6 will likely show a gap, with roughly 260 images per client across 3 non-IID
  clients. The gap is the finding.

## Module 3 — Molecular screener

**Blocked.** The prediction task is not yet chosen. No experiment can be
pre-registered until the following are fixed and recorded here:

- Target or endpoint (a defensible, public, traceable bioactivity task).
- Source dataset and exact query.
- Activity cutoff and how the grey zone is handled.
- Train/test split protocol.

Candidate approaches under consideration, to be decided by evidence rather than
preference:

1. A single well-populated ChEMBL target with abundant actives and inactives,
   chosen for data quality rather than for narrative fit.
2. A standard public benchmark task (for example a MoleculeNet classification
   set), which buys comparability with published baselines.

Once chosen, the pre-registered claims will be:

| # | Claim | Target |
|---|---|---|
| 3.1 | Quantum and classical arms use identical folds | fold indices identical, verified by test |
| 3.2 | Kernel matrix is well-formed | PSD, unit diagonal |
| 3.3 | Kernel does not concentrate | off-diagonal spread above a stated floor |
| 3.4 | Fair comparison reported with uncertainty | ROC-AUC with bootstrap CI for both arms |
| 3.5 | Cost is reported honestly | qubit count, circuit depth, wall-clock, kernel evaluations |

**No quantum advantage will be claimed.** See ADR-0009. A tie or a loss is an
acceptable result.

## Module 4 — 3D bio-digital twin

| # | Claim | Target | Result | Verdict |
|---|---|---|---|---|
| 4.1 | Mesh fits the GPU budget | ≤ 8,000 triangles (lowered from the blueprint's 15,000 for HD 4600) | — | — |
| 4.2 | Interactive frame rate on Intel HD Graphics 4600 | ≥ 30 FPS sustained; 60 FPS aspirational | — | — |
| 4.3 | WebGL2 is available on this GPU and driver | verified in Milestone 1 | — | — |
| 4.4 | Every synthetic value is badged | UI test: a `Quantity` cannot render without its provenance badge | — | — |

## End-to-end

| # | Claim | Target | Result | Verdict |
|---|---|---|---|---|
| 5.1 | Per-scan path latency, with federated and screening cached | measure and report | — | — |
| 5.2 | Full reproduction from a clean environment | `scripts/reproduce_all.ps1` completes green | — | — |

The blueprint's "under 2.5 seconds" end-to-end target is **provisional** pending
measurement on this hardware.

---

## Outcome reconciliation

Each pre-registered claim against what was measured. `FAIL` rows stay; a claim
that was never tested says so rather than being quietly dropped.

Figures here are read from `experiments/results/*.json`, not retyped from prose.

### Module 1 — Dendritic Edge AI

| # | Target | Measured | Verdict |
|---|---|---|---|
| 1.1 | duplicates found and excluded | 174 redundant of 780 images; 38 exact and 171 near-duplicate pairs; **8 groups span classes**; a naive split would have leaked 47 | **PASS** |
| 1.2 | Dice ≥ 0.75 held-out | **0.718** mean, 95% CI [0.665, 0.764]; median 0.819 | **FAIL** — target lies inside the CI, so the shortfall is not resolved by this sample |
| 1.2b | Dice on an external centre (ADR-0047) | **0.578**, 95% CI [0.562, 0.593] on 1,875 BUS-BRA images; lesion missed entirely on 11.3% against 3.1% on BUSI | **FAIL** — the target lies far outside this CI, and the failure mode is bimodal rather than gradual |
| 1.3 | within 2 points of a parameter-matched baseline | dendritic 0.654 accuracy vs MLP 0.752 (−9.8) and logistic regression 0.717 (−6.3, with 15× fewer parameters) | **FAIL** |
| 1.4 | rule fidelity ≥ 0.90 | **0.938**, uncapped (3 branches, 20 literals) | **PASS**, uncapped only |
| 1.5 | ≤ 8 rules covering ≥ 80% | no cap satisfies 1.4 and 1.5 at once — see E8 | **FAIL** |
| 1.6 | measure CPU latency, no target | 8.81 ms PyTorch, **2.46 ms** ONNX Runtime (3.48×), single scan; characterised over 200 timed passes in E16, where the model is 16% of the segmentation stage | **PASS** (measured) |
| 1.7 | each compartment contributes | measured by removing each one at matched parameter count (E19): the synaptic gate contributes (**−0.2405** AUC without it), the membrane sum is not distinguishable from zero, and removing the **dendritic branch product raises** test AUC from 0.6859 to **0.8197** | **FAIL** — one compartment of three contributes; the conjunction costs accuracy and buys the rules (ADR-0071) |
| 1.8 | ONNX parity < 1e-4 | **1.23e-5** max abs; 0 of 524,288 mask pixels disagree | **PASS** |
| 1.9 | the branch product's harm grows with fan-in, 4 of 5 points | gain from removing it, by fan-in on a fixed task: **+0.120, −0.075, −0.201, −0.075, −0.124** — only **1 of 4** steps increases | **FAIL** — refuted, and the sign is wrong: on a conjunctive target the product *helps* above 4 inputs |
| 1.10 | gradient-free training gains ≤ 0.05 where gradient training gains more, fan-in 4 to 32 | at fan-in 32 the evolutionary arm gains **+0.334** (0.500 → 0.834), not ≤ 0.05, while the gradient arm gains **−0.028**; on Breast Cancer Wisconsin's 30 real features the evolutionary arm gains **+0.480** against the gradient arm's +0.280 | **FAIL** — refuted on both halves, and the sign is reversed: the gradient-free optimiser benefits *more* from removing the branch product, not less (E21) |
| 1.11 | median \|∂L/∂w\| falls an order of magnitude from least to greatest fan-in | branch output falls from 8.6e-05 to **7.8e-75** (70 orders), and the gradient does **not fall at all**: 0.045, 0.050, 0.135, 0.049, 0.093 | **FAIL** — refuted by its own measurement; the log-space forward pass and the normalised branch weight cancel the decay (ADR-0078) |

### Module 2 — Federated learning and simulated QKD

| # | Target | Measured | Verdict |
|---|---|---|---|
| 2.1 | within an order of magnitude of Ma et al. (2005) | run at the paper's own GYS parameters and operating point, the maximal secure distance is **140.62 km** against the **140.55 km** its Figure 2 caption states — a relative error of **0.05%** (E20). The project's own defaults give 188.46 km because its receiver is more optimistic | **PASS** — three orders of magnitude inside the bar |
| 2.2 | IR drives QBER → 0.25 ± 0.01 | **0.2575** ± 0.0012 over 200 sessions | **PASS** |
| 2.3 | PNS detected with no QBER rise | PNS QBER **0.015036**, honest channel **0.015036** — identical to six figures; decoy criterion aborts **100%**, QBER rule **0%** | **PASS** |
| 2.4 | key-rate criterion aborts 100% | **1.00** under the key-rate test | **PASS** |
| 2.5 | vacuum yield = dark-count rate | tested analytically over 5 configurations (E9): `yield_n(0)` returns Y₀ bit-for-bit; `gain(0)` agrees to 1.1e-16 absolute, a cancellation residue from `y0 + 1 − exp(−ηµ)` | **PASS** |
| 2.6 | federated ≥ 90% of centralised | the claim named Dice for a task that has no Dice: what is federated is the label classifier, not the segmenter. Restated in AUC at the unchanged 90% bar (ADR-0072) — dendritic central **0.7349** → federated **0.7021**, which is 95.5% of the raw score but **86.0%** of the skill above chance | **FAIL** — 86.0% against a 90% bar, on the floor-preserving reading. Measured under a **Dirichlet alpha-0.5 partition**: E24 later found that protocol reproduces the failure (0.879) where a real device partition passes (1.063) on the same model, budget and client sizes, so part of this verdict belongs to the simulation rather than to federation (ADR-0080) |
| 2.7 | peak RSS below 3.0 GB | **0.030 GB** peak working set during a 4,000,000-pulse decoy-state session (E9). Covers the serving process only: the training environment loads torch and is not measured here, and the browser is not counted | **PASS** |
| 2.8 | AES-256-GCM round-trips bit-exactly | asserted in the test suite | **PASS** |
| 2.9 | device partition at least 1.5x the Dirichlet partition's client distance | real scanners put clients **2.4676** apart in the 18-feature space against the size-matched Dirichlet partition's **0.8689** — a ratio of **2.84** (2.69 without U-Systems) | **PASS** — the real partition carries 2.8x the shift a simulated one does, so 2.10 has something to measure (E24) |
| 2.10 | Dirichlet and device partitions within 0.02 AUC | in the primary 4-client analysis the dendritic gap is **0.0338** (device 0.6958, Dirichlet 0.6620), outside the bar; logistic agrees to 0.0038 but its partitions are all within 0.004 of each other, so it has no effect to predict | **FAIL** — refuted in the one arm where the partition changes anything (E24) |
| 2.11 | device-partition federation at least 90% of centralised skill above chance | **1.063** dendritic and **1.005** logistic over the real device partition, against a 0.90 bar; the same dendritic arm on the *simulated* partition gives **0.879** and would fail it | **PASS** — federation over the real partition matches centralised within seed variation (E24) |

### Module 3 — Molecular screener

The register declared this module **blocked** pending a chosen task. It was
unblocked in Milestone 5 — BACE-1 (MoleculeNet), option 2 of the two candidates
listed, chosen for comparability with published baselines. The register was
never updated to say so.

| # | Target | Measured | Verdict |
|---|---|---|---|
| 3.1 | identical folds across arms | fold indices identical, asserted by test | **PASS** |
| 3.2 | kernel PSD, unit diagonal | verified; shortcut agrees with pairwise circuits to 9e-17 | **PASS** |
| 3.3 | kernel does **not** concentrate | off-diagonal mean **0.351 → 0.092 → 0.022** at 2 → 4 → 6 qubits | **FAIL** — and this failure is the mechanism behind every other Module 3 result |
| 3.4 | ROC-AUC with uncertainty | bootstrap CIs; BCa intervals, Cohen's *d_z* and Holm correction added in R1 | **PASS** |
| 3.5 | cost reported honestly | 6 qubits, 94 gate layers, 18.7 s vs 1.0 s for Tanimoto | **PASS** |

### Module 4 — Bio-digital twin

| # | Target | Measured | Verdict |
|---|---|---|---|
| 4.1 | ≤ 8,000 triangles | 864 on a representative malignant frame | **PASS** |
| 4.2 | ≥ 30 FPS on Intel HD 4600 | measured on the named adapter (E17): **16.7ms median, 59.9 FPS**, 0 of 97 frames over 33.4ms while orbiting | **PASS** |
| 4.3 | WebGL2 available | verified in Milestone 1 | **PASS** |
| 4.4 | no `Quantity` renders without its badge | contract test walks every response model | **PASS** |

### End-to-end

| # | Target | Measured | Verdict |
|---|---|---|---|
| 5.1 | measure per-scan path latency | measured end to end over 60 requests (E18): **117.9 ms** median round trip, **154.3 ms** p95, of which the two models are **57.8 ms** (49%) and everything else 58.8 ms; inference alone characterised in E16 | **PASS** (measured) |
| 5.2 | a one-command reproduction completes green | `scripts/reproduce.ps1` (not `reproduce_all.ps1`) re-runs 5 experiments, diffs every field against the committed results and checks 13 cited figures; exits 0 | **PASS** (ADR-0051) |
| 5.3 | BUS-BRA shares no image with BUSI before it is used as a test set | 10 of 1,462,500 pairs flagged by perceptual hash; none survived correlation calibration or visual inspection | **PASS** (ADR-0046) |
| 5.4 | the external drop is a harder sample, not a worse model | BUS-BRA lesions are *larger* (median area 0.0621 vs 0.0547) and the model still fails more within matched size strata | **FAIL** — it is a genuine generalisation failure (ADR-0048) |
| 5.5 | this project's deduplication agrees with the published manual audit of BUSI | against the 2023 audit, `dct-phash-64` at threshold 6 scores **100.0%** precision and 91.3% recall; it misses 30 of the 346 images the audit places in a duplicate group | **FAIL** — it agrees on what it finds, and does not find everything (ADR-0053) |
| 5.6 | the group-aware split keeps every duplicate off the train/test boundary | three audit duplicate groups span train and test, affecting **1.9%** of the test set, because the phash groups that defined the split never contained those pairs | **FAIL** — residual leakage, reported rather than re-split (ADR-0053) |
| 5.7 | the defects published in 2023 can be located in this project's own files | all 780 names join; Table 3 of the letter is reproduced cell by cell, leaving **529** images; **70** axilla frames, 52 of them in training | **PASS** (ADR-0053) |

| 5.8 | training on the audit's clean subset beats training on the same number of unfiltered images | paired on 105 shared test images: Dice **0.6912** clean against **0.6582** control, difference +0.0329 [+0.0046, +0.0648], Wilcoxon p = 0.030 | **PASS** — real, and small (ADR-0054) |
| 5.9 | the served checkpoint can be compared against the retrained arms | it trained on 64 of the 105 shared test images; the comparison is refused by the tool rather than reported | **FAIL** — contaminated reference, not a control (ADR-0054) |
| 5.10 | retraining the whole pipeline on the clean subset improves what the application serves | the v2 classifier reached **0.890** [0.824, 0.945] accuracy and ROC AUC 0.954 on the 91 lesion-bearing scans of a genuinely held-out set, where v1 reached 0.806 [0.736, 0.876] on a test set partly made of its own training images, with **two** rules at uncapped fidelity **1.000** against v1's one at 0.938 — and then transferred worse, and was withdrawn | **FAIL** — the internal gain was real and did not improve what is served (ADR-0055, reversed by ADR-0057) |
| 5.12 | the clean-subset model transfers to another centre at least as well as the model it replaced | paired over the same 1,875 BUS-BRA images at an unchanged threshold: external Dice **0.5145** against **0.5777**, difference **−0.0632** [−0.0756, −0.0506], Wilcoxon p < 1e-6, 1,051 of 1,875 worse | **FAIL** — the served model is the worse of the two externally (ADR-0056) |
| 5.13 | the gain from removing the dataset's published defects survives a change of centre | at matched training-set size, clean minus control is **−0.1020** [−0.1138, −0.0903] externally against **+0.0329** on held-out BUSI; the lesion is missed outright on **14.83%** of external scans against the control's **4.69%** | **FAIL** — the sign reverses and the magnitude triples (ADR-0056) |
| 5.11 | cleaning the training data reduces false lesions on healthy scans | the served model returns **8 of 14** normal scans clean, against v1's 16 of 26; mean false-positive area fell from 1.05% to 0.20% of the frame, but the rate of inventing a mask at all did not improve | **FAIL** — overlap improved and the abstain failure did not (ADR-0055) |

### Tally

**26 PASS · 19 FAIL · 0 not reconciled · 0 NOT TESTED**, of **45** registered
claims. A test asserts these five numbers against the rows above, because the
first version of this line was counted by hand and was wrong.

It was wrong a second time, and more instructively. Claims 1.2b, 5.3 and 5.4
were registered in December 2026 when the external validation was designed, not
at the start of the project, and the pattern that counts these rows read ids as
`digits.digits` — so **1.2b was silently skipped and the line under-reported
FAIL by one while the test went on passing**. A check that cannot see a row is
indistinguishable from a check that approves of it. The pattern now accepts a
letter suffix.

**1.9 and 1.11 are the register's first pre-registered refutations.** Both were
written down before E21 ran, with the mechanism stated and a falsification
condition attached, and both were refuted by their own first measurement: the
gradient does not decay with fan-in, and the branch product's harm does not
grow with it. What the investigation found instead was a defect nobody had
registered a claim about — the soma threshold is clipped to a floor above the
value 16 inputs already need, so the model saturates (ADR-0078, E22).

**1.10 is the third, and it refutes the hypothesis the other two were built
on.** It asked whether gradients were the obstacle: if the branch product's
problem were the backward pass, a gradient-free optimiser should not share it,
so the substitution should buy that optimiser almost nothing. Measured, the
gradient-free arm gains **more**, not less — +0.334 against the gradient arm's
−0.028 at fan-in 32, and +0.480 against +0.280 on Breast Cancer Wisconsin's 30
real features. Both halves of the condition fail and the sign is reversed.

The reason is in Part B of the same run, and it is not an optimiser failure.
At fan-in 32 the objective landscape is **perfectly flat** — loss standard
deviation 0.0000, range 0.0000, 100% of sampled parameter sets producing a
constant output — and the full arm scores exactly 0.500 ± 0.000, which is what
this experiment reports when a model's predictions have no spread at all. The
forward pass has gone degenerate before any training starts. No optimiser can
select on an objective that returns the same number everywhere, so the obstacle
was never the gradient; it is the forward pass, which is what ADR-0078 found at
the soma and what E19 measured on BUSI.

That reading survives the one objection that would otherwise sink it. This run
was **cut to an affordable budget** (above), and a starved optimiser would fail
in exactly this way for an unrelated reason. It was not starved: the same
optimiser at the same budget scores **1.000 ± 0.000** at fan-in 4 and 8, and
0.965 on wine, beating the gradient arm's 0.767, 0.947 and 0.795 on the same
tasks. It is defeated only where the landscape has collapsed, and at fan-in 16,
where 99.5% of samples are degenerate, it scores 0.804 ± **0.277** — some seeds
collapse and some do not, which is what a half-dead objective looks like.

E21's gradient arm also reproduces 1.9's pattern at different seeds and sample
size (+0.218, −0.079, −0.206, −0.028 across fan-in 4 to 32: one increase in
three steps, mostly negative). It does not change that FAIL; it corroborates it.

One caution about 1.9 that its FAIL does not capture. The task was a two-literal
conjunction padded with noise, chosen so that fan-in would be the only thing
varying. It is also the one target a product of synapses is ideally suited to,
so the comparison was not neutral between the arms: it held the architecture's
best case fixed while varying fan-in. That is a flaw in the design, not in the
recording, and it is why the measured sign disagrees with E19 on BUSI and with
E22 on Breast Cancer Wisconsin, where the target is not conjunctive. The
defensible reading across all three is that the branch product's value depends
on whether the target is conjunctive, which is not what 1.9 asked.

Three rows here postdate their own measurement in the sense that they were
registered once the external-validation work was scoped. That is weaker than
pre-registration and is marked as such rather than presented as the same thing.

**`not reconciled` is now empty, and so is `NOT TESTED`.** Five rows carried
`not reconciled` as a standing excuse. Two were measurable and had simply never
been run — 2.5 and 2.7, resolved in E9 for the cost of one script, which is the
least flattering way a register entry can be closed. Three looked unresolvable
and were moved to NOT TESTED with the reason stated: 1.7's ablation varied the
input rather than the model's compartments, 2.1 needed reference values nobody
had digitised, and 2.6 was written in Dice against an experiment that reports
AUC. A fourth, 4.2, had never been measured on the hardware it names.

All four are now closed, and three of the four reasons turned out to be
narrower than they looked:

* **4.2** was measurable all along. Nobody had asked the machine what GPU it
  has; it is the Intel HD 4600 the claim names. E17 → **PASS**.
* **2.1** did not need the figure digitised. The paper states its parameters in
  Table 1 and its maximal secure distance in the Figure 2 caption, and those are
  quotable. Run at the paper's own parameters the simulation lands 0.05% away
  from its published 140.55 km. E20 → **PASS**.
* **1.7** needed an ablation that had never been written: each compartment
  removed at matched parameter count. E19 → **FAIL**, and the most informative
  failure in the register. The dendritic branch product — the compartment the
  project is named after — costs accuracy rather than buying it.
* **2.6** was a genuine drafting error: it named Dice for a task that produces
  no masks. Restated in AUC at the unchanged 90% bar (ADR-0072) → **FAIL** at
  86.0% of centralised skill above chance.

Two of the four closed as passes, two as failures, and none by relaxing a
threshold. A claim that cannot be evaluated as written is a flaw in the claim;
leaving it unevaluated when it can be is a different flaw, and both are worth
more said than hidden behind an em dash.

The founding FAIL rows are **1.2, 1.3, 1.5 and 3.3** — and they are not
scattered misses. They are the claims carrying the blueprint's central premises: that the
segmenter would be accurate enough, that the dendritic model would hold its own
against a matched baseline, that its rules would be both faithful and readable,
and that the quantum kernel would not concentrate. Every one of them was tested
properly and every one of them failed. That is the project's principal result,
stated in one place rather than assembled from nine narrative sections.

E19 has since added a fifth of the same kind, and it belongs with them: the
dendritic branch product, the architecture's defining compartment, is **worse
than its absence** on this task — 0.6859 AUC with it against 0.8197 without.
The premise under the project's own name is now measured, and it did not hold
either. ADR-0071 keeps the compartment anyway, for the explanation it buys, and
publishes the price.

---

## R3 — What duplicate leakage is worth to a memorising model

Run 2026-12-23, 30 paired seeds, 37.7 min CPU. Raw output in
`experiments/results/r3_deep_leakage.json`.

**Question.** R2 found leakage inflation on BUSI is capacity-dependent: −0.002
AUC for an 18-feature logistic regression, +0.072 for 1-NN on raw pixels. But
nobody publishes a 1-NN classifier. Published audits report a single figure per
dataset, **0.019–0.026 macro-AUC**. Where does a CNN — the thing people actually
publish — actually sit?

**Setup.** Same 638 images and same malignant-vs-benign task as R2. A small CNN
(285,569 parameters, three conv blocks, flattened head, 64×64 greyscale), trained
40 epochs with no augmentation and no early stopping, because memorisation is
the mechanism under test. Two split protocols, paired on seed: stratified random
(groups ignored) against group-aware. The naive split leaks 39.5 of 128 test
images on average.

**Validity check.** Mean train ROC-AUC **0.9994** — the network memorised, so the
mechanism was present. Had this come in below 0.99 the result would be void.

### Result

| | naive | grouped |
|---|---|---|
| Test ROC-AUC | 0.8367 ± 0.0324 | 0.8150 ± 0.0380 |

**Inflation +0.0218**, 95% BCa **[+0.0053, +0.0372]**, Cohen's *d_z* 0.48,
Wilcoxon p = 0.0155, naive higher in **20 of 30** seeds.

### Finding: the published figure is right, and it is right for the model that matters

Placed against R2's other arms, every one on the same images and the same task:

| model | inflation | 95% BCa |
|---|---|---|
| Logistic regression, 18 features | −0.002 | [−0.013, +0.009] |
| MLP, 18 features | +0.008 | [−0.002, +0.018] |
| **CNN, 64×64 pixels** | **+0.022** | **[+0.005, +0.037]** |
| 5-NN, raw pixels | +0.030 | [+0.014, +0.048] |
| 1-NN, raw pixels | +0.072 | [+0.061, +0.084] |

Three things follow, and the second is the one that costs this project a claim.

1. **The effect is real for a CNN.** The interval excludes zero and the sign is
   consistent across two thirds of seeds.
2. **It independently confirms the published 0.019–0.026 range.** +0.022 sits
   almost exactly in the middle of it. The audits are **correct**, not
   understated, for the architecture class they are quoted about. The outcome
   that would have been worth writing up — inflation well above 0.026 — did not
   happen.
3. **Capacity is not the whole story.** The CNN (+0.022) sits *below* 5-NN
   (+0.030) despite far greater capacity. Pixel-space nearest-neighbour methods
   exploit a duplicate more directly than a network that has learned partly
   generalising features. "Capacity" is the wrong word for the axis; "how
   directly the model can match a test image to a stored one" is closer.

### What survives, stated narrowly

The spread across model classes is **0.000 to 0.072 on one dataset** — a factor
the single published figure does not express. That is the only claim here the
literature does not already contain, and it is a refinement, not a finding.

### Limits

- *d_z* = 0.48 is a small-to-medium effect and **10 of 30 seeds went the other
  way**. This is a real but noisy result, not a clean separation.
- One architecture, one image size, one dataset. A ResNet or a U-Net may differ.
- 64×64 greyscale is smaller than published BUSI work typically uses.

---

## Seeds and reproducibility

Every run records `run_id`, `git_sha`, `seed`, `model_version` and the full
configuration. Split files are committed. Experiment configs live in
`experiments/`; outputs go to `D:\qdt\runs\` and are never committed.

---

# Milestone 3 — Dendritic Edge AI

Run 2026-12-22 on Intel Core i5-4440 (4 cores, 3.10 GHz), Python 3.11.9,
NumPy 2.4.6. No GPU. Raw output in `experiments/results/*.json`.

> **All data in these experiments is SYNTHETIC.** Every figure describes the
> implementation running on parametric phantoms whose ground truth is known by
> construction. None of it is a result about breast ultrasound, and nothing here
> is clinically validated. BUSI is not on disk (see "Blocked", below).

---

## E1 — Does the dendritic product underflow at pixel-level fan-in?

**Script:** `experiments/m3_underflow.py`
**Question:** The blueprint applies the dendritic model directly to pixels.
ADR-0007 rejects that. Is the rejection justified?

### Design

A task that depends on exactly two features regardless of input dimension, so
any failure belongs to the architecture rather than the task. Input dimension
swept from 6 to 500; both soma forms trained for 400 epochs, 8 branches, seed
20261222.

### The arithmetic, before any training

A branch computes a product of sigmoids. At n inputs each near 0.5:

| fan-in | 0.5^n | representable in fp32? |
|---|---|---|
| 20 | 9.54e-07 | yes |
| 100 | 7.89e-31 | yes |
| 200 | 6.22e-61 | **no** |
| 500 | 3.06e-151 | **no** |

### Result

| fan-in | linear soma (blueprint) | log soma | min branch activation |
|---|---|---|---|
| 6 | 0.995 | 0.995 | 2.1e-29 |
| 12 | 0.995 | 0.980 | 3.3e-34 |
| 20 | **0.833 = base rate** | 0.998 | 6.3e-48 |
| 50 | 0.823 = base rate | 0.825 = base rate | 4.5e-92 |
| 100 | 0.815 = base rate | 0.995 | 8.7e-172 |
| 200 | 0.825 = base rate | 0.953 | 1.8e-305 |
| 500 | 0.818 = base rate | **1.000** | **0.0** |

### Findings

1. **ADR-0007 is confirmed, and the failure arrives earlier than predicted.**
   The audit estimated the blueprint's architecture would break somewhere past
   100 inputs. It breaks at **20**. The limit is not representing Z — fp32
   handles 9.5e-07 comfortably — it is that the gradient with respect to every
   weight in a branch scales with that branch's output.

2. **The diagnostic is unambiguous.** At fan-in 20 and above, the linear soma's
   largest weight gradient sits at exactly 1.0e-05, which is the L1 term. The
   data gradient has vanished entirely; only the regulariser still moves weights.

3. **Log-space training survives total underflow.** At fan-in 500 the branch
   product is exactly 0.0 in **float64**, and the log soma still reaches 1.000
   accuracy, because the product is never formed.

4. **Honest anomaly:** the log soma also failed at fan-in 50, between two
   dimensions where it succeeded. Single seed, so this is run-to-run variance
   rather than a property of the architecture. It is the reason every figure in
   E2 is averaged over five seeds.

### What this does not show

Nothing about images. It shows that *this* architecture cannot be trained at
pixel fan-in by gradient descent in this formulation. A different parameterisation
or normalisation might rescue it.

---

## E2 — Dendritic model against parameter-matched baselines

**Script:** `experiments/m3_dendritic.py`
**Question:** On the project's own 18 radiomic features, does the dendritic
model earn its complexity?

### Design

900 synthetic phantoms, split 540 / 180 / 180 (train / validation / test). The
label is a two-term DNF over four independent binary traits:

```
(irregular_margin AND hypoechoic) OR (taller_than_wide AND posterior_shadow)
```

**This favours the dendritic model by construction** — its branches are
conjunctions OR-ed at the membrane, so the target is in its native function
class. Any reading of the results has to account for that.

Each trait is expressed through *overlapping* continuous parameter ranges, so no
single feature separates the classes. Verified: the best single-feature
threshold reaches 0.695 against a base rate of 0.605, and
`test_no_single_feature_separates_the_classes` fails the build if that ever
exceeds 0.85.

Baselines take the same 18 features. The MLP is sized to the dendritic model's
parameter count. Hyperparameters for the dendritic model were selected on the
**validation** set; the baselines were left at defaults, which if anything
favours the dendritic model. Five training seeds; test evaluated once.

### Result (test set, mean ± sd over 5 seeds)

| model | parameters | accuracy | ROC AUC | balanced acc |
|---|---|---|---|---|
| MLP (14 hidden) | 281 | **0.752 ± 0.008** | **0.842 ± 0.004** | 0.749 |
| Logistic regression | **19** | 0.717 ± 0.000 | 0.794 ± 0.000 | 0.705 |
| Decision tree (depth 3) | 22 | 0.656 ± 0.000 | 0.694 ± 0.000 | 0.635 |
| **Dendritic (8 branches)** | 289 | **0.654 ± 0.026** | 0.702 ± 0.035 | 0.640 |

Test base rate: 0.583.

### Finding: the dendritic model is the weakest of the four

This is a negative result for the blueprint's central premise, and it is worth
stating plainly rather than burying:

- It is beaten by **logistic regression with 19 parameters** — 15× fewer — by
  6 accuracy points and 9 AUC points.
- It is beaten by a parameter-matched MLP by 10 accuracy points.
- It does not beat a depth-3 decision tree, which is its direct competitor on
  interpretability and uses 22 parameters.
- And this is **on a task constructed in its favour.**

It does clear the base rate (0.654 against 0.583), so it learns something. But
nothing here supports a claim of superiority, and the project will not make one.

### Finding: tuning traded readability for nothing

A validation sweep selected 16 branches over 8. On test the two are
indistinguishable in accuracy (0.643 ± 0.024 against 0.654 ± 0.026) while 16
branches made the output markedly less readable:

| branches | rule fidelity | extracted literals |
|---|---|---|
| 8 | **0.977 ± 0.019** | **7.2** |
| 16 | 0.919 ± 0.061 | 12.6 |

8 branches is the shipped default, chosen on interpretability — a criterion
fixed before the runs — not on test accuracy.

### Finding: the extracted rules are faithful

Rule fidelity, the agreement between the Boolean rule set and the network it
came from, is **0.977 ± 0.019** on held-out data at 8 branches. The explanation
is honest about the model. It says nothing about whether the model is right.

### Measured latency on this CPU

| stage | time |
|---|---|
| Feature extraction (18 features, 128×128) | 31.6 ms |
| Dendritic forward pass | 0.085 ms |
| **Total per scan** | **31.6 ms** |

The model is not the cost; feature extraction is, by a factor of 370. The
blueprint's "< 30 ms CPU inference" target is met for the model and missed for
the pipeline — and both numbers exclude segmentation, which does not exist yet.

### A methodological error worth recording

The first checkpoint was trained with a seed carried over from a sweep run at a
different `k_soma`. Under the final configuration that seed scored 0.544
accuracy / **0.431 AUC** on test — below chance. Selecting on stale results
from a different configuration is how a shipped checkpoint ends up worse than
its own reported numbers. `m3_train_checkpoint.py` now selects the seed on the
validation set under the final configuration, which rejected that seed
(validation AUC 0.458).

### Shipped checkpoint

`D:\qdt\models\dendritic_rules_v1.npz`, 3.9 KB, trained on synthetic phantoms,
seed selected on validation.

| metric | value |
|---|---|
| Test accuracy | 0.656 [0.583, 0.722] |
| Test ROC AUC | 0.718 |
| Test base rate | 0.544 |
| Rule fidelity | 0.739 |
| Rules / literals | 4 / 10 |

Its rule fidelity (0.739) is well below the 8-branch average because the
four-literal cap truncates this seed's longer branches. Readability and
faithfulness trade against each other here, and the trade is visible rather than
hidden.

---

## Blocked, and why

Two parts of Milestone 3 are not done. Both need an approval under
`CLAUDE.md` §12, and neither was started without one.

| Blocked | Needs | Size |
|---|---|---|
| Segmentation network (U-Net), Dice/IoU/HD95, ONNX export | PyTorch + ONNX Runtime, CPU wheels | ~1.5 GB installed, on a C: drive with 16.4 GB free |
| BUSI evaluation, perceptual-hash deduplication, real-data recalibration | The BUSI dataset (780 images) | ~200 MB, plus a Kaggle account or the Scientific Data mirror |

Until BUSI is present, the feature scaling ranges stay calibrated to the phantom
generator, and no figure above transfers to real data.

---

# Milestone 3, part 2 — real data

Part 1 (above) ran on synthetic phantoms because BUSI and PyTorch were not yet
approved. Both were approved on 2026-12-22 and this part re-runs the work on
real data. Where part 1 and part 2 disagree, **part 2 is the result** — part 1
measured a generator I wrote myself.

## E3 — How much of BUSI is duplicated?

**Question.** BUSI is widely said to contain duplicates. How many, and what
would a naive split do with them?

**Method.** 64-bit DCT perceptual hash of every image (resize to 32×32, 2D DCT,
low-frequency 8×8 block excluding DC, threshold at the median), grouped by
union-find at Hamming distance ≤ 6. `experiments/m3_busi_dedup.py`.

**Result.**

| Quantity | Measured |
|---|---|
| Images | 780 |
| Distinct groups | **606** |
| Redundant images | **174 (22.3%)** |
| Exact-hash pairs | 38 |
| Near-duplicate pairs | 171 |
| Largest duplicate group | 4 |
| Cross-class groups | **8** |
| Test images a naive 60/20/20 split would leak | **47 of 156 (30.1%)** |

Examples of 4-image groups: `malignant (6,7,8,9)`, `normal (38,43,50,53)`,
`benign (139,157,65,99)`. The consecutive numbering in the malignant group
suggests successive frames of one acquisition.

**Findings.**

1. **Nearly a third of a naive test set is memorisation.** Any BUSI figure
   published without a deduplication procedure should be read with that in mind,
   including, until this experiment, our own plan's targets.
2. **Exact hashing is not enough.** It finds 38 pairs and misses the 171
   near-duplicate pairs, which are the bulk of the problem.
3. **8 groups are labelled inconsistently** — the same image appears as both
   benign and malignant (6 groups) or benign and normal (2). This is a defect in
   the reference standard and caps achievable accuracy for every model.
4. The split is now assigned by group and verified; `verify_no_group_leaks`
   raises rather than warns, and `test_leak_verifier_actually_catches_a_leak`
   checks that the guard itself works.

Recorded as ADR-0016.

## E4 — The feature ranges were badly wrong for real data

**Question.** `FEATURE_SPECS` ranges were calibrated on phantoms. How much real
data do they clip?

**Method.** Raw (unscaled) features from the 389 training lesions, radiologist
masks, compared against the phantom ranges.
`experiments/m3_busi_features.py`.

**Result.** Worst-calibrated features, by fraction of real training values
falling outside the phantom range:

| Feature | Phantom range | BUSI p1–p99 | Clipped |
|---|---|---|---|
| `margin_definition` | [1.40, 3.60] | [0.63, 2.05] | **64.8%** |
| `posterior_ratio` | [1.10, 2.60] | [0.19, 9.72] | **56.8%** |
| `margin_gradient` | [0.04, 0.17] | [0.02, 0.10] | **57.3%** |
| `lesion_to_background` | [0.25, 0.95] | [0.18, 2.03] | 36.5% |
| `elongation` | [0.50, 1.00] | [0.21, 0.94] | 34.4% |
| `height_width_ratio` | [0.50, 1.80] | [0.22, 1.28] | 27.5% |

**Finding.** Three of eighteen features were clipped for more than half their
real inputs — they were close to constants. `contrast_glcm` is the opposite
problem: its real range [0.001, 0.014] occupies the bottom 17% of the phantom
range [0, 0.08], so it used a sixth of its resolution. All BUSI experiments
recalibrate from the **training split only**; calibrating on all splits would
leak the test distribution into the feature scaling.

## E5 — Annotation leakage, and the three mask conditions

**Question.** The first BUSI classification run gave logistic regression 0.961
accuracy and 0.974 AUC, with `extent` alone at 0.940 AUC. Is that real?

**No.** Six of eighteen features (the `shape` group: `area_fraction`,
`circularity`, `elongation`, `height_width_ratio`, `extent`,
`perimeter_roughness`) are computed **from the mask alone**. With radiologist
masks they encode an expert's judgement made with the diagnosis known.
`extent` — lesion area over bounding-box area — is a pure property of a
human-drawn contour.

**Method.** The same four models under three conditions.
`experiments/m3_busi_ablation.py`, 5 seeds, 389 train / 129 test lesions,
test base rate 0.674.

**Condition A — all 18 features, radiologist masks (NOT REPORTABLE).**

| Model | Parameters | Accuracy | AUC |
|---|---|---|---|
| MLP (14 hidden) | 281 | **0.971 ± 0.003** | **0.986** |
| Logistic regression | 19 | 0.961 ± 0.000 | 0.974 |
| Decision tree (depth 3) | 22 | 0.907 | 0.934 |
| Dendritic | 289 | 0.819 ± 0.073 | 0.865 |

Strongest single feature: `extent`, AUC 0.940.

**Condition B — 12 features, shape group removed, radiologist masks.**

| Model | Parameters | Accuracy | AUC |
|---|---|---|---|
| MLP (13 hidden) | 183 | **0.848 ± 0.006** | **0.912** |
| Logistic regression | 13 | 0.837 ± 0.000 | 0.881 |
| Dendritic | 193 | 0.811 ± 0.036 | 0.850 |
| Decision tree (depth 3) | 22 | 0.752 | 0.870 |

Strongest single feature: `posterior_ratio`, AUC 0.888.

**Findings.**

1. **Removing six mask-derived features costs logistic regression 12.4
   accuracy points** (0.961 → 0.837) and the MLP 12.3 (0.971 → 0.848). That gap
   is the size of the annotation leak, measured.
2. **Condition B still leaks.** The radiologist's mask still determines *where*
   the intensity, margin and acoustic features are measured. Only condition C
   (predicted masks) is free of it.
3. **The dendritic model is the weakest or joint-weakest in both conditions**,
   which replicates the phantom finding of part 1 on real data. In A it is last
   by 14 points; in B it is third of four, within one standard deviation of
   logistic regression.
4. **It is, however, by far the most robust to the leak's removal**: −0.8 points
   versus −12.4 (logistic), −12.3 (MLP) and −15.5 (tree). The honest reading is
   that it never exploited the shape features much in the first place, not that
   it is more robust by design.
5. **Rule fidelity improves when the shape features are removed** — 0.771 ±
   0.174 in A, 0.936 ± 0.037 in B. In A the four-literal cap truncates branches
   that depend on many shape features; with fewer features the branches fit
   inside the cap.
6. The depth-3 tree in condition A reads
   `IF extent <= 0.631 AND elongation > 0.255 AND circularity <= 0.727 THEN malignant`
   — three mask-shape conditions and nothing from the image at all. It is a
   compact, legible, and scientifically worthless rule for this task.

Recorded as ADR-0017.

## E6 — Segmentation on deduplicated BUSI

**Method.** Three-level U-Net, base width 8, **121,033 parameters**, 128×128
input, BCE + soft Dice, Adam 1e-3 with cosine decay, 60 epochs, horizontal flip
and intensity jitter. 469 train / 156 validation / 155 test, grouped split.
Epoch and threshold both chosen on validation; the test split was evaluated
once. `experiments/m3_segment.py`.

**Result.** Best validation Dice 0.674 at epoch 54; selected threshold 0.6.

| Test metric | Value |
|---|---|
| **Dice, mean** | **0.718 [0.665, 0.764]** |
| Dice, median | 0.819 |
| IoU, mean | 0.619 [0.567, 0.665] |
| HD95, median | **9.58 px at 128×128** (defined on 125/129) |
| Dice on benign (87) | 0.719 |
| Dice on malignant (42) | 0.718 |
| Lesions predicted empty | **4 of 129** |
| Normal scans predicted clean | **16 of 26** |
| Mean false-positive area on normals | 1.05% |
| Forward pass, warm | 8.8 ms |

**Findings.**

1. **Dice 0.718 is a modest, honest result** for 121k parameters on 389
   effective training lesions. The mean sits well below the median (0.819),
   which is the signature of a few total failures rather than uniform mediocrity
   — consistent with the 4 empty predictions.
2. **No class bias.** Benign and malignant Dice agree to within 0.001, so the
   segmenter is not quietly better at one class.
3. **Normal scans are the weak point.** Only 16 of 26 come back clean; the other
   10 get a small spurious region. Mean false-positive area is 1.05% of the
   image, so these are small, but a lesion detector that invents lesions in
   healthy tissue is the clinically dangerous direction of error.
4. **HD95 is in pixels, not millimetres.** BUSI ships no pixel spacing, so no
   conversion exists and no comparison with a published millimetre figure is
   meaningful. It is undefined on 4 cases (empty prediction) and reported as
   NaN there rather than substituting the image diagonal, which would turn a
   total miss into a finite, averageable number.
5. **Comparison with published BUSI Dice is not available to us.** Reported
   figures are typically 0.70–0.80, but we found that a naive split leaks 30% of
   the test set (E3), and published work rarely states a deduplication
   procedure. Our number is not claimed to beat or match theirs; it is measured
   under a stated, leak-free protocol.

## E7 — ONNX export

**Method.** Export at opset 17, then compare ONNX Runtime against PyTorch on 32
real held-out scans. `experiments/m3_onnx_export.py`.

| Check | Result |
|---|---|
| Max absolute difference | **1.23e-05** (tolerance 1e-4) |
| Mean absolute difference | 6.80e-07 |
| Thresholded mask pixels disagreeing | **0 of 524,288** |
| PyTorch latency, single scan | 8.6 ms |
| **ONNX Runtime latency** | **2.5 ms (3.48×)** |
| `.pt` size | 505.7 KB |
| `.onnx` size | 479.1 KB |

**Findings.**

1. **The export is numerically exact to within float tolerance**, and the
   thresholded masks are bit-identical. Parity is verified on real images rather
   than noise, because BatchNorm in eval mode and transposed convolutions are
   where exports usually diverge and both are input-dependent.
2. **The 3.48× speedup is measured, not assumed.** It is the reason serving uses
   ONNX Runtime: the API environment needs a 15 MB dependency instead of
   PyTorch's ~900 MB.
3. **The blueprint's "ONNX cuts memory by 70%" is not supported.** The export is
   5.3% smaller on disk (479 KB versus 506 KB). The real saving is in the
   *serving environment* — 329 MB with onnxruntime against 938 MB with torch, a
   65% reduction — which is a different claim about a different thing, and is
   the one we make.

## E8 — Faithful rules and readable rules are not the same rules

**Question.** The blueprint's premise is that dendritic pruning yields
"explainable Boolean rules". Does it, on real data?

**Method.** Extract rules from the shipped checkpoint at varying per-branch
literal caps and measure fidelity — agreement between the rule set and the
network it claims to explain — on the 129 held-out lesions.

| Literal cap | Branches | Total literals | Rule fidelity |
|---|---|---|---|
| 2 | 6 | 12 | 0.364 |
| 3 | 5 | 14 | 0.434 |
| **4** | 3 | 10 | **0.442** |
| 5 | 3 | 11 | 0.744 |
| 6 | 3 | 12 | 0.806 |
| 8 | 3 | 14 | 0.845 |
| 10 | 3 | 16 | 0.853 |
| **None** | 3 | **20** | **0.938** |

**Findings.**

1. **At the readable setting the rules are not explanations.** With four
   literals per branch — which is what "explainable Boolean rule" implies — the
   rule set agrees with its own model on **44.2%** of cases. The test base rate
   is 0.674, so the rules are *less* predictive of the model's output than
   simply always answering "benign". An unfaithful explanation is worse than no
   explanation, because it invites trust it has not earned.
2. **At the faithful setting the rules are not readable.** Fidelity reaches
   0.938 only uncapped, and the dominant branch is then a 14-literal
   conjunction. Here is the actual rule the deployed model fires on most benign
   cases:

   > `echo_mean > 0.323 AND echo_sd > 0.121 AND echo_entropy > 0.324 AND echo_uniformity < 0.600 AND area_fraction < 0.498 AND circularity < 0.881 AND elongation > 0.274 AND height_width_ratio > 0.397 AND perimeter_roughness < 0.444 AND margin_gradient < 0.799 AND margin_irregularity > 0.229 AND margin_definition > 0.383 AND posterior_ratio < 0.556 AND lesion_to_background < 0.680`

   That is a faithful description of the model and not a human explanation of
   anything.
3. **There is no setting on real data at which the rules are both faithful and
   short.** On synthetic phantoms there was: 0.977 fidelity at 7.2 literals
   (part 1, E2). The difference is the data, not the method — real features are
   noisier, so the network distributes evidence across more synapses and no
   small subset reproduces it.
4. The adapter now defaults to **uncapped**. A long faithful rule can at least
   be audited; a short false one cannot. Recorded as ADR-0018.

## E9 — The deployable number, and what it costs

**Condition C — all 18 features, U-Net predicted masks.** This is the only
condition that measures the pipeline the platform actually runs.

| Model | Parameters | Accuracy | AUC |
|---|---|---|---|
| MLP (14 hidden) | 281 | **0.816 ± 0.006** | **0.868** |
| Logistic regression | 19 | 0.798 ± 0.000 | 0.858 |
| Dendritic | 289 | 0.792 ± 0.029 | 0.841 |
| Decision tree (depth 3) | 19 | 0.791 | 0.827 |

Test base rate 0.674; strongest single feature `posterior_ratio`, AUC 0.815.

**The shipped checkpoint** (seed chosen on validation, test evaluated once):
accuracy **0.806 [0.736, 0.876]**, AUC 0.836, rule fidelity 0.938 uncapped.

### The full leakage picture

| Condition | Masks | Features | Logistic regression |
|---|---|---|---|
| A | Radiologist | 18 | 0.961 |
| B | Radiologist | 12 | 0.837 |
| **C** | **U-Net** | **18** | **0.798** |

**Findings.**

1. **The annotation leak is worth 16.3 accuracy points** (0.961 → 0.798). Any
   BUSI malignancy figure computed from radiologist masks and presented as
   pipeline performance is overstated by roughly that much.
2. **In the deployable condition the four models are indistinguishable.** The
   spread is 2.5 points (0.816 to 0.791), smaller than the dendritic model's own
   seed-to-seed standard deviation of ±0.029. **This reverses the headline
   finding of part 1.** On phantoms and on oracle masks the dendritic model was
   clearly the weakest; once the features carry realistic noise, model choice
   stops mattering on this task.
3. The honest summary of the whole milestone: **the dendritic model is not
   better than logistic regression, and on the deployable task it is not
   detectably worse either.** It costs 15× the parameters for no measurable
   gain, and its interpretability advantage does not survive E8.
4. **4 of 129 test scans cannot be classified at all** because the segmenter
   returns an empty mask. The classifier refuses rather than returning a
   confident negative — see "Integration findings" below.

## Integration findings

End-to-end over all 129 held-out test lesions, real adapters, ONNX segmenter:

| Outcome | Count |
|---|---|
| Classified | 125 / 129 |
| Refused (empty mask) | 4 / 129 |

**A real bug, found only by running the pipeline.** The first end-to-end run
produced this on `malignant (10)`:

```
segment  -> 0 px
classify -> 'not_suspicious' @ 0.744
```

The segmenter found nothing, every feature was therefore zero or undefined, and
the classifier turned that into a **confident benign call on a malignant scan**.
No test caught it: the segmenter was correct to return an empty mask, the
classifier was correct to classify the vector it was given, and the failure lived
in the seam between them. The classifier now raises on an empty mask, and
`test_classify_refuses_an_empty_mask` pins the behaviour.

---

# Milestone 4 — Quantum-secured federated learning

All figures below are **SIMULATED** unless marked otherwise: they come from a
statistical model of a quantum channel, not from a physical one. The
*mathematics* (decoy-state estimation, GLLP rate, AES-256-GCM) is real; the
physics is modelled. `docs/SECURITY_MODEL.md` §1 states the limits.

Environment: `D:\qdt\envs\qdt-serve`, Python 3.11.9, NumPy 2.4.6,
cryptography 51.0.1. No new dependency was installed for this milestone.

Channel parameters, held fixed throughout (after Ma, Qi, Zhao & Lo, *Phys. Rev.
A* **72**, 012326 (2005)):

| Parameter | Value |
|---|---|
| Fibre loss | 0.2 dB/km |
| Detector efficiency | 0.1 |
| Dark count rate | 1 × 10⁻⁶ per pulse |
| Misalignment error | 0.015 |
| Error-correction inefficiency `f(E)` | 1.16 |
| Signal / decoy intensities | μ = 0.5, ν = 0.1, vacuum |
| Sifting factor `q` | 1/2 |

---

## M4.1 — Key rate versus distance

`experiments/m4_keyrate.py` → `results/m4_keyrate.json`. Computed from the
channel model directly, with no sampling, so the curve shows the protocol's
shape rather than finite-key noise.

| Distance (km) | η | Q_μ | QBER | Y₁ᴸ | e₁ᵁ | R / pulse | Secure |
|---|---|---|---|---|---|---|---|
| 0 | 1.00e-01 | 4.88e-02 | 0.0150 | 9.73e-02 | 0.0170 | 9.74e-03 | yes |
| 10 | 6.31e-02 | 3.11e-02 | 0.0150 | 6.13e-02 | 0.0170 | 6.11e-03 | yes |
| 25 | 3.16e-02 | 1.57e-02 | 0.0150 | 3.07e-02 | 0.0171 | 3.05e-03 | yes |
| 50 | 1.00e-02 | 4.99e-03 | 0.0151 | 9.70e-03 | 0.0171 | 9.60e-04 | yes |
| 75 | 3.16e-03 | 1.58e-03 | 0.0153 | 3.07e-03 | 0.0173 | 3.02e-04 | yes |
| 100 | 1.00e-03 | 5.01e-04 | 0.0160 | 9.70e-04 | 0.0176 | 9.40e-05 | yes |
| 150 | 1.00e-04 | 5.10e-05 | 0.0245 | 9.79e-05 | 0.0223 | 7.65e-06 | yes |
| 175 | 3.16e-05 | 1.68e-05 | 0.0438 | 3.16e-05 | 0.0332 | 1.26e-06 | yes |
| **190** | 1.59e-05 | 8.92e-06 | **0.0693** | 1.64e-05 | 0.0482 | **−9.32e-08** | **no** |
| 200 | 1.00e-05 | 6.00e-06 | 0.0958 | 1.07e-05 | 0.0647 | −5.26e-07 | no |
| 250 | 1.00e-06 | 1.50e-06 | 0.3383 | 1.96e-06 | 0.2768 | −7.59e-07 | no |

**Findings.**

1. **The cutoff is between 175 and 190 km**, and at the cutoff QBER is still
   about **6.9%** — below the blueprint's 11% abort threshold. An abort rule
   watching QBER alone would keep serving keys from a channel that cannot
   produce any. This is the second independent reason the criterion was changed
   (ADR-0006); the first is PNS, in M4.2.
2. The rate tracks the transmittance linearly out to ~100 km, where the
   single-photon term dominates, then falls faster as dark counts take over.
   Pinned by a test asserting that ratio against the transmittance ratio.
3. **The decoy bound is tight.** Y₁ᴸ recovers η to within 3.0% at ν = 0.1. The
   gap is the bound's known O(ν) conservatism, not an error: measured at
   ν = 0.1 / 0.05 / 0.02 / 0.01 the gap is 3.03% / 1.48% / 0.58% / 0.29%, so
   gap/ν is constant at ≈0.30 across a tenfold range and extrapolates to zero.
   This is the sharpest available check that the algebra is right and it is
   asserted as a test, not just observed here.
4. QBER rises with distance (0.0150 → 0.3383) purely because dark counts come to
   dominate real detections. No attacker is present in this table.

**Optimal signal intensity**, by grid search:

| Distance (km) | Optimal μ | R / pulse | Multiphoton share |
|---|---|---|---|
| 0 | 0.667 | 1.02e-02 | 0.297 |
| 50 | 0.650 | 9.97e-04 | 0.290 |
| 100 | 0.650 | 9.76e-05 | 0.290 |
| 150 | 0.633 | 7.96e-06 | 0.283 |

The optimum sits near μ ≈ 0.65 and drifts *down* with distance, because longer
links are hurt more by multi-photon pulses. The fixed μ = 0.5 used elsewhere is
therefore slightly conservative, costing about 4% of the achievable rate at
50 km — an acceptable trade for using one intensity across every condition.

---

## M4.2 — Does the abort rule catch the attacks?

`experiments/m4_eve_detection.py` → `results/m4_eve_detection.json`.
200 seeded sessions per condition, 4,000,000 pulses each, 50 km. **1,400
sessions in total.** Aborts are counted under each criterion *separately*, so
the two rules can be compared directly rather than argued about.

| Attack | Mean QBER | σ | Abort: QBER > 11% | Abort: R ≤ 0 | Missed by QBER rule |
|---|---|---|---|---|---|
| none (honest) | 0.0150 | 0.0018 | 0.0% | 0.0% | 0.0% |
| intercept-resend, 100% | 0.2575 | 0.0012 | **100.0%** | **100.0%** | 0.0% |
| intercept-resend, 25% | 0.2006 | 0.0019 | **100.0%** | **100.0%** | 0.0% |
| intercept-resend, 10% | 0.1413 | 0.0025 | **100.0%** | **100.0%** | 0.0% |
| **PNS, full** | **0.0150** | 0.0054 | **0.0%** | **100.0%** | **100.0%** |
| **PNS, 80%** | **0.0151** | 0.0053 | **0.0%** | **100.0%** | **100.0%** |
| beam-splitter, 50% tap | 0.0153 | 0.0026 | 0.0% | 0.0% | 0.0% |

### The blueprint's benchmark, tested

> "100% session abort rate when simulated intercept-resend or Photon-Number-
> Splitting attacks elevate QBER above 11%"

**Holds for intercept-resend. Fails completely for photon-number splitting.**

PNS leaves the mean QBER at **0.0150** against the honest channel's **0.0150** —
identical to four decimal places, which is the attack working exactly as the
physics says it should. Eve keeps one photon from each multi-photon pulse and
forwards the rest undisturbed, so Bob's error rate is untouched. A QBER-only
abort rule aborts **0 of 400** such sessions. The decoy-state criterion aborts
**400 of 400**.

The mechanism is visible in the statistics: to keep the *signal* gain looking
normal Eve must forward multi-photon pulses with probability t ≈ 0.055 at 50 km,
and that same t applied at the *decoy* intensity delivers less than half the
gain Bob expects there, because ν = 0.1 produces far fewer multi-photon pulses.
The inconsistency drives Y₁ᴸ to zero and the rate negative.

### The beam-splitter control

Included precisely because **no abort rule should fire on it**, and none does.
A 50% tap is indistinguishable from 3 dB of extra loss in both gain and QBER.
Its security cost is paid by the GLLP bound itself: the rate falls from
9.60e-04 to 4.79e-04, roughly halving, with no alarm. An implementation that
"detected" it would be reporting a false positive, and a security story that
claimed to detect every attack would be wrong about this one.

### What this does and does not establish

It establishes that the **protocol accounting** behaves correctly over simulated
counts, and that the blueprint's stated detector is inadequate for the attack it
names. It establishes nothing about physical security: there is no quantum
channel here, and §4 of `SECURITY_MODEL.md` lists what is missing (no finite-key
analysis, no device imperfections beyond the four modelled, no detector-side
attacks).

---
## M4.3 — Federated learning over non-IID BUSI shards

`experiments/m4_federated.py` → `results/m4_federated.json`. Features are
Milestone 3's **condition C** — all 18 radiomic features measured on **U-Net
predicted masks**, not radiologist contours — because that is the deployable
pipeline. Condition A's radiologist masks leak the annotation and inflate every
figure by about 16 AUC points (M3.5).

**Data.** 647 lesion scans → 638 with a non-empty predicted mask (9 refused, per
the empty-mask rule from Milestone 3). Near-duplicate grouping at Hamming ≤ 6:
638 scans → **510 groups**, 32 exact pairs, 115 near pairs. Group-aware split:
**510 train / 128 test**, test base rate 0.328.

**Partition.** Dirichlet, α = 0.5, 3 clients:

| | hospital-A | hospital-B | hospital-C |
|---|---|---|---|
| n | 94 | 195 | 221 |
| malignant rate | **0.000** | **0.723** | 0.113 |

Positive-rate spread **0.723**, size imbalance 2.35. Hospital-A sees **no
malignant cases at all** — it cannot learn the task alone, which is the point of
federating. The IID control is balanced (spread 0.064).

**Budget.** Every condition sees the same gradient budget: 15 rounds × 60 local
epochs = 900 steps, so centralised and local-only baselines train for 900 epochs
too. A first run without this made FedAvg appear to *beat* centralised training
by 3 AUC points, which was entirely the 15× budget difference and nothing to do
with federation. The corrected comparison is below.

### Results

Two uncertainties are reported, because they answer different questions and
merging them would overstate precision. **σ(seeds)** is the spread across five
retraining seeds. **[95% CI]** is a 2,000-sample percentile bootstrap over the
128-case test set, for seed 0's model.

| Condition | mean ± σ(seeds) | seed 0 AUC [95% CI] |
|---|---|---|
| centralised logistic, pooled data (ceiling) | 0.840 ± 0.000 | 0.841 [0.764, 0.906] |
| **FedAvg logistic, IID** | **0.840 ± 0.000** | 0.840 [0.764, 0.905] |
| FedAvg logistic, non-IID (α = 0.5) | 0.853 ± 0.000 | 0.853 [0.778, 0.913] |
| FedAvg logistic, non-IID, hospital-B under PNS | 0.839 ± 0.000 | 0.840 [0.761, 0.905] |
| local-only logistic, per hospital | 0.806 ± 0.064 | — |
| centralised dendritic, pooled data | 0.735 ± 0.144 | 0.788 [0.701, 0.864] |
| FedAvg dendritic, IID | 0.732 ± 0.140 | 0.793 [0.710, 0.868] |
| FedAvg dendritic, non-IID | 0.702 ± 0.130 | 0.782 [0.691, 0.863] |
| FedAvg dendritic, non-IID, branch-aligned | 0.702 ± 0.130 | 0.782 [0.691, 0.863] |

### Findings

**1. FedAvg on an IID split reproduces centralised training exactly (0.840 vs
0.840).** This is not a result, it is a correctness check: with full client
participation, synchronised rounds and a convex objective, FedAvg provably
converges to the pooled optimum. Reproducing that to three decimals is evidence
the implementation is right. σ = 0.000 across seeds is likewise expected — full
batch gradient descent on a convex loss reaches the same optimum whatever the
initialisation — and is **not** a precision claim; the ±0.07 bootstrap interval
is the honest uncertainty.

**2. Federating cost nothing measurable.** Centralised 0.840 [0.764, 0.906]
against non-IID FedAvg 0.853 [0.778, 0.913]. The +0.013 is far inside either
interval. No claim is made that federation helped; the correct statement is that
at this data size the experiment cannot distinguish them.

**3. Excluding an entire hospital cost 0.014 AUC — also nothing measurable.**
This is the most interesting number in the table. Hospital-B holds 195 of 510
training cases and **72% of all malignant examples**; the PNS attack on its link
causes it to be rejected in all 15 rounds, so the global model is trained on
A + C alone, where the malignant rate is 0.113 and 0.000. Accuracy barely moved
(0.853 → 0.839).

The explanation is not that hospital-B is unimportant. It is that hospital-C
alone (n = 221, 25 malignant) already spans enough of the feature space for a
19-parameter convex model, and `posterior_ratio` — the strongest single feature
in condition C, AUC 0.815 on its own (M3.5) — is learnable from relatively few
positives. **This result should not be generalised.** With a higher-capacity
model, fewer clients, or an attacker targeting the only client holding a class,
the availability cost would be severe. What the experiment establishes is that
the gate *functions*: rejection is detected, reported per round, and the run
continues on the remaining clients rather than silently accepting the update or
crashing.

**4. Branch alignment is a no-op here, and the permutation worry was overstated.**
`align_branches` changed the result by exactly 0.000, and the diagnostic explains
why: mean pairwise cosine similarity between independently trained clients'
branch matrices is **+0.9321 in the slots as given and +0.9321 under the best
available matching**. There is no permutation to correct.

The reason is structural. FedAvg re-synchronises every client to the global
parameters at the start of each round, so no client ever wanders into a different
branch ordering. The hazard is real in principle — it would return with
independent per-client initialisation, with enough local epochs for clients to
reach different optima, or with asynchronous aggregation where a stale client
rejoins — but it does not arise in this configuration. `modules/federated/fedavg.py`
previously asserted that naive averaging *would* mix unrelated conjunctions; that
claim has been corrected to match this measurement. The alignment code is kept,
tested, and costs nothing when there is nothing to fix.

**5. The dendritic model is too unstable here for any federated comparison.**
Its seed-to-seed σ is 0.130–0.144 AUC, an order of magnitude larger than every
federated effect in the table. The nominal 0.033 "damage" from naive FedAvg is a
quarter of one standard deviation. **No claim is made about federated dendritic
performance**, in either direction. Reducing that variance is prerequisite work,
not a tuning detail.

**6. Wire cost.** 152 bytes of parameters per logistic client per round plus a
16-byte GCM tag = 168 bytes; 2,312 bytes for the dendritic model. Over 15 rounds
and 3 clients that is 7.6 kB and 104 kB respectively — trivial, and worth stating
only because the blueprint treats communication cost as a selling point and at
this model size it is not a constraint.

### What this does not establish

- Nothing about privacy. FedAvg's privacy property is that raw data does not
  move; this experiment does not test gradient-inversion or membership-inference
  attacks, and parameter averaging alone is **not** a privacy guarantee. No
  differential privacy is implemented.
- Nothing about real federation. All three clients run in one process. There is
  no network, no stragglers, no client dropout, no heterogeneous hardware.
- Nothing clinical. The task is malignant-vs-benign on 128 held-out ultrasound
  scans with a 19-parameter model, from predicted masks.

---
## M4.4 — Module 2 at the API boundary

Three endpoints, 39 route tests. No new science: these expose what M4.1–M4.3
measured, under the provenance rules of ADR-0004.

| Endpoint | Provenance of its numbers |
|---|---|
| `POST /api/security/qkd/session` | SIMULATED |
| `GET /api/security/qkd/key-rate-curve` | SIMULATED |
| `GET /api/security/federated/round` | DERIVED (real BUSI scans) |

**Both detectors are reported on every session**, because a client that renders
only QBER would show a photon-number-splitting attack as a healthy link. The
session response therefore carries three separate fields saying otherwise:
`pns_flagged`, `qber_rule_would_abort`, and `missed_by_qber_rule` — the last
being true for 100% of PNS sessions. It also carries an `interpretation` string
naming which detector fired and which did not, so the distinction survives into
any UI that shows only one line.

Verified live against the real adapters:

| Attack | QBER | aborted | pns_flagged | qber_rule_would_abort | missed_by_qber_rule |
|---|---|---|---|---|---|
| none | 0.0139 | false | false | false | false |
| intercept_resend | 0.2556 | true | false | **true** | false |
| **pns** | **0.0148** | **true** | **true** | **false** | **true** |
| beam_splitter | 0.0186 | false | false | false | false |

The curve endpoint reproduces M4.1 exactly — cutoff between **175 and 190 km**
with **QBER 0.0693** at the cutoff — and the federated endpoint returns the
recorded AUC of **0.853** honest and **0.840** with hospital-B excluded, each
labelled `recorded:m4_federated.json`.

### One correction worth recording

The first version capped a request at 5×10⁷ pulses, chosen on the assumption
that more pulses meant proportionally more work. That is wrong: a session draws
**binomial counts** rather than iterating pulses, so sampling costs about 0.2 ms
whether it sends a million or a billion. The cap bought no time and made the
interesting regime unreachable — near the cutoff the decoy gain is ~2×10⁻⁶, so
roughly 1.7×10⁸ pulses are needed before the decoy estimate has even 50
detections, and every request in that range aborted with
`insufficient_detections` rather than on the physics. The cap is now 10⁹.

---
## M5.1 — Quantum kernel versus classical kernels on BACE-1

**Question.** The blueprint's Phase 3 asks to "benchmark PennyLane Quantum
Kernel SVM ROC-AUC against classical RBF-SVM on small-data splits", on the
premise that a quantum kernel helps when data is scarce. Does it?

**Answer: no, and the premise is backwards.** The quantum kernel is beaten by
every classical control at every training-set size, and the gap is *largest*
where the blueprint expects an advantage.

### Setup

| | |
|---|---|
| Dataset | BACE-1 (MoleculeNet), 1,513 compounds, 691 active (45.7%) |
| Labels | published binary `Class`; measured IC50, threshold pIC50 ≥ 7 |
| Features | Morgan fingerprint, radius 2, 2,048 bits (60.7 bits set on average) |
| Compression | PCA to 6 components, fit on training rows only |
| Quantum kernel | ZZFeatureMap, 6 qubits, 2 repetitions, 94 gate layers |
| Splits | scaffold-grouped random, 20% test, 8 seeds |
| Tuning | inner 3-fold CV over C (and γ for RBF), identical budget per arm |

Four arms. `quantum` and `rbf` share the same 6-D features, so any gap between
them is attributable to the kernel. `tanimoto` and `linear` use all 2,048 bits
with no compression — the control the blueprint omits, and the one that says
whether the qubit budget was worth paying.

### Result — mean ROC-AUC over 8 scaffold-grouped splits

| n train | quantum | rbf | tanimoto | linear |
|---|---|---|---|---|
| 50 | **0.588** ± 0.035 | 0.702 ± 0.053 | 0.723 ± 0.060 | 0.747 ± 0.036 |
| 100 | **0.621** ± 0.058 | 0.758 ± 0.040 | 0.788 ± 0.041 | 0.777 ± 0.044 |
| 200 | **0.674** ± 0.049 | 0.782 ± 0.034 | 0.805 ± 0.036 | 0.808 ± 0.027 |
| 400 | **0.721** ± 0.048 | 0.821 ± 0.033 | 0.856 ± 0.020 | 0.852 ± 0.019 |
| all (≈1,210) | **0.790** ± 0.022 | 0.845 ± 0.017 | 0.880 ± 0.016 | 0.884 ± 0.017 |

### The arms share splits, so the comparison is paired

Every arm sees identical training rows, identical test rows and identical inner
CV folds. Comparing across-seed standard deviations throws that pairing away and
is far less sensitive, because most of the variance is "this split is hard",
which moves both arms together and cancels in the difference.

Paired difference, quantum minus control:

| n train | vs rbf | vs tanimoto | vs linear |
|---|---|---|---|
| 50 | −0.114 (t = −7.6) | −0.134 (t = −5.5) | −0.159 (t = −7.3) |
| 100 | −0.137 (t = −5.7) | −0.167 (t = −12.7) | −0.156 (t = −8.7) |
| 200 | −0.108 (t = −4.9) | −0.131 (t = −6.1) | −0.134 (t = −7.6) |
| 400 | −0.100 (t = −7.5) | −0.135 (t = −8.6) | −0.131 (t = −8.0) |
| all | −0.056 (t = −5.9) | −0.090 (t = −7.0) | −0.094 (t = −7.0) |

**The quantum kernel won 0 of 120 paired comparisons.**

> **Superseded by R1.** At 32 seeds the count is 6 of 480. See *R1 — paired
> statistics*; this section is the Milestone 5 record as first written.

### What this says

1. **No quantum advantage, and none was expected.** At 6 qubits the feature map
   is exactly classically simulable — this platform computes the kernel as a
   dense matrix product over 64-amplitude statevectors. The comparison is
   between two similarity functions, not between a quantum and a classical
   computer.
2. **The "small-data advantage" premise is refuted, not merely unsupported.**
   The deficit is −0.114 at n = 50 and shrinks to −0.056 at full data. The
   quantum kernel is *relatively worst* exactly where the blueprint expects it
   to win. At n = 50 it scores 0.588, which is not far above the 0.5 of a coin.
3. **Compression costs about 0.04 AUC, and the blueprint pays it twice.** PCA to
   6 components retains **35.6%** of fingerprint variance. On the full
   fingerprint Tanimoto reaches 0.880; the same classical machinery on 6-D
   features reaches 0.845. The six-qubit budget forces a lossy projection on
   *both* arms, and then the quantum kernel loses again on top of it.
4. **It is also 18× slower.** Ranking the held-out set took 18.7 s for the
   quantum kernel against 1.0 s for Tanimoto (M5.2), for a worse result.

### Why it loses: the kernel collapsed

Not a mystery, and not a tuning failure. Fidelity kernels have a known failure
mode — as qubits are added, encoded states become near-orthogonal and the Gram
matrix approaches the identity, which an SVM cannot generalise from, because no
test point resembles any training point.

Measured on 250 real BACE compounds (random vectors would make every kernel look
equally concentrated, so the probe uses actual fingerprints):

| kernel | off-diagonal mean | top eigenvalue share |
|---|---|---|
| ZZFeatureMap, 2 qubits | 0.351 | 0.380 |
| ZZFeatureMap, 4 qubits | 0.092 | 0.106 |
| **ZZFeatureMap, 6 qubits** | **0.022** | **0.027** |
| ZZFeatureMap, 8 qubits | 0.007 | 0.017 |
| RBF on the same 6 features | 0.347 | 0.400 |
| Tanimoto on 2,048 bits | 0.154 | 0.168 |
| *(a pure identity matrix)* | *0.004* | *0.004* |

At the blueprint's six qubits the average similarity between two molecules is
**0.022**, only five times above what an identity matrix would give. On exactly
the same six features the RBF kernel sits at 0.347, eighty-seven times above it,
and holds 40% of its spectrum in one eigendirection against the quantum kernel's
2.7%.

So the quantum kernel has not merely found worse structure than RBF — it has
very nearly stopped distinguishing molecules at all. The trend also says the
blueprint's stated "6–8 qubit" range is the wrong direction to move in: at 8
qubits the off-diagonal mean falls to 0.007. Adding qubits makes this worse, not
better.

### A caveat that cuts the other way

On any *single* split the arms are hard to separate: at seed 0 the quantum
interval is 0.801 [0.751, 0.846] and the RBF interval 0.851 [0.804, 0.890],
and those overlap. The conclusion rests on the paired analysis over 8 splits,
not on one confidence interval. A reader looking at one split alone could
honestly say the arms are indistinguishable — which is why the endpoint serves
the whole table rather than a single headline number.

### Dataset honesty note

The published `Class` column is used as given, so these numbers stay comparable
with the BACE literature. It agrees with the pIC50 ≥ 7 threshold it encodes for
**98.9%** of rows: 17 compounds are labelled active with pIC50 below 7, one as
low as 2.70. That is label noise in the benchmark, it affects all four arms
equally, and it is reported rather than quietly corrected. `Compound.
label_from_pic50` exposes the threshold-derived label for sensitivity checks.

### Correctness of the kernel shortcut

The textbook fidelity kernel runs one circuit per *pair* — about 1.1 million
circuits for 1,500 compounds. Because the simulator returns statevectors, the
same matrix comes from one circuit per *molecule* plus a Gram product. Checked
against the pairwise construction on random pairs: **max disagreement 9.0e-17**,
i.e. machine precision. That the shortcut exists at all is the honest statement
about the method — a real device cannot hand you its statevector, but nothing
here is classically hard.

Reproduce: `python experiments/m5_kernels.py` (337 s) → `results/m5_kernels.json`

---

## M5.2 — The ranked candidate list

Ranks the held-out assayed compounds rather than unassayed candidates, so every
ranked molecule carries a measured label and the ranking can be *checked*
instead of asserted. Split seed 0: 1,201 train / 312 candidates, base rate
0.490 active.

| backend | ROC-AUC [95% CI] | top-25 hits | enrichment | wall clock |
|---|---|---|---|---|
| quantum | 0.801 [0.751, 0.846] | 22 / 25 | 1.79× | 18.7 s |
| rbf | 0.799 [0.746, 0.844] | 21 / 25 | 1.71× | 4.8 s |
| **tanimoto** | **0.888** [0.849, 0.920] | **24 / 25** | **1.96×** | **1.0 s** |

**These are not the benchmark figures.** This run uses the screener's fixed
default hyperparameters (C = 1.0, γ = 0.25) for a single illustrative ranking;
M5.1 tunes every arm per split and repeats over 8 seeds. That is why quantum and
RBF look level here (0.801 vs 0.799) while the tuned, repeated comparison
separates them by 0.056 with t = −5.9. The authoritative comparison is M5.1.

Enrichment is modest for every backend because the candidate base rate is
already 0.490 — with half the set active, the ceiling on enrichment is about 2×.
A realistic screening library would be far more imbalanced, and these enrichment
figures should not be read as what this method would achieve on one.

Reproduce: `python experiments/m5_screen.py` → `results/m5_screen.json`

---

---

## R4–R6 — External validation, and its prior art

These three are registered claims **1.2b, 5.3 and 5.4**, and their verdicts
live in the Outcome reconciliation section with every other claim -- not here.
A second verdict table is how a document comes to disagree with itself: this
section's first version carried its own PASS/FAIL column, which sat outside
the tally and was counted by nothing.

| id | claim | where its verdict is |
|---|---|---|
| R4 | BUS-BRA shares no image with BUSI | claim 5.3 |
| R5 | a BUSI-trained segmenter transfers | claim 1.2b |
| R6 | the drop is a harder sample, not a worse model | claim 5.4 |

### Prior art, searched after the fact (ADR-0049)

The search that should have preceded these experiments, run before presenting
them. **All three results are replications.**

- BUSI duplication is documented in a **peer-reviewed letter in the same
  journal as the dataset**: [Pawłowska, Karwat & Żołek, Data in Brief 2023;48:109247](https://pmc.ncbi.nlm.nih.gov/articles/PMC10293973/).
  It reports 155 copies (19%) and **the same eight benign–malignant cross-class
  cases** this project measured independently — plus 70 axilla frames and at
  least 19 questionable labels, which this project did **not** find and has not
  excluded (ADR-0052). The dataset card
  ([MedOtter/BUSI](https://huggingface.co/datasets/MedOtter/BUSI)) cites it; a
  separate curation removed 330 images to build a 450-image Curated BUSI
  ([caumente/multi_task_breast_cancer](https://github.com/caumente/multi_task_breast_cancer)).
- Duplicate leakage inflating BUSI **segmentation** Dice — 0.7512 full against
  0.7144–0.7211 deduplicated — is reported in
  [arXiv 2508.17768](https://arxiv.org/html/2508.17768v1).
- ~32.5% of BUSI test images having a duplicate or same-patient image in
  training under a random split is reported in
  [arXiv 2603.01295](https://arxiv.org/pdf/2603.01295).
- Cross-dataset degradation is extensively documented: drops ≥0.20 Dice in a
  [YOLO benchmark](https://qims.amegroups.org/article/view/154956/html);
  BUSI→UDIAT 0.826 vs UDIAT→BUSI 0.691 and a five-dataset benchmark including
  BUS-BRA in [arXiv 2511.15968](https://arxiv.org/html/2511.15968); further
  cross-dataset work in [arXiv 2505.23587](https://arxiv.org/pdf/2505.23587)
  and [arXiv 2608.22619](https://arxiv.org/pdf/2608.22619).

**What survives:** the composition-versus-generalisation separation (R6) and
the bimodal shape of the failure. The search found no equivalent of either.
Both are refinements of a known result, not findings.

---

## E15 — How much of the segmentation boundary is the threshold?

**Script:** `experiments/e15_threshold_sensitivity.py`
**Result:** `experiments/results/e15_threshold_sensitivity.json`
**Status:** MEASURED. 647 BUSI lesion scans, every one, served model
`unet_busi_v1.onnx`. Reproduces exactly (`reprodiff verify --tag fast`).

### The question

The segmenter turns a probability surface into a mask with one comparison,
`probability > threshold`, and the mask then looks exactly as definite as a
hand tracing. Three things follow that a reader cannot otherwise check:

1. How saturated is the surface?
2. How much does the mask move as the threshold moves?
3. **Was 0.60 a good choice?**

The third is the one that could embarrass the project, which is why it was
asked.

### Was 0.60 a good choice — yes

| | mean Dice |
|---|---|
| at the trained threshold, 0.60 | **0.7552** |
| at the best threshold on this set, 0.40 | **0.7576** |
| lost to the trained choice | **0.0024** |

0.0024 Dice is noise. The threshold was chosen sensibly, and the honest thing
is to say so rather than only publish the findings that flatter a critique.

The curve is flat where it matters. Every threshold from 0.15 to 0.75 scores
within 0.006 Dice of the best; the full sweep from 0.05 to 0.95 spans 0.1215,
so the choice only costs anything at the extremes.

Only 17 of 647 scans have 0.60 as their own best threshold. Per-scan optima
vary widely and it does not matter, because the curve is flat.

### How saturated — very, usually

Share of pixels with probability strictly between 0.1 and 0.9:

| median | p05 | p95 | max |
|---|---|---|---|
| **0.0252** | 0.0029 | 0.1499 | 0.3925 |

The median scan has 2.5% of its pixels undecided. The model drives almost
everything to 0 or 1.

### How much the mask moves — and the tail that matters

Area at threshold 0.25 divided by area at 0.75:

| median | p05 | p95 | max | no area at 0.75 |
|---|---|---|---|---|
| **1.180** | 1.077 | 2.015 | 13.455 | 13 scans |

**The tail is the finding.** The median scan grows 18% across half the
probability range, which is stable. But p95 is 2.0 — one scan in twenty
roughly doubles — and on 13 scans nothing survives 0.75 at all.

This corrected the interface. An earlier version of the diagnostics panel said
"saturated, so the boundary is stable" on every scan, which on a doubling scan
would have read "grows by 100% ... so the boundary is stable". The copy is now
conditional on the scan in front of the reader (ADR-0065).

### Method notes

* Dice is computed at **model resolution**, where the threshold is applied,
  not at the scan's own resolution. Comparing after the nearest-neighbour
  upscale would not be the Dice the threshold controls.
* Normal scans are excluded: with no lesion, Dice against an empty mask is 1
  or 0 and says nothing about where a boundary should sit.
* This is the training dataset, not a held-out split. It answers "is this
  threshold sane for this model on this data", not "will it generalise" —
  and ADR-0057 already records that this model does not generalise to
  BUS-BRA. Whatever that failure is, E15 shows it is not threshold choice.

---

## E16 — What a reader actually waits for: CPU inference latency

**Script:** `experiments/e16_inference_latency.py`
**Result:** `experiments/results/e16_inference_latency.json`
**Status:** MEASURED on one machine. 40 BUSI lesion scans × 5 timed repeats
through both halves of Module 1, after a discarded warm-up pass.

### Why this exists

`docs/TESTING.md` promised a latency benchmark for several revisions and never
had one. Latency was not wholly unmeasured before this: claim 1.6 records
2.46 ms for the ONNX model on a single scan, and claim 5.1 records 111 ms
observed on one run. But a single sample is not a measurement of a pipeline.
There was no distribution, no p95, and no attribution of the cost to a stage —
so the figure that mattered, how much of the wait is the model, was unknown,
and `CLAUDE.md` section 5's resource constraint was being satisfied on faith.

### The machine

`Intel(R) Core(TM) i5-4440 CPU @ 3.10GHz`, 4 logical cores, Windows 10,
Python 3.11.9, onnxruntime 1.24.1, CPU execution provider only. No CUDA and no
discrete GPU.

This is **not** the 8 GB laptop that `CLAUDE.md` describes — it is a 2014
quad-core desktop with 3.69 GB of RAM. The figures are of the right class for
that constraint but were not measured on that machine, and a reader should
treat them as such.

Earlier revisions of this paragraph said "not the 8 GB laptop **with
integrated graphics**", which was wrong in its second half and is corrected
here. The machine does have integrated graphics, and they are the exact part
the project targets: an `Intel(R) HD Graphics 4600`. That is irrelevant to this
experiment, which measures CPU inference through onnxruntime and never touches
the GPU, but the phrasing implied a gap that does not exist, and E17 measures
the GPU directly. What is genuinely unmeasured here is a laptop's thermal and
memory behaviour, not its graphics adapter.

### Steady state, per scan

| stage | median | p95 | max | n |
|---|---|---|---|---|
| segmentation (what the API reports) | **16.3 ms** | 44.9 ms | 88.4 ms | 200 |
| of which the model itself | **2.6 ms** | 8.1 ms | 22.6 ms | 200 |
| dendritic classification | **48.9 ms** | 81.5 ms | 140.9 ms | 195 |
| segmentation + classification | **66.9 ms** | **120.3 ms** | 211.8 ms | 195 |

### The finding: the model is not the cost

The network is **16%** of segmentation. The other 84% is decoding the source
PNG, resizing it, upscaling the mask and writing two files. Pruning or
quantising the U-Net — the obvious optimisation, and the one the blueprint
anticipates — would buy at most a few milliseconds of a 67 ms pipeline.

The expensive half is the classifier at 48.9 ms, which is radiomic feature
extraction over the predicted mask rather than the dendritic network's own
forward pass. If this pipeline ever needs to be faster, that is where to look.

At 67 ms median and 120 ms p95 nothing needs to be faster. A request is below
the threshold where an interface feels delayed before HTTP, the upload and the
database write are counted, and those are not counted here.

### Cold start

| | |
|---|---|
| ONNX session creation | **112 ms** |
| first scan through it | **72 ms** |

Paid once per process. Session creation varied between 112 ms and 384 ms across
runs depending on whether the model file was in the OS cache, so treat it as the
right order of magnitude rather than a figure.

### What is not measured

HTTP parsing, the multipart upload, the SQLite write and the browser. Those are
real waiting time. The figures above are a **floor** on request latency, not an
estimate of it.

### Method notes

* Timings come from the adapters' own `latency_ms`, the same value the API
  returns, rather than a re-timing of re-implemented steps. The model-only
  figure is the one exception: it times `session.run` on a tensor built the way
  the segmenter builds it, and the script checks that tensor's shape against
  the session's input signature so it cannot drift.
* 5 of the 40 sampled scans produce an empty predicted mask, so the classifier
  refuses them (ADR-0011) and they appear in the segmentation rows but not the
  classification ones. That refusal count is a property of the model, and
  `reprodiff` checks it.
* Scans are sampled with a stride across the sorted set rather than taken from
  the front, because the first 40 would all be `benign` and benign scans are
  smaller on average, which would understate decode time.
* **These numbers do not reproduce across machines**, so every timing field is
  excluded from `reprodiff verify` (ADR-0066). What verification still proves
  for E16 is narrower than for any other experiment here, and that is recorded
  rather than glossed.

## E17 — The frame budget on the GPU the project actually names

**Status:** MEASURED. **Date:** 2026-12-25. **Claim:** 4.2.

### Why this exists

Claim 4.2 says the 3D viewports hold at least 30 FPS on an Intel HD 4600, and
it sat at NOT TESTED while `performance.spec.ts` reported "16.7ms median,
16.8ms at p95" for the same drag. The figure was real but could not settle the
claim, and nothing said so.

Playwright's Chromium renders WebGL with SwiftShader. Asked directly, it
reports `ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)
(0x0000C0DE)), SwiftShader driver)` -- a software rasteriser. Every frame
number in the end-to-end suite is therefore a CPU figure, and a claim about a
GPU cannot be read from it.

The development machine turns out to carry the exact adapter the claim names:
`Intel(R) HD Graphics 4600`, driver 20.19.15.4835, which the in-app browser
reaches through `ANGLE (Intel, Intel(R) HD Graphics 4600 (0x00000412)
Direct3D11 vs_5_0 ps_5_0, D3D11)` -- hardware, not SwiftShader. So the claim
was measurable all along, on the real part.

### Method

The drag `performance.spec.ts` performs, repeated in the in-app browser against
the real adapter: `frameloop="demand"` means nothing renders at rest, so frame
cost only exists during a continuous orbit. 160 synthetic `pointermove` events
at 8ms intervals, `requestAnimationFrame` intervals recorded throughout, first
five samples dropped as drag start-up.

Conditions that had to be controlled, both of which changed results when they
were not: the Browser pane must be **visible** (a hidden pane runs the page as
a background page), and the viewport size must be **fixed**, because the canvas
is laid out from it and a smaller canvas is a cheaper one. `document.hidden`
was asserted false and idle `requestAnimationFrame` confirmed at 16.7ms before
each run. Device pixel ratio 1.

### Results — Intel HD 4600, hardware path

| viewport | canvas | triangles | calls | median | p95 | frames > 33.4ms | FPS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1280×800 | twin 518×340 | 864 | 2 | 16.70ms | 16.8ms | 0 of 97 | 59.9 |
| 1920×1080 | twin 891×340 | 864 | 2 | 16.70ms | 16.8ms | 0 of 95 | 59.9 |
| 1920×1080 | molecule 510×222 | 7,248 | 4 | 16.70ms | 16.8ms | 0 of 96 | 59.9 |

Every run sits on the 16.7ms vsync interval with nothing dropped, so these are
a floor, not a ceiling: the measurement shows the GPU keeping up with the
display, not how much headroom is left. For claim 4.2, which asks only for
30 FPS, that is the question answered.

**Claim 4.2: PASS**, on the named adapter.

### What this does not show

* Headroom. Vsync caps the result at 60 FPS, so a scene twice as expensive
  could produce the same table. Measuring spare capacity needs vsync disabled
  or a timer query, and neither was done.
* Any other machine. One adapter, one driver, one display, one run each.
* A larger molecule. BACE_45 has 40 heavy atoms; the candidate set contains
  larger conformers, and triangle count grows linearly with atoms and bonds.
  `performance.spec.ts` now caps the budget at 8,000 but only checks the first
  ranked compound.

### A reading that did not reproduce

An earlier sample of the molecular viewport gave 33.3ms and 29.9 FPS, which
looked like a genuine failure of claim 4.2's threshold. It was taken with the
Browser pane hidden and at a canvas 2.4x the area of the controlled runs, and
it did not reproduce once either condition was fixed. No claim is made here
that the tessellation change in ADR-0070 repaired a frame-rate problem; what
that change repaired was a triangle count, which `renderer.info` reports
directly and which no timing condition affects.

## E18 — The rest of the wait: end-to-end request latency

**Status:** MEASURED. **Date:** 2026-12-25. **Claim:** 5.1.

### Why this exists

E16 measured inference and was explicit about its own boundary: "The numbers
here are a floor on request latency, not an estimate of it." That floor was the
only latency figure this project had. Claim 5.1 asks for per-scan path latency
and was carried by **one observation of 111 ms on one run** -- a single sample,
which is not a measurement of a pipeline.

So the honest question was open: of the time a person waits after choosing a
scan, how much is the models, and how much is everything around them?

### Method

`experiments/e18_request_latency.py`. 15 repeats over 4 real BUSI frames, 60
requests, against the API running with `QDT_ADAPTERS=real` and the v1
checkpoint. `perf_counter` either side of `POST /api/diagnostics/analyse`,
including the multipart upload and reading the entire response body -- a
response not yet read is not one the caller can use. The run refuses to proceed
unless `/api/health` reports `adapters: real`, so the figure can never be a
measurement of the stubs.

The split is taken from the server's own numbers rather than a re-timing:
`segmentation.latency_ms` and `classification.latency_ms` are read out of the
response, and **everything else** is the subtraction. The first request through
a fresh connection pool is recorded separately and excluded from the steady
state, as E16 separates cold start.

### Results — Intel(R) Core(TM) i5-4440 CPU @ 3.10GHz

| | median | p95 | max | n |
|---|---|---|---|---|
| round trip | **117.9 ms** | 154.3 ms | 243.0 ms | 60 |
| reported inference | 57.8 ms | 79.9 ms | 97.9 ms | 60 |
| everything else | 58.8 ms | 69.5 ms | 179.9 ms | 60 |

First request on a fresh pool: 133.1 ms. Failed requests: 0 of 60.

**The models are 49% of the wait.** The other half is multipart
parsing, writing the scan into the run directory, the run record, mesh
construction and response serialisation.

**Claim 5.1: PASS**, now on a distribution rather than one observation.

### What follows from it

Mainly that optimising the model would buy very little. E16 had already found
the network to be a small share of segmentation -- the cost there was image
handling and file writing. E18 extends the same finding one level out: halving
inference outright would take about 29 ms off a
118 ms request. If this wait ever needs to come
down, the work is in the file and record path, not in the network.

Nothing here is presented as a reason to do that work. At 118 ms
median the request is not a problem to solve; the figure exists so the claim is
evidenced and so a future regression is visible.

### What this does not show

* **The browser's own time.** Parse, layout and the first paint of the viewport
  are after this clock stops. What a person perceives is longer than 118 ms.
* **Any real network.** Client and server are the same machine, so transport is
  loopback. A deployed figure is larger by whatever sits between them.
* **Concurrency.** One client, one request at a time. Nothing here says what
  happens when two people upload at once.
* **Another machine.** Machine-specific, and excluded from `reprodiff verify`
  for the same reason as E16 (ADR-0066).

## E19 — Does each dendritic compartment earn its place?

**Status:** MEASURED. **Date:** 2026-12-25. **Claim:** 1.7.

### Why this exists

Claim 1.7 asks whether removing each compartment degrades the model. It had sat
at NOT TESTED for an honest reason: the ablation this project already had,
`m3_busi_ablation.py`, varies the **input** — shape features withheld, oracle
masks against predicted masks. That is a real experiment answering a different
question. No compartment had ever been removed.

The model has three structural compartments between features and output:

1. **The synaptic gate**, `y = σ(k_syn·(w·x − q))` — one saturating gate per
   (branch, feature). This is what makes a synapse behave like a Boolean
   literal, and it is why extracted rules are faithful.
2. **The dendritic branch product**, `z_j = Π_i y_ij` — a soft AND. A branch
   fires only when all of its synapses do. This is the compartment the word
   *dendritic* refers to.
3. **The membrane sum**, `v = Σ_j z_j` — a soft OR; any branch can carry the
   soma.

### Method

Each arm replaces exactly one compartment with a structure-free equivalent at
**identical parameter count** (289 parameters in every arm), so a difference is
attributable to structure and not to capacity:

| arm | change | removes |
|---|---|---|
| `full` | — | nothing; the architecture as served |
| `linear-synapse` | `y = clip(0.25a + 0.5)` | saturation — the sigmoid's first-order Taylor expansion at 0 |
| `sum-branch` | `z_j = mean_i y_ij` | the conjunction |
| `max-membrane` | `v = max_j z_j` | the disjunction |

Trained on the real BUSI condition-C features — U-Net predicted masks, the
representation the served classifier uses (ADR-0017) — on the committed
group-aware split (385 train / 128 validation / 125 test), over the same eight
seeds the checkpoint selected from. Not the synthetic phantoms:
`m3_dendritic.py` states plainly that its label is a two-term DNF the dendritic
model represents natively, so an ablation there would be rigged in favour of
finding the compartments useful.

Two methodological points, both of which changed the answer:

* **Every ablated backward pass is checked against finite differences before
  it is trained**, and the check is in the result file (worst relative error
  1.0e-05 across all four arms, at the finite-difference floor). A hand-derived
  gradient that is quietly wrong produces an undertrained arm and then a
  confident, meaningless "this compartment matters".
* **The decision threshold is tuned per arm on the validation split.** At a
  fixed 0.5, `sum-branch` and `linear-synapse` both scored exactly 0.5000
  balanced accuracy while ranking perfectly well, because changing a branch
  from a product of eighteen gates to their mean moves the scale of `v`, which
  the soma reads as `log v − log θ`. Judged there, the experiment would have
  measured a scale mismatch and called it a compartment.

### Results — test split, mean over 8 seeds

| arm | ROC AUC | balanced accuracy (tuned) | at a fixed 0.5 |
|---|---|---|---|
| `full` | 0.6859 | 0.6808 | 0.5873 |
| `linear-synapse` | **0.4454** | 0.4993 | 0.5000 |
| `sum-branch` | **0.8197** | **0.7334** | 0.5000 |
| `max-membrane` | 0.6012 | 0.6153 | 0.5702 |

Paired by seed against `full`, with a bootstrap interval on the paired
difference:

| compartment removed | mean AUC change | 95% interval | seeds degraded | contributes? |
|---|---|---|---|---|
| synaptic gate | **−0.2405** | [−0.3977, −0.0629] | 7 of 8 | **yes** |
| branch product | **+0.1337** | [+0.0212, +0.2850] | 2 of 8 | **no — it helps to remove it** |
| membrane sum | −0.0847 | [−0.2426, +0.0394] | 4 of 8 | **not distinguishable from zero** |

**Claim 1.7: FAIL.** One compartment of three contributes.

### What this means, and what it does not

The synaptic gate is doing real work: without saturation the model collapses to
AUC 0.4454, which is worse than guessing. That half of the architecture is
earning its place.

The branch product is not. Replacing the soft AND with a plain mean **improves**
test AUC from 0.6859 to 0.8197 and tuned balanced accuracy from 0.6808 to
0.7334, consistently enough that the interval on the paired difference excludes
zero. The compartment the word *dendritic* names is, on this task and this
feature set, costing accuracy. That is consistent with what was already on
record: a parameter-matched MLP beats the dendritic head (claim 1.4, 0.752
against 0.654). This experiment locates the reason.

**It does not follow that the product should be removed.** The product is what
makes a branch a conjunction of Boolean literals, which is what
`extract_rules` reads: replace it with a mean and there are no AND-rules left
to extract, and Module 1's explainability — the rule set, its fidelity, the
whole claim group 1.5 and 1.6 — goes with it. The honest statement is that the
conjunction **buys interpretability and costs accuracy**, and that this project
had never measured the price. It is 0.13 AUC. ADR-0071 records the decision to
keep the compartment and publish the price rather than quietly drop either.

### What this does not show

* **One dataset, one feature set.** 18 radiomic features over predicted masks,
  125 test scans. A conjunction may well pay for itself on a task whose
  structure is conjunctive — which is exactly what the synthetic benchmark in
  `m3_dendritic.py` was built to be, and why it is not used here.
* **One set of hyperparameters.** `k_syn`, `k_soma` and the learning rate were
  tuned for the full architecture and inherited unchanged by the arms. An arm
  given its own sweep might do better still; none was given one, so the
  comparison is at the served configuration, not at each arm's best.
* **Nothing about segmentation.** This is Module 1's classifier only.

## E24 — Does simulated label skew predict real acquisition skew?

**Status:** MEASURED. **Date:** 2026-12-26. **Claims:** 2.9, 2.10, 2.11.
**Runtime:** 747.5 s.

### Why this exists

Every federated breast-ultrasound study this project could find builds its
clients by partitioning one public dataset, and several name that as their own
largest limitation. This project ships the same protocol — `dirichlet_partition`
at alpha 0.5 — so the question indicts its own method first. BUS-BRA records the
acquisition device for every image, which makes a controlled comparison possible
on *the same images*: hold the model, the budget, the test set and the client
sizes fixed, and change only where the heterogeneity comes from.

### Method

1,875 BUS-BRA scans, 1,663 surviving condition-C feature extraction (212 empty
U-Net predictions dropped). Case-level split on the dataset's own `Case` field —
1,002 cases, 200 held out, 1,329 train / 334 test images, leakage asserted
absent. Three partitions of that training set, **all at identical client sizes**
so quantity skew cannot confound anything: `device` (the real scanners),
`dirichlet` (alpha 0.5 label skew, sizes copied from `device`), `iid` (the
floor). FedAvg, 15 rounds x 60 local epochs, 5 seeds; centralised at the matched
900-epoch budget. Primary analysis keeps all four devices; the secondary drops
U-Systems, which holds 18 training images — both pre-committed before the run.

### What the partitions look like

| partition | client distance | positive-rate spread | sizes |
| --- | --- | --- | --- |
| device | **2.4676** | 0.1507 | 642 / 579 / 90 / 18 |
| dirichlet | 0.8689 | **0.9268** | 642 / 579 / 90 / 18 |
| iid | 0.6401 | 0.0111 | 642 / 579 / 90 / 18 |

**This table is the result.** The two partitions do not differ in degree; they
differ in kind, and in opposite directions. Dirichlet at alpha 0.5 manufactures
severe label imbalance — spread 0.927, two clients entirely malignant — on top
of feature distributions barely distinguishable from an IID split (0.87 against
0.64). Real scanners do the reverse: mild label imbalance (0.151, a sixth of
Dirichlet's) over feature distributions **2.84x further apart**. No real scanner
in this dataset looks remotely like a Dirichlet client.

### Results — AUC on the shared held-out test set

| model | centralised | device | dirichlet | iid |
| --- | --- | --- | --- | --- |
| dendritic | 0.6843 | **0.6958** ± 0.0119 | 0.6620 ± 0.0419 | 0.6742 ± 0.0306 |
| logistic | 0.7413 | 0.7425 ± 0.0001 | 0.7387 ± 0.0001 | 0.7411 ± 0.0001 |

Skill above chance, as a fraction of centralised (ADR-0072's reading):

| model | device | dirichlet | iid |
| --- | --- | --- | --- |
| dendritic | **1.063** | **0.879** | 0.945 |
| logistic | 1.005 | 0.989 | 0.999 |

**Claim 2.9: PASS** at 2.84 (2.69 in the 3-client analysis).

**Claim 2.10: FAIL.** The dendritic gap is 0.0338 against a 0.02 bar. Logistic
agrees to 0.0038, but its four conditions sit within 0.004 of one another with a
seed deviation of 0.0001: it is convex, full-batch gradient descent reaches the
same optimum whatever the partition, and a claim that simulation predicts
reality is vacuous where neither partition does anything. The claim is refuted
in the one arm where the partition changes the answer.

**Claim 2.11: PASS**, 1.063 and 1.005 against a 0.90 bar.

### The finding

Where the partition matters at all, **the simulated partition does not predict
the real one, and it errs in the direction nobody expects**. The field's worry
is that simulation is too easy and reality will be worse. Here alpha 0.5 is
*harsher* than real scanner heterogeneity: it costs 12 points of skill where the
real devices cost none, and it is three times as seed-unstable (± 0.0419 against
± 0.0119).

The sharpest form of it is within this project's own register. Claim 2.6
recorded **FAIL at 86.0%** of centralised skill, measured on a Dirichlet
partition. On BUS-BRA, at the same bar: the Dirichlet arm gives **0.879**, which
also fails, and the real device arm gives **1.063**, which passes comfortably.
The same model, the same budget, the same test set, the same client sizes — the
verdict flips with the partitioning protocol alone. A result this project
published as a property of federation is, at least in part, a property of how
the federation was simulated.

### What this does not show

* **Not a multi-institutional federation.** All four scanners sit in one
  Brazilian institute. This is acquisition shift within a centre. Four hospitals
  would differ by population, protocol and annotator as well, and nothing here
  measures that.
* **Not that federation beats centralised.** Dendritic device skill is 1.063,
  nominally above the pooled ceiling, at ± 0.0119 over 5 seeds. FedAvg averaging
  plausibly regularises a non-convex model, but 5 seeds cannot separate that
  from noise and no superiority is claimed.
* **One alpha.** 0.5 is the value this project ships and the field's common
  default, which is why it was tested; a different alpha would move the
  Dirichlet arm and the comparison with it.
* **One task, one feature set, one segmenter.** The U-Net is out of domain on
  BUS-BRA (Dice 0.578), which lowers every absolute number. It is identical
  across arms, so it cannot explain a difference between them.
* **A defect in this experiment's own pre-registration.** Claim 2.10 was written
  without naming which model family decides it, and the two families disagree.
  The verdict above is reasoned, not mechanical, and a reader is entitled to
  weigh it differently. A pre-registration that leaves the adjudication rule
  implicit is incompletely specified; later claims should name the arm.

---

## E23 — The overview page's 3D on the GPU the project names

**Status:** MEASURED. **Date:** 2026-12-26. **Claim:** none — this measures a
decision (ADR-0079), not a registered claim.

### Why this exists

ADR-0079 put two WebGL objects on the page a reader meets first, and asserted
two things about their cost on an Intel HD 4600: that one context draws at a
time, and that each stage idles when scrolled away. Both were design intent.
Neither had been measured, and the figure quoted nearby — 16.7 ms — was the
**twin panel's** from E17, not this page's. A number borrowed from another
viewport is not evidence about this one.

### Method

E17's method, unchanged, because the point is to be comparable with it: the
in-app browser, which reaches the adapter through
`ANGLE (Intel, Intel(R) HD Graphics 4600 (0x00000412) Direct3D11 vs_5_0
ps_5_0, D3D11)` — hardware, not the SwiftShader path Playwright uses.
`document.hidden` asserted false, Browser pane visible, viewport fixed at
1280×800, device pixel ratio 1, idle `requestAnimationFrame` confirmed at
16.7 ms before each run. 170 `requestAnimationFrame` intervals recorded, first
five dropped.

One difference from E17: these objects **turn on their own**, so no drag is
needed. Continuous rotation is the page's resting state for a reader who has
not pressed Pause, which makes it the cost that matters rather than a
worst-case interaction.

### Results — Intel HD 4600, hardware path, 1280×800

| stage | canvas | triangles | calls | geometries | median | p95 | > 33.4 ms | FPS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hero lesion | 543×368 | 864 | 1 | 1 | 16.70 ms | 16.8 ms | 0 of 165 | 59.9 |
| compound | 531×368 | 7,248 | 4 | 4 | 16.70 ms | 16.8 ms | 0 of 165 | 59.9 |

Both sit on the vsync interval with nothing dropped. As in E17 this is a floor
rather than a ceiling: vsync caps the result at 60 FPS, so a scene twice as
expensive could produce the same table. Headroom was not measured.

The compound's 7,248 triangles are the same figure ADR-0070 recorded for the
instrument's molecular viewport, which is expected — the page draws it with
the instrument's own `Atoms` and `Bonds` at the same segment counts.

### The finding that corrected the ADR

| | measured |
| --- | --- |
| hero frames drawn while scrolled away | **0 of 165 ticks** |
| live WebGL contexts after viewing both | **2** (`landing-lesion`, `landing-molecule`) |

The idling works exactly as designed. The context accounting did not match
what ADR-0079 claimed: it said "one WebGL context on the page at a time", and
there are two. `frameloop="never"` stops a renderer drawing; it does not
dispose it or release its context. A reader who scrolls the whole page ends up
holding both, and on a GPU where an exhausted context pool is an ordinary
failure (ADR-0029's `ViewportBoundary` exists for it) that distinction is worth
stating correctly. ADR-0079 and DESIGN.md were corrected rather than the
measurement being filed as agreement.

### What this does not show

* Headroom, for the vsync reason above.
* Any other machine, driver or display. One adapter, one run per stage.
* The cost of both stages drawing at once. At every supported width the two
  are separated by several full sections, so no scroll position puts both on
  screen; this was not forced.
* Memory. Two retained contexts were counted, not measured in bytes.

---

## E20 — Reproducing Ma et al. (2005) at its own parameters

**Status:** SIMULATED, compared against published simulated values.
**Date:** 2026-12-25. **Claim:** 2.1.

### Why this exists

Claim 2.1 asks whether the decoy-state key rate lands within an order of
magnitude of Ma, Qi, Zhao & Lo (2005). It sat at NOT TESTED because the curve
had been reproduced in *shape* and no reference *values* had been obtained, and
this project does not guess at a number it has not got.

One of the two obstacles was real and one was not. Digitising a 2005 figure by
eye is not a measurement, and it was right to refuse it. But the paper also
states numbers in its **text and figure captions**, and those are quotable
without reading anything off a plot:

> X. Ma, B. Qi, Y. Zhao, H.-K. Lo, "Practical decoy state for quantum key
> distribution", Phys. Rev. A **72**, 012326 (2005); arXiv:quant-ph/0503005v5.

* **Table 1, GYS row:** α = 0.21 dB/km, e_detector = 3.3%, Y₀ = 1.7×10⁻⁶,
  η_Bob = 0.045, at 1550 nm. Section 3.6 gives f(e) = 1.22.
* **Figure 2 caption:** with μ = 0.48, ν₁ = 0.05, ν₂ = 0, the Vacuum+Weak decoy
  protocol reaches a maximal secure distance of **140.55 km**; the infinite
  decoy case reaches 142.05 km.

That is a reference value this simulation can be held against, because it is
the same protocol: two decoy states with the weaker at vacuum, the asymptotic
GLLP rate, q = ½.

### Method

`experiments/e20_ma2005_reproduction.py`. Every physical parameter is the
paper's, none is this project's: the GYS row is entered verbatim, and the
operating point is Figure 2's μ = 0.48, ν = 0.05. The maximal secure distance
is found by bisection to 0.01 km, because the paper reports its own to two
decimal places and a 1 km scan would not be comparable with it.

The models agree equation by equation before any number is compared. The
project's channel uses Q_μ = Y₀ + 1 − e^(−ημ) (the paper's Eq. 10),
E_μQ_μ = e₀Y₀ + e_d(1 − e^(−ημ)) (Eq. 11), e₀ = ½, and the rate
R = q{−Q_μ f(E_μ)H₂(E_μ) + Q₁[1 − H₂(e₁)]} (Eq. 42). The one difference is
that this project keeps the exact inclusion–exclusion term Y₀·η_n that the
paper drops with a "≅"; at Y₀ = 1.7×10⁻⁶ that is a second-order correction.

### Result

| | maximal secure distance |
|---|---|
| Ma et al. (2005), Fig. 2, Vacuum+Weak | **140.55 km** |
| this simulation, same parameters | **140.62 km** |
| ratio | 1.0005 |
| relative error | **0.05%** |

**Claim 2.1: PASS.** The bar was an order of magnitude; the agreement is three
orders of magnitude tighter than that.

Run at this project's own defaults instead — η_Bob = 0.1, e_d = 0.015,
α = 0.2 dB/km, f = 1.16 — the same code gives **188.46 km**. That is the
175–190 km figure previously recorded against this claim, and it is now
explained: the gap was never a disagreement with the paper, it was a more
optimistic receiver. The defaults are described in the source as
"representative values for a decoy-state experiment, not measurements of any
real apparatus", and that remains true.

### What this does and does not establish

It establishes that the decoy-state estimator and the GLLP rate are implemented
correctly, because an independent group's published operating point is
reproduced to 0.05% from their parameters.

It establishes nothing about physics. **Both sides of this comparison are
simulations.** The paper's 140.55 km is its own model's output, not a
measurement of a fibre, and neither is this project's 140.62 km. Agreement here
means two implementations of the same theory agree; it is not evidence that
either matches a real link, and it does not make this project's BB84 a
real-world quantum-secure channel. That restriction is unchanged
(`SECURITY_MODEL.md`, ADR-0012).

### What was not done

* **The key-rate curve was not digitised.** The paper's rate-versus-distance
  values exist only as a figure, and no value here is read off a plot. The
  comparison is against a number stated in a caption.
* **No finite-key comparison.** The paper also reports distances with
  statistical fluctuations (about 125 km at N = 6×10⁹). This project's
  simulation is asymptotic and was compared only against the asymptotic case.
* **One operating point.** μ = 0.48, ν = 0.05. The agreement is not shown to
  hold across the (μ, ν) plane.
