# Research roadmap

What in this project could become a research contribution, what is missing, and
what it would cost. Written at the end of Milestone 8, when the platform is
built and the question changed from "does it work" to "is any of it new".

**The honest starting point.** Nothing here is novel *method*. Every component
is a careful re-implementation of published work: GLLP key rates (Ma, Qi, Zhao
& Lo 2005), FedAvg, ZZFeatureMap fidelity kernels, U-Net. A doctorate needs a
novel contribution to knowledge, and re-implementation is not one.

**What is unusual is the controls.** Three independent "advanced method" claims
were implemented and tested against properly matched baselines, and all three
failed. That is a result. It is not the result the blueprint wanted, and it is
the only kind this project is in a position to defend.

---

## Prior work — read this first

This project had **no related-work section at any point**, which meant none of
its findings had been checked against the literature. That check has now been
done, and it changes the conclusions substantially. Two findings previously
called publishable here are already in the literature.

### BUSI duplicates and leakage — already reported, independently, more than once

| Source | Reports |
|---|---|
| SSRN preprint (Chakir & Zekriti), *audit of the BUSI benchmark* | ~40% of images in near-duplicate groups; **8 groups with conflicting labels**; leak-free model fails to transfer to an independent cohort |
| SSRN preprint (Chandraiah), four-dataset multi-seed evaluation | leaky cross-validation inflates macro-AUC by **0.019–0.026** on BUSI; effect is dataset-specific |
| Hugging Face `MedOtter/BUSI` dataset card | 235 duplicated images (19%); **8 lesions in both benign and malignant folders** |
| arXiv 2508.17768 (segmentation, uncertainty) | duplicate-component splitting; **19 images in 8 components with conflicting diagnoses excluded**; 761 images in 579 groups retained |

This project independently measured **8 cross-class groups** and 174 redundant
images of 780. The agreement on "8" across four independent audits is striking
and is a point in favour of the method used here. It is also the end of the
novelty claim: this is a **replication**, not a discovery.

Most of these are preprints and dataset cards rather than peer-reviewed papers,
and the duplicate counts vary with hash method and threshold (17 to 235 images).
That variation is real and is the one place a careful contribution could still
sit — see C1 below.

### Quantum kernels losing to classical baselines — also established

| Source | Reports |
|---|---|
| arXiv 2604.18837, tabular benchmark with hardware validation | across 9 datasets the best quantum configuration **never** significantly beat the best classical baseline; the one competitive result cost ~2,000× more |
| Nature *Scientific Reports* s41598-026-83414-5 | **no** tuned quantum kernel significantly outperformed tuned classical SVMs on any of **58** non-control datasets; untuned bandwidth was the main cause of poor accuracy |
| arXiv 2610.42029, comparative study | quantum beat the best classical baseline in ~30% of cells, median difference zero, almost all of it from a positive control |
| Thanasilp, Wang, Cerezo & Holmes, *Exponential concentration in quantum kernel methods* (arXiv 2208.11060, Nature Communications) | the theory: kernel values concentrate exponentially in qubit count; identifies expressivity, global measurements, entanglement and noise as the four causes |

The empirical finding is established and the mechanism has a theory paper. The
concentration measured here (off-diagonal mass 0.351 → 0.092 → 0.022 at 2 → 4 →
6 qubits) is a textbook instance of Thanasilp et al.'s result, and should be
cited as such rather than presented as an observation of something new.

A targeted search did **not** surface an equivalent study on molecular
fingerprints with scaffold-grouped splits specifically. That is a narrow gap,
not an open field.

### What this means

Neither C1 nor C2 is a novel contribution. Both are **independent replications
of known results**, arrived at without knowledge of the prior work — which is
evidence that the methodology here is sound, and is not the same thing as a
discovery.

Presenting either as new to an expert audience would be found out in one
question. Presenting them as replications that independently recover published
numbers is defensible and still worth showing.

---

## The four candidates, re-ranked after the literature check

### C1 — BUSI leakage is capacity-dependent (replication, with one new wrinkle)

**Status: replication. The dataset facts are already published (see above).
One sub-result may not be.**

The dataset facts, from E3:

| Measured | Value |
|---|---|
| Images | 780 |
| Redundant after perceptual-hash grouping | **174 (22.3%)** |
| Exact / near-duplicate pairs | 38 / 171 |
| Groups spanning *different classes* | **8** |

The eight cross-class groups are a labelling defect independent of any split:
the same lesion carries two different labels, so BUSI's ground truth is
internally inconsistent in those cases.

**What leakage is actually worth.** R2 holds everything constant — same images,
same features, same 20% test fraction, paired on seed — and varies only the
split protocol: stratified random (groups ignored, what a paper does when it
does not know) against group-aware (duplicates held together). The naive split
puts **39.5 test images of 128 on both sides of the boundary** on average; the
grouped split puts zero.

Over 50 paired seeds:

