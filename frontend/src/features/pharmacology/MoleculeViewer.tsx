/**
 * Ball-and-stick rendering of one recorded conformer.
 *
 * Built with instanced meshes rather than one mesh per atom. A 53-atom
 * molecule with 57 bonds would otherwise be 110 draw calls per frame on the
 * Intel integrated graphics this project targets; grouped by element it is
 * seven. The arithmetic deciding where each instance goes lives in
 * `molecule.ts`, where it can be tested without a WebGL context.
 *
 * `frameloop="demand"` throughout: a molecule that is not being dragged is a
 * still image, and spinning the GPU to redraw an unchanged one is the kind of
 * cost that does not show up until a laptop fan does.
 */

import { registerRenderer, unregisterRenderer } from '@/lib/glProbe'
import { OrbitControls } from '@react-three/drei'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'

import { RENDER_BUDGET } from '@/design/tokens'

import {
  boundingRadius,
  bondRadius,
  centroid,
  elementStyle,
  placeBond,
  type Vec3,
} from './molecule'
import type { Molecule } from './schemas'

/**
 * Enough segments to read as round at the size an atom is drawn, and no more.
 *
 * These were 16×12 spheres and capped 8-segment cylinders, with a comment
 * claiming the molecule stayed inside the 8,000-triangle budget Module 4
 * works to. It did not, and nothing tested it: a three.js sphere at w×h is
 * 2·w·(h−1) triangles, so BACE_45's 40 heavy atoms and 44 bonds came to
 * 14,080 + 1,408 = **15,488**, which is what `renderer.info` reported. On the
 * Intel HD 4600 this project targets, that viewport held 33.4ms per frame
 * while being orbited -- exactly two vsync intervals, so 29.9 FPS, against
 * the twin's 16.7ms on the same GPU. See ADR-0070 and E17.
 *
 * At 12×8 a sphere is 168 triangles. Bond caps are drawn inside the atom
 * spheres where nothing can see them, so the cylinders are open-ended now:
 * 12 triangles each instead of 32. 40·168 + 44·12 = 7,248, inside the budget,
 * and `molecule-budget.spec.ts` keeps it there.
 */
const SPHERE_SEGMENTS = [12, 8] as const
const CYLINDER_SEGMENTS = 6
/** Caps face the inside of an atom; drawing them is pure cost. */
const CYLINDER_OPEN_ENDED = true

/** The cylinder's own axis, which every bond transform rotates away from. */
const UP = new THREE.Vector3(0, 1, 0)

export function Atoms({
  molecule,
  centre,
  selected,
  onSelect,
}: {
  molecule: Molecule
  centre: Vec3
  selected: number | null
  onSelect: (index: number | null) => void
}) {
  // Grouped by element: one instanced mesh per element is one material and one
  // draw call, and the colour is a property of the element rather than of the
  // atom, so nothing is lost by the grouping.
  const groups = useMemo(() => {
    const byElement = new Map<string, number[]>()
    molecule.elements.forEach((symbol, index) => {
      const list = byElement.get(symbol)
      if (list) list.push(index)
      else byElement.set(symbol, [index])
    })
    return [...byElement.entries()]
  }, [molecule])

  return (
    <>
      {groups.map(([symbol, indices]) => (
        <AtomGroup
          key={symbol}
          symbol={symbol}
          indices={indices}
          molecule={molecule}
          centre={centre}
          selected={selected}
          onSelect={onSelect}
        />
      ))}
    </>
  )
}

