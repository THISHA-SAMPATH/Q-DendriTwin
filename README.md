# Q-DendriTwin

**Quantum-Secured Federated Dendritic Diagnostic & Bio-Digital Twin Platform**

**What this project is:** a four-module research platform — edge AI for
ultrasound, federated learning with a simulated quantum key distribution layer,
quantum-kernel molecular screening, and a 3D digital twin — built so that every
claim it makes can be checked, and instrumented so that every number on screen
states where it came from.

**What it found:** that a widely-used breast-ultrasound benchmark is 22.3%
redundant, that the redundancy inflates reported scores, and that a model
trained on it does not transfer to another country's scanners. **All three are
replications.** The literature already contains each of them, and this project
established them independently before locating the prior work — which is a
process failure, recorded as ADR-0037 and ADR-0049, not a discovery. What
survives as its own is narrower and is stated as such below.

> **Status: Milestones 0–8 complete.** The platform runs, the models are
> trained, and every experiment has been executed and recorded. Figures quoted
> below are measured outcomes, not targets, and
> [`scripts/reproduce.ps1`](scripts/reproduce.ps1) regenerates them and checks
> they still match. See [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

> **This is not a medical device.** Nothing here is clinically validated, and no
> output is a diagnosis. The quantum key distribution is simulated in software
> and provides no real cryptographic security. Read
> [`docs/SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) before
> interpreting anything in this project.

---

## What this project found

The headline results are negative or below target, and they are reported that
way on purpose. A demonstration that only confirms its own blueprint is not
evidence of anything.

### The chain that matters — independently obtained, already known

Three results that compound, each measured on the one before it. **Each
replicates published work** (see *What is actually new* below); they are
reported because they were obtained independently and because the platform's
own claims rest on them, not because they are new.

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

ADR-0046 through ADR-0048. Reproduce with `scripts/reproduce.ps1`.

### What is actually new, stated narrowly

A prior-art search (ADR-0049) found the literature already contains the
duplication, the leakage effect and the transfer failure — including the
**same eight cross-class lesion groups**, listed on the public BUSI dataset
card. Independent replication without having read the prior work is a process
failure, not a contribution. Three things survive that search:

1. **The spread of leakage inflation across model classes** — 0.000 to 0.072
   on one dataset, against a single published 0.019–0.026 figure that one
   architecture class happens to sit in the middle of. A refinement.
2. **Ruling out composition as the explanation for the transfer failure.**
   BUS-BRA is the *easier* dataset by lesion size, yet the model still does
   worse within matched strata (ADR-0048). Papers report the drop; this
   separates "worse model" from "harder sample" and the search found no
   equivalent analysis.
3. ~~The shape of the failure — silence rather than degradation.~~
   **Retired (ADR-0050).** A cross-dataset YOLO study already decomposes the
   loss into detection and delineation and reaches the same conclusion, more
   rigorously.

Four candidate contributions have now met four prior-art searches and all four
were already in the literature. None of this is a discovery. What is left is
one methods note, and the project says so rather than padding the list.

### The rest

- **The quantum kernel lost.** Against classical controls on BACE-1 it won
  **6 of 480 paired comparisons** over 32 splits, and was relatively worst where data was
  scarcest — which is exactly where the blueprint expected an advantage. At six
  qubits the feature map is exactly classically simulable, so no advantage was
  available to find.
- **Segmentation missed its target, and generalises worse than that.** Mean
  Dice on BUSI's held-out split is **0.718 [0.665–0.764]** against a blueprint
  target of 0.75. On **BUS-BRA** — 1,875 images from a different country and
  four different scanners, shown disjoint from BUSI in ADR-0046 — the same
  model scores **0.578 [0.562–0.593]**. The drop is not gradual: the model
  misses the lesion *entirely* on **11.3%** of external scans against 3.1% on
  BUSI, and the per-image distribution is bimodal. Quote 0.718 only as a
  BUSI-internal figure.
- **Classification carries less signal than it appears to.** Held-out accuracy
  is **0.806 [0.736–0.876]**, against a majority-class baseline of **0.674** —
  about 13 points of real signal, on 129 held-out scans from one centre.
- **The blueprint's QBER abort rule is wrong**, and this is the project's one
  clearly positive finding. Over 1,400 simulated sessions a photon-number
  splitting attacker left QBER at the honest value (0.0150 vs 0.0150) and was
  caught **0%** of the time by a QBER > 11% rule — and **100%** of the time by
  the decoy-state criterion this platform uses instead.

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
| **1 — Dendritic Edge AI** | Real public ultrasound data, real U-Net segmentation, real dendritic classification over radiomic features, real Boolean rule extraction, measured CPU latency | Nothing clinical. Trained on a single institution and vendor. **Externally validated and it did not hold** — Dice 0.578 on BUS-BRA against 0.718 on BUSI (ADR-0047). No "no lesion" output — the classifier **cannot report a scan as normal**. |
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

Current: **657 passing** in the serve environment, **358** in the training
environment, **165** unit on the front end, **21** end-to-end. Strategy and
layers are in [`docs/TESTING.md`](docs/TESTING.md).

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
itself is [`tools/reprodiff`](tools/reprodiff/README.md) — no dependencies, 101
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
| [`DECISIONS.md`](docs/DECISIONS.md) | Architecture decision record (51 ADRs) |
| [`SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) | What this project does not prove |
| [`DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md) | Datasets, licences, preprocessing |
| [`EXPERIMENTS.md`](docs/EXPERIMENTS.md) | Pre-registered claims and recorded outcomes |
| [`SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) | Threat model and what the simulation does not cover |
| [`DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Visual identity, tokens, components |
| [`TESTING.md`](docs/TESTING.md) | Test layers and quality gates |
| [`CHANGELOG.md`](docs/CHANGELOG.md) | Milestone history |
| [`RESEARCH_ROADMAP.md`](docs/RESEARCH_ROADMAP.md) | Where this work stands against the literature, and what is not a contribution |
| [`PRESENTATION.md`](docs/PRESENTATION.md) | Talk structure, question bank, and claims that must not be made |

## Licence and attribution

This project uses the **BUSI** breast ultrasound dataset of Al-Dhabyani, Gomaa,
Khaled and Fahmy (*Data in Brief* 28:104863, 2020). The copy used here is a
third-party redistribution that declares CC BY 4.0; **the original publisher's
licence terms have not been independently verified**, and the redistribution
omits attribution to the original authors. See
[`docs/DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md) before redistributing
anything derived from it.

The blueprint in `docs/Q-DendriTwin_Blueprint.pdf` is the originating project
specification. Where this implementation departs from it — and it does, in
several recorded places — the departure is an ADR with its reasoning.
