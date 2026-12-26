/**
 * The WebGL half of the overview page. Loaded lazily by `Stage3D`, because
 * everything here pulls in Three.js and the headline should not wait for it.
 *
 * Geometry comes from the same functions the instrument uses, so the page
 * cannot draw a lesion or a molecule differently from the application.
 */

import { OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useMemo } from 'react'

import { RENDER_BUDGET } from '@/design/tokens'
import { boundingRadius, centroid } from '@/features/pharmacology/molecule'
import { Atoms, Bonds } from '@/features/pharmacology/MoleculeViewer'
import type { Molecule } from '@/features/pharmacology/schemas'
import { buildGeometry, framing } from '@/features/twin/geometry'
import type { Mesh } from '@/features/twin/schemas'
import { registerRenderer, unregisterRenderer } from '@/lib/glProbe'

export type StageContent =
  | { kind: 'lesion'; mesh: Mesh }
  | { kind: 'molecule'; molecule: Molecule }

const FOV = 32

/** Which way the camera looks from, per object. Normalised by `Fit`. */
const LESION_VIEW = [0.34, 0.52, 0.78] as const
const MOLECULE_VIEW = [0.42, 0.35, 0.85] as const

function Lesion({ mesh }: { mesh: Mesh }) {
  const geometries = useMemo(
    () => mesh.regions.map((r) => buildGeometry(r, mesh.curvatureReference, 'light')),
    [mesh],
  )
  useEffect(() => () => geometries.forEach((g) => g.dispose()), [geometries])
  const { centre } = useMemo(() => framing(mesh.regions, FOV), [mesh])

  return (
    <group position={[-centre[0], -centre[1], -centre[2]]}>
      {geometries.map((geometry) => (
        <mesh key={geometry.uuid} geometry={geometry}>
          <meshStandardMaterial vertexColors roughness={0.5} metalness={0} />
        </mesh>
      ))}
    </group>
  )
}

const ignoreSelection = () => {}

function Compound({ molecule }: { molecule: Molecule }) {
  const centre = useMemo(() => centroid(molecule.positions), [molecule])
  return (
    <>
      <Bonds molecule={molecule} centre={centre} />
      <Atoms
        molecule={molecule}
        centre={centre}
        selected={null}
        onSelect={ignoreSelection}
      />
    </>
  )
}

/**
 * Puts the camera where the object fits, at whatever shape the stage is.
 *
 * The first version computed one distance from the vertical field of view and
 * set it on the Canvas. That fits a landscape stage and crops a portrait one:
 * at 375px the stage is taller than it is wide, so the horizontal field is the
 * narrower of the two and the lesion ran off both sides. Fitting the smaller
 * half-angle fits both, and reading the size from the renderer means a reader
 * turning a phone gets a correct frame rather than the one the first paint
 * happened to need.
 */
function Fit({
  radius,
  direction,
  margin,
}: {
  radius: number
  direction: readonly [number, number, number]
  margin: number
}) {
  const camera = useThree((state) => state.camera)
  const size = useThree((state) => state.size)

  useEffect(() => {
    const aspect = size.height > 0 ? size.width / size.height : 1
    const halfVertical = (FOV * Math.PI) / 360
    const halfHorizontal = Math.atan(Math.tan(halfVertical) * aspect)
    const distance = (radius / Math.sin(Math.min(halfVertical, halfHorizontal))) * margin
    const length = Math.hypot(...direction) || 1
    camera.position.set(
      (direction[0] / length) * distance,
      (direction[1] / length) * distance,
      (direction[2] / length) * distance,
    )
    camera.near = distance / 100
    camera.far = distance * 10
    camera.lookAt(0, 0, 0)
    camera.updateProjectionMatrix()
  }, [camera, size, radius, direction, margin])

  return null
}

function radiusOf(content: StageContent): number {
  return content.kind === 'lesion'
    ? framing(content.mesh.regions, FOV).radius
    : boundingRadius(content.molecule.positions, centroid(content.molecule.positions))
}

export function LandingScene({
  content,
  moving,
  visible,
}: {
  content: StageContent
  moving: boolean
  visible: boolean
}) {
  const probe = `landing-${content.kind}`
  useEffect(() => () => unregisterRenderer(probe), [probe])

  const radius = useMemo(() => radiusOf(content), [content])
  /*
   * The bounding sphere, not the silhouette. A slab seen three-quarters on
   * projects to well under its own sphere, so fitting the sphere leaves the
   * object sitting small in the middle of the stage. The lesion is a flat
   * extrusion and takes the tighter margin; the molecule is roughly round and
   * needs the room its sphere asks for.
   */
  const lesion = content.kind === 'lesion'
  const margin = lesion ? 0.7 : 0.95
  //: A little higher for the lesion than for the molecule: its outline is the
  //: segmentation result and has to stay legible as a shape.
  const direction = lesion ? LESION_VIEW : MOLECULE_VIEW

  return (
    <Canvas
      onCreated={({ gl }) => registerRenderer(probe, gl)}
      //: Idle when scrolled away, so at most the object being looked at costs
      //: anything on integrated graphics.
      frameloop={visible ? (moving ? 'always' : 'demand') : 'never'}
      dpr={RENDER_BUDGET.maxDevicePixelRatio}
      gl={{
        antialias: RENDER_BUDGET.antialias,
        powerPreference: 'low-power',
        alpha: true,
      }}
      camera={{ fov: FOV }}
    >
      <Fit radius={radius} direction={direction} margin={margin} />
      {/* Summed to 3.15 in the first draft, which is the exact error ADR-0069
          records against the molecule viewer: past about 2, ACES tone mapping
          carries the lit face toward white and the curvature ramp stops being
          readable. The caption says the surface colour IS curvature, so a
          washed-out surface makes the caption untrue rather than merely dull.
          These sum to 1.95, with the fill kept weak so the shaded side still
          falls away. */}
      <ambientLight intensity={0.42} />
      {/* Raking, not frontal. A key above and behind the camera lit the slab's
          top face almost normal-on, which flattened the extrusion's stepped
          wall into one even field -- the staircase is the mask's own pixel
          quantisation and is worth seeing. Low and to the side, the same
          geometry throws the relief it actually has. */}
      <directionalLight position={[-4.2, 1.6, 3.4]} intensity={1.2} />
      <directionalLight position={[4, 2.4, -2.5]} intensity={0.33} />
      {content.kind === 'lesion' ? (
        <Lesion mesh={content.mesh} />
      ) : (
        <Compound molecule={content.molecule} />
      )}
      {/* No zoom: the wheel belongs to the page here, not to the object. */}
      <OrbitControls
        enableZoom={false}
        enablePan={false}
        autoRotate={moving}
        autoRotateSpeed={1.2}
      />
    </Canvas>
  )
}
