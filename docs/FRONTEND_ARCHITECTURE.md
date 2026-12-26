# Frontend Architecture

Status: **shell implemented in Milestone 1.** No feature panel has real data yet,
by design — see §6.

---

## 1. Stack, as installed and verified

| Concern | Choice | Version |
|---|---|---|
| Framework | React | 19.3.1 |
| Build | Vite | 8.4.5 |
| Language | TypeScript | 7.1.2 |
| Styling | Tailwind CSS (CSS-first, via `@tailwindcss/vite`) | 4.3.5 |
| Components | shadcn/ui **idiom**, code owned here | cva 0.7.1 |
| Icons | lucide-react | 1.95.0 |
| Server state | TanStack Query | 5.108.9 |
| Routing | React Router | 7.18.8 |
| Schemas | Zod | 4.6.7 |
| Forms | React Hook Form + resolvers | 7.94.0 |
| Charts | Apache ECharts + echarts-for-react | 6.1.0 / 3.1.0 |
| 3D | Three.js + React Three Fiber + Drei | 0.188.0 / 9.8.2 / 10.7.9 |
| Motion | motion | 15.0.3 |
| Unit tests | Vitest + Testing Library | 5.1.2 |
| Lint | oxlint (Vite 9 scaffold default) | 1.98.0 |

Compatibility was checked before installing, not after. `@react-three/fiber@9`
declares `react: >=19 <19.4`, satisfied by 19.3.1; Vite 8 requires Node
`^20.19 || >=22.12`, satisfied by 24.14.0.

### Deviations from the stated stack, and why

**shadcn/ui is used as an idiom, not as a dependency.** shadcn is a code
generator, not a library: it emits components built on `cva` + `clsx` +
`tailwind-merge` into your own repository. We write them directly in that idiom.
The result is the same files with no fragile codegen step against a brand-new
Tailwind 4 / TypeScript 7 toolchain, and it honours "avoid duplicate or competing
component libraries" because there is exactly one.

**Playwright was installed in Milestone 8** (`npm run test:e2e`, Chromium only).
At Milestone 1 there was no end to test — no backend, no data, no user journey —
so it was deferred. That reason expired at Milestone 7, which built the journey,
and it was deferred again there despite both this document and `docs/TESTING.md`
saying it would arrive; that lapse is recorded in TESTING.md layer 8 rather than
dropped.

It cost 1,016 MB rather than the 400 MB estimated here, and it found a real
defect on its first run — the session report disagreeing with the twin beside
it, which Milestone 7 believed it had already fixed (ADR-0035).

---

## 2. Structure

```
frontend/src/
├── app/
│   ├── CommandCentre.tsx     the four-panel grid
│   ├── TopRail.tsx           traceability rail + theme toggle
│   └── DesignReference.tsx   component gallery, /design, lazy-loaded
├── components/
│   ├── provenance/
│   │   ├── QuantityValue.tsx the ONLY way a number renders
│   │   └── ProvenanceBadge.tsx
│   ├── MaskOverlay.tsx       the predicted mask + its toggle, used by two
│   │                         panels; one tint, one name (ADR-0063)
│   ├── ViewportBoundary.tsx  keeps a failing GPU from blanking the page
│   │                         (ADR-0064)
│   └── ui/                   Panel, Button, buttonVariants, StatusPill,
│                             EmptyState, Skeleton
├── features/
│   ├── diagnostics/          M3
│   ├── security/             M4 + the federated replay (ADR-0062)
│   │   ├── FederatedReplay.tsx  15 recorded rounds, play/pause/step
│   │   └── replay.ts            which client was refused, and why
│   ├── pharmacology/         M5 + molecular structures (ADR-0061)
│   │   ├── StructureView.tsx    composition, atoms, descriptors
│   │   ├── MoleculeViewer.tsx   ball-and-stick, instanced
│   │   └── molecule.ts          CPK table, bond placement
│   └── twin/                 M6 + the 3D workspace (ADR-0059, ADR-0060)
│       ├── ViewControls.tsx     presets, wireframe, opacity, source
│       ├── RegionInspector.tsx  per-region figures
│       ├── SourceFrame.tsx      the frame the geometry was traced from
│       └── viewState.ts         the reducer behind all of it
├── design/tokens.ts          CSS tokens readable from JS, render budget
├── lib/
│   ├── utils.ts              cn(), number formatting
│   ├── useScrollable.ts      a scroll container reachable by keyboard
│   ├── useReducedMotion.ts   subscribes; the setting can change live
│   └── glProbe.ts            dev-only window onto renderer.info; stripped
│                             from production (ADR-0064)
├── types/provenance.ts       mirrors the backend enum
└── index.css                 all design tokens live here
```

