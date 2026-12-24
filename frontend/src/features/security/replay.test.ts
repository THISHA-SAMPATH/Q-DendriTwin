/**
 * Who was refused, and what the replay says about it.
 *
 * The failure these guard against is the quiet one: a replay that marks the
 * wrong hospital, or draws a clean round where the record says someone was
 * turned away, still looks like a working animation.
 */

import { describe, expect, it } from 'vitest'

import { bytesThrough, clientLabels, clientsInRound, metricPosition } from './replay'
import type { Progression, RoundPoint } from './schemas'

const q = (value: number, unit = '') => ({
  value,
  unit,
  provenance: 'derived' as const,
  ciLow: null,
  ciHigh: null,
  note: null,
})

const round = (over: Partial<RoundPoint> = {}): RoundPoint => ({
  index: 0,
  acceptedClients: q(3, 'clients'),
  rejectedClients: q(0, 'clients'),
  globalMetric: q(0.84, 'ROC AUC'),
  bytesTransferred: q(504, 'bytes'),
  rejectedReasons: [],
  ...over,
})

const NAMES = ['hospital-A', 'hospital-B', 'hospital-C']

describe('who was refused', () => {
  it('accepts everyone when the record lists no refusals', () => {
    const { clients, unattributed } = clientsInRound(NAMES, round())
    expect(clients.every((c) => !c.refused)).toBe(true)
    expect(unattributed).toBe(0)
  })

  it('refuses exactly the client the record names', () => {
    const { clients } = clientsInRound(
      NAMES,
      round({
        rejectedClients: q(1, 'clients'),
        rejectedReasons: ['hospital-B: refusing to derive a key from an aborted session'],
      }),
    )
    expect(clients.map((c) => c.refused)).toEqual([false, true, false])
  })

  it('carries the record\u2019s own reason rather than a paraphrase', () => {
    const text = 'hospital-B: refusing to derive a key (vacuous_decoy_bound)'
    const { clients } = clientsInRound(
      NAMES,
      round({ rejectedClients: q(1, 'clients'), rejectedReasons: [text] }),
    )
    expect(clients[1]?.reason).toBe(text)
    expect(clients[0]?.reason).toBeNull()
  })

  it('does not match a name that merely appears inside the text', () => {
    //: The record writes the owner first, as "hospital-B: ...". A reason that
    //: mentions another hospital later must not mark that one as refused.
    const { clients } = clientsInRound(
      NAMES,
      round({
        rejectedClients: q(1, 'clients'),
        rejectedReasons: ['hospital-B: diverged from hospital-A and hospital-C'],
      }),
    )
    expect(clients.map((c) => c.refused)).toEqual([false, true, false])
  })

  it('reports a refusal it cannot attribute instead of drawing a clean round', () => {
    //: The dangerous failure: the count says one was refused, the reasons name
    //: nobody we know, and the picture shows everyone getting through.
    const { clients, unattributed } = clientsInRound(
      NAMES,
      round({
        rejectedClients: q(1, 'clients'),
        rejectedReasons: ['hospital-Z: unknown to this drawing'],
      }),
    )
    expect(clients.every((c) => !c.refused)).toBe(true)
    expect(unattributed).toBe(1)
  })

  it('reports a refusal with no reason text at all', () => {
    const { unattributed } = clientsInRound(
      NAMES,
      round({ rejectedClients: q(2, 'clients'), rejectedReasons: [] }),
    )
    expect(unattributed).toBe(2)
  })
})

describe('client labels', () => {
  const progression = (over: Partial<Progression>): Progression =>
    ({
      eve: false,
      rounds: [round()],
      clientNames: [],
      nClients: q(3, 'clients'),
      source: 'recorded:m4_federated.json',
      note: '',
      ...over,
    }) as Progression

  it('uses the names the record gives', () => {
    expect(clientLabels(progression({ clientNames: NAMES }))).toEqual(NAMES)
  })

  it('numbers them rather than inventing names when the record has none', () => {
    //: "Client 2" is honest about knowing only the count. "hospital-B" when
    //: the record never said so is not.
    expect(clientLabels(progression({}))).toEqual(['Client 1', 'Client 2', 'Client 3'])
  })

  it('returns nothing when there are no clients at all', () => {
    expect(clientLabels(progression({ nClients: q(0, 'clients') }))).toEqual([])
  })
})

describe('metric position', () => {
  const rounds = [
    round({ index: 0, globalMetric: q(0.8, '') }),
    round({ index: 1, globalMetric: q(0.85, '') }),
    round({ index: 2, globalMetric: q(0.9, '') }),
  ]

  it('puts the lowest round at the bottom and the highest at the top', () => {
    expect(metricPosition(rounds, 0)).toBe(0)
    expect(metricPosition(rounds, 2)).toBe(1)
  })

  it('places a middle round proportionally', () => {
    expect(metricPosition(rounds, 1)).toBeCloseTo(0.5)
  })

  it('maps a flat run to the top instead of dividing by zero', () => {
    const flat = [round({ globalMetric: q(0.8, '') }), round({ globalMetric: q(0.8, '') })]
    expect(metricPosition(flat, 1)).toBe(1)
  })

  it('returns null when no round has a metric', () => {
    expect(metricPosition([round({ globalMetric: null })], 0)).toBeNull()
  })
})

describe('bytes transferred', () => {
  it('accumulates through the replayed rounds, inclusive', () => {
    const rounds = [round(), round(), round()]
    expect(bytesThrough(rounds, 0)).toBe(504)
    expect(bytesThrough(rounds, 2)).toBe(1512)
  })

  it('does not run past the end of the run', () => {
    expect(bytesThrough([round()], 9)).toBe(504)
  })
})
