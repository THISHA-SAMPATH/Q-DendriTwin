/**
 * The twin schemas, against fixtures captured from the real API.
 *
 * The buffer checks are the point. A malformed index is not a type error and
 * WebGL does not raise on one — it draws nothing, or draws a spike to the
 * origin, and the console reports only that an attribute is out of range. So
 * the schema refuses the response instead, and the panel shows the error.
 */

import { describe, expect, it } from 'vitest'

import { meshSchema, twinEnvelope } from './schemas'

import mesh from './__fixtures__/mesh.json'
import noGeometry from './__fixtures__/twin-no-geometry.json'
import reconstructed from './__fixtures__/twin-reconstructed.json'

/** A deep clone, so one test's mutation cannot reach another's fixture. */
function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

describe('the reconstruction envelope', () => {
  it('parses a real reconstruction', () => {
    const parsed = twinEnvelope.parse(reconstructed)
    expect(parsed.data.outcome).toBe('reconstructed')
    expect(parsed.data.geometry).not.toBeNull()
    expect(parsed.data.meshUrl).toMatch(/^\/api\/twin\//)
  })

  it('parses a scan with nothing to render', () => {
    const parsed = twinEnvelope.parse(noGeometry)
    expect(parsed.data.outcome).toBe('no_geometry')
    expect(parsed.data.geometry).toBeNull()
    expect(parsed.data.curvature).toBeNull()
    expect(parsed.data.meshUrl).toBeNull()
  })

  it('keeps the depth labelled illustrative', () => {
    const parsed = twinEnvelope.parse(reconstructed)
    expect(parsed.data.geometry?.thickness.provenance).toBe('illustrative')
  })

  it('keeps curvature labelled derived, because the outline is real', () => {
    const parsed = twinEnvelope.parse(reconstructed)
    expect(parsed.data.curvature?.reference.provenance).toBe('derived')
  })

  it('rejects an outcome it does not know', () => {
    const broken = clone(reconstructed) as { data: { outcome: string } }
    broken.data.outcome = 'probably_fine'
    expect(() => twinEnvelope.parse(broken)).toThrow()
  })

  it('rejects an unlabelled number where a quantity belongs', () => {
    const broken = clone(reconstructed) as { data: { geometry: { triangles: unknown } } }
    broken.data.geometry.triangles = 2048
    expect(() => twinEnvelope.parse(broken)).toThrow()
  })
})

describe('the vertex buffers', () => {
  it('parses a real mesh into typed arrays', () => {
    const parsed = meshSchema.parse(mesh)
    expect(parsed.regions).toHaveLength(1)
    const region = parsed.regions[0]!
    expect(region.positions).toBeInstanceOf(Float32Array)
    expect(region.indices).toBeInstanceOf(Uint32Array)
    expect(region.positions.length / 3).toBe(region.curvature.length)
  })

  it('refuses an index that points past the end of the positions', () => {
    const broken = clone(mesh)
    const region = broken.regions[0]!
    region.indices[0] = region.positions.length // one past the last vertex
    expect(() => meshSchema.parse(broken)).toThrow(/not there/)
  })

  it('refuses positions that are not a whole number of points', () => {
    const broken = clone(mesh)
    broken.regions[0]!.positions.push(0.5)
    expect(() => meshSchema.parse(broken)).toThrow(/whole number/)
  })

  it('refuses a normal missing for a vertex', () => {
    const broken = clone(mesh)
    broken.regions[0]!.normals.splice(0, 3)
    expect(() => meshSchema.parse(broken)).toThrow(/one normal/)
  })

  it('refuses a curvature value missing for a vertex', () => {
    const broken = clone(mesh)
    broken.regions[0]!.curvature.pop()
    expect(() => meshSchema.parse(broken)).toThrow(/one curvature/)
  })

  it('refuses indices that do not come in threes', () => {
    const broken = clone(mesh)
    broken.regions[0]!.indices.pop()
    expect(() => meshSchema.parse(broken)).toThrow(/threes/)
  })

  it('refuses a negative index', () => {
    const broken = clone(mesh)
    broken.regions[0]!.indices[0] = -1
    expect(() => meshSchema.parse(broken)).toThrow()
  })
})