**Feature-first, not type-first.** A panel's component, state and eventual API
calls live together under `features/<name>/`, so a module can be built, reviewed
and removed as a unit. Shared pieces move up to `components/` only once a second
feature needs them.

---

## 3. Styling

Tailwind 4 with CSS-first configuration. **All tokens live in `src/index.css`**
as custom properties, bridged into Tailwind utilities through `@theme inline`.
Components reference semantic utility names (`bg-surface-1`, `text-ink-2`,
`border-hairline`) and never a raw hex value.

The dark theme is the default on `:root`; light is opt-in via
`:root[data-theme="light"]` and forced in `@media print`.

`src/design/tokens.ts` reads the same custom properties back out at runtime for
ECharts and Three.js, which cannot read CSS variables themselves. Values are
**resolved from the live stylesheet**, not duplicated, so the theme can never
drift between CSS and canvas.

---

## 4. State

| Kind | Owner |
|---|---|
| Server data | TanStack Query |
| UI state (panel collapse, overlay opacity, theme) | React local state, lifted only when shared |
| Form state | React Hook Form + Zod |
| Live telemetry | WebSocket subscription feeding a small store (Milestone 4) |

No Redux, no global store. There is not enough cross-cutting state to justify
one, and on 3.69 GB the cheapest architecture that works is the right one.

Query defaults are tuned for this machine: `staleTime` 30 s, `gcTime` 120 s,
one retry, no refetch on window focus. Cached payloads are kept short-lived
because memory, not network, is the scarce resource here.

---

## 5. Routing

| Route | Content |
|---|---|
| `/` | Overview page |
| `/command` | Command centre, lazily loaded |
| `/design` | Design reference, lazily loaded |
| `*` | Redirect to `/` |

The overview page explains the project to a reader who has not opened it
(ADR-0075), and since ADR-0076 the instrument shares its paper surface, so
clicking between them is not a jolt. The Clinical Instrument direction is
intact where it matters: the scan, the mask, the geometry and the molecules sit
in a dark well under both themes, because that is the correct viewing condition
for medical imagery. The dark workspace theme remains one click away.

The Command Centre is lazily loaded, which took the entry bundle from 557.66 kB
to 328.34 kB. Three.js and ECharts belong to the instrument, and a reader of the
overview page should not download them to read it.

`/design` is the only route that renders numeric values before the backend
exists, every one of them explicitly synthetic and labelled.

---

## 6. Why every panel is empty

All four feature panels render an `EmptyState` naming the milestone that will
fill them. This is not an unfinished implementation; it is the implementation.

A dashboard showing invented figures is visually indistinguishable from one that
works. That is precisely the failure mode the project's integrity rules forbid,
and it is the easiest way for a demo to become dishonest by accident. Panels stay
empty until a real API response fills them, and `QDT_ADAPTERS=fake` will label
fixture-backed values as synthetic when the backend arrives.

---

## 7. Build

`vite build` runs `tsc -b` first, so a type error fails the build.

Manual chunks split `three` / `@react-three/*` and `echarts` into their own
bundles, because neither is needed on first paint and both are large relative to
what this GPU and this memory budget can comfortably handle.

Current output, measured at Milestone 8:

| Chunk | Raw | gzip |
|---|---|---|
| `index.js` (entry) | 495.66 kB | 150.17 kB |
| `index.css` | 30.04 kB | 6.88 kB |
| `TwinViewer.js` (three + R3F + drei) | 946.58 kB | 250.24 kB |
| `installCanvasRenderer.js` (ECharts) | 532.14 kB | 180.19 kB |
| `BenchmarkChart.js` | 21.09 kB | 7.71 kB |
| `KeyRateChart.js` | 7.49 kB | 3.34 kB |
| `DesignReference.js` | 6.01 kB | 2.22 kB |

The two large chunks are the point of the split: neither is fetched on first
paint. `index.html` emits **no** `modulepreload` for them, which is checked at
each milestone — a preload would pull 1.4 MB over the wire before the user has
chosen a file, and defeat the split entirely.

---

## 8. API integration (Milestone 2 onward)

The TypeScript client will be **generated from FastAPI's OpenAPI schema** with
`openapi-typescript`. No hand-written client: they drift from the backend within
a week.