| model | naive | grouped | inflation | 95% BCa |
|---|---|---|---|---|
| Logistic regression, 18 features | 0.880 | 0.881 | **−0.002** | [−0.013, +0.009] |
| MLP, 18 features | 0.898 | 0.889 | **+0.008** | [−0.002, +0.018] |
| 5-NN, raw pixels | 0.780 | 0.750 | **+0.030** | [+0.014, +0.048] |
| **1-NN, raw pixels** | 0.738 | 0.666 | **+0.072** | [+0.061, +0.084] |

**Inflation scales with the capacity to memorise, and only the memorising arms
show it at all.** Both feature-based models have intervals containing zero —
leakage costs them nothing, because 18 shape descriptors give a model nowhere to
*put* a memorised image. 1-NN, which classifies a test image by its single
nearest training image and is therefore the purest exploiter of a duplicate,
gains 0.072 AUC with an interval nowhere near zero. 5-NN sits between them, as
it must, because averaging over five neighbours dilutes the one that is a copy.

The ordering is the finding. It is a mechanism, not a correlation.

**This corrects an earlier claim in this file.** The first version asserted that
the duplicates mean "published BUSI results are optimistically biased". That is
not what the evidence says. It says results from *memorising* models are
inflated, by up to 0.072 AUC at the extreme, and results from low-capacity
models on hand-crafted features are not measurably affected. The distinction
matters, because most modern BUSI papers use deep CNNs — which sit at the
memorising end — while the probe that found nothing is the one nobody publishes.

**The deep-model arm has now been run (R3), and it closes the question
against this project's interest.** A 285k-parameter CNN that demonstrably
memorised (train AUC 0.9994) gains **+0.022 AUC** [+0.005, +0.037] from the
leakage over 30 paired seeds — almost exactly the middle of the published
0.019–0.026 range.

| model | inflation | 95% BCa |
|---|---|---|
| Logistic regression, 18 features | −0.002 | [−0.013, +0.009] |
| MLP, 18 features | +0.008 | [−0.002, +0.018] |
| **CNN, 64×64 pixels** | **+0.022** | **[+0.005, +0.037]** |
| 5-NN, raw pixels | +0.030 | [+0.014, +0.048] |
| 1-NN, raw pixels | +0.072 | [+0.061, +0.084] |

So the published audits are **confirmed, not corrected**. The outcome that would
have been worth a paper — a CNN gaining well above 0.026 — did not occur. Note
also that the CNN sits *below* 5-NN despite vastly more capacity, so the axis is
not capacity but how directly a model can match a test image to a stored one.

**What is missing:**
- Hash-threshold sensitivity — the grouping must not hinge on one cutoff.
- Per-group montages so a reader can see the duplicates, especially the eight
  cross-class ones.
- Other architectures and input sizes. One CNN at 64×64 is one data point, and
  *d_z* = 0.48 with 10 of 30 seeds going the other way is noisy.

**What survives:** the inflation spans **0.000 to 0.072 on a single dataset**
depending on the model, which the single published figure does not express. That
is a refinement of a published result, not a finding of its own.

**Effort:** a week to firm up. **Venue:** realistically a comment or a
dataset-card note, not a paper.

---

### C2 — Quantum kernels on molecular fingerprints (replication in a narrow domain)

**Status: replication of an established finding, in a domain not specifically covered.**

Over **32** scaffold-grouped splits on BACE-1 the quantum kernel won **6 of
480** paired comparisons (1.3%) against RBF, Tanimoto and linear controls, with
paired deficits from −0.064 to −0.156 AUC. (The 8-seed run reported 0 of 120;
that clean sweep was partly small-sample luck and the honest number is 6/480.) The deficit is *largest at the smallest
training sets*, which is the opposite of the "quantum helps when data is
scarce" premise.

The mechanism is measured, not speculated: off-diagonal kernel mass collapses
**0.351 → 0.092 → 0.022** at 2 → 4 → 6 qubits on real fingerprints. The Gram
matrix approaches the identity and the SVM has nothing to generalise from. This
is the exponential-concentration failure mode of fidelity kernels.

**The power problem, found and fixed.** R1 re-analysed the cached per-split
AUCs with defensible statistics and showed the original reporting was
under-powered: at n = 8 the *exact* Wilcoxon signed-rank test cannot produce a
two-sided p below 2/2⁸ = 0.0078, so after Holm correction across 15 comparisons
every p sat at **0.117** — not significant, regardless of effect size. The
t-test survived correction, but its normality assumption is exactly what 8
points cannot establish.

The fix was more seeds, not a different test. At 32 seeds (22.5 min of CPU):

| | n = 8 | n = 32 |
|---|---|---|
| Wilcoxon floor | 7.8e-03 | **4.7e-10** |
| Worst Holm-corrected Wilcoxon p | 0.117 (n.s.) | **7.0e-09** |
| Worst Holm-corrected t p | 2.5e-03 | **3.9e-10** |
| Effect sizes \|d_z\| | 1.74 – 4.51 | 1.59 – 3.00 |

Every BCa interval excludes zero at both sample sizes. The result is now
properly powered on both the parametric and the distribution-free test.

