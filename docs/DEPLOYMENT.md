# Deployment

The platform deploys as two pieces, because its two halves have genuinely
different needs. This document says what each one requires and, more usefully,
what does not work and why.

---

## The short version

| piece | where | state |
|---|---|---|
| frontend (`/`, `/design`) | Vercel, static | **live** |
| frontend (`/command`) | Vercel, static | needs the API below |
| API | any host that runs one long-lived container | config written, not yet deployed |

---

## Why the API cannot be serverless

This was measured, not assumed. The API is small enough for a serverless
function — `unet_busi_v1.onnx` is **480 KB**, the model directory is 3 MB, and
onnxruntime plus numpy plus the web stack come to about **91 MB** against
Vercel's 250 MB limit. Size is not the problem.

State is. The diagnostic flow spans two requests:

1. `POST /api/diagnostics/analyse` writes the uploaded scan and the predicted
   mask into `{QDT_DATA_ROOT}/runs/{run_id}/`, and records the run in SQLite.
2. `GET /api/twin/{run_id}/mesh` looks that run up, reads **the mask the first
   request wrote**, builds the mesh and caches it beside the mask.

A serverless platform gives each invocation its own `/tmp`, wiped afterwards
and not shared between instances, so the second request can land somewhere the
first request's mask never existed. `QDT_ADAPTERS=fake` does not avoid this —
the fake segmenter writes to `out_dir` the same way.

Verified on a fresh, empty data root with deployment-style environment
variables and nothing from `D:`:

```
/data/qdt.sqlite
/data/runs/785cb3ad-.../scan-47145e80....png   <- written by request 1
/data/runs/785cb3ad-.../mask.png               <- written by request 1
/data/runs/785cb3ad-.../twin-mesh.json         <- written by request 2
```

`/api/ready` reported `ready: true` with the database, the data root and the
adapters all green, having created every one of those paths itself at startup.

So the API wants **one long-lived container with a writable directory**. That
is an ordinary web service, and it is free on several hosts.

---

## The API

`Dockerfile` at the repository root builds it. Two details matter:

* **Build context is the repository root, not `backend/`.** `app/config.py`
  resolves `REPO_ROOT` as `parents[2]` of itself and reads
  `experiments/results` from there — the recorded QKD and conformer results the
  API serves are checked-in evidence (ADR-0003). Building from `backend/` puts
  them out of reach and every recorded-figure endpoint returns 404.
* **Python 3.11 is not a preference.** 3.14 has no wheels for onnxruntime or
  the rest of the stack.

### Environment

| variable | value | why |
|---|---|---|
| `QDT_DATA_ROOT` | `/data` | SQLite, uploads, masks, cached meshes. Must be writable and must survive between requests. |
| `QDT_MODEL_DIR` | `/models` | Where the Dockerfile puts `backend/models/`. |
| `QDT_ADAPTERS` | `fake` or `real` | Deployed as `real`. The three artefacts are committed; see `backend/models/README.md`. |
| `QDT_CORS_ORIGINS` | your Vercel URL | Comma-separated. Wrong value shows as a CORS error in the browser while the API itself looks healthy. |
| `PORT` | injected by the host | The entrypoint honours it, falling back to `QDT_PORT`. |

### Locally

```powershell
docker build -t qdt-api .
```

```powershell
docker run -p 8000:8000 -v qdt-data:/data qdt-api
```

The named volume is what makes the twin reconstruct after a container restart.

### On a host

`render.yaml` is a working blueprint for Render's free tier; Railway and Fly.io
take the same image. Read the note at the foot of that file before relying on
it: **the free plan has no persistent disk**. The container's filesystem lasts
as long as the instance runs — enough for analyse-then-reconstruct, since both
requests hit the same container — but it is wiped on redeploy and restart, and
the service sleeps after about 15 minutes idle, so the first request after a
nap pays a cold start. For a demonstration that is the right trade. A disk is a
paid add-on.

---

## The frontend

`frontend/vercel.json` carries the build config. **Root Directory must be
`frontend`**; the repository root has no `package.json`.

