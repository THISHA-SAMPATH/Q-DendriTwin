/**
 * The report's contract.
 *
 * The fixtures are captured from the real API through TestClient, not written
 * by hand — a hand-written fixture tests the schema against the author's
 * memory of the backend rather than against the backend.
 */

import { describe, expect, it } from 'vitest'

import analysed from './__fixtures__/report-analysed.json'
import reconstructed from './__fixtures__/report-reconstructed.json'
import { reportEnvelope, reportSchema } from './schemas'

describe('parsing a session report', () => {
  it('accepts a report for a scan that has only been analysed', () => {
    const parsed = reportEnvelope.parse(analysed)
    expect(parsed.data.outcome).toBe('analysed')
    expect(parsed.data.twin.built).toBe(false)
  })

  it('accepts a report for a scan whose twin has been built', () => {
    const parsed = reportEnvelope.parse(reconstructed)
    expect(parsed.data.outcome).toBe('reconstructed')
    expect(parsed.data.twin.built).toBe(true)
  })

  it('camelizes the fields the panel reads', () => {
    const parsed = reportSchema.parse(reconstructed.data)
    expect(parsed.scan.mediaType).toBeTruthy()
    expect(parsed.scan.uploadedAt).toBeTruthy()
    expect(parsed.diagnostics.maskAvailable).toBe(true)
    expect(parsed.blueprintNote).toContain('not a pipeline')
  })

  it('truncates the digest to twelve characters', () => {
    const parsed = reportSchema.parse(reconstructed.data)
    expect(parsed.scan.digest).toHaveLength(12)
  })
})

describe('the link statuses are a closed set', () => {
  it('rejects a status the UI has no wording for', () => {
    const tampered = structuredClone(reconstructed.data) as Record<string, unknown>
    const links = tampered.links as Array<Record<string, unknown>>
    links[0]!.status = 'partial'

    // A third state would render as "No link" under a loose schema, silently
    // reporting a severed connection as the UI's default. Fail at the boundary.
    expect(() => reportSchema.parse(tampered)).toThrow()
  })

  it('rejects an outcome the panel has no pill for', () => {
    const tampered = structuredClone(reconstructed.data) as Record<string, unknown>
    tampered.outcome = 'probably_fine'
    expect(() => reportSchema.parse(tampered)).toThrow()
  })
})

describe('what the report must keep saying', () => {
  it('states that exactly one module link is real', () => {
    const parsed = reportSchema.parse(reconstructed.data)
    const connected = parsed.links.filter((l) => l.status === 'connected')
    expect(connected).toHaveLength(1)
    expect(connected[0]).toMatchObject({
      source: 'dendritic_edge_ai',
      target: 'bio_digital_twin',
    })
  })

  it('keeps naming the BACE-1 mismatch on the screener link', () => {
    // The screener targets a beta-secretase studied in Alzheimer's disease; the
    // scans are breast ultrasound. If this assertion ever fails because the
    // wording was softened, the UI has started implying a therapeutic link.
    const parsed = reportSchema.parse(reconstructed.data)
    const link = parsed.links.find(
      (l) => l.source === 'dendritic_edge_ai' && l.target === 'molecular_screener',
    )
    expect(link?.status).toBe('not_connected')
    expect(link?.detail.toLowerCase()).toContain('bace-1')
    expect(link?.detail.toLowerCase()).toContain('breast ultrasound')
  })

  it('carries no compound data, so none can be read as a treatment', () => {
    // The word "compound" does appear — in the sentence explaining why none is
    // carried. What must not appear is compound *data*: a SMILES string, a
    // ranking, a score. Asserted against the keys and against the one shape a
    // SMILES string always has.
    const parsed = reportSchema.parse(reconstructed.data)
    const keys = Object.keys(parsed)
    expect(keys).not.toContain('compounds')
    expect(keys).not.toContain('screening')
    expect(keys).not.toContain('ranking')

    // And no field anywhere in the payload is named for compound data, which
    // is how one would arrive: a `smiles`, a `score`, a `rank`.
    const fields = new Set<string>()
    JSON.parse(JSON.stringify(reconstructed.data), (key: string, value: unknown) => {
      fields.add(key.toLowerCase())
      return value
    })
    // `target` is excluded deliberately: it is a link's endpoint here.
    for (const banned of ['smiles', 'score', 'rank', 'compounds']) {
      expect(fields).not.toContain(banned)
    }
  })

  it('carries the platform disclaimer', () => {
    const parsed = reportSchema.parse(reconstructed.data)
    expect(parsed.disclaimer).toContain('not a medical device')
  })
})