`src/types/provenance.ts` is a temporary hand-written mirror of the backend enum
and is replaced by the generated types once they exist. The generated enum must
match its five values exactly.

Vite proxies `/api` to `http://127.0.0.1:8000` in development. For demos, the
built frontend is served as static files by FastAPI on a single port — running
Vite and Python simultaneously does not fit in 3.69 GB.

---

## 9. Quality gates

Run before any frontend work is reported complete. A green build is explicitly
not sufficient.

```powershell
npm --prefix frontend run build
```

```powershell
npx --prefix frontend oxlint
```

Then, in a real browser: rendering, console errors, network errors, responsive
behaviour at 375 px and at desktop width, actual interactions, and the
accessibility audit (one banner, one `main`, labelled regions, heading order,
accessible names, no horizontal overflow).

## The API boundary

Every response is validated against a Zod schema in `src/lib/api.ts` before it
reaches a component, and converted from the API's snake_case to this codebase's
camelCase in that same step.

Both halves earn their keep. The provenance rule is only as strong as the data
entering the UI: `QuantityValue` throws on an unlabelled number, but it throws
deep inside a render, where the message names a component rather than a field.
Validating at the boundary reports a contract break once, naming the field, and
shows the reader an explicit "the API returned an unexpected shape" panel
instead of a blank. The casing conversion is an anti-corruption layer — done ad
hoc at each call site, `ci_low` silently becomes `undefined` and a confidence
interval stops rendering with no error anywhere.

The schemas are written by hand rather than generated. A generated client is a
Milestone 6 item; until then a hand-written schema that fails loudly beats
generated types that drift silently. The fixtures backing their tests are real
captured responses, so the tests fail when the API moves.

### Errors are rendered, never swallowed

`ApiError` carries the status and the API's own message; `ContractError` carries
the field that did not match. Both render as a visible panel naming what went
wrong. Nothing in this module falls back to a placeholder number when a request
fails — an invented figure in a scientific interface is worse than a visible
error.

## State

- **TanStack Query** for server state. The key-rate curve and the recorded
  federated round are queries with `staleTime: Infinity` — both are
  deterministic reference data, and refetching them only costs this machine
  memory. Running a QKD session is a **mutation**: it is an action the user
  takes, and it must never fire on mount or on a window focus.
- **`RunProvider`** holds the most recent `RunMeta` for the top rail, whose
  whole purpose is traceability — every screenshot should carry the run id,
  commit and seed that produced the figures in it. A context rather than props
  threaded through `CommandCentre`, because all four modules will publish there
  as they are wired and each would otherwise add another callback to the same
  two components.
- Local `useState` for everything else. There is no client-state library and
  Module 2 did not need one.

## Charts

ECharts is registered module by module (`echarts/core` plus the specific charts
and components), never as the full bundle. It is **lazily imported** at the
component that uses it.

A `manualChunks` entry will defeat that: Vite emits a manual chunk as a
`modulepreload` link in `index.html`, so the bundle downloads on first paint
even though the component is lazy. Let the dynamic import create the split.

Every chart ships a table view. A canvas chart is invisible to a screen reader
and unreadable under forced colours, so the same data is available as markup in
a `<details>`.

## Panels

`Panel` is `h-full`. Without it a section takes its content's height, grid
stretch does not override that, and a panel with more content than its row track
paints over the panel below. Panel bodies scroll internally; the page does not.

## Shared panel pieces

`Problem` and `SectionHeading` live in `components/ui/` rather than in a feature
folder, because both panels need identical behaviour and a second copy is a
second thing to forget. `Problem` is the one that matters: it is where the rule
"a failed request shows nothing where a number would go" is implemented once.

## Fixtures are captured, not written

`features/*/__fixtures__/*.json` are responses the real API produced, saved
verbatim. Hand-written fixtures encode what the author *believed* the response
looked like, which is exactly the belief a schema test should be checking.
Capturing them caught three count fields in the screening responses that are
`Quantity` objects rather than bare numbers — the provenance rule at work, and
not something a reading of the router would have made obvious.

Recapture them by running the API against the real adapters and saving the
endpoint output; the test suite fails loudly if a field is renamed underneath.

## Deriving a headline from the same data as the table

`features/pharmacology/verdict.ts` computes the panel's headline sentence from
the response the table is rendered from, rather than hard-coding the finding in
prose. This is not ceremony: the first version of that sentence claimed the
quantum kernel's worst shortfall fell at the smallest training set, which the
measured data contradicts (it falls at 100). A sentence computed from the data
fails a test when it stops being true; a sentence typed into JSX does not.

