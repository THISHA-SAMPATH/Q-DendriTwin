# Design

The visual identity and the reasoning behind it. For the token values as
actually implemented, see `docs/DESIGN_SYSTEM.md`; for how to build a component
against them, `docs/COMPONENT_GUIDELINES.md`.

Status: **implemented in Milestone 1** and running. Verified in a real browser,
not only in a passing build.

---

## 1. Concept: Clinical Instrument

This is a measurement device, not a marketing site. Every pixel either carries
information or gets out of the way. Credibility comes from precision and
restraint — which is also, conveniently, the project's scientific argument.

What the interface is trying to earn is a specific reaction from a technical
reader: *this person knows what they measured and what they did not*. A design
that oversells would work against the research.

### Deliberately avoided

Cyberpunk "quantum" aesthetics: neon on black, glow, particle fields,
glassmorphism, gradient washes, oversized type, decorative motion. These read as
mockup. A reviewer who sees a glowing hexagon grid discounts the science behind
it, and they are usually right to.

### References

Instrument interfaces rather than consumer dashboards — Palantir Foundry for
dense multi-source operator views, Linear for restraint under density, 3D Slicer
and Horos for viewport conventions clinicians already trust, Siemens syngo for
diagnostic panel grammar, Observable Plot for annotation-first charting.

---

## 2. The central idea: provenance has visual grammar

This is the design decision that matters most, and it is the one that makes the
interface specific to this project rather than generically tasteful.

The project's integrity rules require every value to be labelled MEASURED,
DERIVED, SIMULATED, SYNTHETIC or ILLUSTRATIVE. Most projects would satisfy that
with a tooltip and move on. Here it is rendered:

| Provenance | Value treatment | Badge |
|---|---|---|
| `measured` | Plain. It is the baseline the others deviate from. | None |
| `derived` | Thin rule under the value | `DERIV` |
| `simulated` | Dotted left border | `SIM`, amber |
| `synthetic` | Diagonal hatch behind the value | `SYNTH`, orange |
| `illustrative` | Italic | `ILLUS`, teal |

A reader learns the grammar in a few seconds and can then tell a measurement
from a simulation at a glance, from across a room, in greyscale, and with any
form of colour blindness — because the distinction is carried by border style,
texture and slant, never by hue alone.

It is enforced in code. `QuantityValue` is the only component that renders a
number, and a value arriving without a valid provenance label **throws in
development** and renders a red `UNLABELLED VALUE` marker in production. An
unlabelled number in a scientific interface is worse than no number, because the
reader has no way to tell what they are looking at. Failing loudly is correct.

---

## 3. Colour

### Surfaces

Two themes, and a third surface that belongs to neither.

**Paper** is the default since ADR-0076: warm off-white, the same surface as the
overview page a reader arrives from, so the two halves of the project read as
one. **Dark workspace** is one click away and is still the better surface for a
long session on a dim screen. `@media print` forces white regardless.

**The well** is the plate imagery is set into, and it is dark under *both*
themes. Dark is the correct viewing condition for B-mode ultrasound, and that
did not stop being true when the chrome became paper. What changed is everything
a reader *reads*; what did not change is anything a reader *looks at* — the
scan, the predicted mask, the geometry, the molecules, and the curvature key
that has to agree with the geometry's own colours.

That last point is why the twin's ramp no longer follows the page theme. It is
pinned to `WELL_THEME`, and the legend reads the same constant, so a pale key
can never end up beside a dark-ramp object.

Every ratio in the paper theme was computed against its *worst* surface
(`--qdt-surface-3`), not against white. Five tokens that cleared 4.5:1 on white
did not clear it on warm paper and were each walked down in lightness at their
own hue.

Adjacent surfaces sit about **1.08:1** apart in luminance. That is deliberate and
would be a defect in a consumer product: elevation here is carried by **hairline
rings**, not by brightness steps, which is how instrument panels read and which
keeps the eye on the data rather than on the furniture.

### The accent

One teal, from the `#0F4C5C` family named in the project instructions. In the
dark theme it steps up to `#2BA8C4` (6.31:1 against the panel surface); in the
light theme it is `#0F4C5C` itself (9.51:1 on white). It marks primary actions
and measured data. It is used for nothing decorative.

### Status colour is rationed

The four status steps are **reserved for security and safety state**. They are
never reused as a series colour and never appear as decoration. This is what
makes an amber QBER reading unmistakable rather than just another coloured thing
on a colourful screen.

Every status ships as **icon + label**, never colour alone. That pairing is also
what makes the amber and orange steps usable on the light report surface, where
they sit below 3:1 by design.

### The series palette was validated, not chosen

Categorical colours come from the dataviz reference palette in its **validated
order**, and the order is the colour-blindness-safety mechanism, not a cosmetic
choice. It was re-validated against *this project's own surfaces* rather than the
defaults, because contrast results are only meaningful against the surface the
chart actually renders on:

| Theme | Surface | Result |
|---|---|---|
| Dark | `#111A1D` | **All checks pass.** Worst adjacent CVD ΔE 10.1, normal-vision ΔE 21.1, all eight clear 3:1. |
| Light | `#FFFFFF` | No failures. Four slots below 3:1, which triggers the documented **relief rule** — visible direct labels or a table view, both of which the chart layer will ship. |

Scatter, bubble, choropleth and small-multiple forms compare *all* pairs rather
than adjacent ones, and no four of these eight hues clear the all-pairs floors in
both themes. Those forms therefore cap at **three** series; past three, fold into
"Other" or facet. `ALL_PAIRS_SERIES_CAP` in `src/design/tokens.ts` encodes this.

---

## 4. Typography

