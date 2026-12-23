/**
 * The curvature ramp.
 *
 * Mostly arithmetic, but two of these guard real failures: a reference of zero
 * (a rectangular or single-pixel region, where every vertex is equally smooth)
 * used to divide by zero, and a value above the reference must clamp rather
 * than run off the end of the ramp — the backend reports the 95th percentile,
 * so values above it are expected, not exceptional.
 */

import { describe, expect, it } from 'vitest'

import {
  curvatureColours,
  irregularColour,
  mix,
  parseHex,
  rampPosition,
  smoothColour,
  toCss,
} from './ramp'

describe('colour arithmetic', () => {
  it('parses six-digit hex', () => {
    expect(parseHex('#ffffff')).toEqual([1, 1, 1])
    expect(parseHex('#000000')).toEqual([0, 0, 0])
  })

  it('parses three-digit hex', () => {
    expect(parseHex('#fff')).toEqual([1, 1, 1])
  })

  it('reads unparseable input as black rather than NaN', () => {
    expect(parseHex('teal')).toEqual([0, 0, 0])
    expect(parseHex('')).toEqual([0, 0, 0])
  })

  it('round-trips through CSS', () => {
    expect(toCss(parseHex('#2ba8c4'))).toBe('#2ba8c4')
  })

  it('mixes linearly and clamps the amount', () => {
    expect(mix([0, 0, 0], [1, 1, 1], 0.5)).toEqual([0.5, 0.5, 0.5])
    expect(mix([0, 0, 0], [1, 1, 1], 2)).toEqual([1, 1, 1])
    expect(mix([0, 0, 0], [1, 1, 1], -1)).toEqual([0, 0, 0])
  })
})

describe('where a curvature value sits on the ramp', () => {
  it('is proportional below the reference', () => {
    expect(rampPosition(0.05, 0.1)).toBeCloseTo(0.5)
  })

  it('clamps above the reference, which is a percentile not a maximum', () => {
    expect(rampPosition(0.4, 0.1)).toBe(1)
  })

  it('takes the low end when nothing varies, rather than dividing by zero', () => {
    expect(rampPosition(0, 0)).toBe(0)
    expect(rampPosition(5, 0)).toBe(0)
  })

  it('does not propagate a non-finite value into a colour', () => {
    expect(rampPosition(Number.NaN, 0.1)).toBe(0)
    expect(rampPosition(1, Number.NaN)).toBe(0)
  })
})

describe('the ramp is monotonic, one hue, and turns with the surface', () => {
  const luminance = ([r, g, b]: readonly [number, number, number]) =>
    0.2126 * r + 0.7152 * g + 0.0722 * b

  it('runs dim to bright on the dark workspace theme', () => {
    expect(luminance(irregularColour('dark'))).toBeGreaterThan(
      luminance(smoothColour('dark')),
    )
  })

  it('runs pale to deep on the light report theme', () => {
    // Not a cosmetic flip. Keeping the dark ramp on a white page would put the
    // signal -- the most irregular margin -- in the colour closest to the
    // background, which is where it cannot be seen.
    expect(luminance(irregularColour('light'))).toBeLessThan(
      luminance(smoothColour('light')),
    )
  })

  it('stays monotonic in lightness across each theme', () => {
    for (const theme of ['dark', 'light'] as const) {
      const steps = [0, 0.25, 0.5, 0.75, 1].map((t) =>
        luminance(mix(smoothColour(theme), irregularColour(theme), t)),
      )
      for (let index = 1; index < steps.length; index += 1) {
        const rising = luminance(irregularColour(theme)) > luminance(smoothColour(theme))
        if (rising) expect(steps[index]!).toBeGreaterThan(steps[index - 1]!)
        else expect(steps[index]!).toBeLessThan(steps[index - 1]!)
      }
    }
  })

  it('keeps the irregular end visible against its own surface', () => {
    // The far end of the ramp carries the signal, so on either theme it must be
    // the end further from the background, not nearer to it.
    const darkGap = Math.abs(luminance(irregularColour('dark')) - 0)
    const lightGap = Math.abs(luminance(irregularColour('light')) - 1)
    expect(darkGap).toBeGreaterThan(0.3)
    expect(lightGap).toBeGreaterThan(0.3)
  })
})

describe('per-vertex colours', () => {
  it('emits three channels per vertex', () => {
    const colours = curvatureColours(Float32Array.from([0, 0.5, 1]), 1)
    expect(colours).toHaveLength(9)
  })

  it('maps zero to the low end and the reference to the high end', () => {
    const low: readonly [number, number, number] = [0, 0, 0]
    const high: readonly [number, number, number] = [1, 1, 1]
    const colours = curvatureColours(Float32Array.from([0, 1]), 1, low, high)
    expect([colours[0], colours[1], colours[2]]).toEqual([0, 0, 0])
    expect([colours[3], colours[4], colours[5]]).toEqual([1, 1, 1])
  })

  it('returns an empty buffer for an empty region rather than throwing', () => {
    expect(curvatureColours(new Float32Array(0), 1)).toHaveLength(0)
  })
})
