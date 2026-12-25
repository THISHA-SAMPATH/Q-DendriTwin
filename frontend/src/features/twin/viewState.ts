/**
 * What the viewport is showing, kept out of the component that draws it.
 *
 * Everything here is plain data and pure functions, for the same reason
 * `geometry.ts` is: jsdom has no WebGL context, so anything living inside the
 * canvas component can only be tested by rendering it, which here means not at
 * all. The parts that can be quietly wrong — which direction a preset points,
 * whether a reset really restores the default, whether reduced motion is
 * honoured — are the parts most worth testing, so they live out here.
 */

/** A named direction to view the lesion from. */
export type PresetName = 'three-quarter' | 'front' | 'side' | 'top'

export interface CameraPreset {
  /** Shown on the control. */
  label: string
  /** Read by assistive technology and on hover; says what the view is *for*. */
  hint: string
  /**
   * Direction from the lesion centre to the camera, in world space, normalised
   * on use. Y is up; the mask's plane is Z = 0.
   */
  direction: readonly [number, number, number]
}

/**
 * The four views worth having, and no more.
 *
 * `three-quarter` is the default and the one the viewer already used: enough
 * of the side wall to read the extrusion as a drawing choice rather than a
 * measurement. `front` is deliberately *not* the default — face-on, the slab
 * could pass for a photograph of a lesion, which is the single most misleading
 * thing this viewport could show.
 *
 * These exist for a second reason the viewer's own comment names: OrbitControls
 * is a pointer interaction, so without them the view cannot be changed from the
 * keyboard at all. A preset is a button, so it can.
 */
export const CAMERA_PRESETS: Record<PresetName, CameraPreset> = {
  'three-quarter': {
    label: 'Three-quarter',
    hint: 'the default: shows the extruded side wall for what it is',
    direction: [0.36, 0.3, 0.88],
  },
  front: {
    label: 'Front',
    hint: 'face-on to the scan plane; the outline, with the depth hidden',
    direction: [0, 0, 1],
  },
  side: {
    label: 'Side',
    hint: 'edge-on: the slab is this thin, and that thickness is invented',
    direction: [1, 0, 0.001],
  },
  top: {
    label: 'Top',
    hint: 'looking down the scan plane',
    direction: [0, 1, 0.001],
  },
}

export const DEFAULT_PRESET: PresetName = 'three-quarter'

/**
 * A preset's direction, falling back to the default for anything unknown.
 *
 * Indexing the table directly returns `undefined` for a name that is not in
 * it, and reading `.direction` off that throws *inside* the react-three-fiber
 * render loop, which unmounts the canvas: the whole viewport goes blank rather
 * than one control misbehaving. Seen for real during a hot reload that left
 * stale state behind a reloaded module. A persisted or URL-supplied view would
 * reach the same state without any help from the dev server.
 */
export function presetDirection(name: string): readonly [number, number, number] {
  const preset = CAMERA_PRESETS[name as PresetName]
  return (preset ?? CAMERA_PRESETS[DEFAULT_PRESET]).direction
}

/** Bounds for the surface opacity control. */
export const OPACITY = { min: 0.15, max: 1, step: 0.05, default: 1 } as const

/**
 * The two ways the surface may be lit.
 *
 * `key` is ADR-0069's measured arrangement. `flat` is a checking tool rather
 * than a prettier picture: with no directional light there is no shading, so
 * every bit of relief a reader thought they saw either survives as a change
 * in the ramp's colour -- in which case it is curvature, which is data -- or
 * disappears, in which case it was the lighting.
 *
 * There is deliberately no raking or grazing preset. A low-angle key makes
 * relief look deeper than it is, and this geometry is an illustrative
 * extrusion of a 2D mask (ADR-0029): a control whose purpose is to exaggerate
 * the dimension that was invented is the one control this viewer should not
 * have.
 */
export type LightingName = 'key' | 'flat'

