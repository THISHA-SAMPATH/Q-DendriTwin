# Project Status

**Last updated:** 2026-12-22
**Current milestone:** 1 — Design system and frontend foundation (**complete**)
**Next milestone:** 2 — Backend foundation

---

## Milestone board

| # | Milestone | Status |
|---|---|---|
| 0 | Environment, skills, project foundation | **Complete** |
| 1 | Design system and frontend foundation | **Complete** |
| 2 | Backend foundation | Not started |
| 3 | Dendritic Edge AI | Not started |
| 4 | Federated learning and simulated QKD | Not started |
| 5 | Molecular screener | Not started |
| 6 | 3D bio-digital twin | Not started |
| 7 | End-to-end integration | Not started |
| 8 | Final quality and research audit | Not started |

---

## Milestone 1 — detail

### The headline result

**WebGL2 works on this machine.** This was the single largest technical risk to
Module 4 and it is now resolved. Measured in the browser:

```
WebGL 2.0 (OpenGL ES 3.0 Chromium)
ANGLE (Intel, Intel(R) HD Graphics 4600 (0x00000412) Direct3D11 vs_5_0 ps_5_0, D3D11)
MAX_TEXTURE_SIZE 16384 · devicePixelRatio 1
```

The 3D bio-digital twin is viable on this hardware. The reduced budget stands
(8,000 triangles, antialiasing off, DPR capped at 1), but the panel is not
blocked.

### Done

- **Vite + React 19 + TypeScript 7 scaffold**, with compatibility checked against
  every package *before* installing.
- **Design tokens implemented** in `src/index.css`, dark-primary with a light
  printable report theme, bridged into Tailwind 4 via `@theme inline`.
- **Series palette validated against this project's own surfaces**, not the
  library defaults. Dark: all checks pass. Light: no failures, four slots under
  3:1 covered by the documented relief rule.
- **Provenance renderer built and enforced.** `QuantityValue` is the only path
  by which a number renders; a value without a valid provenance label throws in
  development.
- **Component primitives**: Panel, Button, StatusPill, EmptyState, Skeleton.
- **Four-panel command centre** with the twin given the largest area, collapsing
  to a single column with the twin first below 1280 px.
- **Design reference route** at `/design`, lazily loaded, the only route that
  renders numeric values and every one of them labelled synthetic.
- **Two accessibility defects found in the browser and fixed** — see below.
- **Four frontend documents written**: `DESIGN.md`, `PRODUCT.md`,
  `FRONTEND_ARCHITECTURE.md`, `COMPONENT_GUIDELINES.md`.

### Accessibility defects found and fixed

Found by auditing the running page, not by reading the code:

1. **Five `banner` landmarks.** Every panel used a nested `<header>`, which
   Chrome exposes as `role="banner"`. A page may have exactly one. Panels now
   use a `<div>`.
2. **No `<h1>`.** The command centre had four `h2`s and no page heading. A
   visually-hidden `h1` now names the page and states that it is a research
   demonstration, not a medical device.

Also fixed from visual inspection: units were rendering flush against values
(`780images`), and the Security panel label truncated to `SECUR…` at 375 px.

### Not done in Milestone 1

- **Playwright not installed.** It tests end-to-end journeys and there is no
  journey yet — no backend, no data. It would add ~400 MB of browser binaries to
  a `C:` drive with 14.8 GB free in exchange for nothing. Arrives in Milestone 7.
- **No component tests written.** The shared Vitest setup file was declined
  during this milestone, so `vite.config.ts` currently has no `setupFiles` entry.
  This needs resolving before the first test — see "Known problems".
- **ECharts and Three.js installed but not imported.** They belong to the panels
  that need them (Milestones 4 and 6).

---

## Skills

### Active in this session

`artifact-design`, `dataviz`, `natural-writing`, `code-review`,
`security-review`, `simplify`.

The `dataviz` skill was used for Milestone 1: its palette validator produced the
contrast and colour-blindness results recorded in `docs/DESIGN.md` §3.

### Requested but not real

| Requested | Finding |
|---|---|
| `Impeccable` | **Does not exist** as a Claude Code skill, plugin, or MCP server. |
| `Taste` | **Does not exist.** No legitimate compatible package found. |
| Animation / Motion skills | No dedicated skill. Covered by `artifact-design` and the `frontend-design` plugin. |
| Refactoring UI guidance | Not packaged. Closest equivalent is `design-system` in Anthropic's `Design` plugin. |

### Offered but **not installed**

A plugin card was presented in Milestone 0 with `frontend-design` (Anthropic),
`Design` (Anthropic), and `A11y Enforcer`. `ListPlugins` confirms **none were
installed** — the card needs a click from the project owner. Milestone 1 design
decisions were therefore made with `artifact-design` and `dataviz` plus the
Refactoring UI principles applied directly.

---

## Files created or modified in Milestone 1

**Frontend source** (all new unless noted):