function AtomGroup({
  symbol,
  indices,
  molecule,
  centre,
  selected,
  onSelect,
}: {
  symbol: string
  indices: number[]
  molecule: Molecule
  centre: Vec3
  selected: number | null
  onSelect: (index: number | null) => void
}) {
  const mesh = useRef<THREE.InstancedMesh>(null)
  const invalidate = useThree((state) => state.invalidate)
  const style = elementStyle(symbol)

  useEffect(() => {
    const instanced = mesh.current
    if (!instanced) return
    const matrix = new THREE.Matrix4()
    indices.forEach((atom, slot) => {
      const position = molecule.positions[atom]
      if (!position) return
      // The selected atom is grown rather than recoloured. Recolouring would
      // overwrite the one thing the colour already says -- which element this
      // is -- to carry a UI state, and element identity is the whole point of
      // CPK colouring.
      const scale = selected === atom ? 1.45 : 1
      matrix.makeScale(scale, scale, scale)
      matrix.setPosition(
        (position[0] ?? 0) - centre[0],
        (position[1] ?? 0) - centre[1],
        (position[2] ?? 0) - centre[2],
      )
      instanced.setMatrixAt(slot, matrix)
    })
    instanced.instanceMatrix.needsUpdate = true
    instanced.computeBoundingSphere()
    invalidate()
  }, [indices, molecule, centre, selected, invalidate])

  return (
    <instancedMesh
      ref={mesh}
      args={[undefined, undefined, indices.length]}
      onClick={(event) => {
        event.stopPropagation()
        const slot = event.instanceId
        if (slot === undefined) return
        const atom = indices[slot]
        if (atom !== undefined) onSelect(atom)
      }}
    >
      <sphereGeometry args={[style.radius, SPHERE_SEGMENTS[0], SPHERE_SEGMENTS[1]]} />
      <meshStandardMaterial color={style.color} roughness={0.45} metalness={0.05} />
    </instancedMesh>
  )
}

export function Bonds({ molecule, centre }: { molecule: Molecule; centre: Vec3 }) {
  const mesh = useRef<THREE.InstancedMesh>(null)
  const invalidate = useThree((state) => state.invalidate)

  const placements = useMemo(
    () =>
      molecule.bonds
        .map((bond) => {
          const [first, second, order] = bond
          if (first === undefined || second === undefined) return null
          const from = molecule.positions[first]
          const to = molecule.positions[second]
          if (!from || !to) return null
          return placeBond(from, to, order ?? 1)
        })
        .filter((bond) => bond !== null),
    [molecule],
  )

  useEffect(() => {
    const instanced = mesh.current
    if (!instanced) return
    const matrix = new THREE.Matrix4()
    const quaternion = new THREE.Quaternion()
    const direction = new THREE.Vector3()
    const scale = new THREE.Vector3()
    const position = new THREE.Vector3()

    placements.forEach((bond, slot) => {
      direction.set(...bond.direction)
      // The unit cylinder stands along +Y; this is the rotation that lays it
      // along the bond.
      quaternion.setFromUnitVectors(UP, direction)
      // Thickness scales X and Z, length scales Y. Radius 1 in the geometry so
      // one instanced mesh can carry every bond order.
      const thickness = bondRadius(bond.order)
      scale.set(thickness, bond.length, thickness)
      position.set(
        bond.midpoint[0] - centre[0],
        bond.midpoint[1] - centre[1],
        bond.midpoint[2] - centre[2],
      )
      matrix.compose(position, quaternion, scale)
      instanced.setMatrixAt(slot, matrix)
    })
    instanced.instanceMatrix.needsUpdate = true
    instanced.computeBoundingSphere()
    invalidate()
  }, [placements, centre, invalidate])

  if (placements.length === 0) return null

  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, placements.length]}>
      <cylinderGeometry
        args={[1, 1, 1, CYLINDER_SEGMENTS, 1, CYLINDER_OPEN_ENDED]}
      />
      <meshStandardMaterial color="#8d9499" roughness={0.6} metalness={0.05} />
    </instancedMesh>
  )
}

/**
 * A slow turn, so the shape reads as three-dimensional without being dragged.
 *
 * Off until a reader presses Rotate, and stoppable with the same control. That
 * ordering is why there is no `prefers-reduced-motion` check here: the setting
 * governs motion a reader did not ask for, and nothing in this viewport moves
 * until they ask. A check would override an explicit press with a general
 * preference, which is the wrong way round.
 *
 * Nothing else in this module animates, so there is no unprompted motion for
 * the setting to suppress.
 */
function Spin({ on }: { on: boolean }) {
  const camera = useThree((state) => state.camera)
  const invalidate = useThree((state) => state.invalidate)

  useFrame((_, delta) => {
    if (!on) return
    //: Rotating the camera rather than the molecule keeps the atom positions
    //: untouched, so a selection stays on the atom it was made on.
    const angle = delta * 0.25
    const x = camera.position.x * Math.cos(angle) - camera.position.z * Math.sin(angle)
    const z = camera.position.x * Math.sin(angle) + camera.position.z * Math.cos(angle)
    camera.position.set(x, camera.position.y, z)
    camera.lookAt(0, 0, 0)
    invalidate()
  })

  return null
}

