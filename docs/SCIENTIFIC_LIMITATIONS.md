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
  protocol is simulated in software. Keys derive from a classical pseudo-random
  generator. No photons are involved. Nothing here protects any real
  communication channel.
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
- **Results are asymptotic.** No finite-key analysis is implemented. Claims about
  abort rates are therefore statements about the asymptotic regime and should not
  be read as statistical guarantees.
- **Federated performance will be worse than centralised.** With roughly 260
  images per client across 3 non-IID clients, client drift is expected. We report
  the gap rather than tuning until it disappears.

## 4. Module 3 — Hybrid Quantum Molecular Screener

- **No quantum advantage is claimed, and none is possible here.** At 6–8 qubits
  the circuits are exactly classically simulable. See ADR-0009.
- **Kernel concentration is a known failure mode** of `ZZFeatureMap` kernels. We
  report the kernel spectrum and off-diagonal spread as diagnostics.
- **A ranking is not efficacy.** A compound appearing at the top of our ranked
  list is not a drug candidate, has not been tested, and should not be described
  as active against anything.
- **The ultrasound-to-target link is a declared assumption, not a prediction.**
  B-mode ultrasound contains no molecular information. Any mapping from an image
  classification to a molecular target in this project is a hard-coded lookup
  that we state explicitly.
- **The prediction task is not yet chosen.** Until a defensible public dataset and
  endpoint are selected and recorded in `docs/EXPERIMENTS.md`, no screening
  results exist.
- **Dimensionality reduction loses most of the signal.** Compressing a 2048-bit
  Morgan fingerprint to 6 dimensions by PCA typically retains well under 15% of
  variance, and PCA assumes Euclidean geometry where fingerprints are naturally
  compared by Tanimoto similarity. Retained variance will be reported, and an
  interpretable physicochemical-descriptor representation is preferred.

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
