# Q-DendriTwin

**Quantum-Secured Federated Dendritic Diagnostic & Bio-Digital Twin Platform**

A research-grade software demonstration spanning four technical domains:
efficient edge AI for ultrasound analysis, federated learning with a simulated
quantum key distribution layer, small-scale quantum-kernel molecular screening,
and an interactive 3D digital twin.

> **Status: Milestones 0–7 complete; Milestone 8 (final audit) in progress.**
> The platform runs, the models are trained, and the experiments have been
> executed and recorded. Figures quoted below are measured outcomes, not
> targets. See [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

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

- **The quantum kernel lost.** Against classical controls on BACE-1 it won
  **6 of 480 paired comparisons** over 32 splits, and was relatively worst where data was
  scarcest — which is exactly where the blueprint expected an advantage. At six
  qubits the feature map is exactly classically simulable, so no advantage was
  available to find.
- **Segmentation missed its target.** Mean held-out Dice is **0.718**; the
  blueprint targeted 0.75.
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
| **1 — Dendritic Edge AI** | Real public ultrasound data, real U-Net segmentation, real dendritic classification over radiomic features, real Boolean rule extraction, measured CPU latency | Nothing clinical. Single institution, single vendor, never externally validated. No "no lesion" output — the classifier **cannot report a scan as normal**. |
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

Current: **644 passing** in the serve environment, **358** in the training
environment, **160** unit on the front end, **21** end-to-end. Strategy and
layers are in [`docs/TESTING.md`](docs/TESTING.md).

## Documentation

| Document | Purpose |
|---|---|
| [`PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) | What is actually built, right now |
| [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System design, module boundaries, API contracts |
| [`DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md) | Measured hardware, environments, constraints |
| [`DECISIONS.md`](docs/DECISIONS.md) | Architecture decision record (44 ADRs) |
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