function Rig({ radius }: { radius: number }) {
  const camera = useThree((state) => state.camera)
  const placed = useRef(0)

  useEffect(() => {
    if (placed.current === radius) return
    // Far enough that the whole molecule fits with room to spare, on a
    // three-quarter axis so the depth is visible from the first frame.
    const distance = radius * 3.2
    camera.position.set(distance * 0.4, distance * 0.35, distance * 0.85)
    camera.lookAt(0, 0, 0)
    placed.current = radius
  }, [camera, radius])

  return null
}

export function MoleculeViewer({
  molecule,
  selected,
  onSelect,
  spinning,
  description,
  probeId = 'molecule',
}: {
  molecule: Molecule
  selected: number | null
  onSelect: (index: number | null) => void
  spinning: boolean
  description: string
  /*
   * Which slot this viewer takes in the dev-only GL registry. It needs to be
   * given when two viewers are on screen at once: both used to register as
   * 'molecule', so the second overwrote the first, and whichever unmounted
   * first unregistered the survivor's entry along with its own.
   */
  probeId?: string
}) {

  //: Dev-only bookkeeping (see lib/glProbe). The renderer is gone once this
  //: unmounts, so the entry has to go with it or a disposed viewport reads
  //: as a live one holding zero geometries.
  useEffect(() => () => unregisterRenderer(probeId), [probeId])
  const centre = useMemo(() => centroid(molecule.positions), [molecule])
  const radius = useMemo(
    () => boundingRadius(molecule.positions, centre),
    [molecule, centre],
  )

  return (
    <figure className="relative m-0 h-full min-h-56 w-full overflow-hidden rounded-sm border border-well-border bg-well">
      {/* Hidden from assistive technology, described by the figcaption: a
          WebGL canvas announces as an empty graphic, and the structure's
          content is carried by the figures and the atom list beside it. */}
      <div aria-hidden className="h-full w-full">
        <Canvas
          onCreated={({ gl }) => registerRenderer(probeId, gl)}
          frameloop="demand"
          dpr={RENDER_BUDGET.maxDevicePixelRatio}
          gl={{
            antialias: RENDER_BUDGET.antialias,
            powerPreference: 'low-power',
            alpha: true,
          }}
          camera={{ fov: 35, near: 0.1, far: 1000, position: [0, 0, 10] }}
          fallback={
            <p className="p-4 text-xs text-ink-2">
              This browser could not create a WebGL context, so the structure
              cannot be drawn. The formula and descriptors beside it describe
              the same molecule.
            </p>
          }
        >
          <Rig radius={radius} />
          <Spin on={spinning} />
          <OrbitControls enablePan={false} enableDamping={false} makeDefault />
          {/* Element colour is the identification here -- red is oxygen, blue
              is nitrogen -- so washing it out costs information, not just
              looks. The previous rig summed to 3.7 at the lit face, which
              carried the CPK colours most of the way to white: oxygen read as
              pale salmon. Spheres keep slightly more ambient than the twin's
              flat facets do, because a curved terminator goes dead black
              without it. See ADR-0069. */}
          <ambientLight intensity={0.35} />
          <directionalLight position={[4, 6, 8]} intensity={1.5} />
          <directionalLight position={[-6, -2, -4]} intensity={0.4} />

          {/* Clicking past the atoms clears the selection. */}
          <mesh position={[0, 0, -radius * 6]} onClick={() => onSelect(null)} visible={false}>
            <planeGeometry args={[radius * 40, radius * 40]} />
          </mesh>

          <Bonds molecule={molecule} centre={centre} />
          <Atoms
            molecule={molecule}
            centre={centre}
            selected={selected}
            onSelect={onSelect}
          />
        </Canvas>
      </div>

      <figcaption className="sr-only">{description}</figcaption>

      <p className="pointer-events-none absolute bottom-1.5 left-2 m-0 text-[10px] text-well-ink-2">
        Drag to rotate · scroll to zoom · click an atom
      </p>
    </figure>
  )
}
