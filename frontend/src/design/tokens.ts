/**
 * Design tokens readable from JavaScript.
 *
 * CSS owns the tokens (src/index.css). ECharts and Three.js cannot read CSS
 * custom properties directly, so they read them through here. The values are
 * resolved from the live stylesheet rather than duplicated, which means the
 * theme can never drift between CSS and canvas.
 */

const FALLBACK: Record<string, string> = {
  '--qdt-plane': '#0a1113',
  '--qdt-surface-1': '#111a1d',
  '--qdt-surface-2': '#162125',
  '--qdt-ink-1': '#e8f1f3',
  '--qdt-ink-2': '#94a8ad',
  '--qdt-ink-3': '#6b7f85',
  '--qdt-accent': '#2ba8c4',
  '--qdt-good': '#0aac23',
  '--qdt-warning': '#fbb315',
  '--qdt-serious': '#f18a59',
  '--qdt-critical': '#dc3c3d',
  '--qdt-grid': '#303d41',
  '--qdt-axis': '#475a60',
  '--qdt-series-1': '#338ced',
  '--qdt-series-2': '#e76624',
  '--qdt-series-3': '#00a888',
  '--qdt-series-4': '#d28e05',
  '--qdt-series-5': '#e24d8b',
  '--qdt-series-6': '#0aac23',
  '--qdt-series-7': '#9887ef',
  '--qdt-series-8': '#eb6263',
}

/** Read one token from the document, falling back to the compiled default. */
export function token(name: string): string {
  if (typeof window === 'undefined') return FALLBACK[name] ?? '#000000'
  const resolved = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()
  return resolved || FALLBACK[name] || '#000000'
}

/**
 * The categorical series palette, in validated order.
 *
 * Do not reorder. The ordering is the colour-blindness-safety mechanism, not a
 * cosmetic choice: this sequence was validated against both of this project's
 * surfaces with the dataviz validator (dark: all checks pass; light: no
 * failures, four slots below 3:1 which the relief rule covers).
 */
export function seriesPalette(): string[] {
  return [1, 2, 3, 4, 5, 6, 7, 8].map((i) => token(`--qdt-series-${i}`))
}

/**
 * Scatter, bubble, choropleth and small-multiple forms compare ALL pairs rather
 * than adjacent ones, and the full eight cannot clear the separation floors
 * under that comparison. Those forms cap at three series; beyond three, fold
 * into "Other" or facet.
 */
export const ALL_PAIRS_SERIES_CAP = 3

export interface ChartTheme {
  surface: string
  ink1: string
  ink2: string
  ink3: string
  grid: string
  axis: string
  series: string[]
  status: { good: string; warning: string; serious: string; critical: string }
  fontUi: string
  fontMono: string
}

/** Snapshot of the current theme, for handing to ECharts or a Three.js scene. */
export function chartTheme(): ChartTheme {
  return {
    surface: token('--qdt-surface-1'),
    ink1: token('--qdt-ink-1'),
    ink2: token('--qdt-ink-2'),
    ink3: token('--qdt-ink-3'),
    grid: token('--qdt-grid'),
    axis: token('--qdt-axis'),
    series: seriesPalette(),
    status: {
      good: token('--qdt-good'),
      warning: token('--qdt-warning'),
      serious: token('--qdt-serious'),
      critical: token('--qdt-critical'),
    },
    fontUi: '"Inter Tight", Inter, system-ui, sans-serif',
    fontMono: '"JetBrains Mono", ui-monospace, Consolas, monospace',
  }
}

/**
 * Rendering budget for the 3D panel.
 *
 * Lowered from the blueprint's 15,000 triangles because this machine has Intel
 * HD Graphics 4600 on a 2016-era driver (ADR-0001). The backend enforces the
 * same number through QDT_MAX_TRIANGLES.
 */
export const RENDER_BUDGET = {
  maxTriangles: 8_000,
  /** Antialiasing off and DPR capped at 1: both are expensive on Gen7.5 Intel. */
  antialias: false,
  maxDevicePixelRatio: 1,
} as const
