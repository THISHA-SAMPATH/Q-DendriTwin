# Development Setup

Status: **Milestone 0 — backend environment installed and verified.**
Last verified: 2026-12-22

---

## 1. Measured hardware (this machine)

These values were measured on 2026-12-22, not assumed. They differ substantially
from the hardware described in `docs/Q-DendriTwin_Blueprint.pdf`, and the project
plan has been adjusted accordingly (see §6 and `docs/DECISIONS.md`).

| Property | Blueprint assumption | **Measured reality** |
|---|---|---|
| CPU | Intel Core i5-1235U, 10 cores (2022, Alder Lake) | **Intel Core i5-4440, 4 cores / 4 threads @ 3.10 GHz (2013, Haswell)** |
| RAM | 8 GB | **3.69 GB usable (single 4 GB DDR3-1600 DIMM)** |
| GPU | Intel UHD / Iris Xe | **Intel HD Graphics 4600, 1 GB shared, driver 20.19.15.4835** |
| Free disk | "limited" | **C: 14.8 GB free / D: 139 GB free / E: 150 GB free** |
| Pagefile | n/a | 11 GB on `D:` |

Software found:

| Tool | Version | Location |
|---|---|---|
| Python (default) | 3.14.3 | `C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe` |
| **Python (used by this project)** | **3.11.9** | `C:\Users\Admin\AppData\Local\Python\pythoncore-3.11-64\python.exe` |
| Node.js | 24.14.0 | `C:\Program Files\nodejs\node.exe` |
| npm | 11.9.0 | — |
| Git | 2.53.0.windows.2 | — |
| VS Code | installed | `%LOCALAPPDATA%\Programs\Microsoft VS Code` |
| Chrome | installed | `C:\Program Files\Google\Chrome\Application\chrome.exe` |
| Conda / Miniconda | **not installed** | — |

---

## 2. Why Python 3.11, not 3.14

The default `python` on this machine is 3.14.3. The scientific stack this project
needs (PyTorch, ONNX Runtime, RDKit, PennyLane) does not yet publish Windows
wheels for CPython 3.14. Python **3.11.9** is already installed and is the
best-supported version across the whole stack.

Always invoke it through the `py` launcher:

```powershell
py -3.11 --version
```

---

## 3. Why `venv` and not Miniconda

The blueprint recommends Miniconda. We use `venv` instead:

- Miniconda is not installed, and installing it costs roughly 0.5–3 GB on `C:`,
  which has only 14.8 GB free.
- The one historical reason to need conda was RDKit. RDKit has published pip
  wheels on PyPI since 2022, so conda is no longer required.
- `venv` is part of the standard library and adds no package manager overhead on
  a 3.69 GB machine.

Recorded as ADR-0002 in `docs/DECISIONS.md`.

---

## 4. Directory layout: code on `C:`, data and environments on `D:`

`C:` has 14.8 GB free, which is not enough for several scientific environments
plus datasets plus model checkpoints. `D:` has 139 GB free.

```
C:\Users\Admin\Downloads\Q-DendriTwin\     <- the Git repository (code + docs only)
D:\qdt\
  envs\        <- Python virtual environments
    qdt-serve\   (installed, verified)
    qdt-vision\  (Milestone 3)
    qdt-quantum\ (Milestone 4/5)
  datasets\    <- raw downloaded datasets, never committed
  runs\        <- experiment outputs, never committed
  models\      <- exported .onnx / checkpoints, never committed
```

