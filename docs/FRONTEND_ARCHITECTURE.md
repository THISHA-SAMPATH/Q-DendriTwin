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

**Playwright is not installed yet.** It is an end-to-end tool and there is no
end to test — no backend, no data, no user journey. Installing it now would add
roughly 400 MB of browser binaries to a machine with 14.8 GB free on `C:` in
exchange for nothing. It arrives in Milestone 7 with the journey it tests.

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
│   └── ui/                   Panel, Button, buttonVariants, StatusPill,
│                             EmptyState, Skeleton
├── features/
│   ├── diagnostics/          M3
│   ├── security/             M4
│   ├── pharmacology/         M5
│   └── twin/                 M6
├── design/tokens.ts          CSS tokens readable from JS, render budget
├── lib/utils.ts              cn(), number formatting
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
| `/` | Command centre |
| `/design` | Design reference, lazily loaded |
| `*` | Redirect to `/` |

`/design` is the only route that renders numeric values before the backend
exists, every one of them explicitly synthetic and labelled. It is lazily loaded
so it costs the operational route nothing.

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

Current output: `index.js` 331 kB (105 kB gzip), `index.css` 23.6 kB (5.7 kB
gzip), `DesignReference.js` 8.7 kB (3.2 kB gzip). Three.js and ECharts are
installed but not yet imported, so they do not appear in the bundle yet.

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
