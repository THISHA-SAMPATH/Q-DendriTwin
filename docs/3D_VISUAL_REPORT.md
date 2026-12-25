# 3D Twin and Advanced Visual Experience — final report

**Scope:** Parts 3–7 of the execution directive, Milestones A–I.
**Dates:** 2026-12-23 to 2026-12-24.
**Status:** complete. Every figure below was measured on this machine and is
reproducible by the commands in [`TESTING.md`](TESTING.md).

---

## 1. What this report is not

It is not a claim that the platform images anatomy. The 3D object is a 2D
segmentation mask extruded into a slab, and that is stated in the interface
itself, above the viewport, before anything else in the panel.

Nothing here establishes clinical validity, mechanical properties, molecular
efficacy or cryptographic security. ADR-0029 was retained throughout: no
stiffness field, no stress map, no inferred molecular target. Where a number
could be mistaken for a measurement it carries a provenance label, and where a
picture could be mistaken for a scan the panel says so in words.

---

## 2. Milestones, and what each one actually changed

| | Milestone | Outcome | ADR |
|---|---|---|---|
| A | Audit | Read the implementation rather than the docs. Found Motion installed and unused, `prefers-reduced-motion` honoured only by a blanket CSS rule, and the twin viewport a small card in a four-panel grid. | — |
| B | Mask → geometry | Enclosed holes were silently filled by the surface. Now detected, counted and disclosed. | 0058 |
| C | Workspace | Camera presets, wireframe, opacity, selection, reset. | 0059 |
| D | Source frame | The ultrasound frame beside the reconstruction it was traced from. | 0060 |
| E | Molecular 3D | Ball-and-stick from conformers computed offline. | 0061 |
| F | Federated + QKD | 15 recorded rounds replayed; the quantum channel deliberately not animated. | 0062 |
| G | Accessibility | Zero axe violations; two defects found by hand. | 0063 |
| H | Performance | One severe defect found by measuring. | 0064 |
| I | Documentation | This report. | — |

---

## 3. The three findings worth a reader's time

### 3.1 The surface was filling holes it should have disclosed (B)

A lesion mask with an enclosed hole came out of the mesher as a solid object.
The hole was real data — it is in the mask — and the picture quietly removed it.

Prevalence was measured rather than assumed: BUSI benign 11/437, malignant
17/210, and 6/78 of the served model's own predictions. Worst case the hole is
0.1–0.2% of the cross-section, which is why nobody had noticed.

It is now counted, surfaced in the API and named in the panel. Small, and
exactly the kind of thing that makes a figure wrong in a way nobody checks.

### 3.2 The payload falls by exactly one client's share (F)

The panel was showing one number from the last of 15 recorded rounds. The
rounds hold what the experiment was built to measure:

| | honest | attacked |
|---|---|---|
| clients accepted | 3 | 2 |
| hospital-B | accepted | refused, every round |
| bytes per round | 504 | **336** |
| global AUC, round 1 → 15 | 0.8385 → 0.8529 | 0.8301 → 0.8396 |

336 is exactly two thirds of 504. That is the record's own evidence that the
gate **withheld** an update rather than flagging one and passing it on. No
sentence makes the point as plainly as the number falling by one client's
share, which is why the replay exists and why the refused client's wire stays
visibly empty.

### 3.3 One GPU failure blanked the entire application (H)

With WebGL unavailable, `THREE.WebGLRenderer: Error creating WebGL context`
escaped as a React render error. With nothing catching it the whole tree
unmounted: zero landmarks, an empty `<main>`. Not a broken viewport — no
diagnosis, no security panel, no molecular results.

The Canvas already had a `fallback` prop with sensible text in it, so the code
looked like the case was handled. R3F's `fallback` renders when the Canvas
reports itself *unsupported*; a renderer that *throws* mid-creation is a
different path, and only an error boundary catches a throw.

The target machine is an 8GB laptop on Intel integrated graphics with no CUDA,
where a blocklisted driver or an exhausted context pool is ordinary.

---

## 4. Measurements

All from Chromium on the development machine. That is the honest limit of the
claim: nothing here was measured on real integrated-graphics hardware.

### Rendering

| | Measured | Gate |
|---|---|---|
| Frame time, orbiting | 16.7 ms median, 16.8 ms p95 | median < 34 ms |
| Frames over 33 ms | 1 in 162 | < 15% over 50 ms |
| Draw calls | 2 | ≤ 8 |
| Triangles | 156–1,164 | ≤ 8,000 |
| GPU across 4 scans | 2 geometries, 1 texture, 2 programs, flat | unchanged |
| JS heap with a scan | 117 MB, flat across scans | not gated |