Nothing under `D:\qdt\` is tracked by Git. `.gitignore` reflects this.

Recorded as ADR-0003 in `docs/DECISIONS.md`.

---

## 5. Environments

### 5.1 `qdt-serve` — API layer (INSTALLED AND VERIFIED)

Location: `D:\qdt\envs\qdt-serve`
Footprint: **188 MB**
Python: 3.11.9

Installed and import-verified on 2026-12-22:

| Package | Version |
|---|---|
| fastapi | 0.168.4 |
| uvicorn | 0.58.0 |
| starlette | 1.11.2 |
| pydantic | 2.14.4 |
| pydantic-settings | 2.16.4 |
| sqlalchemy | 2.1.10 |
| alembic | 1.20.1 |
| cryptography | 51.0.1 |
| numpy | 2.4.6 |
| pillow | 13.0.0 |
| httpx | 0.29.0 |
| pytest | 9.2.0 |
| pytest-asyncio | 1.5.0 |
| ruff | 0.17.8 |
| python-multipart | 0.0.37 |
| onnxruntime | 1.24.1 |

`orjson` was pinned here until an audit found it was never imported, never set
as a response class, and required by nothing -- while carrying four advisories
of its own. It was removed rather than upgraded. A dependency that is not used
is not a dependency worth auditing.

Verification performed:

- All packages import cleanly under Python 3.11.9.
- AES-256-GCM encrypt/decrypt round trip passes (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`).

To activate:

```powershell
D:\qdt\envs\qdt-serve\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, run this once for your user account:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

You can also skip activation entirely and call the interpreter directly, which is
what the project scripts do:

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -m uvicorn app.main:app --reload
```

### 5.2 `qdt-train` — **created** (Milestone 3), 1,245 MB

The plan below called for *two* environments, `qdt-vision` and `qdt-quantum`,
kept apart because the quantum and deep-learning stacks pin NumPy differently
and have historically conflicted. In practice they did not conflict: current
`pennylane`, `rdkit` and `torch` CPU wheels agree on NumPy 2.x, so splitting
them would have cost a second copy of SciPy and scikit-learn for nothing.

They were merged into one environment, `qdt-train`:

```
torch (CPU) · torchvision · onnx · scikit-image · scipy · scikit-learn
rdkit · pennylane · pandas · pytest
```

**CUDA must not be installed.** Torch comes from the CPU index:

