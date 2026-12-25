# Data Provenance

Every dataset used by this project is recorded here with its source, licence,
retrieval date, checksum and preprocessing. No dataset is used before its entry
exists.

Status: **no datasets downloaded.** `D:\qdt\datasets\` is empty.

---

## Policy

1. Raw downloads live under `D:\qdt\datasets\<dataset>\raw\` and are never
   modified in place.
2. Processed derivatives go to `D:\qdt\datasets\<dataset>\processed\`.
3. Nothing under `D:\qdt\` is committed to Git.
4. Licence terms are **verified from the authoritative source before download**,
   not assumed. Where a dataset requires accepting terms, the project owner
   accepts them in person; no automated tooling does so on their behalf.
5. Before downloading, estimate the size, inspect the structure, and take only
   the subset needed for the current milestone.

---

## 1. BUSI — Breast Ultrasound Images (RETRIEVED, used from Milestone 3)

| Field | Value |
|---|---|
| Full name | Breast Ultrasound Images Dataset |
| Original citation | Al-Dhabyani W., Gomaa M., Khaled H., Fahmy A. "Dataset of breast ultrasound images." *Data in Brief* 28:104863, 2020. doi:10.1016/j.dib.2019.104863 |
| Content as published | 780 images with pixel-level masks: 437 benign, 210 malignant, 133 normal |
| Content as retrieved | **Verified on disk:** 437 / 210 / 133 = 780 images, matching the publication, plus 798 mask files |
| Modality | 2D B-mode ultrasound. **No elastography.** **No 3D volumes.** |
| Copy used | A third-party Hugging Face redistribution ("Pan-Organ Net: BUSI Breast Ultrasound Dataset"), **not** the original publisher's archive |
| Licence as declared by that copy | `cc-by-4.0`, in the redistribution's own README front-matter |
| Licence as verified at source | **NOT VERIFIED.** See the caveat below. |
| Retrieved | Milestone 3; stored outside the repository at `D:/qdt/datasets/busi_raw` (ADR-0003) |
| Size on disk | 266,185,470 bytes across 1,578 PNG files (254 MiB) |
| Manifest SHA-256 | `d8214583073f425497730a7b97dcfaa04579483293efee95cd692255d9ce6201` |

The manifest digest is over every PNG's repository-relative path and bytes, in
sorted path order — a single value that changes if any file is added, removed or
altered. Recompute it with `tools/dataset_digest.py`.

### The licence position, stated exactly

This matters more than a row in a table, so it is spelled out rather than
summarised.

* The copy of BUSI actually used here was obtained as a **redistribution**, and
  that redistribution declares **CC BY 4.0**.
* **The original publisher's licence terms have not been independently
  verified.** A search of the publication record did not surface an explicit
  licence statement for the dataset; the article is in *Data in Brief* and the
  original archive was hosted on Mendeley Data. Confirming the terms means
  reading the publisher's dataset page, and that has not been done.
* The redistribution's own citation block asks users to cite **the
  redistributor** and does not mention Al-Dhabyani et al. at all. CC BY 4.0
  requires attribution to the original authors, so that instruction is not one
  to follow: **this project cites the original publication**, above and in the
  README.

**Consequence.** This is adequate for a local research demonstration and is
*not* adequate for redistribution. Before any derived artefact — a trained
checkpoint, a figure, a paper, a public repository — is published, the original
licence must be read at the publisher and recorded here, and the terms it sets
for derivative works complied with. Recorded as an open item in
`PROJECT_STATUS.md` rather than left implicit.

### Measured against the published description

The retrieved copy matches the publication's class counts exactly. Two
discrepancies in the mask files are real and were handled rather than ignored:

| Class | Images | Mask files | Extra masks |
|---|---|---|---|
| benign | 437 | 454 | 17 |
| malignant | 210 | 211 | 1 |
| normal | 133 | 133 | 0 |

The 18 extra files are the documented multi-mask cases, where one scan carries
several mask files that must be unioned into one. They are unioned in
preprocessing; a pipeline that took only the first mask would silently train
against a partial lesion.

### Known data-quality issues to handle

- **Duplicate and near-duplicate images are present.** A naive random split leaks
  data between train and test and inflates every metric. Deduplication by
  perceptual hash happens *before* splitting, and the duplicate count is reported
  in `docs/EXPERIMENTS.md` (claim 1.1).
- Some cases carry **multiple mask files** that must be unioned into one mask.
- **Patient identifiers are largely unavailable**, so true patient-level splitting
  cannot be guaranteed. Stated as a limitation rather than glossed over.
- **Class imbalance** 437 / 210 / 133 requires stratification and augmentation.
- **Single institution, single vendor.** No external validity.

### Planned preprocessing

To be recorded exactly once implemented: resize target, intensity normalisation,
augmentation set, mask binarisation threshold, split seed. The split file will be
committed at `data/splits/busi_v1.json` so results are reproducible.

---

## 2. Molecular bioactivity data — BACE-1 (MEASURED, as of Milestone 5)

| | |
|---|---|
| **Source** | MoleculeNet BACE, `deepchemdata.s3-us-west-1.amazonaws.com/datasets/bace.csv` |
| **Target** | β-secretase 1 (BACE1), human |
| **Endpoint** | IC50, reported as pIC50 |
| **Activity cutoff** | pIC50 ≥ 7.0, as encoded in the dataset's own `Class` column |
| **Grey zone** | Not excluded. No buffer band is applied, so compounds just either side of the cutoff are kept and the resulting label noise is reported rather than hidden. |
| **Size** | 1,513 compounds; 691 active (45.7%), 822 inactive |
| **Local path** | `D:\qdt\datasets\bace_raw\bace.csv`, 3.9 MB |
| **Provenance label** | `MEASURED` — real assay values. Scores derived from them are `DERIVED`. |
| **Licence** | MIT, via DeepChem/MoleculeNet |

**Columns used: four of 595.** Only the SMILES string, compound id, binary class
and pIC50 are read. The other 591 are precomputed physicochemical descriptors;
using them would hand the model the properties a structure-based screener is
supposed to derive, and inflate every arm's score.

**Known label noise, reported not corrected.** The published `Class` column
agrees with the pIC50 ≥ 7 threshold it encodes for 1,496 of 1,513 rows
(**98.9%**). Seventeen compounds are labelled active with pIC50 below 7, the
lowest at 2.70; none is labelled inactive with pIC50 at or above 7. The
published column is used as given, so results stay comparable with the BACE
literature, and `audit_labels` reports the discrepancy on every load.
`Compound.label_from_pic50` exposes the threshold-derived label for sensitivity
checks.

**The target is unrelated to breast pathology, by necessity.** BACE-1 is an
Alzheimer's target, not an oncology one. The blueprint asks for natural
phytochemicals screened against a biomarker inferred from ultrasound; no public
labelled bioactivity set of Kampo compounds against a single target exists at
benchmark scale, and a B-mode image carries no molecular information from which
a target could be inferred (ADR-0023). The project does not invent a molecular
target: `/api/screening/ranking` **refuses** a request for any target other than
BACE-1 rather than answering it with BACE-1 numbers.

---

## 3. Synthetic and simulated data generated by this project

| Artefact | Provenance label | How it is generated |
|---|---|---|
| BB84 photon statistics | `SIMULATED` | Software simulation of weak coherent pulses, channel attenuation, dark counts, efficiency mismatch |
| Tissue stiffness fields | `SYNTHETIC` | Literature per-class values assigned to segmented regions. Not measured. BUSI has no elastography channel. |
| Pseudo-volume lesion mesh | `ILLUSTRATIVE` | Extrusion or revolution of a 2D mask. Not volumetric anatomy. |
| Non-IID client partitions | `SYNTHETIC` | Dirichlet class-skew partition of BUSI with a recorded alpha and seed |
| Fake-adapter outputs | `SYNTHETIC` | Fixtures used for tests and for running the UI without models. Always badged in the UI. |

Every one of these is labelled in API responses, database records and the
interface. See ADR-0004.

---

## Milestone 3 — datasets actually in use

| Source | What it is | Provenance | Where |
|---|---|---|---|
| BUSI | 780 breast ultrasound images with radiologist masks | **MEASURED** | `D:\qdt\datasets\busi_raw\`, 260 MB, outside the repo |
| Synthetic phantoms | Parametric lesion generator, `modules/dendritic/synthetic.py`. 900 images at 128×128, label a two-term DNF over four overlapping binary traits. | **SYNTHETIC** | Generated on demand from a seed; nothing stored |
| `dendritic_rules_v1.npz` | Dendritic checkpoint, 3.9 KB | Weights **DERIVED**; training data **SYNTHETIC** | `D:\qdt\models\` |
| `unet_busi_v1.pt` / `.onnx` | Segmentation checkpoint and its export | Weights **DERIVED**; training data **MEASURED** | `D:\qdt\models\` |
| `m3_busi_splits.json` | The split manifest: group id, hash and split for all 780 cases | **DERIVED** | `experiments/results/`, in the repo |

### Where BUSI came from, and why that mirror

The dataset is from Al-Dhabyani W, Gomaa M, Khaled H, Fahmy A, "Dataset of
breast ultrasound images", *Data in Brief* **28** (2020) 104863,
doi:10.1016/j.dib.2019.104863. It is 780 images in three classes, with
radiologist-drawn masks.

The original host at `scholar.cu.edu.eg` now redirects to a bot-detection
challenge, which was not bypassed. Of the mirrors checked:

| Mirror | Contents | Used? |
|---|---|---|
| Zenodo record 21128640 | **629 images** — a pruned subset produced for a dataset-pruning paper | **No.** Not the published dataset |
| Academic Torrents | 205.87 MB, appears complete | No — needs a torrent client |
| Kaggle | Appears complete | No — needs account credentials |
| `theshoaibme/panorgan-busi-breast-ultrasound` (Hugging Face), CC-BY-4.0 | **780 images**, 437/210/133, original filenames, 798 masks | **Yes** |

The mirror was verified against the paper before download — 780 images,
437 benign / 210 malignant / 133 normal — and `load_busi` re-asserts that
composition on every load, with an error naming the pruned-mirror problem.
`test_busi_has_the_published_composition` enforces it in the suite. A silently
substituted 629-image mirror would otherwise halve the malignant count without
any visible failure.

The mirror ships its own `splits/` CSVs. **They are not used.** Splitting had to
happen after deduplication, and a split published without a stated
deduplication procedure cannot be assumed leak-free.

### BUSI contains duplicates, and they were measured

Near-duplicates were grouped with a 64-bit DCT perceptual hash at a Hamming
threshold of 6 (`modules/dendritic/data.py`). Measured on all 780 images:

| Quantity | Value |
|---|---|
| Images | 780 |
| Distinct groups after merging | **606** |
| Redundant images | **174** (22.3%) |
| Exact-hash pairs | 38 |
| Near-duplicate pairs | 171 |
| Largest duplicate group | 4 images |
| Groups whose members disagree on class | **8** |
| Test images a naive random split would leak | **47 of 156 (30.1%)** |

The last row is the one that matters. A naive 60/20/20 split puts a copy of
nearly a third of the test set into training, and any score measured that way is
substantially memorisation. All splits here are therefore assigned **by group**,
stratified by class, and `verify_no_group_leaks` raises if a group ever straddles
a boundary.

The 8 cross-class groups are a different problem: the same image appears under
two labels (6 benign/malignant, 2 benign/normal). That is a defect in the
reference standard, not in the split, and it places a ceiling on achievable
accuracy that no model can pass.

### Annotation leakage: why the oracle-mask figures are not reportable

Six of the eighteen radiomic features (the `shape` group) are computed **from
the lesion mask alone**. When that mask is the radiologist's contour, those
features encode an expert's judgement of the lesion, made with the diagnosis
known. Measured effect on BUSI malignancy classification:

| Condition | Logistic regression accuracy |
|---|---|
| All 18 features, radiologist masks | **0.961** |
| 12 features, shape group removed, radiologist masks | **0.837** |

Removing six mask-derived features costs 12.4 accuracy points. `extent` alone —
the ratio of lesion area to its bounding box, a pure mask property — reaches
0.940 AUC. **No figure computed from radiologist masks may be presented as the
platform's performance**, because the deployed pipeline has only predicted
masks. See `docs/EXPERIMENTS.md` for the three-condition ablation.

### The checkpoints record their own provenance

`save_checkpoint` refuses to write a file without a `trained_on` value, and
`load_checkpoint` refuses a file whose feature names do not match the current
extractor. The shipped checkpoint carries `trained_on: "synthetic-phantoms"`,
which the adapter exposes as `model_version: "dnm-v1-synthetic-phantoms"` so
every response names the data behind it.

### Why the synthetic data is not a stand-in for BUSI

The generator encodes BI-RADS-flavoured distinctions — margin, orientation,
echo pattern, posterior features — taken from descriptive literature. A model
trained on it has learned those encoded assumptions, not tissue. Its speckle is
uncorrelated multiplicative Rayleigh noise; real B-mode speckle is correlated
and depth-dependent.

The feature scaling ranges in `FEATURE_SPECS` were calibrated from the 1st and
99th percentiles of 120 phantoms at seed 7 — a seed used for nothing else, so no
label information leaks. They are **calibrated to the generator**, and measuring
them against BUSI showed how badly: `margin_definition` has 64.8% of real
training values outside the phantom range, `posterior_ratio` 56.8%,
`margin_gradient` 57.3%. A feature clipped that often carries far less
information than its name suggests. BUSI experiments therefore recalibrate from
the **training split only**, and the measured ranges are recorded in
`experiments/results/m3_busi_ablation.json`.

### Deduplication, by dataset

Synthetic phantoms are independent by construction, so there are no
near-duplicates to leak across a split. BUSI is deduplicated as described above
before any split is drawn.
