# Model artefacts for a deployed API

These three files are committed, and the deployed API serves them. Together
they are 496 KB.

| file | bytes | what it is |
|---|---|---|
| `unet_busi_v1.onnx` | 490,561 | the segmenter, served through onnxruntime |
| `unet_busi_v1.json` | 407 | its sidecar: threshold, provenance, limitations |
| `dendritic_rules_v1.npz` | 4,833 | the classifier and rule engine |

The segmenter adapter finds the sidecar by `onnx_path.with_suffix(".json")`
(`app/adapters/segmenter.py:59`), so the two must keep matching stems.

On the development machine the canonical copies live at `D:/qdt/models`
(ADR-0003, which keeps artefacts off `C:` for disk space and says explicitly
that paths are configuration so another machine can relocate them). A deployed
container has no `D:`, so it reads them from `QDT_MODEL_DIR`, which the
Dockerfile sets to `/models`.

## Why these are in the repository

`.gitignore` excludes `*.onnx` and `*.npz` everywhere, so these three are
exempted file by file rather than by a `backend/models/*` wildcard -- a
checkpoint dropped here by a training run stays ignored. The training
checkpoints (`.pt`), the v2 arm and the ablation arms are **not** committed:
they are larger, they are regenerable, and nothing serves them.

The alternative was fetching them at deploy time from a release asset, which
keeps binaries out of the repository. At 496 KB that trade is not worth the
extra moving part, and a clone that cannot run the model it documents is a
worse outcome than half a megabyte of history.

## Attribution

Both artefacts are trained on **BUSI**, redistributed under **CC-BY-4.0**.
That licence permits derivatives and requires attribution, so the citation
travels with the weights:

> Al-Dhabyani W., Gomaa M., Khaled H., Fahmy A. "Dataset of breast ultrasound
> images." *Data in Brief* 28:104863, 2020. doi:10.1016/j.dib.2019.104863

`docs/DATA_PROVENANCE.md` carries the full provenance, including the published
defects in that dataset and the fact that the redistribution's own citation
block omits the original authors.

## Real versus fake

`QDT_ADAPTERS` selects which. Both modes run the whole pipeline end to end.

| | `fake` | `real` |
|---|---|---|
| segmentation | fixture | onnxruntime, ~27 ms |
| classification | fixture | dendritic rules, ~53 ms |
| `synthetic` field | `true` | `false` |
| labelling | every response **SYNTHETIC** | MEASURED / DERIVED as earned |
| readiness checks | 3 | 4 (adds `model_artifacts`) |

`fake` is a legitimate way to deploy the interface for people to click through;
it is not a demonstration of the model. Nothing fabricated is ever presented as
a measurement in either mode.

## Measured on this hardware

Nine BUSI frames through `QDT_ADAPTERS=real`, i5-4440 / 3.69 GB RAM, Python
3.11, onnxruntime 1.24.1 on CPU:

| | |
|---|---|
| end-to-end analyse | 113-230 ms, mean 170 ms |
| process working set | 107 MB, stable across the nine |
| peak working set | 140 MB |
| written per run | ~450 KB (scan, mask, probability map) |

Render's free instance allows 512 MB, so the headroom is about 3.5x. Measured
on Windows, where the working set is not exactly a Linux RSS -- treat it as an
indication with wide margin, not a guarantee. The per-run disk figure matters
more than it looks: the free plan's filesystem is not a persistent disk, and a
long-running demonstration accumulates runs until the next redeploy clears
them.
