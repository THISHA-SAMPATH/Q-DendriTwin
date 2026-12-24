# Product

What Q-DendriTwin is, who it is for, and what it deliberately is not.

---

## 1. What it is

A research-grade software demonstration that joins four technical domains into
one working pipeline: efficient edge AI for ultrasound analysis, federated
learning with a simulated quantum key distribution layer, small-scale
quantum-kernel molecular screening, and an interactive 3D digital twin that
presents all of it.

The product thesis is **integration**, not any single module. Four disconnected
demos would be four homework exercises. One pipeline where a scan produces a
mask, the mask produces geometry, the model produces an encrypted federated
update, and all of it lands in one command centre is an engineering achievement
that is hard to fake.

## 2. What it is not

- **Not a medical device.** Nothing here is clinically validated and no output is
  a diagnosis.
- **Not secure.** The QKD is a software simulation. There is no quantum channel,
  no photons, no real cryptographic benefit.
- **Not a drug discovery tool.** A ranking is not efficacy.
- **Not deployed.** Local, single-user, no authentication, not hardened, not
  intended for network exposure.

These are stated in the product, not only in the documentation: the interface
carries them, and `docs/SCIENTIFIC_LIMITATIONS.md` holds the full list.

---

## 3. Who it is for

| Audience | What they need from it |
|---|---|
| **Primary — a technical reviewer** (admissions, research supervisor, engineering interviewer) | To see, in about three minutes, that the author can integrate four hard domains and knows precisely which claims hold. |
| **Secondary — the project owner** | A codebase that can be extended module by module without rewriting, and that never embarrasses them with an overclaim. |
| **Not an audience — clinicians or patients** | This product must never be positioned as a clinical tool. |

The primary audience changes the design calculus. A reviewer is looking for
reasons to discount the work. Every unlabelled number, every unexplained figure,
every glowing decorative element is such a reason. Restraint is the feature.

---

## 4. The demonstration

What a reviewer should be able to do, start to finish, on this laptop:

1. **Upload a scan.** See a lesion mask, a classification with confidence, and
   **one Boolean rule** written over the radiomic features, with the feature
   values beside it so the rule can be checked rather than taken on trust. See
   the measured CPU latency, whatever it turns out to be.

   > **This was written as "three to eight plain-English `IF … THEN …` rules"
   > and that is not what the product does.** Measured across BUSI scans, the
   > extractor returns exactly one rule whenever a lesion is classified, never
   > three to eight. A checkpoint that served **two** rules at an uncapped
   > fidelity of **1.000** was built and withdrawn for generalising worse
   > (ADR-0057), so the closest this came to the promise arrived by accident
   > and left the same way. The rule is feature algebra
   > (`area_fraction > 0.125 AND elongation > 0.093 AND …`), not plain English,
   > and carries no `IF … THEN` structure. When no rule fires, the
   > highest-ranked one is shown as context instead, and that one can run to
   > **14 literals**, which is not readable by any standard this document would
   > defend.
   >
   > The promise is corrected rather than implemented because the honest
   > version is worth more: the rule that is served is faithful to the model
   > (0.938 fidelity uncapped, measured on 129 held-out lesions), and the
   > capped variants that would read better are not — at the old default of 4
   > literals per branch, fidelity was **0.442**, meaning the explanation
   > disagreed with the model it claimed to explain more often than it agreed
   > (ADR-0026, E8). A readable explanation that is wrong is worse than an
   > ugly one that is right.
   >
   > What makes this worse rather than better: **a depth-3 decision tree in the
   > same ablation already produces exactly what was promised** — one to three
   > genuine `IF … THEN malignant` rules over named features, in 22 parameters
   > or fewer, at accuracy within a few points of the dendritic head and above
   > it on predicted masks (`m3_busi_ablation.json`, conditions A, B and C).
   > The readable rules are not out of reach; they come from a model the
   > blueprint did not specify. Serving them instead of, or beside, the
   > dendritic rule is the obvious fix and has not been done.
2. **Flip the eavesdropper toggle.** Watch QBER climb, watch the federated round
   abort, read the stated abort reason. See that intercept-resend and
   photon-number-splitting are detected by *different* mechanisms, because they
   are different attacks.
3. **Compare kernels.** See a ranked compound table with the quantum and
   classical columns side by side, each with a confidence interval, and see
   honestly whether the intervals overlap.
4. **Rotate the twin.** See the 3D geometry with its overlays, each badged with
   its provenance, and read the structured report.

The success criterion is not that the numbers are impressive. It is that **every
number on screen traces to a reproducible run, and every simulated element says
it is simulated.**

---

## 5. Scope boundaries

### In scope

Four modules, one integrated pipeline, one command centre, local execution, free
cloud GPU for training only, reproducible experiments with pre-registered claims.

### Out of scope

Authentication, multi-user, deployment, DICOM or PACS integration, real QKD
hardware, real clinical data, regulatory anything, mobile applications, paid
cloud services.

### Explicitly descoped from the originating blueprint

Recorded with reasoning in `docs/DECISIONS.md`:

| Blueprint claim | Status |
|---|---|
| PNS detected by QBER rising above 11% | **Corrected.** Wrong physics; PNS raises no error. Two separate detectors, key-rate-based abort. (ADR-0006) |
| Dendritic computation at pixel level | **Corrected.** Underflows in fp32 at convolutional fan-in. Moved to radiomic features, which the blueprint's own example rule already assumes. (ADR-0007) |
| "≥ 70% fewer parameters than ResNet-18" | **Superseded.** Unfalsifiable baseline. Parameter-matched comparison instead. (ADR-0008) |
| Quantum advantage in screening | **Descoped.** Impossible at 6–8 qubits by construction. Reframed as a benchmark. (ADR-0009) |
| 3D volumetric reconstruction and measured stiffness | **Relabelled.** BUSI is 2D B-mode with no elastography. Pseudo-volume and synthetic stiffness, both badged. (ADR-0010) |
| "< 30 ms CPU inference" | **Re-baselined.** Assumed a 2022 10-core laptop; this is a 2013 4-core desktop. Measure and report. (ADR-0001) |

None of these shrink the project. Two of them arguably make the QKD module more
interesting than the blueprint described.

---

## 6. Current state

Milestone 1 of 8 complete. The design system and command-centre shell are built
and verified in a browser. No feature panel has data, because no backend exists
yet — Milestone 2 — and a panel showing invented figures would undermine the one
thing this product is actually selling.

See `docs/PROJECT_STATUS.md` for the milestone board.
