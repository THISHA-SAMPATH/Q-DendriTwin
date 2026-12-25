# Changelog

All notable changes to this project are recorded here, newest first.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

This project has not been released. Versions are milestone markers.

---

## [Unreleased] — The instrument moves to paper; the imagery does not

The command centre now sits on the same warm paper as the overview page, so
clicking between them no longer feels like two products. The dark workspace is
one click away and unchanged.

### Added

- **The well** (`--qdt-well`), the dark plate imagery is set into — dark under
  *both* themes. Everything a reader reads is paper; everything a reader looks
  at keeps the viewing condition it had: the scan, the predicted mask, the 3D
  geometry, the molecules and the curvature key.

- `.qdt-panel-title`, the overview page's display serif, for panel names.

- Contrast coverage for the well: `--qdt-well-ink` must clear AA on it, and the
  well must be dark, asserted in both themes.

### Changed

- **Paper is the default theme.** The toggle now reads "Switch to the paper
  theme" / "Switch to the dark workspace theme".

- **The twin's ramp no longer follows the page theme.** It is pinned to
  `WELL_THEME`, and `CurvatureLegend` reads the same constant, so a pale key
  can never appear beside a dark-ramp object — the exact failure ADR-0069 was
  written about. ADR-0069's measurements were taken against this surface, so
  they are preserved rather than invalidated.

- **Tracked capitals are gone.** `.qdt-label` was 11px tracked capitals in 64
  places and is now the body face, sentence case, untracked. Every source
  string was already sentence case, so this was one rule rather than 64 edits.
  This reverses DESIGN.md's standing exception for panel labels.

- The accessibility suite's second axe scan switched from the light theme to
  the dark one, because paper is now the default and the scan that matters is
  of whichever theme is *not* on screen.

### Fixed

- **Five tokens that failed AA on warm paper.** `accent-hover`, `warning`,
  `serious`, `critical` and `ink-3` all cleared 4.5:1 on white and landed
  between 3.66 and 3.89 against this theme's worst surface. Each was walked
  down in lightness at its own hue. Tuning a palette for white and then warming
  the paper underneath it is how a theme fails quietly.

- **A latent bug in the contrast suite.** It split the stylesheet into its two
  themes by searching for the literal `--qdt-plane:        #f6f8f8`. Retheming
  moved the marker to -1 and both themes would have silently collapsed into the
  dark one, with every assertion passing against the wrong palette. Its own
  guard caught it. It now splits on the selector.

### Verified

axe WCAG 2.1 AA across the whole command centre in **both** themes: zero
violations. The series palette was re-validated against the new chart surface —
no check fails, same relief profile as on white. 291 unit, 110 end-to-end, 700
backend.

### Not claimed

No clinical reading was validated on either surface. The claim is that the
imagery keeps the viewing condition it had, not that either chrome is better
for reading a scan.

---

## [Unreleased] — An overview page, and a test that stops it drifting

The root route is now a page that explains the project; the Command Centre
moved to `/command` and is otherwise untouched. The instrument keeps its dark
Clinical Instrument direction, because dark is still the correct viewing
condition for medical imagery.

### Added

- **The overview page** at `/`. Warm paper, editorial serif, three screenshots
  of the running application on real BUSI data. Its hero sentence ends
  "Fifteen of them fail", and the summary reads "24 pass, 15 fail" rather than
  leading with the passes.

- **An animated dendritic neuron** as the hero figure, drawn as the model
  computes: each branch takes the product of its own four synapses, so it
  conducts only when all four are lit. Captioned as a diagram of the
  architecture, not as measured data. It is the only animated thing on the
  page.

- **A test that fails the build if the page drifts from the register.**
  `test_documentation.py` parses the page's claim table and compares every
  verdict and the tally against `EXPERIMENTS.md`. Verified by flipping a FAIL
  to a PASS and confirming both assertions fire. 7 new tests.

- `frontend/scripts/capture-shots.mjs`, which regenerates the three
  screenshots from the running application, so they can be refreshed rather
  than slowly becoming fiction.

- 6 end-to-end tests covering the route, the failure summary, that every
  picture actually loads with alt text, the fold at 1280 × 800, horizontal
  overflow at four widths, and the reduced-motion state.

### Changed

- **The Command Centre is loaded lazily**, cutting the entry bundle from
  **557.66 kB to 328.34 kB** (168 → 104 kB gzipped). A reader was downloading
  three.js and ECharts to read a page of text about them.

### Fixed

- **A contrast failure, and the comment that was hiding it.** `--ink-3` was
  annotated "4.6:1" and measured **3.37:1** against the darker paper surface,
  failing AA at the size captions are set. It is now #50666B at 4.88:1 worst
  case. The pipeline's sequence markers, set in `--sage` at **1.80:1**, now use
  it too — they carry the order, so they are information rather than
  decoration. Every ratio in that stylesheet is now computed and quoted
  worst-case.

### Decided

- **The footer carries no count of tests or decision records** (ADR-0075).
  Those drift within a working day, and the page that argues for honest
  reporting is the worst place to keep a stale figure. It says what is durable
  instead: that the build fails if the register moves and the page does not.

- **No terracotta.** The page's anchor is #0F4C5C, the platform's own brand
  teal, and its drawing colour is #A7B7BA — the measured brightest lit pixel of
  the twin's surface under ACES tone mapping (ADR-0069). The palette is the
  product's own measurements rather than the reflex pairing for a cream page.

---

## [Unreleased] — The twin's regions name themselves, and the lighting can be checked

Part 3B, the last unbuilt item of the 3D directive. With it the directive has
no item left and the 3D report's known-gaps list is fully closed.

### Added

- **In-scene region labels.** Anchored to each region, carrying which region
  it is and its area in pixels — the whole of what the record holds about a
  region that can be put beside the shape. Clicking one selects that region.
  Off by default, because a label draws on top of the geometry whatever its
  depth.

- **A lighting control with two presets.** `Key light` is ADR-0069's measured
  arrangement. `Flat` removes directional light entirely, so relief that
  survives is curvature and relief that vanishes was shading — a way to check
  the picture, like the mask toggle in diagnostics.

- `regionCentroid`, with tests. The vertex mean rather than the bounding-box
  centre: for a crescent-shaped region the box centre lands in the concavity,
  outside the solid, and a label floating beside the shape it names reads as
  pointing at something else.

- 10 unit tests and 6 end-to-end tests, two of which exist to assert that the
  lighting preset list stays at two.

### Decided

- **No raking or grazing preset** (ADR-0074). A low-angle key makes relief look
  deeper than it is, and the depth here is the extrusion's invention
  (ADR-0029). A control whose purpose is to exaggerate the dimension that was
  invented is the one control this viewer should not have.

- **A label never states millimetres.** BUSI ships pixels, so an area in mm²
  would need a pixel spacing nobody recorded. Asserted end to end.

### Changed

- **Labels are ordinary DOM, not `<Html>` from `@react-three/drei`.** That
  component mounts a second React root per label and, under React 19 here,
  unmounts it mid-render: the container appears in the DOM with nothing in it
  and the console carries "Attempted to synchronously unmount a root while
  React was already rendering". Each centroid is projected through the camera
  per rendered frame and written as a `transform` instead — no second root, no
  new dependency, and nothing through React state.

  Two things improved as a result. **The labels are keyboard-reachable**, so
  every region can now be selected without a pointer — OrbitControls is
  pointer-only, a limitation `TwinViewer` has carried in a comment since it was
  written. And the projector calls `invalidate()` on mount, because the canvas
  renders on demand and turning labels on does not by itself produce a frame.

### Measured

Labels on, camera moving, Intel HD 4600, DPR 1: **16.70 ms median, p95 16.8,
0 of 78 frames over 33.4 ms, 59.9 FPS**, and still **864 triangles, 2 draw
calls** — the labels are DOM and cost no geometry. Claims 4.1 and 4.2 both hold
with labels on.

The flat-lighting claim is an implementation fact, not a measurement: the
preset sets key and fill to zero, which a test asserts. The canvas runs without
`preserveDrawingBuffer` and reads back black, and that was not turned on just
to produce a number.

---

## [Unreleased] — Two candidates side by side, on what actually compares

The last unbuilt item of the 3D directive (Part 4). Side-by-side comparison of
two molecular structures, built around the boundary between what this record
can compare and what it cannot.

### Added

- `ComparisonView` — two viewports, each with its own atom inspector, a
  descriptor table carrying both values and the difference, and the ranking
  facts for each compound.

- **The ordering verdict**, which is the actual content. One sentence saying
  whether the model's ranking of the pair agrees with the measured activity
  labels. In the served quantum ranking `BACE_979` sits at rank 7 and is a
  measured *inactive* while `BACE_664` at rank 8 is a measured *active* — a
  miss a reader can check, now stated in words. Only that arrangement counts:
  ranking one active above another is unjudged, not wrong, and a pair with an
  unlabelled compound cannot be scored at all.

