# Component Guidelines

How to build a component in this repository. The live gallery is at `/design`.

---

## 1. The rule that overrides the others

**A number renders through `QuantityValue` or it does not render.**

```tsx
// Right
<QuantityValue quantity={{ value: 0.784, provenance: 'derived' }} />

// Wrong — there is no way for a reader to tell what this is
<span>{dice.toFixed(3)}</span>
```

`QuantityValue` throws in development when given a value without a valid
provenance label, and renders a red `UNLABELLED VALUE` marker in production.
Do not work around it. If you find yourself wanting to, the fix is upstream:
whatever produced the value should be carrying its provenance.

Exceptions, which are narrow: counts that are plainly interface state rather
than data (how many rows are selected), and ordinal positions in a ranked list.

---

## 2. Styling

- **Semantic token utilities only.** `bg-surface-1`, `text-ink-2`,
  `border-hairline`, `text-accent`. Never `bg-[#111a1d]`, never `text-gray-400`.
- **New token → `src/index.css` first**, in both the `:root` and
  `[data-theme="light"]` blocks, then bridged in `@theme inline`. A token that
  exists in only one theme is a bug.
- **Status colour is reserved.** `text-good`, `text-warning`, `text-serious`,
  `text-critical` belong to security and safety state. If you want one of those
  colours for anything else, you want a different colour.
- **Series colours are for data marks only**, never for text, borders or
  backgrounds of interface chrome.
- Numbers get `.qdt-num` (JetBrains Mono, tabular figures). Labels get
  `.qdt-label` — the body face, a step smaller, **sentence case, untracked**.
  A panel's own name gets `.qdt-panel-title`, in the display serif the overview
  page uses. Headings only: nothing in a table, a control or a figure is set in
  a serif. These are the three global classes.

  Until ADR-0076 `.qdt-label` was tracked capitals, in 64 places. Tracked
  capitals read slower than sentence case at small sizes, and they are the
  commonest piece of template chrome in a generated interface. Every source
  string was already sentence case, so the change was one rule rather than 64
  edits.

---

## 3. Component shape

```tsx
import { cn } from '@/lib/utils'

export interface ThingProps {
  /** Document every prop that is not obvious. */
  label: string
  className?: string
}

export function Thing({ label, className }: ThingProps) {
  return <div className={cn('base classes here', className)}>{label}</div>
}
```

- Named exports. Default exports only for route-level components.
- Always accept and merge `className` through `cn` so callers can adjust layout
  without a wrapper div.
- Variants go through `cva` in a **separate `*Variants.ts` module**. A `.tsx`
  file that exports both a component and a non-component breaks React Fast
  Refresh, and oxlint will tell you so.
- `forwardRef` for anything that wraps a native interactive element.

---

## 4. Accessibility, non-negotiable

- **One `<h1>` per page.** Panels are `<h2>`. Do not skip levels.
- **Never nest `<header>`.** Chrome exposes a nested one as a second `banner`
  landmark, and a page may have only one. Panels use a `<div>`; this is why.
- **Every icon is either `aria-hidden="true"` or labelled.** An icon-only button
  needs both `aria-label` and `title`.
- **Status is never colour alone.** `StatusPill` enforces icon + text. If you are
  about to render a coloured dot with no label, stop.
- **Visible focus.** The global `:focus-visible` ring uses the accent. Do not
  remove it; do not replace it with something subtler.
- Interactive targets are at least 24 px in their smallest dimension.
- Anything that changes without user action (an abort, a round completing) needs
  an ARIA live region.

Audit in a real browser before calling a component done. The checks are listed in
`docs/FRONTEND_ARCHITECTURE.md` §9.

---

## 5. States

Every data-bearing component needs all of these designed, not just the happy
path. Retrofitting them is where interfaces go wrong.

| State | Component |
|---|---|
| Empty | `EmptyState` — say *why* it is empty and what fills it |
| Loading | `Skeleton` / `SkeletonStat`, shaped like the final content |
| Error | Explain what failed and what to do; never a bare stack trace |
| Partial | Render what arrived; mark what did not |
| Stale | Show the data with its age, not a spinner over it |

**No spinners.** Progress is determinate and driven by real job state.

---

## 6. Motion

- 120–200 ms, ease-out, via the `--qdt-dur-*` and `--qdt-ease` tokens.
- Opacity and transforms under about 4 px. Nothing slides across the screen.
- `prefers-reduced-motion` is handled globally; do not re-implement it, and do
  not add animation that breaks when it is honoured.
- The one permitted dramatic motion in this product is the eavesdropper abort
  sweep. Adding a second would cost the first its weight.

---

## 7. Charts

Read the `dataviz` guidance before writing chart code. In short:

- ECharts only. No second charting library.
- **Never a dual axis.** Two measures of different scale means two charts.
- Categorical hues are assigned in the palette's fixed order and **never
  cycled**. A ninth series folds into "Other".
- Scatter, bubble, choropleth and small multiples cap at **three** series
  (`ALL_PAIRS_SERIES_CAP`).
- Sequential = one hue, light to dark. Diverging = two hues with a neutral grey
  midpoint. Never a rainbow.
- Every axis labels its unit; every series states its provenance.
- A legend for two or more series, with selective direct labels. Never a number
  on every point.
- Colours come from `chartTheme()`, never from a literal.

---

## 8. Tests

Component tests use Vitest and Testing Library, placed beside the component as
`Thing.test.tsx`. Query by role and accessible name, not by class or test id —
a test that passes while the accessible name is wrong is worse than no test.

The one test this layer must always have: **`QuantityValue` cannot render a
number without its provenance badge.** That assertion is what keeps ADR-0004
from decaying into a convention nobody follows.

> Note: the shared Vitest setup file (`src/test/setup.ts`, registering
> `jest-dom` matchers and jsdom shims for `matchMedia` and `ResizeObserver`) was
> declined during Milestone 1 and does not exist yet. `vite.config.ts` currently
> has no `setupFiles` entry. It needs to be added before the first component
> test is written.

---

## 9. Performance

This machine is an Intel HD Graphics 4600 with 3.69 GB of RAM.

- Lazy-load anything that pulls in Three.js or ECharts.
- Memoise expensive derived values; do not memoise everything reflexively.
- Virtualise any list expected to exceed about 200 rows.
- In 3D: respect `RENDER_BUDGET` — 8,000 triangles, antialiasing off, device
  pixel ratio capped at 1. No post-processing, no shadow maps.
