# Experiments

Claims are **pre-registered here before the experiment runs**, and outcomes are
recorded against them afterwards, including failures. A claim whose result is
never filled in is a claim that was not tested.

Status: **no experiments have been run.** Every row below is a target.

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

## Seeds and reproducibility

Every run records `run_id`, `git_sha`, `seed`, `model_version` and the full
configuration. Split files are committed. Experiment configs live in
`experiments/`; outputs go to `D:\qdt\runs\` and are never committed.
