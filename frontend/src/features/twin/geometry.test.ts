/**
 * The Three.js side of the twin.
 *
 * jsdom has no WebGL context, so nothing here renders. What is testable is
 * everything that happens before the GPU: the attributes a geometry ends up
 * with, and the camera framing — which is the piece that fails quietly, because
 * a wrong distance shows a lesion as either a dot or an off-screen wall and
 * both look like "the twin is broken" rather than "the arithmetic is wrong".
 */

import { describe, expect, it } from 'vitest'

import { buildGeometry, framing, regionCentroid } from './geometry'
import { meshSchema, type MeshRegion } from './schemas'

import meshFixture from './__fixtures__/mesh.json'

const mesh = meshSchema.parse(meshFixture)
const region = mesh.regions[0]!

/** A flat square of side `size`, centred on the origin, as a fake region. */
function square(size: number, centre: [number, number, number] = [0, 0, 0]): MeshRegion {
  const half = size / 2
  const [cx, cy, cz] = centre
  return {
    areaPx: 1,
    positions: Float32Array.from([
      cx - half, cy - half, cz,
      cx + half, cy - half, cz,
      cx + half, cy + half, cz,
      cx - half, cy + half, cz,
    ]),
    normals: Float32Array.from([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]),
    indices: Uint32Array.from([0, 1, 2, 0, 2, 3]),
    curvature: Float32Array.from([0, 0, 0, 0]),
  }
}

describe('building a geometry from buffers', () => {
  it('sets every attribute the material needs', () => {
    const geometry = buildGeometry(region, mesh.curvatureReference)
    expect(geometry.getAttribute('position')).toBeTruthy()
    expect(geometry.getAttribute('normal')).toBeTruthy()
    expect(geometry.getAttribute('color')).toBeTruthy()
    expect(geometry.getIndex()).toBeTruthy()
  })

  it('gives one colour per vertex', () => {
    const geometry = buildGeometry(region, mesh.curvatureReference)
    expect(geometry.getAttribute('color').count).toBe(geometry.getAttribute('position').count)
  })

  it('computes a bounding sphere, without which the mesh is frustum-culled', () => {
    const geometry = buildGeometry(region, mesh.curvatureReference)
    expect(geometry.boundingSphere).not.toBeNull()
    expect(geometry.boundingSphere!.radius).toBeGreaterThan(0)
  })

  it('keeps the triangle count the backend reported', () => {
    const geometry = buildGeometry(region, mesh.curvatureReference)
    expect(geometry.getIndex()!.count / 3).toBe(region.indices.length / 3)
  })
})

describe('framing the camera', () => {
  it('centres on the geometry, not on the frame origin', () => {
    const view = framing([square(0.2, [0.3, -0.2, 0])])
    expect(view.centre[0]).toBeCloseTo(0.3)
    expect(view.centre[1]).toBeCloseTo(-0.2)
  })

  it('pulls further back for a larger lesion', () => {
    const small = framing([square(0.1)])
    const large = framing([square(0.4)])
    expect(large.distance).toBeGreaterThan(small.distance)
  })

  it('scales the distance with the extent', () => {
    const single = framing([square(0.1)])
    const double = framing([square(0.2)])
    expect(double.distance / single.distance).toBeCloseTo(2, 1)
  })

  it('spans every region, not just the first', () => {
    const view = framing([square(0.1, [-0.4, 0, 0]), square(0.1, [0.4, 0, 0])])
    expect(view.centre[0]).toBeCloseTo(0)
    expect(view.distance).toBeGreaterThan(framing([square(0.1)]).distance)
  })

  it('fits the height on a wide viewport and the width on a tall one', () => {
    const wide = framing([square(0.3)], 35, 4.5)
    const tall = framing([square(0.3)], 35, 0.4)
    // A tall, narrow viewport is constrained by its width, so the camera has to
    // sit further back than for a wide one of the same height.
    expect(tall.distance).toBeGreaterThan(wide.distance)
  })

  it('does not move the camera closer as a viewport gets wider than square', () => {
    const squareView = framing([square(0.3)], 35, 1)
    const wide = framing([square(0.3)], 35, 4.5)
    expect(wide.distance).toBeCloseTo(squareView.distance, 6)
  })

  it('fits the enclosing sphere, so a rotated lesion does not overflow', () => {
    const view = framing([square(0.4)], 35, 1)
    const halfFov = Math.tan((35 * Math.PI) / 180 / 2)
    const visibleHalfHeight = view.distance * halfFov
    expect(visibleHalfHeight).toBeGreaterThanOrEqual(view.radius)
  })

  it('falls back to a usable camera when there is nothing to frame', () => {
    const view = framing([])
    expect(view.distance).toBeGreaterThan(0)
    expect(view.centre).toEqual([0, 0, 0])
  })

  it('does not divide by zero on a degenerate region', () => {
    const view = framing([square(0)])
    expect(Number.isFinite(view.distance)).toBe(true)
    expect(view.distance).toBeGreaterThan(0)
  })

  it('frames a real lesion inside a sane distance', () => {
    const view = framing(mesh.regions)
    expect(view.distance).toBeGreaterThan(0)
    expect(view.distance).toBeLessThan(10)
  })
})

describe('regionCentroid', () => {
  function withPositions(positions: number[]) {
    return {
      areaPx: 1,
      positions: Float32Array.from(positions),
      normals: Float32Array.from(positions),
      indices: Uint32Array.from([0, 1, 2]),
      curvature: Float32Array.from(positions.slice(0, positions.length / 3)),
    } as unknown as MeshRegion
  }

  it('averages the vertices', () => {
    const centre = regionCentroid(withPositions([0, 0, 0, 2, 0, 0, 0, 2, 0, 2, 2, 0]))
    expect(centre).toEqual([1, 1, 0])
  })

  it('is pulled towards where the vertices are, not the bounding box centre', () => {
    /*
     * Three vertices bunched at one end and one at the other. The box centre
     * is 1.5; the vertex mean is 0.75, which is where the surface is. A label
     * at the box centre would sit in empty space.
     */
    const centre = regionCentroid(withPositions([0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0]))
    expect(centre[0]).toBeCloseTo(0.75, 6)
  })

  it('does not divide by zero on a region with no vertices', () => {
    expect(regionCentroid(withPositions([]))).toEqual([0, 0, 0])
  })
})