```powershell
py -3.11 -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

The split that *was* kept is the one that matters (ADR-0002): `qdt-serve`
(329 MB) has the API stack and no torch; `qdt-train` has torch and no FastAPI.
Both test suites must be run — `pytest` from `backend/` with each interpreter —
because each skips the files the other covers.

### 5.3 Frontend — **created** (Milestone 1)

Node 24.14.0 and npm 11.9.0. `npm install` in `frontend/`, then `npm run dev`.

Milestone 8 added Playwright with Chromium only, which puts a further
**1,016 MB** in `%LOCALAPPDATA%\ms-playwright` — outside the repository and
outside `D:`, so it is the one large install that does land on `C:`. Remove it
with `npx playwright uninstall --all` if that space is needed; `npm test`,
`tsc`, `oxlint` and `vite build` do not depend on it.

---

## 6. Working within 3.69 GB of RAM

This is the dominant constraint on the project and it is tighter than the
blueprint assumed. Rules:

1. **Never run the Vite dev server and a Python training or inference job at the
   same time.** Run one, stop it, then run the other.
2. **Close Chrome tabs before backend work.** Chrome was measured using ~520 MB
   across three processes during setup.
3. **No local model training.** All training goes to Google Colab or Kaggle.
4. **Federated clients run strictly sequentially**, one process at a time. The
   blueprint's "keep total RAM below 5 GB" target is not achievable here, because
   the machine does not have 5 GB.
5. **Quantum simulations stay at 6–8 qubits.** At 8 qubits a statevector is
   ~4 KB, so this is not the binding constraint; circuit count is.
6. For demos, serve the **built** frontend from FastAPI as static files on a
   single port rather than running two servers.

---

## 6b. Datasets

Both datasets live on `D:` so the laptop's `C:` drive stays clear. The error
message you get when one is missing names this section.

### BUSI — breast ultrasound (Module 1), ~260 MB

Already in place at `D:\qdt\datasets\busi_raw` from Milestone 3.

### BACE-1 — molecular bioactivity (Module 3), ~3.9 MB

1,513 compounds with measured IC50 values against beta-secretase 1, from
MoleculeNet. Small enough to fetch in a second.

```powershell
New-Item -ItemType Directory -Force D:\qdt\datasets\bace_raw
```

```powershell
D:\qdt\envs\qdt-train\Scripts\python.exe -c "import urllib.request; urllib.request.urlretrieve('https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/bace.csv', r'D:\qdt\datasets\bace_raw\bace.csv')"
```

Expected result: a file of about 3.9 MB. Check it:

```powershell
(Get-Item D:\qdt\datasets\bace_raw\bace.csv).Length
```

The CSV carries 595 columns, but this project reads only four of them -- the
SMILES string, the compound id, the binary class and the pIC50. The other 591
are precomputed physicochemical descriptors, and using them would hand the model
exactly the properties a screener is supposed to work out from structure.

## 7. Verifying your setup

Run this to confirm the backend environment is healthy:

```powershell
D:\qdt\envs\qdt-serve\Scripts\python.exe -c "import fastapi, pydantic, sqlalchemy, cryptography, numpy, PIL; print('environment OK')"
```

Expected output: `environment OK`

---

## 8. Known setup issues

- Two zero-byte test files, `D:\qdt_write_test.txt` and `E:\qdt_write_test.txt`,
  were created while checking drive writability and could not be removed
  automatically (the sandbox blocks deletion at a drive root). They are harmless
  and can be deleted manually.
- `README.md` at the repository root is currently a stub.

---

## 6. Design skills (added 2026-12-23)

`CLAUDE.md` §6 names Impeccable, Taste and "animation skills" as tools to use
"when available". **They were never available.** `.claude/skills/` was empty for
Milestones 0–8 and there was no user-level skill directory, so every design
decision in this project up to this point was made against the written design
direction alone, with no design skill in the loop. That is recorded here rather
than left implied.

### What was evaluated

Eight sources were proposed. Each was checked before anything was installed.

| Source | Verdict |
|---|---|
| `pbakaus/impeccable` | **Real.** Apache-2.0, version 4.13.20. Installed, partially — see below. |
| `anthropics/skills` → `frontend-design` | **Real.** Anthropic's own. Installed whole. |
| `emiliodominguez/threejs-skills` | **Not found.** No such account or repository surfaced. Not installed. |
| `Flaeren/immersive-3d-web` | **Not found.** Not installed. |
| Blender connector | Not evaluated further: Blender is a ~1 GB install and no asset in this project needs modelling software. |
| Motion | **Already a dependency** (`motion ^15.0.3`). No action. |
| GSAP | Not installed. Nothing here needs timeline animation that Motion cannot do. |
| Taste | **Ambiguous.** At least five unrelated repositories publish a skill by that name. Picking one would be a guess. Not installed. |

Two of eight proposed sources do not exist, which is itself a reason to check
such lists rather than install from them.

### What was installed, and what was deliberately left out

Both skills were cloned to a scratch directory, inspected, and copied in by
hand. No `npx` installer was run and no remote script was executed.

**`.claude/skills/frontend-design/`** — 2 files, 24 KB. Pure markdown. Complete.

**`.claude/skills/impeccable/`** — 52 files, 533 KB. `SKILL.md` and the 41
reference documents **only**.

Three things were left out on purpose:

1. **`scripts/`.** The launcher (`scripts/impeccable`) downloads a platform
   binary over the network and executes it. It is checksum-verified against a
   manifest and appears to be a legitimate design, but downloading and running
   a binary is outside what this project does without the owner's explicit
   decision.
2. **Hooks.** The plugin ships `hooks.json` registering `SessionStart`,
   `PostToolUse` on every `Edit|Write`, and `Stop`. Each runs that binary.
   `.claude/settings.json` was not modified.
3. **The other 120 MB** of the repository — Rust crates, a CLI, a browser
   extension and plugin variants for eight other agents.

### Consequence: roughly half the reference documents assume the binary

21 of the 41 reference files call `scripts/impeccable`. Those commands — `live`,
`generate`, `audit`, `visualize`, `document` and others — will not run as
written. What does work is the design guidance itself: the critique rubric, the
craft floor, and the direction documents for layout, typography, colour and
motion. That is the part with value for this project, and it is inert.

To get the full tool, the owner would install the plugin through the plugin
system it ships with, which is a decision about running a downloaded binary on
every file edit, and it is the owner's to make.
