# Related work

Where Q-DendriTwin sits in the literature of each field it touches, and what it
adds to them — which in most cases is nothing, stated plainly.

This document exists because the project did not have one. Every other claim
here is measured and registered; the question of whether anyone had already
done this work was answered in scattered ADRs (ADR-0046, ADR-0049, ADR-0050,
ADR-0053) and nowhere a reader could find it.

## How this survey was made, and what that is worth

Literature search by keyword query, in December 2026, plus the papers the
project already cites for its datasets and methods. Two works are load-bearing
here and were checked against their own records before being quoted: Ma et al.
(2005), read directly for E20, and the bibliographic details of Gao et al.
(2019) and Thanasilp et al. (2024).

**The rest was surveyed, not read.** Where a figure from another paper appears
below it is attributed and marked as reported rather than verified, and no
number from another group is compared against this project's own without
saying what makes the two incomparable. A keyword search is not a systematic
review: it finds the well-indexed and the recent, and it misses the rest. A
reader should treat the coverage claims here as "nothing was found", never as
"nothing exists".

---

## Module 1a — Dendritic computation

### The lineage

The dendritic neuron model this project implements descends from a specific
line of work:

> S. Gao, M. Zhou, Y. Wang, J. Cheng, H. Yachi and J. Wang, "Dendritic Neuron
> Model With Effective Learning Algorithms for Classification, Approximation,
> and Prediction", *IEEE Transactions on Neural Networks and Learning Systems*
> **30**(2):601–614, February 2019. doi:10.1109/TNNLS.2018.2846646

**That group is at the University of Toyama**, where Shangce Gao leads the
work, and the modern DNM literature — classification, approximation,
prediction, and applications to medical diagnosis — is substantially theirs.
Anyone building a dendritic model for a diagnostic task is working downstream
of it, and this project is no exception.

The shared architecture is the four-compartment one: a synaptic layer of
sigmoid gates, a dendritic layer that multiplies within a branch, a membrane
layer that sums across branches, and a soma threshold. This project's
`backend/modules/dendritic/dnm.py` implements exactly that structure.

### Where this project differs

**Training.** Gao et al. (2019) train the model with metaheuristics —
biogeography-based optimisation, particle swarm, genetic algorithms, ant
colony, evolution strategies, population-based incremental learning — and use
Taguchi design to select hyperparameters. This project derives the analytic
gradient of the binary cross-entropy through all four compartments and trains
by full-batch gradient descent with momentum. That is a deliberate choice for a
CPU-only machine with no budget for population methods, and it makes runs
exactly reproducible; it is not presented as an improvement, and no comparison
against metaheuristic training was run.

**Task.** The DNM literature is largely benchmark classification. This project
applies it to radiomic features computed over *predicted* segmentation masks —
condition C of ADR-0017 — so the classifier inherits the segmenter's errors.
That is a harder and more honest setting than features over radiologist masks,
which inflate every figure by around 16 points (ADR-0017).

### What this project contributes here

One measured result, and it is a negative one.

**E19 removes each compartment at matched parameter count** and finds that the
synaptic gate carries the model (without saturation it collapses to 0.4454 test
ROC AUC), the membrane sum is not distinguishable from zero, and the **dendritic
branch product is worse than its absence** — replacing the soft AND with a plain
mean raises test AUC from 0.6859 to 0.8197 and tuned balanced accuracy from
0.6808 to 0.7334, paired over eight seeds with the interval on the difference
excluding zero.

No compartment-level ablation of the DNM was found in the searches run for this
document. That is not a claim that none exists — see the caveat above — but if
this project has a result worth sending to the group that built this model, it
is this one: on real breast-ultrasound radiomics, the compartment the
architecture is named after costs accuracy rather than buying it, and what it
buys instead is the rule extraction (ADR-0071).

Every gradient in that experiment is checked against finite differences before
the arm is trained, and the check ships in the result file, because a wrong
hand-derived backward pass would produce exactly this finding by accident.

---

## Module 1b — Breast ultrasound segmentation

### The dataset

