/**
 * Contract tests for the Module 2 schemas.
 *
 * The fixtures are real responses, captured from the API running with real
 * adapters — not hand-written objects. A hand-written fixture only proves the
 * schema agrees with my idea of the response, which is the thing most likely to
 * be wrong. These catch the drift that matters: a renamed field, a changed
 * provenance label, a number that stops being a `Quantity`.
 */

import { describe, expect, it } from 'vitest'

import federatedRound from './__fixtures__/federated-round.json'
import keyRateCurve from './__fixtures__/key-rate-curve.json'
import sessionPns from './__fixtures__/session-pns.json'
import {
  federatedRoundEnvelope,
  keyRateCurveEnvelope,
  qkdSessionEnvelope,
} from './schemas'

/**
 * Deep-clone the session fixture and damage its `qber` quantity.
 *
 * Typed as a loose record on purpose: the point is to produce a body the schema
 * must REJECT, so it cannot be typed as a valid response.
 */
function mutateQber(
  damage: (qber: Record<string, unknown>) => void,
): unknown {
  const clone = structuredClone(sessionPns) as unknown as {
    data: { qber: Record<string, unknown> }
  }
  damage(clone.data.qber)
  return clone
}

describe('the QKD session schema', () => {
  it('parses a real response from the API', () => {
    expect(qkdSessionEnvelope.safeParse(sessionPns).success).toBe(true)
  })

  it('renames the API snake_case fields to this codebase camelCase', () => {
    const { data } = qkdSessionEnvelope.parse(sessionPns)
    expect(data.keyRate).toBeDefined()
    expect(data.missedByQberRule).toBe(true)
    expect(data.qberRuleWouldAbort).toBe(false)
    expect(data.pnsFlagged).toBe(true)
  })

  it('preserves the photon-number-splitting signature', () => {
    // The whole reason this panel exists: QBER below the threshold, session
    // rejected anyway. If this ever flips, either the physics changed or the
    // API stopped reporting the two criteria separately.
    const { data } = qkdSessionEnvelope.parse(sessionPns)
    expect(data.qber.value).toBeLessThan(0.11)
    expect(data.aborted).toBe(true)
    expect(data.secure).toBe(false)
  })

  it('labels every quantity it renders', () => {
    const { data } = qkdSessionEnvelope.parse(sessionPns)
    for (const quantity of [data.qber, data.keyRate, data.y1Lower, data.e1Upper]) {
      expect(quantity.provenance).toBe('simulated')
    }
  })

  it('carries the run that produced it, for traceability', () => {
    const { run } = qkdSessionEnvelope.parse(sessionPns)
    expect(run.runId).toMatch(/[0-9a-f-]{36}/)
    expect(run.seed).toBeTypeOf('number')
  })

  it('rejects a body whose quantity has no provenance', () => {
    const broken = mutateQber((qber) => {
      delete qber.provenance
    })
    expect(qkdSessionEnvelope.safeParse(broken).success).toBe(false)
  })

  it('rejects an unrecognised provenance label rather than passing it through', () => {
    const broken = mutateQber((qber) => {
      qber.provenance = 'measured-ish'
    })
    expect(qkdSessionEnvelope.safeParse(broken).success).toBe(false)
  })
})

describe('the key-rate curve schema', () => {
  it('parses a real response from the API', () => {
    expect(keyRateCurveEnvelope.safeParse(keyRateCurve).success).toBe(true)
  })

  it('reports a cutoff where QBER is still below the blueprint threshold', () => {
    const { data } = keyRateCurveEnvelope.parse(keyRateCurve)
    expect(data.qberAtCutoff).not.toBeNull()
    expect(data.qberAtCutoff!.value).toBeLessThan(0.11)
    expect(data.cutoffLowKm!.value).toBeLessThan(data.cutoffHighKm!.value!)
  })

  it('gives the chart at least one secure point to draw', () => {
    const { data } = keyRateCurveEnvelope.parse(keyRateCurve)
    expect(data.points.filter((point) => point.secure).length).toBeGreaterThan(1)
  })
})

describe('the federated round schema', () => {
  it('parses a real response from the API', () => {
    expect(federatedRoundEnvelope.safeParse(federatedRound).success).toBe(true)
  })

  it('names where the figures came from, since they are recorded not live', () => {
    const { data } = federatedRoundEnvelope.parse(federatedRound)
    expect(data.source).toContain('recorded:')
  })

  it('reports the rejected client and why', () => {
    const { data } = federatedRoundEnvelope.parse(federatedRound)
    expect(data.rejectedClients.value).toBeGreaterThan(0)
    expect(data.rejectedReasons.length).toBeGreaterThan(0)
  })

  it('labels accuracy as derived, not simulated — it comes from real scans', () => {
    const { data } = federatedRoundEnvelope.parse(federatedRound)
    expect(data.globalMetric?.provenance).toBe('derived')
  })
})