| File | Purpose |
|---|---|
| `frontend/src/index.css` | All design tokens, base styles, provenance hatch, abort sweep |
| `frontend/src/types/provenance.ts` | Provenance enum and `Quantity` type, mirrors the backend |
| `frontend/src/lib/utils.ts` | `cn()`, number and percentage formatting |
| `frontend/src/design/tokens.ts` | Tokens readable from JS, series palette, render budget |
| `frontend/src/components/provenance/QuantityValue.tsx` | The only way a number renders |
| `frontend/src/components/provenance/ProvenanceBadge.tsx` | The five badge treatments |
| `frontend/src/components/ui/Panel.tsx` | Command-centre panel |
| `frontend/src/components/ui/Button.tsx` | Button component |
| `frontend/src/components/ui/buttonVariants.ts` | Button cva variants, split out for Fast Refresh |
| `frontend/src/components/ui/StatusPill.tsx` | Security/safety status, icon + label always |
| `frontend/src/components/ui/EmptyState.tsx` | The honest default for every panel |
| `frontend/src/components/ui/Skeleton.tsx` | Loading placeholders |
| `frontend/src/app/CommandCentre.tsx` | Four-panel grid |
| `frontend/src/app/TopRail.tsx` | Traceability rail, theme toggle |
| `frontend/src/app/DesignReference.tsx` | `/design` gallery |
| `frontend/src/features/diagnostics/DiagnosticsPanel.tsx` | M3 placeholder, empty state |
| `frontend/src/features/security/SecurityPanel.tsx` | M4 placeholder, empty state |
| `frontend/src/features/twin/TwinPanel.tsx` | M6 placeholder, empty state |
| `frontend/src/features/pharmacology/PharmacologyPanel.tsx` | M5 placeholder, empty state |
| `frontend/src/App.tsx` | Modified — providers, routing |
| `frontend/src/main.tsx` | Modified — entry point |
| `frontend/index.html` | Modified — fonts, metadata, `lang`, noscript |
| `frontend/vite.config.ts` | Modified — Tailwind, alias, proxy, chunks, Vitest |
| `frontend/tsconfig.app.json` | Modified — strict mode, path alias, TS 7 fixes |
| `frontend/package.json` | Modified — dependencies |

Removed: `frontend/src/App.css`, `frontend/src/assets/` (scaffold defaults).

**Documentation:**

| File | Action |
|---|---|
| `docs/DESIGN.md` | Created |
| `docs/PRODUCT.md` | Created |
| `docs/FRONTEND_ARCHITECTURE.md` | Created |
| `docs/COMPONENT_GUIDELINES.md` | Created |
| `docs/PROJECT_STATUS.md` | Updated |
| `docs/CHANGELOG.md` | Updated |
| `.claude/launch.json` | Created — dev server definition |

---

## Dependencies installed

**Runtime** (17): react 19.3.1, react-dom 19.3.1, @tanstack/react-query 5.108.9,
react-router-dom 7.18.8, zod 4.6.7, react-hook-form 7.94.0,
@hookform/resolvers 7.0.25, echarts 6.1.0, echarts-for-react 3.1.0,
three 0.188.0, @react-three/fiber 9.8.2, @react-three/drei 10.7.9,
lucide-react 1.95.0, motion 15.0.3, clsx 2.1.1, tailwind-merge 3.7.3,
class-variance-authority 0.7.1.

**Development** (15): vite 8.4.5, typescript 7.1.2, tailwindcss 4.3.5,
@tailwindcss/vite 4.3.5, @vitejs/plugin-react 6.3.1, vitest 5.1.2, jsdom 31.3.0,
@testing-library/react 16.3.3, @testing-library/jest-dom 6.9.1,
@testing-library/user-event 14.6.15, oxlint 1.98.0, @types/react 19.3.4,
@types/react-dom 19.3.0, @types/three 0.188.0, @types/node 26.6.12.

`node_modules`: **428 MB**, on `C:` (npm does not support relocating it cleanly).
No CUDA. No Docker. No paid services.

---

## Tests executed, with actual results

| Check | Result |
|---|---|
| `tsc -b` type check | **PASS** (exit 0) |
| `oxlint` | **PASS** (exit 0, no warnings) |
| `vite build` production build | **PASS** (exit 0, built in 1.83 s) |
| Browser rendering at 1440×900 | **PASS** — four-panel grid, rows 345 px / 483 px as designed |
| Browser rendering at 1024×768 | **PASS** — single column, twin first |
| Browser rendering at 375×812 | **PASS** — no horizontal overflow |
| Console errors | **PASS** — none (only Vite connect and React DevTools notices) |
| WebGL2 availability | **PASS** — WebGL 2.0 via ANGLE/D3D11 |
| Accessibility audit | **PASS after two fixes** — one banner, one `main`, four labelled regions, correct heading order, every control named, no unlabelled SVG, `lang="en"` |

Bundle: `index.js` 331 kB (105 kB gzip), `index.css` 23.6 kB (5.7 kB gzip),
`DesignReference.js` 8.7 kB (3.2 kB gzip).

**No component test suite was run, because none exists yet.**

---

## Known problems

1. **Vitest has no setup file.** `src/test/setup.ts` — registering jest-dom
   matchers and jsdom shims for `matchMedia` and `ResizeObserver` — was declined
   during this milestone, and the `setupFiles` entry was removed from
   `vite.config.ts` to keep the config valid. It must be resolved before the
   first component test, including the one that asserts `QuantityValue` cannot
   render without its badge.
2. **Node version warning.** `w3c-xmlserializer@6.0.0` (a jsdom transitive
   dependency) requires Node `^22.22.2 || ^24.15.0 || >=26`. This machine has
   24.14.0. Harmless today but it may surface once tests run; a Node patch
   upgrade would clear it.
3. **3.69 GB RAM.** Unchanged and still dominant. Do not run the Vite dev server
   and a Python process at the same time.
4. **Design plugins still not installed.** The card from Milestone 0 is
   unanswered.
5. **npm install failed once** with `ECONNRESET` partway through, leaving the
   runtime dependencies missing. Retried in smaller batches and succeeded.
   `fetch-retries` is now set to 5 for this project.
6. **Module 3's prediction task is still undecided.**
7. **Not yet a Git repository.**

---

## Next actions

1. Owner: initialise Git and commit Milestones 0 and 1 (commands in the
   milestone report).
2. Owner: optionally install the offered design plugins.
3. Claude: Milestone 2 — FastAPI application, configuration, structured logging,
   health endpoint, typed schemas with the `Provenance` contract test, SQLite
   experiment metadata, and the first real test suite.