## The quantity contract lives in one place

`src/types/quantity.ts` holds `quantitySchema`, which each feature imports. It
was copied into three feature modules until a backend change (ADR-0026) had to
be made three times.

`value` is `number | null`. `null` means the backend did not measure the
figure, and the schema refuses a `null` without a note explaining it, so
"not measured" can never be confused with a parsing bug.

Three helpers consume it, and the choice between them is the point:

| Helper | Use when | Behaviour with no value |
|---|---|---|
| `QuantityValue` | rendering a figure | renders `not measured` with the reason as tooltip and screen-reader text |
| `asPercent` | a figure inside a sentence | returns `not measured`, never `NaN%` or `0.0%` |
| `requireValue` | arithmetic that cannot proceed without a number | throws, naming the figure |

`requireValue` exists so a missing value never becomes a substituted zero
inside a comparison. A benchmark row without an AUC is a broken response, not
an unmeasured quantity, and it should fail loudly — the same reasoning that
makes `QuantityValue` throw on an unlabelled number, applied to arithmetic.

## Diagnostics panel

The analysis is a **mutation**, not a query: it is an action the user takes
with a file they chose, and it must never fire on mount or on a window refocus.

Ordering within the panel is deliberate, because the panel scrolls inside a
fixed grid row and whatever sits last is what nobody reads:

1. the verdict, with the model output placed against the 0.5 decision boundary
2. the notice that this model cannot report a normal scan
3. the scan and its mask overlay
4. the rules, each marked fired or not
5. the measured cohort

The confidence bar shows distance from the boundary rather than the raw
winning-side share, so a 0.519 that is a coin toss does not look like a 0.998
that is not. Below a 0.1 margin the panel says the label would flip on a small
change to the image.

The uploaded scan is drawn from a local object URL, revoked when it is replaced
and when the panel unmounts; only the mask comes from the API, because only the
mask is something the model produced.

## Twin panel

Module 1's risk was a number meaning more than it should. This panel's risk is a
**picture** meaning more than it should: a shaded object rotating on a dark
background looks like a scan of a body, and it is one 2D segmentation mask
extruded into a slab. The layout is the answer to that.

| Piece | What it is for |
|---|---|
| `TwinPanel` | states, caveat placement, the three empty states |
| `TwinViewer` | the canvas — **lazily loaded**, see below |
| `CurvatureLegend` | names both ends of the sequential ramp, and where it varies |
| `TwinStats` | the figures, and the canvas's table view |
| `geometry.ts` | buffers → `BufferGeometry`, camera framing (imports `three`) |
| `ramp.ts` | the colour ramp — **deliberately free of `three`** |

### The caveat sits above the viewport

The panel scrolls inside a fixed grid row, so anything below the canvas is
below the fold. "The depth of this object is invented" is therefore the first
thing in the panel after the header — the same reasoning that moved the "cannot
report a normal scan" notice up in the diagnostics panel.

### Three.js must not reach the entry chunk

`TwinViewer` is lazily loaded because Three.js and the R3F reconciler are around
946 kB, and a session that never analyses a scan should not pay for them on
first paint. Two things have broken that, both found by reading
`dist/index.html` rather than the chunk list:

1. `vite.config.ts` carried a `manualChunks` group for `three`. A manual chunk
   is emitted as a `modulepreload` link, so the library downloaded on first
   paint regardless of the lazy import. (The same trap had already cost a
   544 kB ECharts preload; that entry was removed and this one was not.)
2. `CurvatureLegend` renders on first paint and imported the colour helpers,
   which imported `three` for one `THREE.Color`. That alone put Three.js in the
   entry chunk's static imports.

Hence `ramp.ts`: pure arithmetic, no Three.js, shared by the legend and the
mesh so the two cannot drift. **The check is that `dist/index.html` carries no
`modulepreload` beyond the runtime**, not that the chunk list looks split.

### Canvas does not follow CSS

`useTheme` (in `src/design/`) reports the active theme as a value that
re-renders, by observing `data-theme` on the document element. CSS follows that
attribute on its own; a WebGL scene has already baked its colours into vertex
buffers and materials by the time it flips. Without this the dark theme's
palette stayed on a white page, inside an opaque context that cleared to black —
a black rectangle in the middle of the one theme meant to be printed.