- `comparison.ts` with 13 unit tests, and 5 end-to-end tests covering the
  flow, both viewports, and the sentences that stop the view being misread.

### Decided

- **Nothing superposes the two molecules** (ADR-0073). Each conformer was
  embedded and relaxed independently from its own SMILES, so the two
  coordinate sets share no frame of reference. Aligning them would need a
  common reference this record does not have, and inventing one would produce
  the most persuasive and least honest picture in the project. The note under
  the viewports says so.

- **The difference column carries no provenance badge**, because the API did
  not send it — it is computed in the browser as right minus left. Every other
  number in the panel is a `Quantity` with its provenance (ADR-0004). A
  difference across mismatched units is refused rather than subtracted.

- **A pair lives inside one ranking.** Switching backend clears it, and both
  halves are resolved by lookup against the top-25 on screen rather than
  stored, so a pair can never outlive the ranking it was made in.

### Fixed

- Both molecular viewers registered with the dev-only GL registry under the
  key `molecule`, so the second overwrote the first and whichever unmounted
  first unregistered the survivor. The viewer takes a `probeId` now. Nothing
  shipped depended on it — the registry is dropped from production builds —
  but any measurement of two viewports would have been wrong.

### Measured

Both viewports live on the Intel HD 4600, DPR 1, pane composited: **16.70 ms
median, p95 16.9, 0 of 76 frames over 33.4 ms, 59.9 FPS** while orbiting one.
7,248 and 5,796 triangles, 4 and 5 draw calls. Each viewport is inside
ADR-0070's per-viewport budget, and the pair draws the same 113,220 pixels the
single viewport did in E17, at the same frame time.

---

## [Unreleased] — Every claim evaluated, and the architecture's own premise measured

The four claims that had never been tested are closed. Two pass, two fail, none
by moving a threshold, and the register now reads **24 PASS · 15 FAIL · 0 not
reconciled · 0 NOT TESTED, of 39**.

### Added

- `experiments/e19_compartment_ablation.py` — removes each dendritic
  compartment at matched parameter count (289 parameters in every arm), on real
  BUSI condition-C features over eight seeds. Every ablated backward pass is
  checked against finite differences before training and the check ships in the
  result file.

  **Result:** the synaptic gate carries the model (**0.4454** AUC without it);
  the membrane sum is not distinguishable from zero; and the **dendritic branch
  product is worse than its absence** — **0.6859** AUC with it against
  **0.8197** without, paired, interval excluding zero. Claim 1.7 **FAILS**: one
  compartment of three contributes. ADR-0071 keeps the product for the rule
  extraction it buys and records the 0.13 AUC it costs.

- `experiments/e20_ma2005_reproduction.py` — the key-rate simulation run at the
  GYS parameters and operating point of Ma et al. (2005). **140.62 km** against
  the paper's stated **140.55 km**, a relative error of 0.05%. Claim 2.1
  **PASSES**. The previously recorded 175–190 km is explained: it was this
  project's own, more optimistic, default receiver (188.46 km).

- `experiments/e18_request_latency.py` — end-to-end `POST /analyse` latency over
  60 requests. **117.9 ms** median round trip, 154.3 ms p95; the two models are
  **57.8 ms** of it, or **49%**. Claim 5.1 now rests on a distribution rather
  than one observation of 111 ms.

- **E17** — the 3D frame budget measured on the real adapter. Claim 4.2
  **PASSES**: 16.70 ms median, 0 of 97 frames over 33.4 ms, both viewports, at
  1920×1080.

- `docs/RELATED_WORK.md` — where this project sits in the literature of each
  module, including the Toyama lineage of the dendritic neuron model it
  implements, and an honest statement of what it adds (in medical imaging,
  nothing; in research infrastructure, possibly something; in dendritic
  computation, one negative result).

- A skip link past the 25 interactive rows of the ranked-candidates table, and
  an end-to-end test for it.

- A triangle-budget test for the molecular viewport, which had a budget written
  in a comment and no test.

### Changed

- **The molecular viewport draws 7,248 triangles instead of 15,488.** A source
  comment claimed it stayed inside the twin's 8,000 budget; `renderer.info` said
  otherwise. Spheres 16×12 → 12×8, bond cylinders capped → open-ended, which
  removes caps drawn inside the atoms where nothing can see them (ADR-0070).

- **Claim 2.6 restated in AUC** at the unchanged 90% bar. It named Dice for a
  task that produces no masks. **FAILS** at 86.0% of centralised skill above
  chance (ADR-0072).

- The twin panel renders the uploaded frame when the segmenter localises
  nothing. It carried that frame in state and never showed it, having just told
  the reader that an empty mask is not evidence of a normal scan.

- `reprodiff` builds, installs and runs as a wheel for the first time; its
  `Homepage` and `Issues` URLs are filled in.

### Fixed

- **A provenance error in the frame-rate figures.** Playwright renders WebGL on
  SwiftShader, so the "16.7 ms" in `performance.spec.ts` was a software figure
  and could not settle a claim about a GPU. Labelled, with E17 measuring the
  real adapter.

- **Three stale hardware caveats.** E16, ADR-0066 and ADR-0069 said the
  measurements were not made on the Intel HD 4600 this project targets. The
  machine *is* an Intel HD 4600. The CPU and memory mismatch is real and stands;
  the GPU half was wrong.

---

## [Unreleased] — R3: the deep-model arm, which closed the last opening

The one claim the literature did not already contain, tested and settled against
this project's interest.

### Added

- `experiments/r3_deep_leakage.py` — a 285k-parameter CNN that demonstrably
  memorised (mean train ROC-AUC **0.9994**), over 30 paired seeds, 37.7 min CPU.

  **Result: +0.0218 AUC** [+0.0053, +0.0372], *d_z* 0.48, Wilcoxon p = 0.0155,
  naive higher in 20 of 30 seeds. That is almost exactly the middle of the
  published **0.019–0.026** range.

### Changed — the last candidate contribution is withdrawn

- R2 had suggested the published single-figure leakage estimate might be the
  wrong shape, because inflation varied from 0.000 to 0.072 across model
  classes. R3 tested the architecture class the published figure is actually
  quoted about, and **confirmed it**. The audits are correct, not understated.
- The CNN (+0.022) also lands *below* 5-NN (+0.030) despite far more capacity,
  so the axis is not capacity but how directly a model can match a test image to
  a stored one. R2's framing is corrected accordingly.
- `RESEARCH_ROADMAP.md` now states plainly that **no unclaimed finding remains**.
  Every empirical result in the project either reproduces or confirms published
  work. Three experiments were run specifically to try to overturn that
  conclusion and none did.

### Not done

- A pre-registration of R3's predictions was drafted and **abandoned**. A
  2-seed timing probe had already been run to size the job, so a dated document
  claiming the predictions were registered beforehand would have been
  backdating them — a disclosure line in the body does not fix that. The
  predictions were stated in conversation before the run instead, and all three
  held. Recording this is cheaper than the alternative, which is a register
  nobody can trust.

---

## [Unreleased] — R2: the literature check, and two demotions

The related-work check this project never did. It cost both of the findings R1
had called publishable.

### Changed — two findings demoted from contribution to replication

- **BUSI duplicates are already published**, by four independent sources, three
  of which report the **same count of 8 cross-class conflicting groups** this
  project measured independently. One quantifies leakage inflation at
  0.019–0.026 macro-AUC. The agreement is evidence the method here is sound; it
  is not a discovery (ADR-0037).
- **Quantum kernels losing to tuned classical baselines is established** across
  9, 58 and dozens of datasets, and the concentration mechanism has a theory
  paper (Thanasilp et al., arXiv 2208.11060). The 0.351 → 0.092 → 0.022
  collapse measured here is a textbook instance of it, to be cited rather than
  announced.

### Added

- `experiments/r2_leakage.py` — what duplicate leakage is actually worth, paired
  over 50 seeds. **It refuted the claim it was written to confirm.** A naive
  split leaks 39.5 of 128 test images, yet costs an 18-feature logistic
  regression nothing (−0.002 AUC, CI [−0.013, +0.009]). Inflation appears only
  in models that can memorise, and scales with that capacity: MLP +0.008,
  5-NN on pixels +0.030, **1-NN on pixels +0.072** [+0.061, +0.084].

  This ordering is the one claim in the project the literature does not already
  contain: the published audits report a single inflation figure per dataset,
  while it varies from 0.000 to 0.072 *within* BUSI by model capacity.

