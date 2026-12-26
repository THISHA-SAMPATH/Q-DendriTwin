# Model artefacts for a deployed API

This directory is empty on purpose, and the Docker image builds either way.

## What goes here

Three files, about 3 MB in total, produced by the Milestone 3 experiments:

| file | what it is |
|---|---|
| `unet_busi_v1.onnx` | the segmenter, 480 KB, served through onnxruntime |
| `unet_busi_v1.json` | its sidecar: threshold, provenance, limitations |
| `dendritic_rules_v1.npz` | the classifier and rule engine, 4.8 KB |

On the development machine they live at `D:/qdt/models` (ADR-0003, which keeps
artefacts off `C:` for disk space and says explicitly that paths are
configuration so another machine can relocate them). A deployed container has no
`D:`, so it reads them from `QDT_MODEL_DIR`, which the Dockerfile sets to
`/models`.

## Without them

The API runs with `QDT_ADAPTERS=fake`, which is the Dockerfile's default. The
whole pipeline works — upload, segment, classify, reconstruct the twin — and
every response is labelled **SYNTHETIC** and badged as such in the interface.
Nothing fabricated is ever presented as a measurement. That is a legitimate way
to deploy the interface for people to click through; it is not a demonstration
of the model.

## With them

Copy them in and switch the adapter:

```powershell
Copy-Item D:\qdt\models\unet_busi_v1.onnx, D:\qdt\models\unet_busi_v1.json, D:\qdt\models\dendritic_rules_v1.npz backend\models\
```

Then set `QDT_ADAPTERS=real` on the host.

**They are git-ignored by default.** `.gitignore` excludes `*.onnx` and `*.npz`
everywhere, so committing them to this directory needs an explicit negation:

```gitignore
!backend/models/*.onnx
!backend/models/*.npz
```

That is a decision about what belongs in the repository, not a technical
necessity — the alternative is fetching them at deploy time from a GitHub
release asset, which keeps the repository free of binaries. Either is defensible
at 3 MB; neither should happen silently.