> W. Al-Dhabyani, M. Gomaa, H. Khaled and A. Fahmy, "Dataset of breast
> ultrasound images", *Data in Brief* **28**:104863, 2020.
> doi:10.1016/j.dib.2019.104863

780 images in three classes. The project's external set is BUS-BRA
(Gómez-Flores, Gregorio-Calas and Coelho de Albuquerque Pereira; ADR-0046), and
its defect map comes from the published audit:

> Z. Pawlowska, P. Karwat and N. Zolek, *Data in Brief* **48**:109247, 2023.

### Why the published Dice numbers are not a leaderboard

Reported U-Net-family Dice on BUSI clusters roughly between **0.77 and 0.85**
across the papers surveyed, with attention variants at the upper end. Those
numbers are not comparable with each other, let alone with this project's,
because the protocols differ in ways that move the figure more than the
architecture does:

* **Duplicate handling.** BUSI contains duplicate and near-duplicate images
  (Pawlowska et al., 2023). A random split puts copies of the same lesion on
  both sides of the train/test boundary. This project measured that effect
  directly: the group-aware split exists because of it (ADR-0016), and residual
  leakage of 1.9% is reported rather than hidden (claim 5.6).
* **Normal images.** Papers differ on whether the 133 lesion-free frames are
  included. Dropping them removes the hardest failure mode — inventing a lesion
  where there is none — which this project reports as a standing failure
  (claim 5.11).
* **Split level.** Image-level and patient-level splits give different numbers
  on the same model.

This project's segmenter reaches **Dice 0.718** held out and **0.578** on
BUS-BRA. Against the published range that is low, and it is not argued away:
claim 1.2 is a FAIL. The one methodologically comparable figure found — a
leakage-free grouped split, normals excluded, reported at 0.772 — is still
above it. The honest summary is that this is a correct but unremarkable
segmenter, and that the difference between 0.718 and a reported 0.85 is partly
model quality and partly a protocol this project refuses to use.

### Saturation

ADR-0049 and ADR-0050 record what happened when four candidate contributions in
this area were each checked for prior art: all four were already in the
literature — the duplication, the leakage effect, the external transfer
failure, and the shape of that failure. Each took one search to retire, and two
had been written up here as findings before anyone looked.

That is itself the finding. Breast-ultrasound segmentation is saturated and
well resourced, and the conclusion drawn was to stop hunting for gaps in it.

---

## Module 2a — Decoy-state quantum key distribution

> X. Ma, B. Qi, Y. Zhao and H.-K. Lo, "Practical decoy state for quantum key
> distribution", *Physical Review A* **72**:012326, 2005;
> arXiv:quant-ph/0503005.

This is the method the project implements — two decoy states with the weaker at
vacuum, the asymptotic GLLP rate — and it is the one piece of the project
validated against another group's published numbers.

**E20 reproduces it to 0.05%.** Run at the paper's own GYS parameters
(α = 0.21 dB/km, η_Bob = 0.045, Y₀ = 1.7×10⁻⁶, e_detector = 3.3%, f(e) = 1.22)
and its Figure 2 operating point (μ = 0.48, ν₁ = 0.05, ν₂ = 0), this project's
simulator gives a maximal secure distance of **140.62 km** against the paper's
stated **140.55 km**.

That is a reproduction, not a contribution. It establishes that the estimator
and the rate formula are implemented correctly; it establishes nothing new
about QKD, and both sides of the comparison are simulations. The project's
BB84 remains simulated throughout and is not a quantum-secure channel
(`SECURITY_MODEL.md`, ADR-0012).

---

## Module 2b — Federated learning on breast ultrasound

The surveyed work converges on one point: **FedAvg degrades under non-IID
client data**, and methods designed for client drift — FedProx, SCAFFOLD,
FedNova — do better. Simulated three-client setups partitioned from public
datasets (BUSI, UDIAT, BUS-BRA), often with a Dirichlet partition at α = 0.5,
are the standard experimental arrangement.

