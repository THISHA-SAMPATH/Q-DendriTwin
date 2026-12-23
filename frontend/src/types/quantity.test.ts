/**
 * The shared quantity contract: an unmeasured value stays unmeasured.
 */

import { describe, expect, it } from 'vitest'

import { asPercent, NOT_MEASURED, quantitySchema, requireValue } from './quantity'

const measured = {
  value: 0.806,
  unit: null,
  provenance: 'measured',
  ci_low: 0.736,
  ci_high: 0.876,
  note: null,
}

const unmeasured = {
  value: null,
  unit: null,
  provenance: 'derived',
  ci_low: null,
  ci_high: null,
  note: 'no evaluation set was saved with this checkpoint',
}

describe('quantitySchema', () => {
  it('accepts a measured value', () => {
    expect(quantitySchema.parse(measured).value).toBe(0.806)
  })

  it('accepts a null value when it says why', () => {
    const parsed = quantitySchema.parse(unmeasured)
    expect(parsed.value).toBeNull()
    expect(parsed.note).toContain('no evaluation set')
  })

  it('rejects a null value with no explanation', () => {
    // Otherwise "not measured" is indistinguishable from a bug.
    expect(() => quantitySchema.parse({ ...unmeasured, note: null })).toThrow()
  })

  it('still rejects a missing provenance', () => {
    expect(() => quantitySchema.parse({ ...measured, provenance: undefined })).toThrow()
  })
})

describe('asPercent', () => {
  it('formats a value', () => {
    expect(asPercent({ value: 0.806 })).toBe('80.6%')
    expect(asPercent({ value: 0.0105 }, 2)).toBe('1.05%')
  })

  it('says so rather than printing a figure for nothing', () => {
    // The bug this prevents: "NaN%" or, worse, "0.0%" standing in for unknown.
    expect(asPercent({ value: null })).toBe(NOT_MEASURED)
    expect(asPercent({ value: null })).not.toContain('0')
  })
})

describe('requireValue', () => {
  it('returns the value when there is one', () => {
    expect(requireValue({ value: 0.88 }, 'tanimoto AUC')).toBe(0.88)
  })

  it('throws rather than letting a substituted number into a comparison', () => {
    expect(() => requireValue({ value: null }, 'tanimoto AUC')).toThrow(/tanimoto AUC/)
  })
})
