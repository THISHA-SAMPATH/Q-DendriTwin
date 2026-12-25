# Design System

Status: **implemented.** The tokens, components and both themes are built and
in use across all five panels. This document records the direction, the
constraints it has to satisfy, and what was actually adopted.

No design skill was installed when this system was built, so it was built
against the written direction instead. `Impeccable` was later installed from
its public repository and vendored at `.claude/skills/impeccable/` — its
written guidance only, since its launcher commands do not run here — and has
since been used for the design critiques recorded in `docs/DECISIONS.md`.
`Taste` was not installed. `shadcn/ui` was specified in `CLAUDE.md` and not
adopted — the component set needed proved small enough that a second component
library was not worth the dependency.

---

## Concept: Clinical Instrument

This is a measurement device, not a marketing site. Every pixel either carries
information or gets out of the way. Credibility comes from precision and
restraint, which is also the project's scientific argument.

### References worth studying

Instrument interfaces rather than consumer dashboards: Palantir Foundry for dense
multi-source operator views, Linear for restraint under density, 3D Slicer and
Horos for viewport conventions clinicians already trust (window/level,
crosshairs, orientation cube, measurement rulers), Siemens syngo for diagnostic
panel grammar, Observable Plot for annotation-first charting, Ableton for
precision affordances.

### Explicitly avoided

Cyberpunk "quantum" aesthetics — neon on black, glow, particle fields,
glassmorphism, gradient washes, oversized type, decorative motion. These read as
mockup and would undermine the exact credibility this project needs.

---

## Provenance has visual grammar

The single most important idea in this design system. The provenance taxonomy
(`MEASURED`, `DERIVED`, `SIMULATED`, `SYNTHETIC`, `ILLUSTRATIVE`) is rendered,
not just stored:

| Provenance | Treatment |
|---|---|
| `MEASURED` | Solid fill, full contrast, no ornament |
| `DERIVED` | Solid fill with a thin rule beneath the value |
| `SIMULATED` | Dotted left border plus a small-caps `SIM` badge |
| `SYNTHETIC` | Diagonal hatch behind the value plus a `SYNTHETIC` badge |
| `ILLUSTRATIVE` | Outlined treatment plus an `ILLUSTRATIVE` badge |

A reader learns the grammar in a few seconds and can then distinguish measurement
from simulation at a glance, from across a room. This turns the scientific
honesty requirement into a design asset instead of a compliance burden.

Enforced in code: a `Quantity` renders through exactly one component, and that
component always draws the badge. A Vitest test asserts it cannot render without
one.

---

## Tokens (to be implemented in Milestone 1)

Defined as CSS custom properties on `:root`, redefined for light mode, consumed
through Tailwind theme extension. No hard-coded colours anywhere in components.

### Colour

- **Surfaces.** Four elevation steps, about 1.08:1 apart, in both themes.
  **Paper** (warm off-white) is the default since ADR-0076 and shares its
  surface with the overview page; the **dark workspace** remains one click
  away. The **well** — the dark plate the scan, the mask, the geometry and the
  molecules are set into — is dark under both, because that is the correct
  viewing condition for medical imagery and the chrome changing did not change
  it.
- **Accent.** A single restrained teal in the `#0F4C5C` family, carried forward
  from the blueprint document's own palette. Used for primary actions and
  measured data, nothing else.
- **Semantic status.** A small, strictly rationed set. **Status colours are
  reserved exclusively for security and safety state** and are never used
  decoratively, so an amber QBER reading is unmistakable.
- **Paper theme.** The default reading surface, and what `@media print`
  approximates. Its series palette was re-validated against `#f4f1ea` with the
  dataviz validator: no check fails, and the same four slots sit below 3:1 as
  on white, which triggers the relief rule the chart components already satisfy
  with direct labels and a table view.
- Colour-blind safe throughout. Every status is carried by shape or text as well
  as hue, never by hue alone.

### Typography

- Interface: Inter Tight or Geist.
- **Numbers and telemetry: JetBrains Mono with tabular figures**, so digits do not
  jitter as values update.
- Compact scale — 12 / 13 / 14 / 16 / 20 / 28 — because density matters more than
  drama here.
- All-caps letterspaced small text for panel labels only.

### Spacing and grid

4 px base unit. 12-column grid. A persistent 48 px top rail carrying run id, git
sha, model version and latency, so every screenshot is traceable.

### Motion

120–200 ms, ease-out, opacity and 2–4 px transforms only. One deliberate
exception: the eavesdropper abort gets a 400 ms sweep across the security panel,
because that event should feel alarming. `prefers-reduced-motion` is honoured
throughout. No spinners — determinate progress driven by real job state, and
skeletons that match the final layout.

---

## Layout: four-panel command centre

| Panel | Position | Contents |
|---|---|---|
| **Diagnostics** | top-left | Ultrasound image, mask overlay with opacity control, classification, confidence, rule tree |
| **Security** | top-right | QBER with threshold band, decoy statistics, estimated key rate, federated client status, eavesdropper toggle, abort log |
| **Bio-Digital Twin** | bottom-left, largest | 3D viewport, orientation cube, measurement tools, overlay legend |
| **Molecular Screening** | bottom-right | Ranked candidates, quantum and classical columns always paired, confidence intervals |

Panels are independently collapsible and maximisable. Below 1280 px they stack to
a single column with the twin first.

---

## Charts

Apache ECharts, per `CLAUDE.md` §6. No decorative 3D charts, no misleading dual
axes, no pie charts.

| Chart | Treatment |
|---|---|
| QBER over time | Line with a shaded threshold band (`markArea`) and explicit abort markers (`markLine`) |
| Secure key rate vs distance | Log-y, with the breakdown distance annotated |
| Quantum vs classical comparison | Paired dot plot with CI whiskers, never grouped bars — the whole question is whether the intervals overlap |
| Federated convergence | Line per client plus the global aggregate, with aborted rounds marked |

Every axis labels its unit. Every series states its provenance.

---

## Required states

The design system must specify all of these before screens are built, because
retrofitting them is where interfaces go wrong: default, hover, focus-visible,
active, disabled, loading, empty, error, partial, and stale. Empty and error
states are designed, not left to chance.

---

## Accessibility

WCAG 2.2 AA minimum on all text. Visible focus rings everywhere. Full keyboard
operation including the 3D viewport. `prefers-reduced-motion` honoured. The
eavesdropper abort announced through an ARIA live region. Verified with `axe` in
the Milestone 1 quality gate.

---

## Hardware constraints on the design

This machine has Intel HD Graphics 4600 with a 2016-era driver and 3.69 GB of RAM
(ADR-0001). The design must therefore avoid: post-processing passes, SSAO, shadow
maps, and high device pixel ratios. One directional light plus a hemisphere light.
Device pixel ratio capped at 1. Mesh budget 8,000 triangles rather than the
blueprint's 15,000. WebGL2 availability on this GPU is verified in Milestone 1
before the 3D panel is designed in detail.