**What is missing, given the prior work:**
- The general finding is already established across 9, 58 and dozens of
  datasets. Repeating it on one more target adds nothing.
- The only defensible narrow claim is **scaffold-grouped molecular
  fingerprints**, where the search found no equivalent study. That needs 4–6
  MoleculeNet targets, not one, and must cite Thanasilp et al. for the
  mechanism rather than presenting concentration as a new observation.
- Honest assessment: this is a **confirmation** in a corner of a settled
  question. It is good coursework and a poor paper.

**Effort:** one to two months for a workshop submission with a real chance of
desk rejection on novelty.

---

### C3 — Dendritic neuron models lose to parameter-matched baselines

On a task *constructed in its favour*, the dendritic model placed last of four:

| model | parameters | accuracy |
|---|---|---|
| MLP | 281 | **0.752** |
| Logistic regression | **19** | 0.717 |
| Decision tree (depth 3) | 22 | 0.656 |
| Dendritic (8 branches) | 289 | 0.654 |

Beaten by logistic regression with **15× fewer parameters**, and by a depth-3
tree that is its direct competitor on interpretability.

**What is missing:** this is a single task with a single architecture. A real
contribution reproduces the setups of three or four published DNM papers and
shows the gap appears whenever the baseline is parameter-matched — which is the
claim worth making, and a much heavier lift than C1 or C2.

**Effort:** three months or more. **Venue:** depends entirely on how many
published setups are reproduced.

---

### C4 — Provenance as a type

Every served number carries one of five provenance labels, enforced by a
Pydantic wrapper, a contract test that walks all response models, and a single
UI renderer. A value that is not measured **cannot** be rendered without saying
so. Documentation claims and the pre-registration register are themselves under
test (ADR-0033, ADR-0036).

This is a reproducibility-engineering contribution rather than a scientific one.
It is real, it is unusual, and it is small.

**Venue:** a research-software or reproducibility track, or a tools paper.

---

## What to fix regardless of which is chosen

1. **Close the eight unreconciled claims.** Eight of 27 pre-registered claims
   have no comparable outcome. Claim 2.6 states its target in Dice and was
   measured in AUC — that is the kind of thing a reviewer finds immediately.
2. **Raise the seed count everywhere.** The n = 8 power ceiling is not specific
   to Module 3.
3. **Resolve the BUSI licence.** Blocking for *any* publication. Nothing
   derived from the dataset can go out until the publisher's terms are read.
4. **Related-work positioning.** There is none anywhere in this repository. No
   contribution is assessable without it, and this is the single largest gap
   between the project as it stands and anything submittable.
5. **A reproduction script.** Claim 5.2 registered one; it does not exist.

---

## The honest recommendation

**There is no publishable paper here yet, and pretending otherwise is the one
mistake that cannot be recovered from in front of an expert audience.** C1 and
C2 are replications of published results. C3 is unfinished. C4 is engineering.

What this project *is*, stated accurately:

> An implementation study in which four pre-registered premises from a
> hybrid quantum/bio-inspired diagnostic blueprint were tested against
> parameter-matched controls. All four failed. Two of the failures
> independently reproduce findings already in the literature, which were
> located only after the fact; the agreement is evidence the method is sound.

That is a genuinely respectable thing to present, and it is **not** a PhD
contribution. It is strong evidence of research *capability* — pre-registration,
matched controls, a power analysis that overturned the author's own reporting,
and an experiment that refuted the author's own hypothesis and was reported
anyway.

**The best single demonstration is the sequence, not any result.** C1 was
claimed, then tested, then narrowed when the test refuted it (R2 found zero
inflation for feature-based models), then demoted to a replication when the
literature check found it published. Three self-corrections, all recorded, none
hidden. A professor assessing a prospective student learns far more from that
than from a result.

**The last open question has now been answered, and the answer is no.** R3 ran
the deep-model arm: a CNN gains +0.022, dead centre of the published 0.019–0.026.
The published summary statistic is correct for the architectures it is quoted
about. What remains is that the figure hides a 0.000–0.072 spread across model
classes on one dataset — true, checkable, and a refinement rather than a result.

**There is now no unclaimed finding in this project.** Every empirical result
either reproduces published work or confirms it. That is worth saying plainly,
because it is the conclusion the preceding four sections were built to test, and
three separate experiments were run specifically to try to overturn it.

What the project demonstrates is **method**, not discovery: pre-registration,
parameter-matched controls, a power analysis that overturned its own reporting,
an experiment that refuted its own hypothesis, a literature check that demoted
its own best claim, and a final experiment that closed the last opening against
its own interest. Present that. It is true, it is unusual, and it is the honest
answer to "is this research-grade".

**C2 is the better paper** and the one with a genuine mechanism behind it, but
it needs the multi-target extension before it is more than an anecdote.

Do not present this project as "a quantum-secured federated diagnostic
platform". Present it as what the evidence supports: *an implementation study in
which four pre-registered premises were tested against matched controls and four
of them failed, on a dataset that turns out to contain cross-class duplicates.*