`/` and `/design` make **zero API calls** — verified on the production build,
not the dev server. The overview page's two 3D objects read
`frontend/public/data/*.json`, which are endpoint responses saved verbatim, so
the page is genuinely static.

`/command` calls `/api/ready` and needs the API. `frontend/vercel.json`
therefore rewrites `/api` to the deployed API, so the browser keeps talking to
one origin and CORS stops mattering for ordinary traffic:

```json
{
  "rewrites": [
    { "source": "/api/(.*)", "destination": "https://qdt-api.onrender.com/api/$1" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```

Order matters: the `/api` rule must come first, or the SPA catch-all swallows
it and every API call returns `index.html`.

The host is written out rather than read from an environment variable because
Vercel resolves `vercel.json` before the build, so `$VITE_*` is not available
here. Moving the API means editing this file -- a deliberate trade for having
the deployed topology readable in the repository instead of only in a
dashboard.

### What the deployed API actually reports

Checked against `https://qdt-api.onrender.com` on 2026-12-26, not assumed:

| endpoint | response |
| --- | --- |
| `/api/health` | `status ok`, `version 0.2.0`, `adapters fake` (before the models were committed) |
| `/api/ready` | `ready true`; database, data_root and adapters all ok |
| `/api/meta` | all four modules, each with its provenance note |

`git_sha` reported `unknown` on that first deploy. `.dockerignore` excludes
`.git`, so the running container could not read the commit it was built from,
and the gap was wider than `/api/health`: `app/runs.py` stamps the SHA onto
every run record, so each result the API stored named no code.

It is now read from the environment, which survives the trip into a container,
in this order:

| source | set by | used when |
| --- | --- | --- |
| `QDT_GIT_SHA` | `docker build --build-arg GIT_SHA=$(git rev-parse HEAD)` | any Docker build |
| `RENDER_GIT_COMMIT` | Render, on every deploy | the Render deployment |
| `git rev-parse HEAD` | the repository itself | local development |

A value that is not 7 to 40 hexadecimal characters is refused rather than
echoed back, and `unknown` remains the floor. The string means the commit could
not be established -- never that it does not matter -- so reporting a malformed
one would be worse than admitting the gap, given where the value ends up.

Render needs no build argument: redeploying picks the commit up by itself.

---

## What is deliberately not here

* **No CI deployment.** Pushing to `main` redeploys the frontend through
  Vercel's own GitHub integration. The API is deployed by hand, which is
  honest for a project with one contributor.
* **No secrets.** `.env.example` says the application requires none, and that
  is still true. Nothing in this document needs a key.
## Running the trained models

The deployment serves the real segmenter and classifier. `backend/models/`
holds the three artefacts (496 KB, committed) and the image copies them to
`/models`.

Measured locally over nine BUSI frames before deploying, not assumed:

| | |
|---|---|
| end-to-end analyse | 113-230 ms, mean 170 ms |
| peak process memory | 140 MB, against the free plan's 512 MB |
| memory growth over nine runs | none; working set stable at 107 MB |
| written per run | ~450 KB (scan, mask, probability map) |

In `real` mode `/api/ready` reports a fourth check, `model_artifacts`, which
`fake` mode does not have: it is the difference between an API that is up and
one that can actually answer.

Falling back costs one dashboard change: set `QDT_ADAPTERS=fake` on the
service. The whole pipeline still runs; it stops demonstrating the model and
every response is labelled SYNTHETIC again.

What this does **not** change: the model is still trained on 389 images from
one public dataset at a single centre, and it still failed external validation
on BUS-BRA (mean Dice 0.718 -> 0.578, lesion missed entirely on 11.3%). Serving
the real model makes the demonstration honest about what the model *is*; it
does not make the model better. Every response carries that note.

---

* **No claim that `fake` mode demonstrates the model.** It exercises the
  interface. Every response it produces is labelled SYNTHETIC and badged, and
  that labelling is the point, not a disclaimer bolted on afterwards.