export const LIGHTING: Record<
  LightingName,
  { label: string; ambient: number; key: number; fill: number }
> = {
  //: The measured values. Moving ambient 0.55 -> 0.12 with the key at 1.55
  //: raised mean saturation across the lit surface from 0.189 to 0.229.
  key: { label: 'Key light', ambient: 0.12, key: 1.55, fill: 0.3 },
  //: Ambient only. Ambient adds the same amount to every channel of every
  //: face, so the surface reads as flat colour and the ramp stands alone.
  flat: { label: 'Flat', ambient: 1, key: 0, fill: 0 },
}

export interface ViewState {
  preset: PresetName
  wireframe: boolean
  opacity: number
  /** The scan-frame rectangle at the mask's plane. */
  showFrame: boolean
  /**
   * The source frame beside the reconstruction. On by default, because the
   * generated geometry is a claim and this is the only thing on screen that
   * lets a reader check it.
   */
  showSource: boolean
  /** Index of the selected region, or null. */
  selected: number | null
  /**
   * Labels anchored to each region in the scene.
   *
   * Off by default. A label is drawn on top of the geometry whatever its
   * depth, so with several regions the labels are the first thing a reader
   * sees and the shape is the second. The reader asks for them.
   */
  showLabels: boolean
  /**
   * How the surface is lit. `key` is the measured default (ADR-0069); `flat`
   * removes directional light entirely, so what is left is the curvature
   * ramp's own colour with no shading on it.
   */
  lighting: LightingName
}

export const INITIAL_VIEW: ViewState = {
  preset: DEFAULT_PRESET,
  wireframe: false,
  opacity: OPACITY.default,
  showFrame: true,
  showSource: true,
  selected: null,
  showLabels: false,
  lighting: 'key',
}

export type ViewAction =
  | { type: 'preset'; preset: PresetName }
  | { type: 'wireframe'; on: boolean }
  | { type: 'opacity'; value: number }
  | { type: 'frame'; on: boolean }
  | { type: 'source'; on: boolean }
  | { type: 'select'; index: number | null }
  | { type: 'labels'; on: boolean }
  | { type: 'lighting'; name: LightingName }
  | { type: 'reset' }

/**
 * `reset` restores everything, selection included.
 *
 * An earlier shape of this reset only the camera, which read as broken: a user
 * who has turned on wireframe, dropped the opacity and selected a region
 * presses Reset to get back to a picture they recognise, and a reset that
 * leaves three of those four changes in place has not done what it says.
 */
export function viewReducer(state: ViewState, action: ViewAction): ViewState {
  switch (action.type) {
    case 'preset':
      return { ...state, preset: action.preset }
    case 'wireframe':
      return { ...state, wireframe: action.on }
    case 'opacity':
      return { ...state, opacity: clampOpacity(action.value) }
    case 'frame':
      return { ...state, showFrame: action.on }
    case 'source':
      return { ...state, showSource: action.on }
    case 'select':
      return { ...state, selected: action.index }
    case 'labels':
      return { ...state, showLabels: action.on }
    case 'lighting':
      return { ...state, lighting: action.name }
    case 'reset':
      return INITIAL_VIEW
  }
}

/** Keeps a slider, a URL or a test from pushing opacity somewhere unusable. */
export function clampOpacity(value: number): number {
  if (!Number.isFinite(value)) return OPACITY.default
  return Math.min(OPACITY.max, Math.max(OPACITY.min, value))
}

/**
 * Whether a camera move should be animated.
 *
 * Moving the camera is motion the user did not ask for frame by frame, so it
 * is exactly what `prefers-reduced-motion` covers. Answered here rather than
 * inside the render loop so the decision is testable, and so the viewer has one
 * place to get it from.
 */
export function shouldAnimateCamera(
  matchMedia: typeof window.matchMedia | undefined = globalThis.window?.matchMedia,
): boolean {
  const reduced = matchMedia?.('(prefers-reduced-motion: reduce)').matches
  return !reduced
}