This project's Module 2 is that same arrangement: three clients, Dirichlet
α = 0.5, FedAvg, on BUSI condition-C features. It is therefore a
reimplementation of a common setup, not a new one, and it should be read as
such. It does not use Flower (ADR-0019, which records that the library proved
uninstallable in this environment) and implements FedAvg weighted by sample
count directly.

Two of its measured results are worth stating against that background:

* **The cost of federation here is small but the model is unstable.** Dendritic
  central 0.7349 AUC against federated non-IID 0.7021, but with standard
  deviation across seeds of 0.1435 and 0.1298 respectively — against 0.0002 for
  the logistic control. Claim 2.6 fails at 86.0% of centralised skill above
  chance against a 90% bar (ADR-0072).
* **FedAvg is not what hurts the dendritic model.** The logistic control loses
  nothing measurable under the same partition. The instability is the dendritic
  model's own, which is consistent with the permutation symmetry of its
  branches that `m4_federated.py` was written to probe.

What is simulated here is simulated: no real multi-hospital deployment, no real
QKD link gating it, and the surveyed literature has the same limitation.

---

## Module 3 — Quantum kernels for molecular screening

Two results in the literature frame this module, and this project's own
measurement agrees with both.

**Exponential concentration.**

> S. Thanasilp, S. Wang, M. Cerezo and Z. Holmes, "Exponential concentration in
> quantum kernel methods", *Nature Communications* **15**, 2024.
> doi:10.1038/s41467-024-49287-w; arXiv:2208.11060.

Quantum kernel values concentrate around a fixed value as the number of qubits
grows, which makes the Gram matrix uninformative and the model untrainable.
This project's claim **3.3 is a FAIL on exactly that**: the kernel concentrates.
That is not a surprising defect of this implementation, it is the predicted
behaviour of the method, and the right reading of the failure is that the
project measured a known phenomenon rather than discovered a bug.

**No advantage on BACE specifically.** A benchmark across ten therapeutically
relevant targets, surveyed but not read in full for this document, reports that
classical ensembles do best on BACE1 — a data-rich, structurally coherent
target — while quantum kernels do better on sparse, structurally bimodal
targets, with no model class dominating overall. Broader tabular benchmarks
point the same way.

This project screens BACE. Its quantum kernel won **6 of 480 paired
comparisons** against the classical baseline. That is the result the literature
would predict for this target, and it is reported as a negative result rather
than dressed up.

Nothing in this module establishes drug efficacy. A ranking score is a ranking
score (`SCIENTIFIC_LIMITATIONS.md`).

---

## Module 4 — The 3D bio-digital twin

This module is **visualisation, not research**, and no contribution is claimed
for it. The lesion mesh is reconstructed from the segmenter's own predicted
mask; the biomechanical overlay is simulated and is not a tissue measurement
(ADR-0029), and the interface says so where a reader can see it rather than in
a footnote.

The surveyed "digital twin" literature in medical imaging is largely concerned
with patient-specific biomechanical simulation validated against measurement.
This project does none of that, and calling its viewport a digital twin in that
sense would be a misuse of the term. What it is: a 3D rendering of a
segmentation result with provenance labelling attached to every quantity shown.

---

## Where this project sits

The honest position, carried over from ADR-0050 and unchanged by anything
since:

**In medical imaging, nothing.** Four candidate contributions were checked and
four were already published. The area is saturated and the project stopped
hunting there.

**In research infrastructure, possibly something.** Provenance enforced as a
type that cannot be rendered without its badge; a claim register that records
failures with the same weight as successes; and `reprodiff`, which re-runs the
experiments and diffs every documented figure against the regenerated one, so a
number in a document cannot drift from the code that produced it. No equivalent
was found in the searches run. That is a software and research-practice
contribution, not a scientific one, and ADR-0050 says it should be claimed as
such or not at all.

**In dendritic computation, one negative result** — E19, above — which did not
exist when ADR-0050 was written and is the one measured finding here that a
specialist audience might not already have.

**What this project mostly is**: a correct, documented, reproducible
implementation of four published methods, integrated into one application, with
every claim about it tested and 15 of 39 failing. The failures are the evidence
that the tests were real.
