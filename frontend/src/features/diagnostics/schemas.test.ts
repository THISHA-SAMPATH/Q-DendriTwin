/**
 * Schemas and the honesty rules that depend on them, against captured
 * responses from the real models.
 */

import { describe, expect, it } from 'vitest'

import benign from './__fixtures__/analysis-benign.json'
import malignant from './__fixtures__/analysis-malignant.json'
import noLesion from './__fixtures__/analysis-no-lesion.json'
import normal from './__fixtures__/analysis-normal.json'
import { analysisEnvelope } from './schemas'

const parse = (fixture: unknown) => analysisEnvelope.parse(fixture).data

describe('analysisEnvelope', () => {
  it.each([
    ['benign', benign],
    ['malignant', malignant],
    ['normal', normal],
    ['no lesion', noLesion],
  ])('parses the %s response', (_name, fixture) => {
    expect(() => analysisEnvelope.parse(fixture)).not.toThrow()
  })

  it('renames snake_case to this codebase casing', () => {
    const data = parse(benign)
    expect(data.anyRuleFired).toBe(false)
    expect(data.segmentation.areaPx.value).toBeGreaterThan(0)
    expect(data.cohort.baseRate.value).toBeGreaterThan(0)
  })

  it('rejects an outcome outside the closed set', () => {
    const broken = structuredClone(benign) as unknown as { data: { outcome: string } }
    broken.data.outcome = 'probably_fine'
    expect(() => analysisEnvelope.parse(broken)).toThrow()
  })

  it('rejects a quantity that lost its provenance', () => {
    const broken = structuredClone(benign) as unknown as {
      data: { segmentation: { area_px: Record<string, unknown> } }
    }
    delete broken.data.segmentation.area_px.provenance
    expect(() => analysisEnvelope.parse(broken)).toThrow()
  })
})

describe('what the API refuses to claim', () => {
  it('runs no classifier when nothing was localised', () => {
    const data = parse(noLesion)
    expect(data.outcome).toBe('no_lesion_localised')
    expect(data.classification).toBeNull()
    expect(data.rules).toEqual([])
    expect(data.features).toBeNull()
  })

  it('offers no mask when nothing was localised', () => {
    expect(parse(noLesion).segmentation.maskUrl).toBeNull()
  })

  it('says an empty mask is not evidence of a normal scan', () => {
    expect(parse(noLesion).note).toContain('not evidence that the scan is normal')
  })

  it('never labels a per-image output as a probability of being correct', () => {
    for (const fixture of [benign, malignant, normal]) {
      const data = parse(fixture)
      expect(data.classification?.confidence.note).toContain(
        'not a probability of being right',
      )
    }
  })

  it('marks a rule that did not fire', () => {
    // The benign scan classifies at 0.998 with nothing explaining it.
    const data = parse(benign)
    expect(data.anyRuleFired).toBe(false)
    expect(data.rules.every((rule) => !rule.fired)).toBe(true)
    expect(data.note).toContain('offered as context')
  })

  it('marks a rule that did fire', () => {
    const data = parse(malignant)
    expect(data.anyRuleFired).toBe(true)
    expect(data.rules.some((rule) => rule.fired)).toBe(true)
  })

  it('labels the features once rather than not at all', () => {
    const data = parse(malignant)
    expect(data.featureProvenance).toBe('derived')
    expect(data.featureScaling).toContain('not a physical measurement')
    expect(Object.keys(data.features ?? {}).length).toBeGreaterThan(10)
  })
})

describe('the cohort that gives a per-image figure its scale', () => {
  it('rides along with every result, including the empty one', () => {
    for (const fixture of [benign, malignant, normal, noLesion]) {
      const cohort = parse(fixture).cohort
      expect(cohort.accuracy.provenance).toBe('measured')
      expect(cohort.accuracy.value).not.toBeNull()
      expect(cohort.accuracy.ciLow).toBeLessThan(cohort.accuracy.value!)
    }
  })

  it('reports the majority-class rate the accuracy has to beat', () => {
    const cohort = parse(benign).cohort
    expect(cohort.baseRate.value).toBeGreaterThan(0.5)
    expect(cohort.accuracy.value).toBeGreaterThan(cohort.baseRate.value!)
  })

  it('admits the mean Dice missed the target', () => {
    expect(parse(benign).cohort.diceMean.value).toBeLessThan(0.75)
  })

  it('admits the rules explain a minority of decisions', () => {
    expect(parse(benign).cohort.ruleFidelityCapped.value).toBeLessThan(0.5)
  })

  it('reports that a lesion-free scan is still marked', () => {
    expect(parse(normal).cohort.normalFalsePositiveArea.value).toBeGreaterThan(0)
  })
})

describe('the lesion-free scan', () => {
  it('is still classified, which is the gap this module has', () => {
    // BUSI "normal" scans contain no lesion. The model has no way to say so,
    // and this fixture records what it does instead. If this starts failing,
    // Module 1 gained a no-lesion path and the docs need updating.
    const data = parse(normal)
    expect(data.outcome).toBe('classified')
    expect(data.segmentation.areaPx.value).toBeGreaterThan(0)
    expect(data.classification?.label).toBe('suspicious')
  })
})