Inter Tight for the interface. **JetBrains Mono with tabular figures for every
number**, so telemetry digits do not jitter as values update — a small thing that
makes a live dashboard feel like an instrument instead of a webpage. Newsreader
for panel titles since ADR-0076, the same display face as the overview page;
headings only, and nothing in a table, a control or a figure is set in a serif.

A compact scale (12 / 13 / 14 / 16 / 20 / 28) because density matters more than
drama here.

**All-caps letterspaced text is permitted nowhere**, which reverses the earlier
exception for panel labels. It read slower at 11px than sentence case, and it is
the commonest piece of template chrome in a generated interface — the overview
page does not use it anywhere, and the instrument beside it should not either.

---

## 5. Motion

120–200 ms, ease-out, opacity and small transforms only. `prefers-reduced-motion`
is honoured globally.

No spinners anywhere. Progress is determinate and driven by real job state, and
skeletons match the final layout so nothing shifts when data arrives.

**One deliberate exception**: the eavesdropper abort gets a 400 ms red sweep
across the security panel. That event *should* feel alarming, and making it the
only dramatic motion in the product is what gives it weight.

---

## 6. Layout

A four-panel command centre on a 12-column grid, under a persistent 48 px rail.

| Panel | Wide layout | Share |
|---|---|---|
| Diagnostics | top-left | 7 cols, 5fr row |
| Security | top-right | 5 cols, 5fr row |
| Bio-Digital Twin | bottom-left | 7 cols, **7fr row — the largest panel** |
| Molecular Screening | bottom-right | 5 cols, 7fr row |

Below 1280 px the grid collapses to a single column with the **twin first**,
because on a narrow viewport the 3D view is the thing worth the vertical space.
Verified at 375 px: no horizontal overflow, and the panel label never truncates
(the hint drops first).

The rail exists for traceability: run id, commit, model version and seed, so any
screenshot of this application can be traced back to a reproducible run.

---

## 7. Hardware shaped these decisions

This machine has Intel HD Graphics 4600 on a 2016-era driver and 3.69 GB of RAM
(ADR-0001). WebGL2 was verified as working — `WebGL 2.0 (OpenGL ES 3.0
Chromium)` through ANGLE/D3D11, max texture 16384 — so the 3D panel is viable.
But the budget is tight, and the design reflects it:

- Mesh budget 8,000 triangles, not the blueprint's 15,000.
- Antialiasing off; device pixel ratio capped at 1.
- One directional light plus a hemisphere light. No post-processing, no SSAO, no
  shadow maps.
- Three.js and ECharts are split into separate chunks so they load only on the
  routes that need them.

---

## 7a. The overview page's 3D (ADR-0079)

The overview page carries two WebGL objects, and both are **endpoint responses
saved verbatim** rather than models made for the page: the hero is a real BUSI
lesion reconstructed by `build_twin` (864 triangles, 69,526 px), and the
screening figure is the compound the quantum kernel ranked first (40 heavy
atoms, 44 bonds). They are parsed by the same strict schemas the instrument
uses and drawn by the same geometry functions, so the page cannot render either
differently from the application. `landingAssets.test.ts` checks every figure
printed in the captions against the shipped files.

Rules that follow from the hardware and from what the captions claim:

- **One context *draws* at a time; two are retained.** Each stage fetches
  nothing until it is near the viewport and sets `frameloop` to `never` once
  scrolled away — measured at 0 frames drawn while off screen (E23). Idling a
  renderer does not dispose it, so a reader who reaches the foot of the page
  is holding two live contexts.
- **Light sums below about 2.** The lesion is lit by a raking key summing to
  1.95. Past roughly 2, ACES carries the lit face toward white and the
  curvature ramp stops being readable — which would make the caption's claim
  that the surface colour *is* curvature untrue on screen. Same failure as
  ADR-0069.
- **Rake, do not front-light.** A frontal key flattens the extrusion's stepped
  wall into one even field. That staircase is the mask's own pixel
  quantisation and is worth seeing.
- **Fit the smaller half-angle.** The camera fits the lesser of the horizontal
  and vertical fields, read from the renderer. Fitting the vertical alone crops
  the object on a stage taller than it is wide, which is every phone.
- **Anything that turns by itself carries a pause control**, and starts stopped
  under `prefers-reduced-motion` (WCAG 2.2.2).

The numeral row under the hero takes its form from the reference design and
refuses its content: two of its four figures are failures, because a row of
flattering numbers is the one thing this page cannot do. The single full-bleed
colour block is spent on *What this is not* rather than on a call to action.

---

## 8. Accessibility

WCAG 2.2 AA is the floor, and it was audited in a real browser rather than
assumed. Two defects were found and fixed during Milestone 1:

1. Every panel used a nested `<header>`, which Chrome exposed as a second
   `banner` landmark. A page may have only one. Panels now use a `<div>`.
2. The command centre had four `h2`s and no `h1`. A visually-hidden `h1` now
   names the page and states that it is a research demonstration, not a medical
   device.

A third was found in December 2026 (ADR-0079) and is worth recording because
of how it hid: the hint over the molecule and twin canvases was set in
`--qdt-ink-3`, a token tuned for the **page** background, while sitting on the
near-black `well`. In dark theme that is 5.85:1 and passes; in light theme it
is 2.94:1 and fails AA at 10px. The token for that surface is
`--qdt-well-ink-2`, at 7.68:1 in both. **A colour token carries the surface it
was measured against**, and moving text onto a different surface means
re-checking it, not reusing the name.

Current state: one banner, one `main`, four labelled regions, correct heading
order, no element without an accessible name, no unlabelled SVG, `lang="en"`, no
horizontal overflow at 375 px. Focus rings are visible and use the accent. The
18 checks in `e2e/accessibility.spec.ts` and the 8 in `e2e/landing.spec.ts`
pass, axe reporting no violations on either route.