The ramp turns with the surface: dim to bright on dark, pale to deep on light.
Flipping only the background would put the signal, the most irregular margin, in
the colour closest to it.

### Accessibility of a canvas

The canvas is `aria-hidden` inside a `<figure>` whose `<figcaption>` describes
the reconstruction in words, and `TwinStats` lists every figure the geometry
embodies. A WebGL canvas otherwise announces as an empty graphic, and an
`aria-label` long enough to be useful would be a paragraph read as an element
name.

Stated rather than papered over: the view cannot be rotated from the keyboard,
because OrbitControls is a pointer interaction. The caption and the figures
carry the same content, which is why the geometry is never the only way to read
a result.

### The Module 1 → Module 4 seam

`RunContext.scan` is a three-state value, not a run id:

```ts
type ScanState =
  | { status: 'none' }
  | { status: 'no_mask' }
  | { status: 'ready'; runId: string }
```

Two states were not enough. The middle one — a scan analysed whose segmenter
localised nothing — is not rare (3.1% of held-out scans that did contain a
lesion, and `malignant (10)` of BUSI), and collapsing it into "no scan" made the
twin tell a user who had just analysed a frame to go and analyse a frame.

It is kept apart from `RunContext.run`, which is last-write-wins across every
module. Reusing `run` would break the moment the twin published its own run: the
twin would then ask the backend to reconstruct from itself and get a 404.

## Session report panel

The other panels report what a module computed. This one reports what the
*platform* recorded, read back out of the database — so a figure that was never
written down is shown as not recorded rather than recomputed.

### It sits under the grid, not in it

The report is a full-width row beneath the four module panels rather than a
fifth tile among them, and that placement is the point of the component.

Four panels side by side assert a pipeline without a word of code: a frame goes
in at one end and ranked compounds come out at the other. Only one of the
blueprint's four arrows exists. The report sits under the arrangement it has to
correct, where a reader reaches it after forming that impression rather than
before.

### Severed links are drawn

`PipelineDiagram` renders all four arrows, including the three that do not
exist. Rendering only the real one would be accurate and useless — a reader who
has seen the blueprint would assume the rest were merely undrawn.

Status is never colour alone: a severed link is dashed, captioned "No link", and
states its reason in text. The row is a `<li>` in a real list, so the structure
survives a screen reader and the light report theme.

### The seam, again

`RunContext.scan`'s `no_mask` state carries its run id as well as `ready` does.
The report exists for a run whose segmenter localised nothing, and that is the
case where its wording matters most — "an empty segmentation is not evidence
that a scan is free of disease" is the sentence a reader needs there, and a
panel that could not fetch the report would leave them with silence instead.
`analysedRunId(scan)` is the accessor; only `none` has no run.

### Reconstructing is a write

`useTwin` invalidates `['report', runId]` once a reconstruction lands. The twin
is what sets `analyses.mesh_path`, and the report is assembled from that row.

Without the invalidation the report sat on its own `staleTime: Infinity` entry,
fetched moments earlier while the twin was still building, and told the reader
that no reconstruction had been requested — directly beneath the reconstruction.
That was on screen before it was fixed, and no test caught it: both queries were
individually correct.

---

## The one console warning, and why it stays

Loading any page with a 3D view prints:

```
THREE.Clock: This module has been deprecated. Please use THREE.Timer instead.
```

It is not ours. `@react-three/fiber` 9.8.2 constructs a `THREE.Clock` in its
own render loop, and `three` 0.188.0 deprecated that class. Nothing in
`src/` names `Clock`:

```powershell
Select-String -Path frontend/src/*.ts,frontend/src/**/*.tsx -Pattern "Clock"
```

returns nothing. There is no supported way to make React Three Fiber use
`THREE.Timer` from outside it, so the fix is a version of the library that
has moved across, and the options meanwhile would be pinning `three` back or
silencing the console -- both worse than one honest warning.

It is written down here so the next person does not spend an afternoon
looking for it in this codebase. A console that prints one known, explained
warning is still a quiet console; a console whose warnings nobody has
accounted for is not.

### Production build weight

`build.sourcemap` is `false` (`vite.config.ts`). It was `true`, which put
11 MB of maps into a 13 MB `dist` -- about five sixths of everything
deployed -- with nothing to consume them: there is no error-reporting service
to symbolicate a trace, and the source is already public in this repository.
Turning it off took `dist` to 2.9 MB. Set it back to `true` while chasing a
production-only fault.