- 32-seed rerun of the kernel comparison (22.5 min), which fixes the power
  ceiling R1 found. Holm-corrected Wilcoxon p goes from **0.117 (not
  significant)** to **7.0e-09**. The honest win count is **6 of 480**, not the
  0 of 120 the 8-seed run reported — that clean sweep was partly small-sample
  luck.

- `--source` on `r1_paired_statistics.py`; ADR-0037.

### Fixed

- Two reporting bugs in `r1_paired_statistics.py`, which hardcoded "120 paired
  splits" and "n=8" in its own output and so mislabelled the 32-seed run.

---

## [Unreleased] — R1: research extension

The platform was finished at Milestone 8. This is the first work aimed at the
separate question of whether any of it is a research contribution.
`docs/RESEARCH_ROADMAP.md` is the assessment; this entry is what changed.

No new dependency was installed.

### Fixed

- **The pre-registration register was never filled in.** `EXPERIMENTS.md`
  opened with *"no experiments have been run; every row below is a target"* for
  five milestones while fifteen experiments were run and written up three
  hundred lines below it. All 27 registered claims kept `—` in their Result and
  Verdict columns, and the Module 3 register still declared the module *blocked
  pending a chosen prediction task* long after BACE-1 had been chosen, run and
  reported.

  Pre-registration without outcome reporting is not weaker rigour — it is the
  specific practice that makes selective reporting invisible, because a reader
  cannot distinguish an untested claim from a failed one. The register tables
  are left unedited; outcomes are reported against them in a new **Outcome
  reconciliation** section, and five tests now assert that every claim carries a
  verdict and that the stated tally matches the rows (ADR-0036).

  Honest tally: **16 PASS · 4 FAIL · 5 not reconciled · 2 NOT TESTED** of 27.
  The four failures are the blueprint's central premises.

- **The first tally line was counted by hand and was wrong** — it claimed 22
  claims, 8 PASS and 8 unreconciled against the true 27, 16 and 5. Caught by
  checking the rows programmatically, which is now a test.

### Added

- `experiments/r1_paired_statistics.py` — defensible statistics for the kernel
  comparison, recomputed from the 160 cached per-split AUCs with no new
  simulation: BCa bootstrap intervals, Cohen's *d_z*, exact Wilcoxon signed-rank
  and Holm-Bonferroni across all 15 comparisons.

  **It found that the original reporting was under-powered.** At n = 8 the exact
  Wilcoxon test cannot report a two-sided p below 2/2⁸ = 0.0078, so after Holm
  correction every comparison sits at 0.117 — not significant, and no effect
  size can change that. The conclusion survives on effect size and consistency
  (0 of 120 wins, |d_z| 1.74–4.51, every BCa interval excluding zero), but not
  on the p-values originally quoted.

- `experiments/m5_kernels.py --seeds N` — the seed count is now a parameter, so
  the power ceiling above can actually be lifted. A count other than the
  published 8 writes to its own file and leaves the published artefact alone,
  extending the existing guard rather than bypassing it.

- `docs/RESEARCH_ROADMAP.md` — four candidate contributions ranked by strength
  and cost. The strongest is already measured and needs no compute: **BUSI
  contains 174 redundant images of 780, with 8 duplicate groups spanning
  different classes and 47 images a naive split would leak.**

- ADR-0036.

---

## [Unreleased] — Milestone 8: final quality and research audit

An audit of what the project says about itself against what it does. It found
the same defect Milestone 7 found in `/api/meta`, one layer out and larger: the
README described a project that had not been built.

One dependency was installed, at the user's decision: **Playwright** (Chromium only, 1,016 MB of browser binaries).

### Fixed

- **The README described Milestone 0.** It announced "no application code, no
  models, and no experimental results exist yet" over seven built milestones,
  three trained artefacts and a full set of recorded experiments; said the
  platform was "not yet runnable" and testing "not yet applicable"; listed
  **Flower** and **shadcn/ui**, neither of which is installed; and drew an
  architecture diagram of the four-module pipeline that ADR-0032 had established
  does not exist. Rewritten: it now leads with the project's actual findings,
  which are mostly negative, and draws one real link out of four.
