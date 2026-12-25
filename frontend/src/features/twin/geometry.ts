/**
 * Buffers to renderable geometry, and curvature to colour.
 *
 * Kept as plain functions rather than inside the viewer component so the part
 * that can be wrong in a quiet way — the bounding box the camera is framed
 * from — can be tested without a WebGL context, which jsdom does not have.
 *
 * Everything in here imports Three.js, so everything in here is reachable only
 * from the lazily loaded viewer. The colour ramp lives in `ramp.ts` instead,
 * because the legend needs it on first paint; see that file for why that
 * matters.
 */

import * as THREE from 'three'

import type { ThemeName } from '@/design/useTheme'

import { curvatureColours, irregularColour, smoothColour } from './ramp'
import type { MeshRegion } from './schemas'

/**
 * A region's buffers as a `BufferGeometry`.
 *
 * Built imperatively rather than with `<bufferAttribute attach=...>` JSX: the
 * attach strings are not type-checked, so a typo there produces geometry with a
 * missing attribute and a blank viewport, which is exactly the class of failure
 * this module is arranged to avoid.
 */
export function buildGeometry(
  region: MeshRegion,
  reference: number,
  theme: ThemeName = 'dark',
): THREE.BufferGeometry {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(region.positions, 3))
  geometry.setAttribute('normal', new THREE.BufferAttribute(region.normals, 3))
  geometry.setAttribute(
    'color',
    new THREE.BufferAttribute(
      curvatureColours(
        region.curvature,
        reference,
        smoothColour(theme),
        irregularColour(theme),
      ),
      3,
    ),
  )
  geometry.setIndex(new THREE.BufferAttribute(region.indices, 1))
  geometry.computeBoundingSphere()
  return geometry
}

export interface Framing {
  /** Centre of everything rendered, in world units. */
  centre: [number, number, number]
  /** Radius of the sphere enclosing it, so framing does not depend on rotation. */
  radius: number
  /** Camera distance that fits that sphere in the viewport, with a little air. */
  distance: number
}

/** Air left around the geometry, as a multiple of the fitted distance. */
const MARGIN = 1.15

/**
 * Where to put the camera so the lesion fills the viewport.
 *
 * Two things this has to get right, and both were wrong first time.
 *
 * **Aspect.** The twin panel is wide and short — around 1000x220 on a 1024px
 * viewport. A distance fitted to the vertical field of view alone left the
 * lesion a sixth of the height with 800px of black either side. The horizontal
 * field is the vertical one widened by the aspect ratio, so the binding
 * constraint on a letterbox viewport is the height, and fitting to the larger
 * of the two distances is what actually fills the frame.
 *
 * **Rotation.** The user can turn the object. Fitting the bounding *box* means
 * a lesion that fits face-on overflows once its diagonal faces the camera, so
 * this fits the enclosing sphere instead and needs no fudge factor for it.
 *
 * Lesions vary from under 1% to around 35% of a frame's area, so a fixed camera
 * either loses the small ones to a few pixels or crops the large ones. Zooming
 * to fill is the right trade, but it costs the viewer any sense of scale: the
 * frame outline is drawn, and for a small lesion it is outside the view. The
 * panel therefore reports the share of the frame as a figure, which is the only
 * honest way to tell a 0.6% region from a 26% one here.
 */
export function framing(
  regions: MeshRegion[],
  fovDegrees = 35,
  aspect = 1,
): Framing {
  if (regions.length === 0) return { centre: [0, 0, 0], radius: 0.5, distance: 1.6 }

  const box = new THREE.Box3()
  const point = new THREE.Vector3()
  for (const region of regions) {
    for (let index = 0; index < region.positions.length; index += 3) {
      box.expandByPoint(
        point.set(
          region.positions[index] ?? 0,
          region.positions[index + 1] ?? 0,
          region.positions[index + 2] ?? 0,
        ),
      )
    }
  }

  const centre = box.getCenter(new THREE.Vector3())
  const size = box.getSize(new THREE.Vector3())
  const radius = Math.max(size.length() / 2, 1e-3)

  const halfVertical = Math.tan((fovDegrees * Math.PI) / 180 / 2)
  const halfHorizontal = halfVertical * Math.max(aspect, 1e-3)

  return {
    centre: [centre.x, centre.y, centre.z],
    radius,
    distance: Math.max(radius / halfVertical, radius / halfHorizontal) * MARGIN,
  }
}

/**
 * The mean of a region's vertices, as a point to anchor a label to.
 *
 * Deliberately the vertex mean rather than the centre of the bounding box. A
 * box centre for a crescent-shaped region lands in the concavity, outside the
 * solid, and a label floating beside the shape it names reads as pointing at
 * something else. The vertex mean is pulled towards where the surface actually
 * is.
 *
 * This is a position in the drawing, not a measurement of anything. It locates
 * a label and says nothing about where a lesion sits in a patient: the whole
 * third dimension of this geometry was added by the extrusion (ADR-0029).
 */
export function regionCentroid(region: MeshRegion): [number, number, number] {
  const vertices = region.positions.length / 3
  if (vertices === 0) return [0, 0, 0]

  let x = 0
  let y = 0
  let z = 0
  for (let index = 0; index < region.positions.length; index += 3) {
    x += region.positions[index] ?? 0
    y += region.positions[index + 1] ?? 0
    z += region.positions[index + 2] ?? 0
  }
  return [x / vertices, y / vertices, z / vertices]
}