### Bundle

| Chunk | Raw | Gzip | When it loads |
|---|---|---|---|
| `index` | 529 kB | 160 kB | first paint |
| `OrbitControls` (three.js) | 943 kB | 249 kB | a 3D view mounts |
| `installCanvasRenderer` (ECharts) | 532 kB | 180 kB | a chart mounts |
| `TwinViewer` | 4.3 kB | 2.1 kB | the twin mounts |
| `MoleculeViewer` | 4.2 kB | 1.9 kB | a structure opens |

### Tests

| Suite | Result |
|---|---|
| Backend, serve env | 686 passed, 13 skipped |
| Backend, training env | 378 passed, 1 skipped |
| `reprodiff` | 111 passed |
| Front end, unit | 248 passed, 20 files |
| Front end, browser | 82 passed |
| `reprodiff cite` | 78 cited figures, all verified |

---

## 5. Decisions a reader might question

**The default camera is three-quarter, not face-on.** Face-on, the
reconstruction could pass for a photograph of a lesion. The side view makes the
invented thickness unmistakable, and it is one keystroke away.

**Opacity has a floor of 0.15.** The lesion must not be able to vanish while
the figures beside it say it is drawn.

**Molecular coordinates are computed offline, not parsed in the browser.** A
SMILES parser bug in the browser produces a *different molecule, drawn
confidently*. The conformers are embedded by RDKit, committed, and verified
byte-identical on rerun.

**The quantum channel is not animated.** There is no channel. Drawing light in
flight would suggest hardware that does not exist. A browser test asserts no
such markers appear in the QKD section.

**The API status pill was not collapsed to save 78px on a phone.** Its own
contract says a status never renders icon-only, because meaning must never be
carried by hue alone. The tagline gave way instead.

**Reduced motion suppresses decoration, not requested playback.** The
travelling marker is removed; the replay still runs when someone presses play.
Suppressing an explicit press would be the wrong way round.

---

## 6. Known gaps

Stated rather than left for a reader to find.

* ~~The segmentation animation in Part 5 was not built.~~ Built afterwards as
  the threshold sweep (ADR-0065, E15).
* ~~Side-by-side comparison of two molecular structures (Part 4) was not
  built.~~ Built afterwards (ADR-0073): two viewports, a descriptor table
  with the difference, and the ordering checked against the assay labels.
  Nothing superposes the two conformers, because they were embedded
  independently and share no frame of reference.
* ~~In-scene annotations and lighting controls (Part 3B) were not built.~~
  Built afterwards (ADR-0074): labels anchored to each region carrying its
  area in pixels and selecting it when clicked, and a two-preset lighting
  control whose second preset removes directional light so a reader can
  tell curvature from shading. No preset exaggerates relief.
* ~~The `no_mask` state carries a source frame and does not render it.~~
  Rendered afterwards: the panel shows the frame the segmenter found nothing
  in, with no outline, since none was produced.
* ~~Tabbing past the ranked-candidates table costs 25 stops; a skip link would
  fix it.~~ Added afterwards, hidden until focused, with an e2e test.
* ~~Inference latency is unmeasured.~~ Measured afterwards as E16 (ADR-0066):
  median 66.9 ms to segment and classify, of which the network is 16% of the
  segmentation half. ~~Still unmeasured: end-to-end request latency, and
  anything on the target laptop class.~~ Both measured afterwards as E18 and
  E17: 117.9 ms median round trip, of which the two models are 49%; and
  16.70 ms median frame time on the Intel HD 4600 itself.
* ~~The molecular viewport has no triangle budget, unlike the twin's.~~ It had
  no budget and was over the twin's: 15,488 triangles against a comment
  claiming 8,000. Retessellated to 7,248 and tested (ADR-0070).
* ~~No measurement on real integrated-graphics hardware.~~ Closed by E17. The
  machine is an Intel HD 4600, which PROJECT_STATUS.md had recorded since the
  Milestone 1 WebGL check without anyone connecting it to claim 4.2.

---

## 7. Dependencies added

| Package | Scope | Size | Why |
|---|---|---|---|
| `@axe-core/playwright` | dev | 3.4 MB | the accessibility audit in Milestone G |

Nothing else was installed. `motion` remains present and unused: every
animation here is CSS, which the compositor runs without per-frame JavaScript
and which inherits the stylesheet's existing reduced-motion rule.