- **Four documents were frozen at the milestone that wrote them** —
  `ARCHITECTURE.md` ("designed, not yet implemented"), `TESTING.md` ("no test
  suite exists yet"), `DESIGN_SYSTEM.md` ("tokens not yet implemented"), and
  `PROJECT_STATUS.md` ("Not yet a Git repository", "two of four panels are
  wired").
- **A promise lapsed in silence.** `TESTING.md` and `FRONTEND_ARCHITECTURE.md`
  both said Playwright "arrives in Milestone 7". Milestone 7 came and went.
  Nothing failed, because nothing read the sentence. The gap is now recorded as
  open, with what stands in its place and what the install costs.
- **The dataset provenance record was empty.** BUSI is the only real data in the
  project and every measured figure comes from it; its entry still read
  "PLANNED, Milestone 3" with no licence, no retrieval date and no hash
  (ADR-0034).
- **The session report disagreed with the twin beside it — again.** The
  end-to-end suite failed on its first run: 864 triangles rendered while the
  report still read *Analysed* rather than *Analysed and reconstructed*. This is
  the Milestone 7 defect returning, because that fix — invalidating the report
  when the twin finished — only narrowed the race rather than removing it. When
  the report's own request is still in flight at that moment, its stale response
  lands afterwards and wins. The reconstruction is now part of the report's
  query key (ADR-0035), so there is no ordering left to get wrong. Four
  consecutive clean runs since.
- The two ECharts canvases were not `aria-hidden` while the twin's WebGL surface
  was. All three carry a `figcaption` and a table view, so the canvas itself
  contributes nothing but an empty graphic node; the treatment is now
  consistent.

### Added

- **Playwright, and the end-to-end layer promised for Milestone 7** —
  `frontend/e2e/`, 9 tests driving the real browser against the real API with
  the trained models. Two scans: one the segmenter localises, and
  one it does not, because the second is where an interface is tempted to round
  an absence down to a reassurance. A third test guards ADR-0032 — no compound,
  rank or SMILES string may appear in a scan's report.

  The eavesdropper journey covers four attacks and asserts on *which rule
  fires*, not on the abort: photon-number splitting must be reported as having
  fooled the blueprint's QBER rule, a beam-splitter tap must fire no rule at
  all, and an honest channel must establish a key. A suite that only checked
  "an attack aborts the session" would pass while the interface repeated the
  blueprint's false claim about QBER. `npm run test:e2e`.
- `backend/tests/test_documentation.py` (13) — documentation claims are now
  **tested** (ADR-0033): no document may claim the project is unbuilt, promise a
  milestone that has passed, present uninstalled dependencies as the stack, or
  cite an ADR that does not exist. The current milestone is read from the board
  rather than hard-coded, so the test file is not itself a thing to update.
- `tools/dataset_digest.py` — a manifest digest over path and bytes in sorted
  order, reproducing the value recorded in `DATA_PROVENANCE.md`.
- ADR-0033, ADR-0034 and ADR-0035.

### Verified, not assumed

- **The licence position was checked rather than asserted.** The BUSI copy in
  use is a third-party redistribution declaring CC BY 4.0, whose citation block
  asks users to cite *the redistributor* and never mentions Al-Dhabyani et al.
  The original publisher's terms were searched for and **not found**, so they
  are recorded as unverified. Adequate for local research; not adequate for
  redistribution.
- The README's claim that federated updates are encrypted under a QKD-derived
  key was checked against `modules/federated/orchestrator.py` and is **true**.
- All 32 ADR references in code and docs resolve, and the numbering is
  contiguous.
- No hardcoded secrets; `.env` is gitignored with an `.env.example` exception;
  CORS is origin-restricted with credentials off.

---

## [Unreleased] — Milestone 7: the modules as one platform

The four modules each worked and each was honest about its own results. What
was missing was everything between them: a database none of them wrote to, a
self-description that had drifted, and an interface whose layout asserted a
pipeline that does not exist.

No new dependency was installed, and no schema change was needed.

### Added

- `backend/app/records.py` — the pipeline writes itself down. `scans`,
  `analyses` and `rules` were designed in Milestone 2, documented, unit-tested,
  and **never written to by the application**; every endpoint created a `runs`
  row and put its real output on disk, so the database recorded that something
  had happened and nothing about what (ADR-0031).
- `GET /api/session/{run_id}` — the session report, assembled entirely from
  those rows. It runs no model, loads no checkpoint and opens no image; a test
  monkeypatches `build_twin` to raise and asserts the report still returns 200.
- **Module links as data** (ADR-0032). The blueprint draws a four-arrow chain
  and exactly one arrow exists. Each is served with its real status and the
  reason, and drawn in the UI beneath the four panels whose arrangement implies
  the chain. The severed ones are drawn too — rendering only the real link would
  be accurate and useless, since a reader who has seen the blueprint would
  assume the rest were merely undrawn.
- `frontend/src/features/report/` — the panel, `PipelineDiagram`, schemas and
  query, with fixtures captured from the real API.
- `backend/tests/test_integration.py` (28) and
  `frontend/src/features/report/schemas.test.ts` (10).

### Changed

- Scans are deduplicated by SHA-256. `scans.sha256` has been unique since
  Milestone 2 and the model's docstring has always promised this; nothing
  implemented it. It matters beyond disk use — the same BUSI frame uploaded
  twice under different names must not read as two independent cases. Analyses
  are deliberately *not* deduplicated.
- `store_image` returns a `StoredImage` carrying the digest, media type and
  dimensions the decoder established, rather than a bare path.
- `RunContext`'s `no_mask` state now carries its run id. The session report
  exists for a run whose segmenter found nothing, and that is the case where its
  wording matters most.
- `analyses.mesh_path` is set when a twin is built, so a reconstruction is
  linked to the scan it came from.

### Fixed

- **`/api/meta` described the bio-digital twin as planned, with a synthetic
  stiffness overlay, for the whole of Milestone 6** — while the module was
  serving reconstructions and explicitly refusing to serve stiffness
  (ADR-0029). The cause was an empty adapter slot: `MesherProtocol` was declared
  before Module 4 existed, returning a `.glb` path and a bounding box that the
  real implementation could not use, so the router called `app.mesh` directly
  and `REAL_AVAILABLE["mesher"]` stayed `False`. A test in `test_config.py`
  asserted the same falsehood.
- The dead mesher adapter is removed and `NON_ADAPTER_MODULES` records each
  implemented module that deliberately has no adapter, with the reason
  (ADR-0030). An unknown probe now raises instead of reading as "planned", which
  is how the drift went unnoticed.
- The session report claimed no reconstruction had been requested, directly
  beneath the reconstruction. It sat on its own `staleTime: Infinity` cache
  entry fetched while the twin was still building; the twin query now
  invalidates it. Found on screen, not in a test.
- **QKD sessions did not replay identically across restarts**, though the route
  docstring promised they would. The seed mixed in `hash(str(attack))`, and
  Python salts string hashing per process, so re-opening a recorded run after
  the API restarted showed fresh noise. `zlib.crc32` now supplies the salt and
  the derived seeds are pinned by a test. This was also the cause of the
  intermittent failure carried since Milestone 4: at 200 km the GLLP rate sits
  just below zero, so a different draw occasionally produced a positive rate and
  no abort — roughly one run in five. Eight consecutive full runs are now
  clean.

### Not done, deliberately

- **The blueprint's pipeline is not delivered**, and the platform says so rather
  than implying it. Three of its four arrows describe relationships that do not
  exist, one of them between a β-secretase studied in Alzheimer's disease and a
  breast ultrasound. The session report carries no compound at all.
- Alembic is still not introduced. No schema change was needed; the first real
  migration remains its trigger.

---

## [Unreleased] — Module 4, the 3D bio-digital twin

The Twin panel rendered an empty state and Module 4 had no code at all. This
builds the reconstruction, the endpoints and the viewport, keyed on a
diagnostics run so Module 1 feeds Module 4 rather than the two being separate
demonstrations.

No new dependency was installed. `three`, `@react-three/fiber` and
`@react-three/drei` were already present from Milestone 1; the backend meshing
is pure NumPy and Pillow, because the serve environment has neither scipy nor
scikit-image (ADR-0002).

### Added

- `backend/app/mesh/` — mask to renderable solid, in four parts:
  `labels.py` (4-connected components by scanline union-find), `outline.py`
  (Moore-neighbour boundary tracing with Jacob's stopping criterion, then
  Ramer-Douglas-Peucker simplification), `solid.py` (ear clipping, extrusion,
  flat normals, per-vertex boundary curvature) and `build.py` (the budget loop).
- `backend/app/routers/twin.py` — `GET /twin/{run_id}` and
  `GET /twin/{run_id}/mesh`, the second cached beside the mask it was built
  from.
- `backend/app/schemas/twin.py` — `TwinData` and its parts.
- `frontend/src/features/twin/` — the panel: `TwinViewer` (lazily loaded),
  `CurvatureLegend`, `TwinStats`, plus `geometry.ts`, `ramp.ts`, `schemas.ts`
  and `queries.ts`.
- `frontend/src/design/useTheme.ts` — the active theme as a value that
  re-renders. CSS follows `data-theme` on its own; a WebGL scene has already
  baked its colours into vertex buffers by the time the attribute flips.
- `backend/tests/test_mesh.py` (42) and `backend/tests/test_twin_routes.py`
  (29); `schemas.test.ts`, `ramp.test.ts` and `geometry.test.ts` on the front
  end (43).

### Changed

- `RunContext` gained `scan`, a three-state value (`none` / `no_mask` /
  `ready`) rather than a run id. This is the seam between Module 1 and Module 4.
  Two states were not enough: the twin told a user who had just analysed a frame
  to go and analyse a frame, which is what it looks like when the segmenter
  finds nothing — as it does on `malignant (10)` of BUSI.
- `is_run_id` moved from `routers/diagnostics.py` into `app/runs.py`. Both
  routers join a run id onto a filesystem path and both must reject one that is
  not a run id.
- The curvature of a slab's flat faces is the region's mean rather than the
  per-vertex boundary figure, so the ear clipper's fan is no longer drawn across
  the top face as though it were structure (ADR-0029).

### Fixed

- **`test_registry_covers_all_response_models` had been covering nothing.** It
  scans `app.routes` for `APIRoute`; FastAPI 0.168 keeps an included router as a
  single `_IncludedRouter` holding its routes on `original_router`, so the scan
  found zero routes and the assertion passed vacuously — for four routers, while
  being the test that exists to stop the provenance contract from silently
  losing coverage. It now follows both shapes and fails if it discovers fewer
  payloads than are registered.
- **Three.js was downloaded on first paint.** `vite.config.ts` still carried a
  `manualChunks` group for `three`, directly above the comment explaining why
  that same pattern had been removed for ECharts: a manual chunk is emitted as a
  `modulepreload` link, so the library loaded before anyone had analysed a scan.
  `manualChunks` is gone; `dist/index.html` now carries no `modulepreload` at
  all and the 946 kB Three.js chunk loads with the viewer.
- The light report theme showed a black rectangle where the viewport is. An
  opaque WebGL context clears to black whatever the stylesheet says; the context
  is now transparent and the colour ramp turns with the surface — dim to bright
  on dark, pale to deep on light.
- Camera framing ignored the viewport's aspect ratio, leaving the lesion a
  sixth of the height of a 1000×220 panel with black either side. It now fits
  the enclosing sphere against both fields of view, which also means a rotated
  lesion no longer overflows.
- `trace` returned its start pixel twice, giving a ring with a zero-length edge
  that the ear clipper cannot cut and the shoelace formula counts as a vertex.

### Not done, deliberately

- **No stiffness or biomechanical overlay.** The blueprint asks for one; B-mode
  ultrasound carries no elastography, so there is nothing to compute it from and
  producing a plausible-looking one would be fabricated data. The response says
  so in a field a test asserts on. See ADR-0029.
- The viewport cannot be rotated from the keyboard: OrbitControls is a pointer
  interaction. The figcaption and the figures beneath carry the same content, so
  the geometry is never the only way to read a result.

---

## [Unreleased] — Module 1 served over HTTP (diagnostics wiring)

Module 1 had models, experiments and adapters but **no HTTP endpoints at all**;
the Diagnostics panel rendered an empty state. This connects it end to end.

No new dependency was installed.

### Added

- `backend/app/uploads.py` — upload handling that trusts nothing the client
  sends: the filename is discarded (files are stored as `scan-<uuid4>.<ext>`),
  the declared content type is ignored in favour of a server-side format probe,
  and both the byte count and the decoded pixel count are capped.
- `backend/app/performance.py` — loads the measured Milestone 3 cohort figures
  from `m3_segmentation.json` and `m3_busi_checkpoint.json`, raising
  `adapter_unavailable` when they are missing rather than substituting a figure.
- `backend/app/routers/diagnostics.py` — `POST /diagnostics/analyse`
  (multipart) and `GET /diagnostics/mask/{run_id}`.
- `backend/app/schemas/diagnostics.py` — `AnalysisData` and its parts, with
  `outcome` a closed set of `classified` / `no_lesion_localised`.
- `frontend/src/features/diagnostics/` — the panel: `ScanPicker`, `ScanView`
  (mask overlay, toggleable), `Verdict` (model output shown against the 0.5
  decision boundary, with a warning when the call is marginal), `RuleList`
  (each rule marked fired or not), `CohortPanel`.
- `frontend/src/types/quantity.ts` — the shared `quantitySchema`, previously
  duplicated across three features, plus `asPercent` and `requireValue`.
- `apiPostFile` in `src/lib/api.ts`, for multipart uploads.
- 29 backend route tests and 32 frontend tests, including four captured
  fixtures covering every branch the endpoint can take.

### Changed

- **`Quantity.value` is now `float | None`** (ADR-0026). Per-rule support and
  fidelity were being reported as `0.0` and `NaN` when neither had been
  measured; both now report **not measured** with the reason. A quantity with
  no value must carry a note saying why, enforced on both sides.
- **`readError` now reads the API's actual error envelope.** It expected
  `error` to be an object and `detail` to be FastAPI's `{loc, msg}`; the API
  sends `error` as a string and `detail` as `{code, message, field}`. Every
  API failure in the app had been degrading to a bare status line — a user who
  picked the wrong file saw "415 Unsupported Media Type" instead of "the upload
  is not an image this project can read."
- `GET /diagnostics/mask/{run_id}` serves a canonical per-run filename instead
  of guessing the adapter's (ADR-0027). The real segmenter writes
  `<stem>_mask.png` and the fake writes `mask.png`, so the endpoint had worked
  only under fakes.
- `FakeSegmenter` now writes the mask file it returns, so fake mode renders an
  overlay instead of advertising a URL that 404s.
- `RuleEngineProtocol` gained `features_for()` and `holds()`; `_rule_holds`
  became public `rule_holds`.

### Fixed

- The scan frame sized itself to the column rather than the image, so a
  portrait ultrasound frame sat in a wide black letterbox.
- The verdict and the "this model cannot report a normal scan" notice were
  below the fold of a panel that scrolls inside a fixed grid row.

## [Unreleased] — Milestone 4: quantum-secured federated learning

No new dependency was installed. `cryptography` 51.0.1 was already present, and
Flower was rejected (ADR-0019).

### Added

- `modules/qkd/channel.py` — weak-coherent-pulse channel model after Ma, Qi,
  Zhao & Lo (2005): transmittance, per-photon-number yields and error rates,
  gain, QBER, Poisson photon statistics.
- `modules/qkd/keyrate.py` — binary entropy, two-decoy estimation of the
  single-photon yield lower bound and error upper bound, the GLLP key rate, and
  grid-search intensity optimisation.
- `modules/qkd/eve.py` — four eavesdropper models (none, intercept-resend,
  photon-number-splitting, beam-splitter), each declaring which signal detects
  it, verified numerically rather than asserted.
- `modules/qkd/bb84.py` — session sampling with finite counts, sifting, and the
  abort decision under both criteria reported separately.
- `modules/qkd/crypto.py` — HKDF-SHA256 → AES-256-GCM envelopes, with the round
  number and client id bound as associated data so an envelope cannot be
  replayed into another round. No primitive is implemented here.
- `modules/federated/partition.py` — Dirichlet non-IID and IID partitioning with
  measured skew reporting.
- `modules/federated/fedavg.py` — weighted parameter averaging and greedy
  branch alignment.
- `modules/federated/adapters.py` — federated wrappers over the existing
  logistic and dendritic models.
- `modules/federated/orchestrator.py` — QKD-gated federated rounds; a client
  whose session aborts is rejected for that round, never accepted unencrypted.
- `app/adapters/qkd.py` — `SimulatedQKD` and `FedAvgStrategy`.
- `app/routers/security.py` — three endpoints: `POST /api/security/qkd/session`
  runs one session and reports **both** abort criteria separately plus a
  `missed_by_qber_rule` flag; `GET /api/security/qkd/key-rate-curve` returns the
  analytic rate-versus-distance curve with the measured cutoff; and
  `GET /api/security/federated/round` serves a recorded federated round.
- `app/schemas/security.py` — response models in which every number is a
  `Quantity`. QKD figures are SIMULATED, federated accuracy is DERIVED, and
  echoed channel configuration is labelled with a note saying plainly that it is
  an input rather than a measurement.
- `app/runs.py` — records a `Run` row and returns the `RunMeta` envelope, so the
  traceability `RunMeta` claims is actually backed by a stored row.
- `app/dependencies.py` — `get_adapters`, reading the set built once in the
  lifespan.
- `tests/test_security_routes.py` — 39 route tests.

## Milestone 5 — hybrid quantum molecular screener

### The result

The blueprint asks to benchmark a quantum kernel SVM against a classical
RBF-SVM "on small-data splits". Measured over 8 scaffold-grouped splits of
BACE-1, the quantum kernel **lost all 120 paired comparisons**, and the deficit
is largest at the smallest training sets (-0.114 at n=50, narrowing to -0.056 at
full data) -- the opposite of the premise. The mechanism is kernel
concentration: at 6 qubits the Gram matrix has collapsed to near-identity
(off-diagonal mean 0.022 against an identity's 0.004), while an RBF kernel on
the *same* six features sits at 0.347.

### Frontend — the pharmacology panel is wired

The panel reports a negative result, and is built to report it plainly: the
chart shows all four arms together, the controls are never behind a toggle, and
the headline sentence is computed from the same response as the table beneath
it, so the two cannot drift apart.

- `features/pharmacology/{schemas,queries,verdict}.ts` — Zod schemas written
  against captured responses, not against a reading of the Python.
- `features/pharmacology/{BenchmarkChart,BenchmarkTable,RankingTable,BackendControl}.tsx`
- `features/pharmacology/__fixtures__/` — three real API responses.
- `components/ui/{Problem,SectionHeading}.tsx` — lifted out of `SecurityPanel`
  so both panels share one failure renderer.
- 25 new frontend tests (43 total).

Three defects found by building it, each caught before it shipped:

1. **A false claim in the headline.** The panel said the quantum kernel's worst
   shortfall was at the smallest training set. Against the *best* control it is
   actually at 100 compounds, not 50. A test asserting the original wording
   failed on the real data. The panel now reports the gap at both ends of the
   ladder — 0.159 at 50 narrowing to 0.094 at 1201 — which is what the
   measurement supports and still contradicts the small-data premise.
2. **The accessible name did not match the visible one.** `title` on a table
   cell becomes that cell's accessible name, so a screen reader announced
   ninety characters of SMILES where the screen read `BACE_45` (WCAG 2.5.3).
   Fixed with an explicit label; the tooltip still serves mouse users.
3. **A hit count with no yardstick.** "22/25 are known actives" reads as
   near-perfect until you learn the candidate set is half active. The summary
   now states what random selection would have returned (about 12), derived
   from the enrichment the API sends rather than assumed.

The chart's log x axis was also pinned to the data: ECharts had rounded it out
to 10–10000 and squeezed the 50–1201 range into the middle.

### New modules

- `modules/molecular/data.py` -- BACE loading, and a label audit that reports
  rather than silently corrects: the published `Class` column agrees with the
  pIC50 threshold it encodes for 98.9% of rows.
- `modules/molecular/featurize.py` -- Morgan fingerprints and PCA, with the
  retained variance (35.6%) carried on the fitted object so no result can quote
  a compressed score without it.
- `modules/molecular/splits.py` -- Bemis-Murcko scaffold splitting, plus a
  grouped random variant so results carry a spread across partitions.
- `modules/molecular/kernels.py` -- the ZZFeatureMap fidelity kernel, the
  classical controls, and a concentration diagnostic.
- `modules/molecular/screen.py` -- ranking, and enrichment at K, which returns
  `None` rather than a number when the candidates carry no known labels.
- `app/adapters/screener.py`, `app/schemas/screening.py`,
  `app/routers/screening.py` -- two endpoints: `/api/screening/ranking` and
  `/api/screening/benchmark`.
- `experiments/m5_kernels.py`, `experiments/m5_screen.py`.
- 69 new tests across four files.

### Decisions worth reading

- **ADR-0023** -- BACE-1 rather than Kampo phytochemicals. No public labelled
  bioactivity set of Kampo compounds against one target exists at benchmark
  scale, and a B-mode ultrasound image carries no molecular information to infer
  a target from. The natural-product story is not implemented and not claimed.
- **ADR-0024** -- four arms, not the blueprint's two. Both of the blueprint's
  arms are handicapped by the same lossy compression, so a comparison between
  them can look respectable while a trivial classical baseline does better.
- **ADR-0025** -- the fidelity kernel is computed as a matrix product
  (O(n) circuits, not O(n^2)), verified against the pairwise construction to
  9e-17. That the shortcut exists is the clearest statement of the method's
  limits.

### A failure mode found by hitting it

`m5_kernels.py` wrote to a fixed path. Trimming `SEEDS` to one to check a code
change -- a sensible thing to do -- silently replaced the published 8-seed
result with a 1-seed file, and the only reason it was caught was a glance at the
file size. The script now compares its configuration against the module default
and writes a partial run to `m5_kernels_partial.json` instead, leaving the
published artefact alone. The API reads that artefact, so the failure was one
step from serving a single-split number as if it were the benchmark.

### Corrections to earlier documentation

- `SCIENTIFIC_LIMITATIONS.md` predicted PCA to 6 dimensions would retain "well
  under 15%" of fingerprint variance. Measured: **35.6%**. The estimate was
  pessimistic; the conclusion it supported still holds, and the measured figure
  replaces it.
- The same section promised kernel-spectrum diagnostics "as diagnostics" without
  any having been produced. They now exist and are measured on real compounds.
- `SCIENTIFIC_LIMITATIONS.md` said the prediction task was "not yet chosen". It
  is chosen, justified in ADR-0023, and the frontend's placeholder text saying
  otherwise is now stale.

### Frontend — the security panel is wired

- `src/lib/api.ts` — the HTTP boundary. Validates every response against a
  schema and converts snake_case to camelCase in one typed place, so a contract
  break is reported once, at the boundary, naming the field — rather than as a
  confidence interval that quietly stops rendering.
- `src/features/security/` — `schemas.ts` (Zod, mirroring the API),
  `queries.ts`, `SessionControl.tsx`, `DetectorComparison.tsx`,
  `KeyRateChart.tsx`, `CurveTable.tsx`, `FederatedRound.tsx`, and a rewritten
  `SecurityPanel.tsx`.
- **Both abort criteria are shown on every session.** A panel rendering only
  QBER would display a photon-number-splitting attack as a healthy link, so the
  two detectors sit side by side with which one fired, and when they disagree
  the disagreement is the headline rather than a footnote.
- `src/app/RunProvider.tsx` and `runContext.ts` — the top rail was rendered with
  no props, so it permanently read "API not connected" and showed no run id.
  Accurate while nothing talked to the API; a visible contradiction once
  something did. The panel now publishes its run, and `useReady.ts` polls
  `/api/ready` for the status pill.
- `schemas.test.ts` and `DetectorComparison.test.tsx` — 18 tests. The fixtures
  are **real captured API responses**, not hand-written objects: a hand-written
  fixture only proves the schema matches my idea of the response, which is the
  thing most likely to be wrong.
- `npm test` / `npm run test:watch` added; no Vitest setup file, so the tests
  use Testing Library queries with plain Vitest assertions.

### Frontend fixes found by actually opening the page

- **`Panel` never constrained itself to its grid cell.** Without `h-full` a
  section takes its content's height, grid stretch does not override that, and a
  panel with more content than its row track paints straight over the panel
  below. Latent until a panel held real data; the security panel rendered 825 px
  of content into a 340 px cell and covered molecular screening.
- **ECharts was downloading on first paint.** `KeyRateChart` is lazily imported,
  but a `manualChunks` entry for echarts is emitted as a `modulepreload` link in
  `index.html`, so the 544 kB bundle was fetched anyway. Dropping the manual
  chunk and letting the dynamic import do the splitting keeps it off the initial
  load entirely.
- A vertical mark line's label is rotated by ECharts to follow the line, so
  "cutoff" rendered sideways and clipped; pinned upright.
- The rail showed a full 36-character run UUID, crowding out commit, model and
  seed. Shortened to eight characters with the full id on hover.
- A decorative `aria-hidden` spacer reading "Run" was visible below `sm` — shown
  to exactly the people it was not for. Removed at that breakpoint.
- Clicking "Run session" announced nothing to a screen reader. A polite live
  region now states the verdict and names the QBER disagreement explicitly.
- `experiments/m4_keyrate.py`, `m4_eve_detection.py`, `m4_federated.py` and
  their results.
- 196 tests across `test_qkd_channel.py`, `test_qkd_keyrate.py`,
  `test_qkd_eve.py`, `test_qkd_session.py`, `test_qkd_adapter.py` and
  `test_federated.py`.

### Changed

- `AggregationResult` gained a **required** `source` field (ADR-0020), so a
  recorded run can never be served as a live computation.
- `REAL_AVAILABLE` now marks `qkd` and `strategy` implemented, and the registry
  wires the real adapters.
- `app/routers/meta.py` gained `ARTEFACT_FREE_MODULES`, so a module that
  legitimately loads nothing from disk is distinguishable from one that forgot
  its checkpoint. The contract test now asserts a module appears in exactly one
  of the two maps.
- `tests/conftest.py` skips test files whose environment lacks their
  dependencies and reports what it skipped, so a plain `pytest` now works in
  both environments instead of failing collection twelve times in the training
  environment. The first version used a hand-written file → dependency table,
  which went stale within the hour; it now probes by importing each module and
  catching `ModuleNotFoundError` (and a module-level `importorskip`).
- The API pulse-count cap rose from 5×10⁷ to 10⁹. Sampling is O(1) in the pulse
  count — measured at 0.2 ms either way — and the old cap made the 175–190 km
  cutoff region unreachable: every request there aborted for want of decoy
  detections rather than on the physics.
- `modules/federated/orchestrator.py` validates payload length before
  reshaping, so a truncated update reports as truncated.

### Corrected

- **`modules/federated/fedavg.py` overstated the branch-permutation problem.**
  It claimed naive averaging would mix unrelated conjunctions. Measurement shows
  branch similarity is identical as-given and best-matched (+0.9321), because
  FedAvg re-synchronises clients each round, so `align_branches` is a no-op in
  this configuration. The docstring now says so and names the conditions under
  which the hazard would return.
- **The first federated run compared unequal training budgets** — 900 effective
  epochs for FedAvg against 60 for centralised — which made FedAvg appear to beat
  centralised training. Budgets are now matched and the apparent advantage
  disappeared.
- **Seed spread was being reported as if it were precision.** For a convex model
  σ across seeds is ~0, which implies a precision the 128-case test set does not
  support. Bootstrap intervals over the test set are now reported alongside, and
  separately labelled.

### Superseded

- ADR-0005 (Flower first) → ADR-0019. Flower pins `cryptography<51.0.0`,
  `fastapi<0.139.0`, `protobuf<7.0.0` and `starlette<1.4.0`; installing it would
  downgrade the cryptography library this milestone depends on.

---

## [Unreleased] — Milestone 3 completion: real data

PyTorch and the BUSI dataset were approved on 2026-12-22. Everything that was
blocked is now done, and the real-data results revise several part-1 findings.

### Added

- `modules/dendritic/data.py` — BUSI loading, 64-bit DCT perceptual hashing,
  near-duplicate grouping, and grouped stratified splits with a leak verifier
  that raises.
- `modules/dendritic/segmentation.py` — a 121k-parameter U-Net plus Dice, IoU,
  HD95 and false-positive-area metrics.
- `app/adapters/segmenter.py` — serves the ONNX export, so the API environment
  needs onnxruntime (15 MB) instead of torch (900 MB).
- `experiments/m3_busi_dedup.py`, `m3_segment.py`, `m3_onnx_export.py`,
  `m3_busi_ablation.py`, `m3_busi_checkpoint.py`; `m3_busi_features.py` reduced
  to the calibration report it uniquely provides.
- A `model_artifacts` readiness check: `/ready` now returns 503 when a module
  claimed implemented has no checkpoint on disk.
- `ruff.toml` at the repo root — `experiments/` previously had no ruff config
  at all, so its lint was passing for the wrong reason.
- 61 new tests (222 passing, 10 skipped without the optional dependencies).

### Changed

- **The served dendritic checkpoint is retrained on BUSI with predicted masks**
  (`trained_on: busi-predicted-masks`), replacing the phantom-trained one. A
  phantom-trained classifier behind a BUSI-trained segmenter was incoherent.
- **Checkpoints now carry their feature calibration.** A rule threshold
  describes a *scaled* feature, so a checkpoint loaded without its ranges
  mis-reads every input — `margin_definition` alone has 64.8% of real values
  outside the phantom range.
- **Rule extraction defaults to uncapped** (was 4 literals per branch). See the
  fix below for why.
- `REAL_AVAILABLE["segmenter"]` is now True.
- The two registry contract tests now check that each module claimed real is
  actually wired to a non-stub adapter, rather than comparing against a
  hard-coded list.
- conftest's FastAPI imports are deferred, so the scientific modules can be
  tested in the training environment too.

### Fixed

- **An empty mask produced a confident benign classification.** The segmenter
  returns an empty mask on 4 of 129 held-out lesions; the classifier turned that
  all-zero feature vector into `not_suspicious` at 0.744 confidence on a
  malignant scan. Both components were individually correct and no unit test
  caught it — the bug was in the seam. The classifier now refuses.
- **Multi-region masks were silently ignored.** `glob` was used on stems like
  `benign (100)`, whose parentheses it reads as pattern syntax, so all 17
  multi-region cases loaded only their first mask.
- The `/api/meta` note for Module 1 still said the segmenter needed PyTorch.

### Measured, and revising part 1

- **BUSI is 22.3% redundant** (174 of 780 images). A naive 60/20/20 split leaks
  **47 of 156 test images (30.1%)**. 8 duplicate groups carry inconsistent
  labels.
- **Annotation leakage is worth 16.3 accuracy points.** Logistic regression
  scores 0.961 from radiologist masks and 0.798 from predicted masks. Six of
  eighteen features are computed from the mask alone.
- **Segmentation: Dice 0.718 [0.665, 0.764]**, IoU 0.619, HD95 median 9.58 px
  at 128×128. Only 16 of 26 normal scans come back clean.
- **ONNX parity: 0 of 524,288 mask pixels disagree**; 3.48× faster. The
  blueprint's "70% memory reduction" is not supported — the file is 5.3%
  smaller; the real saving is 65% in the serving environment.
- **"Explainable Boolean rules" does not hold on real data.** Fidelity is 0.442
  at four literals per branch — worse than a constant answer — and 0.938 only
  uncapped, where the dominant rule is a 14-literal conjunction. Claim withdrawn
  (ADR-0018).
- **Part 1's "the dendritic model is the weakest of four" does not replicate**
  in the deployable condition: 0.792 against 0.798, 0.816 and 0.791, a spread
  smaller than its own ±0.029 seed variance.

---

## [Unreleased] — Milestone 3: Dendritic Edge AI (partial)

### Added

- `modules/dendritic/dnm.py` — the dendritic neuron model in NumPy. Four
  compartments, computed entirely in log space; analytic gradients verified
  against finite differences at rel 1e-5 for every parameter.
- `modules/dendritic/rules.py` — synapse classification into five states,
  branch pruning, and Boolean rule extraction with measured fidelity.
- `modules/dendritic/features.py` — 18 radiomic features from NumPy and Pillow
  only, each scaled by a fixed documented range so rule thresholds stay readable.
- `modules/dendritic/synthetic.py` — phantom generator whose label is a two-term
  DNF over four overlapping binary traits.
- `modules/dendritic/baselines.py` — logistic regression, a parameter-matched
  MLP, and a depth-3 decision tree (the interpretability competitor).
- `modules/dendritic/metrics.py` — AUC by rank-sum, balanced accuracy, and
  percentile bootstrap intervals.
- `modules/dendritic/checkpoint.py` — checkpoints that **must** record what they
  were trained on.
- `app/adapters/dendritic.py` — real classifier and rule-engine adapters.
- `experiments/m3_underflow.py`, `m3_dendritic.py`, `m3_train_checkpoint.py`.
- 86 new tests (158 total).

### Changed

- **`REAL_AVAILABLE` now reports `classifier` and `rules` as implemented.** The
  segmenter stays False.
- **`QDT_ADAPTERS=real` no longer refuses to start.** It wires real adapters
  where they exist and an `Unavailable` stub elsewhere; the stub satisfies the
  protocol but raises on any call, naming the module and its milestone. Nothing
  returns a fixture while presenting itself as real (ADR-0011 unchanged).
- The default soma operates on `log V` (ADR-0013). The linear form is kept and
  tested.
- `fit` reports loss from the **logits** form of cross-entropy, which needs no
  clipping and stays exact at saturation.

### Fixed

- **GLCM contrast was identically zero on every input.** The offset slicing
  computed mismatched shapes and silently skipped all four offsets, so one of
  18 features carried no information at all.
- **`compression` could exceed 1.0.** Synapses in a dead branch were counted
  twice — once as constants, once as part of the branch.
- **Rule extraction with no evaluation data returned an empty rule set.** Every
  non-tautology branch was dropped by a support filter that cannot be applied
  without data, which made the real adapter return nothing.
- **The shipped checkpoint was trained with a seed selected from a stale sweep**
  at a different `k_soma`. Under the final configuration that seed scored 0.431
  AUC — below chance. Seed selection now happens on the validation set.

### Measured

- The blueprint's linear soma **stops learning at fan-in 20**, with its largest
  weight gradient falling to exactly the L1 term. The log soma trains at fan-in
  500, where the branch product underflows to 0.0 in float64. ADR-0007 confirmed.
- **The dendritic model is the weakest of four models on the project's own
  benchmark** — beaten by 19-parameter logistic regression, beaten by a
  parameter-matched MLP, matched by a depth-3 tree, on a task constructed in its
  favour. Reported rather than tuned around (ADR-0014).
- Rule fidelity 0.977 +/- 0.019 at 8 branches. Forward pass 0.085 ms; feature
  extraction 31.6 ms.

### Not done — needs approval

- Segmentation network, Dice/IoU/HD95, ONNX export: needs PyTorch (~1.5 GB).
- BUSI evaluation, perceptual-hash deduplication, recalibrated feature ranges:
  needs the BUSI dataset (~200 MB).

---

## [Unreleased] — Milestone 2: Backend foundation

### Added

- FastAPI application factory with a lifespan that initialises the database,
  creates the run directory and wires the adapter set. CORS restricted to the
  Vite dev origin; docs at `/api/docs`.
- `Provenance` and `Quantity` in `app/schemas/common.py`: the backend half of
  ADR-0004. `Quantity` cannot be constructed without a provenance label, and
  confidence-interval bounds must be paired and ordered.
- **The provenance contract test.** `tests/test_provenance_contract.py` walks
  every registered response model and fails on a bare numeric field. A second
  test fails if a route's response model is missing from `RESPONSE_MODELS`, so
  the contract cannot silently stop covering new endpoints.
- Settings via pydantic-settings, `QDT_`-prefixed, no secrets required.
- Structured logging with a per-request correlation id, returned as
  `X-Correlation-ID` and echoed when the client supplies one.
- Centralised error handling: one response shape, and a 500 that carries no
  stack trace, exception message or filesystem path.
- `GET /api/health`, `GET /api/ready` (database, data root, adapter checks) and
  `GET /api/meta` (the five-term vocabulary plus an honest per-module status).
- SQLAlchemy models for `runs`, `scans`, `analyses` and `rules`, with the
  SQLite foreign-key and WAL pragmas that the declared cascades depend on.
- Adapter protocols for all five module boundaries, plus deterministic fakes.
  Every fake marks its output synthetic.
- Cross-boundary test asserting the frontend's provenance enum matches the
  backend's, value for value.

### Decisions recorded here

- **`QDT_ADAPTERS=real` raises rather than falling back.** Requesting a real
  adapter that does not exist returns 503 with the list of missing modules. A
  silent substitution would leave a caller unable to tell a model result from a
  fixture, which is the failure this project most needs to avoid.
- **`Base.metadata.create_all` for now; Alembic in Milestone 3.** A migration
  tool with nothing yet to migrate is ceremony. The dependency is pinned and
  the switch happens with the first schema change.
- **Only four tables.** The QKD, federated and screening tables arrive with
  their own milestones rather than being speculated about now.

### Verified

- 56 tests pass; `ruff check` and `ruff format --check` both clean.
- Live server: health, readiness, meta, the 404 shape and `/api/docs` all
  correct, with `X-Correlation-ID` on every response.
- **Full frontend-to-backend path confirmed.** With both dev servers running,
  `GET http://localhost:5173/api/meta` returns the API's response through the
  Vite proxy.
- `git_sha` now resolves to a real commit, so the traceability envelope carries
  genuine provenance rather than `unknown`.

---

## [Unreleased] — Milestone 1: Design system and frontend foundation

### Verified

- **WebGL2 works on Intel HD Graphics 4600.** Measured in the browser:
  `WebGL 2.0 (OpenGL ES 3.0 Chromium)` through ANGLE/D3D11, max texture 16384.
  This was the largest open risk to Module 4 and it is resolved. The reduced
  render budget stands (8,000 triangles, no antialiasing, DPR 1) but the 3D
  panel is not blocked.

### Added

- Vite 8 + React 19 + TypeScript 7 frontend scaffold, with every package's
  compatibility checked before installation.
- Design tokens in `frontend/src/index.css`: dark-primary workspace theme, light
  printable report theme, forced light under `@media print`. Bridged into
  Tailwind 4 through `@theme inline`.
- Categorical series palette validated against this project's own surfaces with
  the dataviz validator — dark `#111A1D`: all checks pass; light `#FFFFFF`: no
  failures, four slots under 3:1 covered by the relief rule.
- `QuantityValue` and `ProvenanceBadge`: the provenance grammar, with the rule
  that a number without a valid provenance label throws in development and
  renders a visible defect marker in production.
- Component primitives: `Panel`, `Button`, `StatusPill`, `EmptyState`,
  `Skeleton`.
- Four-panel command centre, twin given the largest area, collapsing to one
  column with the twin first below 1280 px.
- `/design` route: component and token gallery, lazily loaded, the only route
  rendering numeric values and every one labelled synthetic.
- `docs/DESIGN.md`, `docs/PRODUCT.md`, `docs/FRONTEND_ARCHITECTURE.md`,
  `docs/COMPONENT_GUIDELINES.md`.
- `.claude/launch.json` defining the dev server.

### Fixed

- **Five `banner` landmarks** — every panel used a nested `<header>`, which
  Chrome exposes as `role="banner"`. Panels now use a `<div>`.
- **Missing `<h1>`** — the command centre had four `h2`s and no page heading.
- Units rendered flush against values (`780images`).
- The Security panel label truncated to `SECUR…` at 375 px; the hint now drops
  before the label does.
- `tsconfig.app.json` used `baseUrl`, removed in TypeScript 7.
- `vite.config.ts` used object-form `manualChunks`, no longer accepted by Vite 8.
- `Button.tsx` exported a non-component, breaking React Fast Refresh.

### Known issues

- Vitest has no setup file; `setupFiles` was removed from `vite.config.ts` to
  keep the config valid. Must be resolved before the first component test.
- `w3c-xmlserializer@6.0.0` requires Node `^24.15.0`; this machine has 24.14.0.
- Playwright deliberately not installed — no end-to-end journey exists yet.
- Design plugins offered in Milestone 0 remain uninstalled.

---

## [Unreleased] — Milestone 0: Environment, skills, and project foundation

### Added

- `README.md` with project overview, honest module table, architecture diagram,
  technology stack, installation and documentation index.
- `.gitignore` excluding datasets, model artefacts, run outputs, environments and
  secrets.
- `.claude/settings.json` with explicit deny rules for every Git write operation,
  reinforcing the sole-contributor rule at the tooling level. The file was
  previously zero bytes, which is invalid JSON.
- `docs/PROJECT_STATUS.md` — milestone board and current state.
- `docs/DEVELOPMENT_SETUP.md` — measured hardware, environment layout, setup and
  verification steps.
- `docs/ARCHITECTURE.md` — module boundaries, adapter protocols, API contract,
  persistence schema, configuration.
- `docs/DECISIONS.md` — ten architecture decision records.
- `docs/SCIENTIFIC_LIMITATIONS.md` — provenance vocabulary and per-module
  limitations.
- `docs/DATA_PROVENANCE.md` — dataset policy and planned entries.
- `docs/EXPERIMENTS.md` — pre-registered claims with empty result columns.
- `docs/TESTING.md` — eleven test layers and the eight per-milestone quality gates.
- `docs/DESIGN_SYSTEM.md` — Clinical Instrument direction and token brief.
- `docs/SECURITY_MODEL.md` — threat model and the simulation's boundaries.
- Python environment `qdt-serve` at `D:\qdt\envs\qdt-serve` (188 MB, Python
  3.11.9, 16 packages), import-verified.
- Workspace directories `D:\qdt\{envs,datasets,runs,models}`.

### Changed

- `docs/Q-DendriTwin_Blueprint.pdf.pdf` renamed to
  `docs/Q-DendriTwin_Blueprint.pdf`, matching the path `CLAUDE.md` already
  referenced.
- `CLAUDE..md` renamed to `CLAUDE.md` by the project owner.

### Scientific corrections to the originating blueprint

Recorded with reasoning in `docs/DECISIONS.md`:

- **ADR-0006** — Photon-number-splitting attacks do not raise QBER. The blueprint's
  stated detection mechanism could not fire on the attack it claims to detect.
  Replaced with two independent detectors, and the abort criterion changed from a
  fixed 11% QBER threshold to a non-positive estimated secure key rate.
- **ADR-0007** — Dendritic computation moved from pixel level to radiomic features.
  The branch-product operation underflows in fp32 at convolutional fan-in, which
  is a numerical impossibility rather than a tuning problem. The blueprint's own
  worked example already assumes the feature-level design.
- **ADR-0008** — Baselines must be parameter-matched. The ResNet-18 comparison is
  unfalsifiable, since any small U-Net beats it without dendritic computation.
- **ADR-0009** — Module 3 reframed as a benchmark. Quantum advantage is impossible
  at 6–8 qubits by construction.
- **ADR-0010** — 3D geometry labelled as a pseudo-volume. BUSI contains 2D slices
  and no elastography, so neither volumetric anatomy nor measured stiffness is
  available.

### Known issues

- Machine has **3.69 GB RAM** and a 2013 4-core CPU, against the blueprint's
  assumed 8 GB and 2022 10-core CPU. All performance targets re-baselined
  (ADR-0001).
- WebGL2 support on Intel HD Graphics 4600 with a 2016-era driver is unverified.
  Largest risk to Module 4; checked in Milestone 1.
- Design plugins offered but not yet installed; requires an owner click.
- `Impeccable` and `Taste` were not found in the official plugin marketplace.
  (`Impeccable` was installed later from its public repository; the install and
  its limits are recorded in `docs/DEVELOPMENT_SETUP.md`.)
- Module 3's prediction task remains undecided.
- Repository is not yet under Git.

---

## 3D twin and advanced visual experience (Milestones A–I)

**2026-12-23 to 2026-12-24.** Parts 3–7 of the execution directive. Full
account with measurements in [`3D_VISUAL_REPORT.md`](3D_VISUAL_REPORT.md).

### Added

* **Twin workspace** (ADR-0059) — camera presets reachable from the keyboard,
  wireframe, surface opacity with a floor, region selection, reset, fullscreen.
* **Source frame** (ADR-0060) — the ultrasound frame beside the reconstruction
  it was traced from, carried as the user's own blob rather than re-fetched.
* **Molecular structures** (ADR-0061) — ball-and-stick from conformers embedded
  offline by RDKit and committed; `GET /api/screening/molecule/{cid}`.
* **Federated replay** (ADR-0062) — 15 recorded rounds with play, pause and a
  round slider; `GET /api/security/federated/progression`.
* **Interior hole detection** (ADR-0058) — holes the surface used to fill
  silently are now counted and disclosed.
* **Accessibility suite** (ADR-0063) — `@axe-core/playwright`, 17 tests.
* **Performance suite** (ADR-0064) — 6 tests with stated budgets.
* `ViewportBoundary`, `MaskOverlay`, `useReducedMotion`, `lib/glProbe.ts`.

### Fixed

* **A failing GPU blanked the entire application.** With WebGL unavailable the
  three.js context error escaped as a React render error and unmounted the
  whole tree — zero landmarks, empty `<main>`, no diagnosis or results of any
  kind. Now caught, with the figures kept and the absence explained.
* **The page scrolled sideways at 375px**, by 58px, because of the top rail.
* **One control, two names** — the predicted-mask toggle was "Show predicted
  mask" in diagnostics and "Mask overlay" in the twin, with the tint chain
  copied into both.
* A measurement race in `keyboard.spec.ts` that made the suite order-dependent.

### Measured

Frame time 16.7 ms median in 2 draw calls; GPU flat across four scans; first
load 160 kB gzipped; zero axe violations across 31 rules.

### Tests

686 backend (serve) · 378 backend (training) · 104 reprodiff · 248 front-end
unit · 82 browser. 78 cited figures verified.

## CPU inference latency measured (E16, ADR-0066)

`TESTING.md` had promised a latency benchmark for several revisions without
building one. Two single-sample figures existed (claims 1.6 and 5.1) but no
distribution and no stage attribution, so the project's central resource claim
rested on two anecdotes. E16 measures both halves of Module 1 on the real
adapters: 40 BUSI lesion scans,
5 timed repeats each, after a discarded warm-up.

Median 16.3 ms to segment and 66.9 ms to segment and classify, p95 120.3 ms,
cold start about 112 ms of session creation plus 72 ms for the first scan.

The finding that matters is that **the network is 16% of segmentation**. The
rest is PNG decoding, resizing, mask upscaling and file writing, and the single
most expensive stage in the pipeline is radiomic feature extraction in the
classifier at 48.9 ms. Pruning or quantising the U-Net — the performance lever
the blueprint anticipates for Module 1 — would buy a few milliseconds of a 67 ms
pipeline. No optimisation is warranted; recording that it was measured rather
than assumed is the point.

Timings do not reproduce across machines, so E16 declares `ignore_paths` over
every timing field and `reprodiff` checks only that the script runs, that the
result keeps its shape, that the machine has not changed under the figures, and
that the classifier still refuses exactly 5 of the 40 sampled scans. That is
weaker verification than any other experiment gets and the manifest says so.

The figures were measured on a 2014 quad-core desktop, not on the 8 GB laptop
with integrated graphics `CLAUDE.md` section 5 describes; the result file
records the machine and the mismatch. 78 cited figures verified.
