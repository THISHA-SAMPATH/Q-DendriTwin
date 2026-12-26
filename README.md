# Q-DendriTwin

**Quantum-Secured Federated Dendritic Diagnostic & Bio-Digital Twin Platform**

Read a breast-ultrasound frame. Outline the lesion. Explain the verdict as a
Boolean rule. Build a 3D model of what was found. Label every number on screen
with where that number came from.

That is the whole product. It is built to be **checked**, not to impress — and
most of what it found is negative, which is why the results are near the top
rather than buried.

**[Open the platform](https://q-dendri-twin.vercel.app)** · [API health](https://qdt-api.onrender.com/api/health) · [API schema](https://qdt-api.onrender.com/api/docs)

The deployment runs the **trained** segmenter and classifier, not fixtures:
upload an ultrasound frame at `/command` and the U-Net that produced every
figure below runs on it. The API sleeps after about fifteen minutes of
inactivity, so the first request after a quiet spell waits for a cold start,
and uploads do not survive a redeploy. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

![The overview page: the headline reads "A research platform that publishes its failures", beside a 3D reconstruction of a real BUSI lesion with a control to stop it turning](docs/images/landing-hero.png)

*The overview page at* `/`*. The figure is one dendritic neuron drawn the way
the model computes: each branch takes the product of its own four synapses, so
it conducts only when all four are open.*

![The Q-DendriTwin command centre, four modules running on real data](docs/images/dashboard.jpg)

*The instrument at* `/command`*. One screen, four modules, live. Every figure
carries a provenance tag —* `DERIV` *computed from real data,* `SIM` *from a
simulation,* `ILLUS` *a drawing choice. Nothing on this screen is a mock-up.*

> **This is not a medical device.** Nothing here is clinically validated and no
> output is a diagnosis. The quantum key distribution is simulated in software
> and provides no real cryptographic security. Read
> [`docs/SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) before
> interpreting anything.

---

## In one minute

| Question | Answer |
|---|---|
| Does it work? | It runs end to end on real public data. Its accuracy is **below** the blueprint's target, and it is honest about that. |
| Is it a medical tool? | No. One public dataset, one country, no clinical validation. |
| Is the quantum part real? | The **mathematics** is real. The photons are simulated. No real security. |
| What's genuinely new? | One methods note. Four other candidate findings turned out to already exist in the literature, and the project says so. |
| Can I check the numbers? | Yes — one command re-runs every experiment and verifies every figure quoted in these docs. |

---

## The 3D bio-digital twin

A segmentation mask is a flat outline. The twin turns it into geometry you can
rotate: the outline is traced, simplified, triangulated, and extruded into a
slab, then coloured by how sharply the boundary curves at each point. Sharp,
irregular margins are the feature clinicians care about, so the colour carries
information rather than decoration.

![The bio-digital twin panel: 3D mesh, curvature legend and reconstruction figures](docs/images/twin-panel.png)

**The depth is invented, and the interface says so before you can scroll past
it.** A single B-mode frame fixes a lesion's extent in two dimensions and
measures nothing at all in the third. Rotating the model makes this obvious
rather than hiding it:

**Angled — it looks volumetric.**

![Three-quarter view of the twin, appearing volumetric](docs/images/twin-angled.png)

**Edge-on — it is a flat slab of constant thickness.**

![Edge-on view, the geometry collapsing to a flat plate](docs/images/twin-edge-on.png)

**From above — the footprint, which is the part actually measured.**

![Top-down view showing three lesion regions](docs/images/twin-top-down.png)

The middle image is the honest one. Turn the model edge-on and the "volume"
collapses to a constant-thickness plate, because that is all the data supports.
Most 3D medical visualisations would rather you did not try this.

Geometry is budgeted to **≤ 8,000 triangles** so it renders on Intel HD
Graphics 4600. Boundary tracing, Ramer–Douglas–Peucker simplification,
ear-clipping triangulation and curvature are all implemented directly —
no mesh library.

---

## What the diagnostics module actually produces

![Diagnostics panel: classification, confidence and the predicted mask over the scan](docs/images/diagnostics.png)

The model returns a verdict, a confidence, a mask drawn over the original scan,
and the Boolean rule behind the decision. The orange warning is permanent and
deliberate — **this model has no "no lesion" output**, so a healthy scan still
receives a verdict, and that is a failure mode a user has to be told about
before reading anything else on the panel.

---

## Catching an eavesdropper

![Security panel: an intercept-resend attacker detected, both abort criteria fired](docs/images/security-eavesdropper.png)

Decoy-state BB84, simulated. Choose an attacker and run a session: here an
intercept-resend eavesdropper drives the error rate to **0.2580**, the secure
key rate goes negative, and both abort criteria fire. The platform reports the
blueprint's rule and its own side by side — because on one attack **they
disagree**, which is the project's single clearly positive finding (below).

---

## The molecular screener, which lost

![Molecular screening panel: the quantum kernel below every classical control](docs/images/molecular.png)

A quantum kernel ranked against classical controls on BACE-1. The blue line is
the quantum kernel. It is **below every classical control at every training
size**, and worst where data is scarcest — precisely where an advantage was
expected. The panel says "No advantage found" in its own header.

---

## What this project found

The headline results are negative or below target, and they are reported that
way on purpose. A demonstration that only confirms its own blueprint is not
evidence of anything.

### The chain that matters — independently obtained, already known

Three results that compound, each measured on the one before it. **Each
replicates published work**; they are reported because they were obtained
independently and because the platform's own claims rest on them, not because
they are new.

1. **The benchmark is contaminated.** BUSI holds **174 redundant images of
   780 (22.3%)** in 606 perceptual-hash groups. **Eight groups span classes** —
   the same lesion filed as both benign and malignant. A naive random split
   would place 47 images on both sides of the train/test boundary.
2. **That contamination inflates published-style scores.** Measured, paired on
   the seed: nearest-neighbour on pixels gains **+0.0721 AUC**
   [+0.0606, +0.0835], a small CNN **+0.0218** [+0.0053, +0.0372], logistic
   regression **−0.0015** (not significant). Leakage flatters a model in
   proportion to what it can memorise.
3. **A model trained on it does not transfer.** On **BUS-BRA** — 1,875 images,
   1,064 patients, four scanners, another continent, proven disjoint from BUSI
   before use — Dice falls from **0.718** [0.665, 0.764] to **0.578**
   [0.562, 0.593]. The failure is bimodal, not gradual: the lesion is missed
   **entirely** on **11.3%** of external scans against 3.1% on BUSI. Stratified
   by lesion size, BUS-BRA is the *easier* dataset and the model still does
   worse — so this is a genuine generalisation failure, not a harder sample.
4. **Cleaning the training data made transfer worse, not better — the opposite
   of what this project expected.** The external test was repeated on the
   retrained model. At **matched training-set size**, removing the defects the
   2023 letter identified costs **−0.1020 Dice** [−0.1138, −0.0903] on
   BUS-BRA (p < 1e-6, 1,111 of 1,875 images worse) and **triples** the rate of
   missing the lesion outright, 4.69% → 14.83%. On held-out BUSI the same
   comparison *gained* +0.0329. **The sign reverses and the magnitude
   triples.** The likely reason — untested — is that the excluded images are
   disproportionately the hard and atypical ones, so removing them narrows the
   training distribution toward canonical BUSI appearance. The audit's
   exclusions are correct as dataset criticism and appear to be harmful as a
   training recipe (ADR-0056).

   This is the finding this project is least comfortable with, and it is kept
   because it is the most useful: **a model was promoted on an internal
   improvement that did not survive contact with another centre.** That is the
   commonest way a medical-imaging result fails to replicate, and the only
   reason it was caught here is that the external test was run before the
   result was presented rather than after.

ADR-0046 through ADR-0048 and ADR-0056. Reproduce with `scripts/reproduce.ps1`.

### What is actually new, stated narrowly

Prior-art searches (ADR-0049, ADR-0050) found the literature already contains
the duplication, the leakage effect and the transfer failure — including the
**same eight cross-class lesion groups**. Independent replication without
having read the prior work is a process failure, not a contribution. One thing
survives those searches:

**Ruling out composition as the explanation for the transfer failure.**
BUS-BRA is the *easier* dataset by lesion size, yet the model still does worse
within matched strata (ADR-0048). Papers report the drop; this separates
"worse model" from "harder sample", and no equivalent analysis was found.

Two others were retired against prior art, and a third — the spread of leakage
inflation across model classes — stands only as a refinement of a published
figure. Four candidate contributions met four prior-art searches and all four
were already in the literature. **None of this is a discovery**, and the
project says so rather than padding the list.

### The rest

- **The blueprint's QBER abort rule is wrong**, and this is the project's one
  clearly positive finding. Over 1,400 simulated sessions a photon-number
  splitting attacker left QBER at the honest value (0.0150 vs 0.0150) and was
  caught **0%** of the time by a QBER > 11% rule — and **100%** of the time by
  the decoy-state criterion this platform uses instead.
- **The quantum kernel lost.** Against classical controls on BACE-1 it won
  **6 of 480 paired comparisons** over 32 splits. At six qubits the feature map
  is exactly classically simulable, so no advantage was available to find.
- **Segmentation missed its target.** Mean Dice on BUSI's held-out split is
  **0.718 [0.665–0.764]** against a blueprint target of 0.75 — and **0.6912
  [0.6336, 0.7447]** for the model now served, measured on a test set with the
  dataset's published defects removed. Quote either only as a BUSI-internal
  figure. The retrained model scores *lower* on BUSI and is the more
  trustworthy of the two there, because 0.718 was measured on a test set
  containing near-copies of its own training images — **but it is the worse of
  the two on another centre's scans** (0.5145 against 0.5777). It was served
  briefly and withdrawn on that evidence; the app serves the 0.718 model again
  (ADR-0056, ADR-0057). The model now served is the one with the flattered
  internal figures and the better external ones, and both are stated rather
  than reconciled.
- **On a healthy scan the segmenter invents a lesion two times in five, and
  retraining on clean data did not fix it.** Of 26 BUSI scans labelled normal,
  the served model returns only **16/26** clean; the other 10 get a mask. The
  retrained model was no better — **8/14** clean on its own normal scans, a
  false mask on 6 of 14 — though 14 images cannot separate those. Its mean
  false-positive area did fall, from 1.05% of the frame to 0.20%. For a tool whose job is to flag a lesion, a false mask on a healthy
  patient is the failure that matters most, and it is the one Dice never shows
  — Dice is computed over scans that *have* a lesion. **Cleaning the data
  improved overlap and left this untouched**, which says the problem is the
  architecture's missing abstain path, not the labels.
- **Classification carries less signal than it appears to.** Held-out accuracy
  was **0.806 [0.736–0.876]** for v1 against a majority-class baseline of
  **0.674** — about 13 points of real signal, on 129 held-out scans from one
  centre. The retrained classifier reached **0.890 [0.824, 0.945]** against a
  base rate of 0.648 on the 91 lesion-bearing scans of a cleanly held-out set,
  with two rules at an uncapped fidelity of 1.000 — a better number on a better
  test set, from a model that then generalised worse and was withdrawn. Both
  are single-centre figures.
- **This project's own held-out split leaked, and it found out by checking.**
  Against the 2023 manual audit of BUSI, the perceptual hashing used to build
  the group-aware split scores 100% precision but **91.3%** recall. The misses
  matter: **3** audit duplicate groups straddle this project's train and test
  sets, so 1.9% of the held-out images have a near-copy in training. Small, but
  it is the same contamination this project criticised the benchmark for
  (ADR-0053). Nothing was re-split — re-running an experiment after seeing its
  flaw is how a result gets laundered.

### What the dataset's published defects cost, exactly

The 2023 audit's supplementary file has now been joined onto this project's own
780 files, reproducing the letter's summary table cell by cell before reporting
anything. **52** of the 70 axilla frames — images of armpit, not breast — are
in the training set, and seven more are in the held-out test set. Applying
every exclusion the letter recommends would leave 529 images, keeping just
**65.2%** of what the served checkpoint actually learned from.

The figures in this README were measured over the dataset as it is, defects
included, because that is what was trained on.

**Retraining on the clean subset has now been run** (ADR-0054), with the
control the obvious version of that experiment leaves out. Because the clean
subset is also the *smaller* subset — 318 training images against 469 — a
straight before-and-after would confound data quality with data quantity. So a
third model was trained on the same *number* of images drawn from the
unfiltered collection, and both were scored on the same 105 clean, held-out
images:

| Trained on | Dice on the shared test set |
|---|---|
| 318 clean images | 0.6912 [0.6336, 0.7447] |
| 318 unfiltered images | 0.6582 [0.5980, 0.7136] |

Cleaning the data is worth **+0.0329** Dice [+0.0046, +0.0648], Wilcoxon
*p* = **0.030**, with size held constant. Real, and small: dropping 36% of the
training images as defective buys back about a third of what contamination
alone was worth. A worthwhile trade for honesty and a poor one for accuracy.

The served checkpoint scores 0.786 on that test set and is **excluded from the
comparison**, because it turned out to have trained on **64** of those 105
images — its split was drawn before this test set existed. The experiment now
computes that overlap itself and refuses any comparison against a contaminated
arm, rather than relying on someone remembering to check. That is the same
contamination this project criticises BUSI for, found inside its own results.

---

## It is four modules, not a pipeline

The blueprint draws the platform as a chain. **One of its four links exists.**

```
   Ultrasound frame
          │
          ▼
  ┌───────────────────┐        ┌──────────────────────┐
  │ M1 Dendritic      │───────►│ M4 Bio-Digital Twin  │   mask → geometry
  │    Edge AI        │  mask  │                      │   (the one real link)
  └───────────────────┘        └──────────────────────┘
          ╎
          ╎ no link ──────────► M2 Federated + QKD
          ╎                      reads no scan; transmits no gradient from one
          ╎
          └╌ no link ──────────► M3 Molecular screener
                                 targets BACE-1 (Alzheimer's); the scans are
                                 breast ultrasound — no therapeutic relationship
```

Each module is implemented and each is honest about its own results. They are
not a pipeline, and the platform says so rather than letting four panels side by
side imply the diagram: every session report serves the four links with their
real status and the reason (ADR-0032). **No compound this project ranks is a
candidate treatment for anything a scan shows**, which is why no session report
contains one.

## The honest version of the four modules

| Module | What is real | What is simulated, invented or absent |
|---|---|---|
| **1 — Dendritic Edge AI** | Real public ultrasound data, real U-Net segmentation, real dendritic classification over radiomic features, real Boolean rule extraction, measured CPU latency. The **defects published in 2023** have been located in this project's own files image by image, and a model trained without them was built, measured and withdrawn (ADR-0053 → ADR-0057) | Nothing clinical. Trained on a single institution and vendor, on a dataset with 155 duplicates, 70 axilla frames and 19 questionable labels, **none of which this model excludes**. **Externally validated and it did not hold** — Dice 0.578 on BUS-BRA against 0.718 on BUSI (ADR-0047), and the cleaner model did *worse* still (0.5145), so cleaning the data was not the fix (ADR-0056). No "no lesion" output — the classifier **cannot report a scan as normal**, and on healthy scans it invents a mask roughly two times in five. |
| **2 — Federated + QKD** | Real FedAvg, real AES-256-GCM over real HKDF, real decoy-state mathematics and GLLP key rate | The photons. There is no quantum channel and no real security. Key bytes are CSPRNG output, not quantum-derived; the simulation decides only whether a key *could* exist. Aggregation is served from a recorded run (ADR-0020). |
| **3 — Molecular screener** | Real public bioactivity data, real RDKit fingerprints, real quantum and classical kernels on identical folds | No quantum advantage — none was observed and none is claimed. No efficacy. **No link to the imaging modules at all.** |
| **4 — Bio-digital twin** | Real geometry traced from a real segmentation mask; curvature derived from that outline | The third dimension, which is a drawing choice. **No stiffness or biomechanical overlay is served** — B-mode carries no elastography, so there is nothing to compute one from (ADR-0029). |

## Technology

**Backend** — Python 3.11, FastAPI, Pydantic, Uvicorn, SQLAlchemy, `cryptography`,
NumPy, Pillow, ONNX Runtime, Pytest, Ruff.

**Science** — PyTorch (CPU), ONNX, scikit-learn, scikit-image, SciPy, RDKit,
PennyLane.

**Frontend** — React, Vite, TypeScript, Tailwind, TanStack Query, Zod,
Apache ECharts, Three.js via React Three Fiber, Vitest, oxlint, Playwright
(Chromium only).

Two things the blueprint specified and this project does **not** use: **Flower**
(federated orchestration is ~200 lines and Flower's process model does not fit a
3.69 GB machine — ADR-0019) and **shadcn/ui** (the component set needed was
small enough that a second component library was not worth the dependency).
**Alembic** is pinned but unused: no schema change has been needed, and a
migration tool with nothing to migrate is ceremony (ADR-0031).

Environments are deliberately split so the deep-learning and quantum stacks
never share a NumPy pin. See
[`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md).

## Hardware reality

Developed on a 2013 desktop CPU with **3.69 GB of RAM** and Intel HD Graphics
4600 — less than half the memory the blueprint assumed. That shapes nearly every
decision here: no local GPU training, strictly sequential federated clients, an
8,000-triangle budget for the 3D view, and a single-process configuration.
Measurements and consequences are in
[`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md) and ADR-0001.

## Installation

Requires Python 3.11 and Node.js 20+. Python 3.14 will not work; the scientific
stack has no wheels for it.

```powershell
py -3.11 -m venv D:\qdt\envs\qdt-serve
```

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -m pip install -r backend\requirements.txt
```

The training environment is separate and carries the heavy stack:

```powershell
D:\qdt\envs\qdt-train\Scripts\python.exe -m pip install -r backend\requirements-train.txt
```

Full setup, including why environments live on `D:`, is in
[`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md).

## Running

The API serves fixture data by default. Every value it produces in that mode is
labelled `synthetic`, and the interface says so in its top rail.

```powershell
cd backend ; D:\qdt\envs\qdt-serve\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

To serve the trained models instead, point it at the model directory:

```powershell
cd backend ; $env:QDT_ADAPTERS="real" ; $env:QDT_MODEL_DIR="D:/qdt/models" ; D:\qdt\envs\qdt-serve\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend ; npm install ; npm run dev
```

The interface is then at `http://localhost:5173`. Checkpoints live outside the
repository (ADR-0003); without them the service starts and `/api/ready` reports
which artefacts are missing rather than failing on the first request.

Press `?` in the interface for keyboard shortcuts; digits `1`–`5` jump between
the panels.

## Testing

The two environments test different halves of the project, so both are needed
for full coverage.

```powershell
cd backend ; D:\qdt\envs\qdt-serve\Scripts\python.exe -m pytest
```

```powershell
cd backend ; D:\qdt\envs\qdt-train\Scripts\python.exe -m pytest
```

```powershell
cd frontend ; npm test ; npx tsc -b ; npm run lint
```

End-to-end, which drives a real browser against the real models and needs BUSI
present:

```powershell
cd frontend ; npm run test:e2e
```

Current: **663 passing** in the serve environment, **358** in the training
environment, **189** unit on the front end, **21** end-to-end, and **101** for
the reproduction tool. Strategy and layers are in
[`docs/TESTING.md`](docs/TESTING.md).

### Reproducing the research results

Passing tests show the code runs. They do not show that the numbers quoted in
this README and in the ADRs came from the experiments that claim to produce
them. This does:

```powershell
cd C:\Users\Admin\Downloads\Q-DendriTwin ; .\scripts\reproduce.ps1
```

This runs both halves of the question. **`verify`** re-runs each experiment and
diffs the fresh output against the committed result field by field, to a
relative tolerance of 1e-9, ignoring only timing. **`cite`** checks that every
figure quoted in this README and in `docs/` resolves to a named path in a
committed result file — so a number cannot go stale in the prose while the
tests keep passing. Committed results are saved first and restored afterwards
whatever happens, so an interrupted run cannot leave the repository holding
numbers that disagree with its own documentation.

What is checked is declared in [`reprodiff.toml`](reprodiff.toml), and the tool
itself is [`tools/reprodiff`](tools/reprodiff/README.md) — no dependencies, 111
tests of its own, and a **Non-goals** section that says plainly what passing
does and does not establish. For the citations alone, which takes a second:

```powershell
cd C:\Users\Admin\Downloads\Q-DendriTwin ; .\scripts\reproduce.ps1 -CiteOnly
```

The default tier takes about three minutes and covers every claim in ADR-0043
to ADR-0050. `-Full` adds the long studies (the 32-seed kernel sweep ~22 min,
deep leakage ~38 min). `-Train` additionally retrains the segmentation model
(~18 min on CPU) — off by default because it overwrites the checkpoint the
application serves.

## Documentation

| Document | Purpose |
|---|---|
| [`PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) | What is actually built, right now |
| [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System design, module boundaries, API contracts |
| [`DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md) | Measured hardware, environments, constraints |
| [`DECISIONS.md`](docs/DECISIONS.md) | Architecture decision record (78 ADRs) |
| [`SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) | What this project does not prove |
| [`DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md) | Datasets, licences, preprocessing |
| [`EXPERIMENTS.md`](docs/EXPERIMENTS.md) | Pre-registered claims and recorded outcomes |
| [`RELATED_WORK.md`](docs/RELATED_WORK.md) | Where this sits in the literature, and what it adds |
| [`SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) | Threat model and what the simulation does not cover |
| [`DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Visual identity, tokens, components |
| [`3D_VISUAL_REPORT.md`](docs/3D_VISUAL_REPORT.md) | The 3D twin and visual work: what was measured, and the gaps |
| [`TESTING.md`](docs/TESTING.md) | Test layers and quality gates |
| [`CHANGELOG.md`](docs/CHANGELOG.md) | Milestone history |
| [`RESEARCH_ROADMAP.md`](docs/RESEARCH_ROADMAP.md) | Where this work stands against the literature, and what is not a contribution |
| [`PRESENTATION.md`](docs/PRESENTATION.md) | Talk structure, question bank, and claims that must not be made |

## Licence and attribution

The code is **Apache License 2.0** ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
That grants the right to use, modify and redistribute it with attribution. It
does not make this an open-contribution project: there is no contribution
process and one person commits to it (ADR-0068). `tools/reprodiff/` carries the
same licence separately so that it stays self-contained if extracted.

**Datasets are not redistributed here.** They are obtained separately under
their own terms.

This project uses the **BUSI** breast ultrasound dataset of Al-Dhabyani, Gomaa,
Khaled and Fahmy (*Data in Brief* 28:104863, 2020), published open access under
**CC BY 4.0** — verified at the publisher, which governs where mirrors disagree.
Redistribution is permitted **with attribution** (ADR-0052).

Read it alongside the correction published in the same journal three years
later: Pawłowska, Karwat and Żołek, *Data in Brief* 48:109247 (2023), which
audits BUSI image by image and reports 155 duplicates, 70 frames of axilla
rather than breast, at least 19 questionable class labels, and eight
benign–malignant cross-class cases. **None of these were excluded here**, so
every Module 1 figure in this README is a measurement over a dataset known to
carry those defects — now counted file by file in ADR-0053 rather than left as
a general warning. See
[`docs/DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md).

The blueprint in `docs/Q-DendriTwin_Blueprint.pdf` is the originating project
specification. Where this implementation departs from it — and it does, in
several recorded places — the departure is an ADR with its reasoning.
