# Q-DendriTwin

**Quantum-Secured Federated Dendritic Diagnostic & Bio-Digital Twin Platform**

A research-grade software demonstration that joins four technical domains into
one pipeline: efficient edge AI for ultrasound analysis, federated learning with
a simulated quantum key distribution layer, small-scale quantum-kernel molecular
screening, and an interactive 3D digital twin that presents all of it.

> **Status: Milestone 0 of 8 — foundation.** The backend environment is installed
> and verified. No application code, no models, and no experimental results exist
> yet. Every performance figure mentioned in this repository is a target, not an
> achievement. See [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md).

> **This is not a medical device.** Nothing here is clinically validated, and no
> output is a diagnosis. The quantum key distribution is simulated in software and
> provides no real cryptographic security. Read
> [`docs/SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) before
> interpreting anything in this project.

---

## What it does

An ultrasound image goes in. Four things come out, and the point of the project is
that they come out of one connected system rather than four demos in a trench coat:

1. **A lesion segmentation and a classification**, plus a handful of plain-English
   `IF ... THEN ...` rules that explain the decision. The model is deliberately
   small enough to run on CPU.
2. **A federated training round** across simulated hospital clients, where each
   client's weight update is encrypted with a key derived from a simulated
   decoy-state BB84 exchange, and the round aborts if the estimated secure key
   rate collapses.
3. **A ranked list of candidate compounds**, scored by both a quantum kernel and a
   classical kernel on identical data folds, so the comparison is fair.
4. **An interactive 3D view** of the lesion with clearly labelled derived and
   synthetic overlays, the security telemetry, the compound ranking, and a
   structured report.

## The honest version of the four modules

| Module | What is real | What is simulated or assumed |
|---|---|---|
| **1 — Dendritic Edge AI** | Real public ultrasound data, real segmentation, real measured CPU latency | Nothing clinical. Dataset is single-institution. |
| **2 — Federated + QKD** | Real federated averaging, real AES-256-GCM, real decoy-state mathematics | The photons. There is no quantum channel. No real security is provided. |
| **3 — Molecular screener** | Real public bioactivity data, real RDKit descriptors, real kernels | No quantum advantage. No efficacy. The link from an ultrasound image to a molecular target is a declared lookup, not an inference. |
| **4 — Digital twin** | Real geometry derived from a real segmentation mask | The third dimension and the stiffness field. A 2D slice does not establish 3D anatomy. |

## Architecture

```
                          ┌─────────────────────────────┐
  Ultrasound image  ─────►│  M1  Dendritic Edge AI      │
                          │  segment → radiomics →      │
                          │  classify → Boolean rules   │
                          └──────┬───────────────┬──────┘
                                 │ weights       │ mask
                                 ▼               │
                   ┌──────────────────────────┐  │
                   │  M2  Federated + QKD     │  │
                   │  BB84 sim → decoy stats  │  │
                   │  → key rate → abort?     │  │
                   │  → AES-GCM → FedAvg      │  │
                   └──────────┬───────────────┘  │
                              │ telemetry        │
                              │                  ▼
                   ┌──────────┴──────────────────────────┐
  Label (lookup) ─►│  M4  3D Bio-Digital Twin            │
         │         │  pseudo-volume → mesh → overlays    │
         ▼         │  + telemetry + ranking + report     │
  ┌──────────────┐ └─────────────────────────────────────┘
  │ M3 Molecular │                  ▲
  │ screener     │──────────────────┘ ranking
  └──────────────┘
```

Full detail in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Technology

**Backend** — Python 3.11, FastAPI, Pydantic, Uvicorn, SQLAlchemy, Alembic,
`cryptography`, Pytest, Ruff.

**Science** — PyTorch (CPU), ONNX Runtime, scikit-image, scikit-learn, RDKit,
PennyLane, Flower.

**Frontend** — React, Vite, TypeScript, Tailwind, shadcn/ui, TanStack Query, Zod,
Apache ECharts, Three.js via React Three Fiber.

Environments are deliberately split so the deep-learning and quantum stacks never
share a NumPy pin. See [`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md).

## Hardware reality

This project is developed on a 2013 desktop CPU with **3.69 GB of RAM** and Intel
HD Graphics 4600. That is less than half the memory the original blueprint assumed,
and it shapes nearly every engineering decision here: no local training, strictly
sequential federated clients, a reduced triangle budget for the 3D view, and a
single-process demo configuration. The measurements and their consequences are in
[`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md) and ADR-0001.

## Installation

Requires Python 3.11 and Node.js 20+. Python 3.14 will not work; the scientific
stack has no wheels for it yet.

```powershell
py -3.11 -m venv D:\qdt\envs\qdt-serve
```

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Verify:

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -c "import fastapi, pydantic, sqlalchemy, cryptography, numpy, PIL; print('environment OK')"
```

Full setup, including why environments live on `D:`, is in
[`docs/DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md).

## Running

Not yet runnable. The FastAPI application arrives in Milestone 2.

## Testing

Not yet applicable. The testing strategy is in
[`docs/TESTING.md`](docs/TESTING.md).

## Documentation

| Document | Purpose |
|---|---|
| [`PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) | What is actually built, right now |
| [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System design, module boundaries, API contracts |
| [`DEVELOPMENT_SETUP.md`](docs/DEVELOPMENT_SETUP.md) | Measured hardware, environments, constraints |
| [`DECISIONS.md`](docs/DECISIONS.md) | Architecture decision record |
| [`SCIENTIFIC_LIMITATIONS.md`](docs/SCIENTIFIC_LIMITATIONS.md) | What this project does not prove |
| [`DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md) | Datasets, licences, preprocessing |
| [`EXPERIMENTS.md`](docs/EXPERIMENTS.md) | Pre-registered claims and recorded outcomes |
| [`SECURITY_MODEL.md`](docs/SECURITY_MODEL.md) | Threat model and what the simulation does not cover |
| [`DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Visual identity, tokens, components |
| [`TESTING.md`](docs/TESTING.md) | Test layers and quality gates |
| [`CHANGELOG.md`](docs/CHANGELOG.md) | Milestone history |

## Licence and attribution

Datasets retain their original licences; see `docs/DATA_PROVENANCE.md`. The
blueprint in `docs/Q-DendriTwin_Blueprint.pdf` is the originating project
specification. Where this implementation departs from it, the departure is
recorded as an ADR with its reasoning.
