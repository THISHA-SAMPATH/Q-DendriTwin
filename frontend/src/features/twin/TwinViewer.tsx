import { registerRenderer, unregisterRenderer } from '@/lib/glProbe'
import { OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'

import { token, RENDER_BUDGET } from '@/design/tokens'
import { useTheme, type ThemeName } from '@/design/useTheme'

import { buildGeometry, framing } from './geometry'
import { presetDirection, type PresetName, type ViewState } from './viewState'
import type { Mesh, MeshRegion } from './schemas'

/**
 * The 3D viewport.
 *
 * Three decisions here are about the target machine rather than about the
 * picture, and all three come from ADR-0001 (Intel HD 4600, 8 GB, no discrete
 * GPU):
 *
 * 1. `frameloop="demand"`. A static slab does not need 60 frames a second. The
 *    renderer draws when the user moves the camera and then stops, which keeps
 *    the integrated GPU idle while someone reads the panel beside it.
 * 2. Antialiasing off and device pixel ratio capped at 1, from `RENDER_BUDGET`.
 * 3. `powerPreference: 'low-power'`, which on a laptop with switchable graphics
 *    asks for the integrated adapter rather than spinning up a discrete one.
 *
 * The mesh is flat-shaded with vertex colours. Flat is not a style choice: the
 * object genuinely is a slab with hard edges, and smooth shading would round
 * the silhouette into something that looks more like a volume than it is.
 */

function Lesion({
  region,
  reference,
  theme,
  wireframe,
  opacity,
  selected,
  dimmed,
  onSelect,
}: {
  region: MeshRegion
  reference: number
  theme: ThemeName
  wireframe: boolean
  opacity: number
  selected: boolean
  /** Another region is selected, so this one steps back. */
  dimmed: boolean
  onSelect: () => void
}) {
  // Rebuilt on a theme change: the colours live in a vertex buffer, so unlike
  // everything styled in CSS they do not follow the document attribute.
  const geometry = useMemo(
    () => buildGeometry(region, reference, theme),
    [region, reference, theme],
  )

  // Selection is shown by dimming the others rather than by tinting the chosen
  // one. The surface colour is the curvature scale -- the one quantitative
  // thing this viewport encodes -- and overpainting it to say "selected" would
  // destroy the reading to carry a UI state.
  const effective = dimmed ? Math.min(opacity, 0.25) : opacity

  return (
    <mesh
      geometry={geometry}
      onClick={(event) => {
        event.stopPropagation()
        onSelect()
      }}
    >
      <meshStandardMaterial
        vertexColors
        flatShading
        wireframe={wireframe}
        transparent={effective < 1}
        opacity={effective}
        // Depth writes off only while translucent: left on, a transparent slab
        // hides its own back wall and reads as a flat sheet.
        depthWrite={effective >= 1}
        roughness={selected ? 0.4 : 0.62}
        metalness={0.05}
        side={THREE.DoubleSide}
      />
    </mesh>
  )
}

/**
 * The outline of the scan frame, at the plane the mask was taken from.
 *
 * Without it the camera framing is a lie by omission: a lesion zoomed to fill
 * the viewport gives no sense of whether it occupied 1% or 30% of the image.
 */
function FrameOutline({
  width,
  height,
  scale,
}: {
  width: number
  height: number
  scale: number
}) {
  // Read during render, not inside the memo below. `token` resolves against the
  // live stylesheet, so the memo needs something that actually changes when the
  // theme does; the resolved colour is that something, and a `theme` prop in
  // the dependency list would only be a hint that the linter is right to
  // distrust.
  const colour = token('--qdt-grid')

  // A `THREE.Line` object passed through `<primitive>` rather than the `<line>`
  // element: that element's name collides with SVG's in JSX typing, and the
  // workarounds are worse than constructing the one object by hand.
  const outline = useMemo(() => {
    const halfWidth = width / scale / 2
    const halfHeight = height / scale / 2
    const corners = new Float32Array([
      -halfWidth, -halfHeight, 0,
      halfWidth, -halfHeight, 0,
      halfWidth, halfHeight, 0,
      -halfWidth, halfHeight, 0,
      -halfWidth, -halfHeight, 0,
    ])
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', new THREE.BufferAttribute(corners, 3))
    const material = new THREE.LineBasicMaterial({
      color: new THREE.Color(colour),
      transparent: true,
      opacity: 0.75,
    })
    return new THREE.Line(geometry, material)
  }, [width, height, scale, colour])

  return <primitive object={outline} />
}


/**
 * Places the camera, and keeps it placed when the panel is resized.
 *
 * Two different jobs, deliberately kept apart:
 *
 * * A **new mesh** gets a full placement — position and target both — because
 *   nothing on screen belongs to the user yet.
 * * A **resize** only changes the distance, along whatever direction the user
 *   has already turned the object to. Re-placing the camera on every resize
 *   would snap their view back to three-quarters each time the window moved,
 *   which reads as the panel fighting them.
 */
function CameraRig({ mesh, preset }: { mesh: Mesh; preset: PresetName }) {
  const camera = useThree((state) => state.camera)
  const size = useThree((state) => state.size)
  const invalidate = useThree((state) => state.invalidate)
  const placed = useRef<Mesh | null>(null)
  const lastPreset = useRef<PresetName | null>(null)

  const aspect = size.height > 0 ? size.width / size.height : 1
  const view = useMemo(() => framing(mesh.regions, 35, aspect), [mesh.regions, aspect])

  useEffect(() => {
    const centre = new THREE.Vector3(...view.centre)
    const presetChanged = lastPreset.current !== preset

    if (placed.current !== mesh || presetChanged) {
      // The preset's direction, normalised here rather than in the table so the
      // table stays readable as plain numbers.
      const direction = new THREE.Vector3(...presetDirection(preset))
        .normalize()
        .multiplyScalar(view.distance)
      camera.position.copy(centre).add(direction)
      placed.current = mesh
      lastPreset.current = preset
    } else {
      const direction = camera.position.clone().sub(centre)
      if (direction.lengthSq() > 1e-9) {
        camera.position.copy(centre).add(direction.setLength(view.distance))
      }
    }

    // Clipping planes scaled to the object: a near plane of 0.01 on geometry
    // a tenth of a unit across wastes most of the depth buffer and shows as
    // z-fighting between the cap and the wall behind it.
    //
    // The lint rule below objects to assigning through a value a hook returned.
    // A Three.js camera is a mutable scene object, not React state;
    // react-three-fiber hands out the live instance precisely so it can be
    // driven imperatively, and holding it in state would rebuild the renderer's
    // camera on every frame of a drag.
    /* oxlint-disable react/immutability */
    camera.near = Math.max(view.distance - view.radius * 2, 0.001)
    camera.far = view.distance + view.radius * 4
    /* oxlint-enable react/immutability */
    camera.lookAt(centre)
    camera.updateProjectionMatrix()
    invalidate()
  }, [camera, invalidate, mesh, view, preset])

  return null
}

function Scene({ mesh, frameWidth, frameHeight, theme, view, onSelect }: {
  mesh: Mesh
  frameWidth: number
  frameHeight: number
  theme: ThemeName
  view: ViewState
  onSelect: (index: number | null) => void
}) {
  const centre = useMemo(() => framing(mesh.regions).centre, [mesh.regions])

  return (
    <>
      <CameraRig mesh={mesh} preset={view.preset} />

      {/* Targeted on the lesion rather than the frame origin, which for a
          peripheral lesion is off screen. */}
      <OrbitControls
        target={centre}
        enablePan={false}
        enableDamping={false}
        makeDefault
      />

      {/* Ambient is kept low on purpose. Ambient light adds the same amount to
          every channel of every face, which is flat white: it lifts the whole
          surface towards grey and takes the curvature ramp's colour with it.
          Measured on a real scan, moving ambient 0.55 -> 0.12 and the key
          1.5 -> 1.55 raised mean saturation across the lit surface from 0.189
          to 0.229 and cost 22 points of mean luma, with no pixel clipped at
          either setting. The facets also separate, because shading now comes
          from the key rather than being filled in. See ADR-0069. */}
      <ambientLight intensity={0.12} />
      <directionalLight position={[2, 3, 4]} intensity={1.55} />
      {/* A dim fill from behind, so the far side of the slab is not pure black
          against a dark background and the silhouette stays readable. */}
      <directionalLight position={[-2, -1, -3]} intensity={0.3} />

      {view.showFrame ? (
        <FrameOutline
          width={frameWidth}
          height={frameHeight}
          scale={mesh.scalePxPerUnit}
        />
      ) : null}

      {/* Clicking past the geometry clears the selection, which is the gesture
          people try first and the only way back out with a pointer. */}
      <mesh
        position={[centre[0], centre[1], centre[2] - 50]}
        onClick={() => onSelect(null)}
        visible={false}
      >
        <planeGeometry args={[400, 400]} />
      </mesh>

      {mesh.regions.map((region, index) => (
        <Lesion
          key={`${region.areaPx}-${index}`}
          region={region}
          reference={mesh.curvatureReference}
          theme={theme}
          wireframe={view.wireframe}
          opacity={view.opacity}
          selected={view.selected === index}
          dimmed={view.selected !== null && view.selected !== index}
          onSelect={() => onSelect(index)}
        />
      ))}
    </>
  )
}

export function TwinViewer({
  mesh,
  frameWidth,
  frameHeight,
  description,
  view,
  onSelect,
}: {
  mesh: Mesh
  frameWidth: number
  frameHeight: number
  /** Read out in place of the canvas, which a screen reader cannot describe. */
  description: string
  view: ViewState
  onSelect: (index: number | null) => void
}) {

  //: Dev-only bookkeeping (see lib/glProbe). The renderer is gone once this
  //: unmounts, so the entry has to go with it or a disposed viewport reads
  //: as a live one holding zero geometries.
  useEffect(() => () => unregisterRenderer('twin'), [])
  const theme = useTheme()

  return (
    <figure className="relative m-0 h-full min-h-56 w-full overflow-hidden rounded-sm border border-grid bg-plane">
      {/* The canvas is hidden from assistive technology and the figcaption
          below describes it instead. A WebGL canvas announces as an empty
          graphic otherwise, and an aria-label long enough to be useful here
          would be a paragraph read as an element name.

          Known limitation, stated rather than papered over: OrbitControls is a
          pointer interaction, so the view cannot be rotated from the keyboard.
          The description and the figures beneath carry the same content, which
          is why the geometry is never the only way to read a result. */}
      <div aria-hidden className="h-full w-full">
        <Canvas
          onCreated={({ gl }) => registerRenderer('twin', gl)}
          frameloop="demand"
          dpr={RENDER_BUDGET.maxDevicePixelRatio}
          gl={{
            antialias: RENDER_BUDGET.antialias,
            powerPreference: 'low-power',
            // Tone mapping is left at React Three Fiber's ACES Filmic default
            // deliberately. The surface carries a quantitative colour ramp and
            // the legend beside it is CSS, which no tone curve touches, so
            // turning the curve off looked like the obvious fidelity fix. It
            // is not: measured on a real scan, the brightest lit pixel is
            // #a7b7ba under ACES and #94a9ad with tone mapping off, against a
            // legend high end of #a0d8e4 -- so removing it moves the surface
            // further from the legend, not closer. See ADR-0069.
            // Transparent, so the container's themed background shows through.
            // An opaque context clears to black whatever the stylesheet says,
            // which left a black rectangle in the middle of the light report
            // theme -- the one theme meant to be printed.
            alpha: true,
          }}
          camera={{ fov: 35, near: 0.01, far: 100, position: [0, 0, 2] }}
          fallback={
            <p className="p-4 text-xs text-ink-2">
              This browser could not create a WebGL context, so the geometry
              cannot be drawn. The measurements below describe the same
              reconstruction.
            </p>
          }
        >
          <Scene
            mesh={mesh}
            frameWidth={frameWidth}
            frameHeight={frameHeight}
            theme={theme}
            view={view}
            onSelect={onSelect}
          />
        </Canvas>
      </div>

      <figcaption className="sr-only">{description}</figcaption>

      <p className="pointer-events-none absolute bottom-1.5 left-2 m-0 text-[10px] text-ink-3">
        Drag to rotate · scroll to zoom · use the view buttons from the keyboard
      </p>
    </figure>
  )
}
