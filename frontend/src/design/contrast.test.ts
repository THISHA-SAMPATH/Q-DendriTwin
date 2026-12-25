import { describe, expect, it } from 'vitest'

//: `?raw` rather than `node:fs`: this file is inside `src`, which is compiled
//: without node types, and the stylesheet is an asset Vite can hand over as a
//: string. Typed by `vite/client`, already in tsconfig.
import CSS from '../index.css?raw'

/**
 * Every text token must clear WCAG AA against every surface it can land on.
 *
 * This is a token test, not a render test, and that is the point: a design
 * token is a promise made in one place and spent in several hundred, and the
 * cheapest moment to catch a broken promise is when the token changes.
 *
 * It exists because the promise had already been broken twice. `--qdt-ink-3`
 * carried the comment "large text only" and was then used for 11px body copy
 * in 69 places, including every scientific-integrity disclaimer and the
 * accuracy confidence interval -- the sentences that most need reading were
 * the hardest to read. And the light theme declared the status *washes* but
 * never the status *colours*, so it silently inherited the dark theme's: amber
 * tuned for a near-black panel, sitting on white at 1.82:1.
 *
 * Neither was visible in a screenshot and neither failed a test. See ADR-0042.
 */

type Rgba = [number, number, number, number]

/** `noUncheckedIndexedAccess` is on, and a missing token here is a real failure. */
function must<T>(value: T | undefined, what: string): T {
  if (value === undefined) throw new Error(`${what} is not declared`)
  return value
}

function parseColour(value: string): Rgba | null {
  if (value.startsWith('#')) {
    const raw = value.slice(1)
    const full =
      raw.length === 3
        ? raw
            .split('')
            .map((c) => c + c)
            .join('')
        : raw
    return [
      parseInt(full.slice(0, 2), 16) || 0,
      parseInt(full.slice(2, 4), 16) || 0,
      parseInt(full.slice(4, 6), 16) || 0,
      1,
    ]
  }
  const parts = value.match(/[\d.]+/g)?.map(Number)
  if (!parts || parts.length < 3) return null
  return [parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0, parts[3] ?? 1]
}

