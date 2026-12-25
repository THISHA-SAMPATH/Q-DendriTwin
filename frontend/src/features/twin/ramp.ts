/**
 * The curvature colour ramp — deliberately free of any Three.js import.
 *
 * The legend needs these colours and the legend renders on first paint. When
 * this lived alongside the geometry helpers, importing `three` for one
 * `THREE.Color`, the entry chunk statically imported Three.js and the built
 * `index.html` carried `<link rel="modulepreload" href="three-*.js">` — 253 kB
 * gzipped downloaded before anyone had analysed a scan. The viewer is lazily
 * loaded precisely so that does not happen; a colour utility must not undo it.
 * (The same trap cost this project a 544 kB ECharts preload earlier on.)
 *
 * The ramp is sequential: one hue, monotonic lightness, because curvature is a
 * magnitude. Which way it runs depends on the surface, and it has to, because
 * "light to dark" is only the rule for a light background. On the dark
 * workspace theme it runs dim to bright; on the light report theme it runs pale
 * to deep. Either way the far end of the ramp is the most irregular margin and
 * the most visible colour — flipping only one of the two would put the signal
 * where the background hides it.
 */

import { token } from '@/design/tokens'
import type { ThemeName } from '@/design/useTheme'

type Rgb = readonly [number, number, number]

/** Parse `#rrggbb` (or `#rgb`) to unit RGB. Unparseable input reads as black. */
export function parseHex(hex: string): Rgb {
  const text = hex.trim().replace(/^#/, '')
  const full =
    text.length === 3
      ? text
          .split('')
          .map((character) => character + character)
          .join('')
      : text
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return [0, 0, 0]
  const value = Number.parseInt(full, 16)
  return [((value >> 16) & 255) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255]
}

export function toCss(rgb: Rgb): string {
  const channel = (value: number) =>
    Math.round(Math.min(Math.max(value, 0), 1) * 255)
      .toString(16)
      .padStart(2, '0')
  return `#${channel(rgb[0])}${channel(rgb[1])}${channel(rgb[2])}`
}

export function mix(from: Rgb, to: Rgb, t: number): Rgb {
  const amount = Math.min(Math.max(t, 0), 1)
  return [
    from[0] + (to[0] - from[0]) * amount,
    from[1] + (to[1] - from[1]) * amount,
    from[2] + (to[2] - from[2]) * amount,
  ]
}

/** Low end of the ramp: a smooth margin. */
/**
 * The theme the viewports are drawn for.
 *
 * Not the page theme. Since ADR-0076 the chrome can be paper while the plate
 * imagery is set into stays dark, and these ramps are tuned for that plate.
 * Everything that draws into a well, or draws a key to what is in one, reads
 * this rather than `useTheme()`.
 */
export const WELL_THEME: ThemeName = 'dark'

export function smoothColour(theme: ThemeName = 'dark'): Rgb {
  const accent = parseHex(token('--qdt-accent'))
  return theme === 'light'
    ? mix([1, 1, 1], accent, 0.28)
    : mix(parseHex(token('--qdt-surface-2')), accent, 0.45)
}

/** High end: the most irregular margin present on this surface. */
export function irregularColour(theme: ThemeName = 'dark'): Rgb {
  const accent = parseHex(token('--qdt-accent'))
  return theme === 'light' ? mix(accent, [0, 0, 0], 0.42) : mix(accent, [1, 1, 1], 0.55)
}

/**
 * Where a curvature value sits on the ramp, in [0, 1].
 *
 * `reference` is the 95th percentile the backend reports, not the maximum, so
 * values above it exist and are clamped. A reference of zero means every vertex
 * is equally smooth — a rectangle, or a one-pixel region — and the whole
 * surface then takes the low end rather than dividing by zero.
 */
export function rampPosition(value: number, reference: number): number {
  if (!Number.isFinite(reference) || reference <= 0) return 0
  if (!Number.isFinite(value)) return 0
  return Math.min(Math.max(value / reference, 0), 1)
}

/** Per-vertex RGB for a region, as a flat array ready for a GPU attribute. */
export function curvatureColours(
  curvature: Float32Array,
  reference: number,
  low: Rgb = smoothColour(),
  high: Rgb = irregularColour(),
): Float32Array {
  const colours = new Float32Array(curvature.length * 3)
  for (let index = 0; index < curvature.length; index += 1) {
    // Typed-array reads widen to `| undefined` under noUncheckedIndexedAccess
    // even though a Float32Array never yields one.
    const [red, green, blue] = mix(low, high, rampPosition(curvature[index] ?? 0, reference))
    colours[index * 3] = red
    colours[index * 3 + 1] = green
    colours[index * 3 + 2] = blue
  }
  return colours
}
