/**
 * The schemas, checked against responses the real API actually produced.
 *
 * The fixtures in `__fixtures__/` were captured from the live endpoints backed
 * by the recorded experiment, not written by hand, so a field the backend
 * renames fails here instead of blanking a figure on screen.
 */

import { describe, expect, it } from 'vitest'

import benchmarkFixture from './__fixtures__/benchmark.json'
import rankingQuantum from './__fixtures__/ranking-quantum.json'
import rankingTanimoto from './__fixtures__/ranking-tanimoto.json'
import { benchmarkEnvelope, screeningEnvelope } from './schemas'
import { armVerdict } from './verdict'

/**
 * A copy of the quantum ranking with its accuracy quantity tampered with.
 *
 * Typed through `unknown` on purpose: the point is to build a response the
 * schema must reject, so it cannot also satisfy the schema's own output type.
 */
function mutateRocAuc(mutate: (quantity: Record<string, unknown>) => void): unknown {
  const broken = structuredClone(rankingQuantum) as unknown as {
    data: { roc_auc: Record<string, unknown> }
  }
  mutate(broken.data.roc_auc)
  return broken
}

describe('screeningEnvelope', () => {
  it('parses a real quantum ranking', () => {
    expect(() => screeningEnvelope.parse(rankingQuantum)).not.toThrow()
  })

  it('parses a real ranking from a backend that uses no qubits', () => {
    expect(() => screeningEnvelope.parse(rankingTanimoto)).not.toThrow()
  })

  it('renames snake_case to this codebase casing', () => {
    const { data } = screeningEnvelope.parse(rankingQuantum)
    expect(data.nCandidates.value).toBeGreaterThan(0)
    expect(data.rocAuc.ciLow).toBeLessThan(data.rocAuc.value!)
    expect(data.compounds[0]!.sourceId).toMatch(/^BACE_/)
  })

  it('keeps the measured label on every compound', () => {
    // Without it the ranking cannot be checked, only believed.
    const { data } = screeningEnvelope.parse(rankingQuantum)
    expect(data.compounds.every((c) => c.knownLabel === 0 || c.knownLabel === 1)).toBe(
      true,
    )
  })

  it('reports no qubits for a backend that does not compress', () => {
    const { data } = screeningEnvelope.parse(rankingTanimoto)
    expect(data.nQubits).toBeNull()
    expect(data.pcaExplainedVariance).toBeNull()
  })

  it('keeps the provenance label on the accuracy', () => {
    const { data } = screeningEnvelope.parse(rankingQuantum)
    expect(data.rocAuc.provenance).toBe('derived')
  })

  it('rejects a response whose quantity lost its provenance', () => {
    const broken = mutateRocAuc((q) => delete q.provenance)
    expect(() => screeningEnvelope.parse(broken)).toThrow()
  })

  it('rejects an unknown provenance rather than passing it through', () => {
    const broken = mutateRocAuc((q) => {
      q.provenance = 'measured_probably'
    })
    expect(() => screeningEnvelope.parse(broken)).toThrow()
  })
})

describe('benchmarkEnvelope', () => {
  it('parses the real benchmark', () => {
    expect(() => benchmarkEnvelope.parse(benchmarkFixture)).not.toThrow()
  })

  it('carries all four arms at every training size', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    for (const point of data.points) {
      expect(point.arms.map((a) => a.arm).sort()).toEqual([
        'linear',
        'quantum',
        'rbf',
        'tanimoto',
      ])
    }
  })

  it('averages every arm over more than one split', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    expect(data.points.every((p) => p.arms.every((a) => a.nSplits > 1))).toBe(true)
  })

  it('discloses what the compression discarded', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    expect(data.pcaExplainedVariance.value).toBeGreaterThan(0)
    expect(data.pcaExplainedVariance.value).toBeLessThan(1)
  })

  it('names its recorded source', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    expect(data.source).toMatch(/^recorded:/)
  })
})

describe('armVerdict', () => {
  it('finds the quantum arm beaten at every training size', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    const verdict = armVerdict(data)
    expect(verdict.sizes).toBe(5)
    expect(verdict.lostAt).toBe(verdict.sizes)
  })

  it('reports the gap at both ends of the training ladder', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    const verdict = armVerdict(data)
    expect(verdict.smallest).toBe(Math.min(...data.points.map((p) => p.nTrain)))
    expect(verdict.largest).toBe(Math.max(...data.points.map((p) => p.nTrain)))
  })

  it('finds the deficit narrowing as training data grows', () => {
    // The finding that contradicts the small-data premise: the quantum kernel
    // is relatively WORST where data is scarcest. If a future result reverses
    // this, the test fails and the panel's claim with it.
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    const verdict = armVerdict(data)
    expect(verdict.gapAtSmallest).toBeGreaterThan(verdict.gapAtLargest)
    expect(verdict.gapAtLargest).toBeGreaterThan(0)
  })

  it('reports a mixed result when the quantum arm wins somewhere', () => {
    const { data } = benchmarkEnvelope.parse(benchmarkFixture)
    const doctored = structuredClone(data)
    const quantum = doctored.points[0]!.arms.find((a) => a.arm === 'quantum')!
    quantum.meanRocAuc = { ...quantum.meanRocAuc, value: 0.99 }
    expect(armVerdict(doctored).lostAt).toBe(data.points.length - 1)
  })
})