function luminance([r, g, b]: Rgba): number {
  const channel = (v: number) => {
    const n = v / 255
    return n <= 0.03928 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

function contrast(fg: Rgba, bg: Rgba): number {
  const sorted = [luminance(fg), luminance(bg)].sort((a, b) => b - a)
  const hi = sorted[0] ?? 0
  const lo = sorted[1] ?? 0
  return (hi + 0.05) / (lo + 0.05)
}

/** Composite a translucent colour over an opaque one. */
function over(top: Rgba, bottom: Rgba): Rgba {
  return [
    top[0] * top[3] + bottom[0] * (1 - top[3]),
    top[1] * top[3] + bottom[1] * (1 - top[3]),
    top[2] * top[3] + bottom[2] * (1 - top[3]),
    1,
  ]
}

function tokensIn(block: string): Record<string, Rgba> {
  const out: Record<string, Rgba> = {}
  for (const match of block.matchAll(
    /(--qdt-[\w-]+):\s*(#[0-9a-fA-F]{3,8}|rgba?\([^)]+\))/g,
  )) {
    const name = match[1]
    const raw = match[2]
    if (!name || !raw) continue
    const colour = parseColour(raw)
    if (colour) out[name] = colour
  }
  return out
}

//: The light theme is a second block in the same file. Anything it does not
//: redeclare it inherits -- which is exactly how it ended up with the dark
//: theme's amber, so the test has to model the inheritance to see the bug.
/*
 * The selector, not one of the colours inside it. An earlier version split on
 * the literal `--qdt-plane: #f6f8f8`, so retheming the paper surfaces in
 * ADR-0076 moved the split to -1 and both themes collapsed into the dark one.
 * The selector is the thing that actually means "the second block starts
 * here", and it survives any change to the palette it introduces.
 */
const LIGHT_MARKER = ':root[data-theme="light"]'
const splitAt = CSS.indexOf(LIGHT_MARKER)

const dark = tokensIn(CSS.slice(0, splitAt))
const light = { ...dark, ...tokensIn(CSS.slice(splitAt)) }

const SURFACES = [
  '--qdt-plane',
  '--qdt-surface-1',
  '--qdt-surface-2',
  '--qdt-surface-3',
] as const

const TEXT_TOKENS = [
  '--qdt-ink-1',
  '--qdt-ink-2',
  '--qdt-ink-3',
  '--qdt-accent',
] as const

const STATUS = ['good', 'warning', 'serious', 'critical'] as const

const AA_NORMAL = 4.5

describe.each([
  ['dark', dark],
  ['light', light],
])('%s theme', (themeName, theme) => {
  it('declares the light theme marker this test splits on', () => {
    //: If the marker is edited away, both themes silently collapse into one
    //: and every assertion below would pass against the dark palette alone.
    expect(splitAt).toBeGreaterThan(0)
  })

  it('the well carries its own ink, and it clears AA', () => {
    /*
     * The well is the dark plate imagery is set into, and since ADR-0076 it is
     * dark under BOTH themes -- so paper-theme ink would be invisible on it.
     * The tokens written on it are its own, and this is the only place that
     * checks them.
     */
    const well = must(theme['--qdt-well'], '--qdt-well')
    for (const token of ['--qdt-well-ink', '--qdt-well-ink-2'] as const) {
      const ratio = contrast(must(theme[token], token), well)
      expect(
        ratio,
        `${themeName}: ${token} on the well is ${ratio.toFixed(2)}:1`,
      ).toBeGreaterThanOrEqual(AA_NORMAL)
    }
  })

  it('keeps the well dark in this theme', () => {
    //: If the well ever went light, the ramp pinned to WELL_THEME would be
    //: drawing a dark-surface palette onto a light plate.
    const well = must(theme['--qdt-well'], '--qdt-well')
    const white = parseColour('#ffffff')
    if (!white) throw new Error('white did not parse')
    expect(
      contrast(well, white),
      `${themeName}: the well is not dark enough to draw the ramp on`,
    ).toBeGreaterThanOrEqual(10)
  })

  it.each(TEXT_TOKENS)('%s clears AA on every surface', (token) => {
    for (const surface of SURFACES) {
      const ratio = contrast(must(theme[token], token), must(theme[surface], surface))
      expect(
        ratio,
        `${themeName}: ${token} on ${surface} is ${ratio.toFixed(2)}:1`,
      ).toBeGreaterThanOrEqual(AA_NORMAL)
    }
  })

  it.each(STATUS)('%s clears AA on every surface and on its own wash', (name) => {
    const colour = must(theme[`--qdt-${name}`], `${themeName}: --qdt-${name}`)
    const wash = must(theme[`--qdt-${name}-wash`], `${themeName}: --qdt-${name}-wash`)

    for (const surface of SURFACES) {
      const ratio = contrast(colour, must(theme[surface], surface))
      expect(
        ratio,
        `${themeName}: ${name} on ${surface} is ${ratio.toFixed(2)}:1`,
      ).toBeGreaterThanOrEqual(AA_NORMAL)
    }

    //: A status colour is always painted on its own wash -- that is what
    //: StatusPill does -- and the wash lightens the surface underneath it,
    //: which makes this the worst case rather than an edge case.
    const onWash = contrast(
      colour,
      over(wash, must(theme['--qdt-surface-1'], 'surface-1')),
    )
    expect(
      onWash,
      `${themeName}: ${name} on its own wash is ${onWash.toFixed(2)}:1`,
    ).toBeGreaterThanOrEqual(AA_NORMAL)
  })

  it('declares its own status colours rather than inheriting them', () => {
    if (themeName === 'dark') return
    const ownBlock = tokensIn(CSS.slice(splitAt))
    for (const name of STATUS) {
      expect(
        ownBlock[`--qdt-${name}`],
        `the light theme must declare --qdt-${name}, not inherit the dark one`,
      ).toBeDefined()
    }
  })
})
