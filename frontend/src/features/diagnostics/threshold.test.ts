import { describe, expect, it } from 'vitest'

import {
  clampThreshold,
  cut,
  nearestStep,
  sensitivity,
  shareAbove,
  sweepSteps,
} from './threshold'

/** A map where exactly `n` of 100 bytes are above `value`. */
function mapWith(aboveValue: number, count: number): Uint8Array {
  const grey = new Uint8Array(100)
  grey.fill(0)
  for (let i = 0; i < count; i += 1) grey[i] = aboveValue
  return grey
}

describe('cut', () => {
  it('converts a probability to the byte the server compared against', () => {
    expect(cut(0.5)).toBe(128)
    expect(cut(0)).toBe(0)
    expect(cut(1)).toBe(255)
  })

  it('rounds the way the stored map was rounded', () => {
    //: The server writes round(p * 255). Comparing in float space instead
    //: would put a boundary pixel on the wrong side of the decision.
    expect(cut(0.4)).toBe(102)
    expect(cut(0.6)).toBe(153)
  })
})

describe('clampThreshold', () => {
  it('keeps a threshold inside the unit interval', () => {
    expect(clampThreshold(-1)).toBe(0)
    expect(clampThreshold(2)).toBe(1)
    expect(clampThreshold(0.3)).toBe(0.3)
  })

  it('falls back to the middle rather than propagating a bad number', () => {
    expect(clampThreshold(Number.NaN)).toBe(0.5)
    expect(clampThreshold(Number.POSITIVE_INFINITY)).toBe(0.5)
  })
})

describe('shareAbove', () => {
  it('reports the fraction of the map above the threshold', () => {
    expect(shareAbove(mapWith(255, 25), 0.5)).toBeCloseTo(0.25)
  })

  it('is strictly above, matching the server comparison', () => {
    //: The server writes `probability > threshold`, not >=. A pixel exactly
    //: at the cut is outside the mask.
    const exact = mapWith(128, 100)
    expect(shareAbove(exact, 0.5)).toBe(0)
  })

  it('returns zero for an empty map rather than dividing by zero', () => {
    expect(shareAbove(new Uint8Array(0), 0.5)).toBe(0)
  })

  it('never grows as the threshold rises', () => {
    const grey = new Uint8Array(256)
    for (let i = 0; i < 256; i += 1) grey[i] = i
    let previous = 1
    for (const step of sweepSteps()) {
      const share = shareAbove(grey, step)
      expect(share).toBeLessThanOrEqual(previous + 1e-9)
      previous = share
    }
  })
})

describe('sweepSteps', () => {
  it('spans the range a reader would compare, not the whole unit interval', () => {
    const steps = sweepSteps()
    expect(steps[0]).toBeCloseTo(0.05)
    expect(steps.at(-1)).toBeCloseTo(0.95)
  })

  it('rises monotonically', () => {
    const steps = sweepSteps()
    for (let i = 1; i < steps.length; i += 1) {
      expect(steps[i]!).toBeGreaterThan(steps[i - 1]!)
    }
  })

  it('honours the requested count', () => {
    expect(sweepSteps(5)).toHaveLength(5)
    expect(sweepSteps()).toHaveLength(25)
  })
})

describe('nearestStep', () => {
  it('finds the step closest to the trained threshold', () => {
    const steps = sweepSteps()
    const index = nearestStep(steps, 0.5)
    expect(Math.abs(steps[index]! - 0.5)).toBeLessThan(0.05)
  })

  it('clamps to the ends rather than running off them', () => {
    const steps = sweepSteps()
    expect(nearestStep(steps, 0)).toBe(0)
    expect(nearestStep(steps, 1)).toBe(steps.length - 1)
  })
})

describe('sensitivity', () => {
  it('is near one when the mask barely moves', () => {
    //: Every pixel either certainly in or certainly out. A sweep over this
    //: shows nothing, and the panel should say so instead of animating.
    const confident = new Uint8Array(100)
    confident.fill(0)
    for (let i = 0; i < 30; i += 1) confident[i] = 255
    expect(sensitivity(confident)).toBeCloseTo(1)
  })

  it('is large when the mask depends on where the line is drawn', () => {
    const uncertain = new Uint8Array(100)
    for (let i = 0; i < 100; i += 1) uncertain[i] = i < 10 ? 255 : 120
    //: 90 of 100 pixels sit between the two thresholds.
    expect(sensitivity(uncertain)).toBeGreaterThan(5)
  })

  it('reports infinity rather than dividing by zero when nothing survives', () => {
    const faint = new Uint8Array(10)
    faint.fill(10)
    expect(sensitivity(faint)).toBe(Number.POSITIVE_INFINITY)
  })
})
