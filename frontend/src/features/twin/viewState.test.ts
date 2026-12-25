/**
 * The viewport's state machine, tested without a WebGL context.
 *
 * These are the failures that would be invisible on screen until someone
 * looked closely: a preset pointing somewhere subtly wrong, a reset that
 * leaves settings behind, an opacity that can reach zero and make the lesion
 * disappear while the panel still says it is drawn.
 */

import { describe, expect, it } from 'vitest'

import {
  CAMERA_PRESETS,
  DEFAULT_PRESET,
  LIGHTING,
  INITIAL_VIEW,
  OPACITY,
  clampOpacity,
  presetDirection,
  shouldAnimateCamera,
  viewReducer,
  type PresetName,
} from './viewState'

const names = Object.keys(CAMERA_PRESETS) as PresetName[]

describe('the camera presets', () => {
  it('all point somewhere, so none leaves the camera on the lesion centre', () => {
    for (const name of names) {
      const [x, y, z] = CAMERA_PRESETS[name].direction
      expect(Math.hypot(x, y, z), name).toBeGreaterThan(0)
    }
  })

  it('front looks down the scan plane normal', () => {
    //: Face-on means the Z axis. If this drifts, "Front" shows a slightly
    //: skewed view that still looks plausible, which is the hard kind of wrong.
    const [x, y, z] = CAMERA_PRESETS.front.direction
    expect(x).toBe(0)
    expect(y).toBe(0)
    expect(z).toBeGreaterThan(0)
  })

  it('side and top are nudged off the axis so the camera never sits on its own up vector', () => {
    //: A camera placed exactly along +Y looking at the origin with up = +Y has
    //: an undefined orientation; Three.js resolves it, but the resolution is
    //: arbitrary and flips. The small Z keeps it defined.
    expect(CAMERA_PRESETS.top.direction[2]).not.toBe(0)
    expect(CAMERA_PRESETS.side.direction[2]).not.toBe(0)
  })

  it('the default is the three-quarter view, not face-on', () => {
    //: Face-on, the slab could pass for a photograph of a lesion. The default
    //: view has to show the extrusion as the drawing choice it is.
    expect(DEFAULT_PRESET).toBe('three-quarter')
    expect(INITIAL_VIEW.preset).toBe('three-quarter')
  })

  it('every preset says what it is for, not just what it is called', () => {
    for (const name of names) {
      expect(CAMERA_PRESETS[name].hint.length, name).toBeGreaterThan(10)
    }
  })
})

describe('the view reducer', () => {
  it('changes one thing at a time', () => {
    const next = viewReducer(INITIAL_VIEW, { type: 'wireframe', on: true })
    expect(next.wireframe).toBe(true)
    expect(next.preset).toBe(INITIAL_VIEW.preset)
    expect(next.opacity).toBe(INITIAL_VIEW.opacity)
    expect(next.selected).toBe(INITIAL_VIEW.selected)
  })

  it('does not mutate the state it was given', () => {
    const before = { ...INITIAL_VIEW }
    viewReducer(INITIAL_VIEW, { type: 'opacity', value: 0.5 })
    expect(INITIAL_VIEW).toEqual(before)
  })

  it('restores everything on reset, not only the camera', () => {
    let state = INITIAL_VIEW
    state = viewReducer(state, { type: 'preset', preset: 'top' })
    state = viewReducer(state, { type: 'wireframe', on: true })
    state = viewReducer(state, { type: 'opacity', value: 0.3 })
    state = viewReducer(state, { type: 'frame', on: false })
    state = viewReducer(state, { type: 'select', index: 2 })
    expect(viewReducer(state, { type: 'reset' })).toEqual(INITIAL_VIEW)
  })

  it('clears a selection when asked for null rather than ignoring it', () => {
    const selected = viewReducer(INITIAL_VIEW, { type: 'select', index: 1 })
    expect(viewReducer(selected, { type: 'select', index: null }).selected).toBeNull()
  })
})

describe('opacity cannot reach zero', () => {
  it('clamps below the floor, so the lesion never vanishes while the panel says it is drawn', () => {
    expect(clampOpacity(0)).toBe(OPACITY.min)
    expect(clampOpacity(-1)).toBe(OPACITY.min)
  })

  it('clamps above one', () => {
    expect(clampOpacity(4)).toBe(OPACITY.max)
  })

  it('falls back to the default for a value that is not a number', () => {
    expect(clampOpacity(Number.NaN)).toBe(OPACITY.default)
  })

  it('clamps through the reducer too, not only when called directly', () => {
    expect(viewReducer(INITIAL_VIEW, { type: 'opacity', value: 0 }).opacity).toBe(
      OPACITY.min,
    )
  })
})

describe('reduced motion', () => {
  const media = (matches: boolean) =>
    (() => ({ matches })) as unknown as typeof window.matchMedia

  it('does not animate the camera when reduce is requested', () => {
    expect(shouldAnimateCamera(media(true))).toBe(false)
  })

  it('animates when it is not', () => {
    expect(shouldAnimateCamera(media(false))).toBe(true)
  })

  it('animates when the browser cannot answer, rather than throwing', () => {
    expect(shouldAnimateCamera(undefined)).toBe(true)
  })
})

describe('presetDirection never returns undefined', () => {
  it('resolves every known preset', () => {
    for (const name of names) {
      expect(presetDirection(name), name).toEqual(CAMERA_PRESETS[name].direction)
    }
  })

  it('falls back to the default for an unknown name rather than throwing', () => {
    //: Reading `.direction` off an undefined lookup throws inside the r3f
    //: render loop, which unmounts the canvas: the whole viewport blanks
    //: because one control held a stale value. Observed during a hot reload.
    expect(() => presetDirection('isometric')).not.toThrow()
    expect(presetDirection('isometric')).toEqual(
      CAMERA_PRESETS[DEFAULT_PRESET].direction,
    )
  })

  it('falls back for an empty string too', () => {
    expect(presetDirection('')).toEqual(CAMERA_PRESETS[DEFAULT_PRESET].direction)
  })
})

describe('labels and lighting', () => {
  it('starts with labels off and the measured lighting', () => {
    // Labels draw on top of the geometry whatever their depth, so with
    // several regions they would be the first thing a reader sees. The
    // reader asks for them.
    expect(INITIAL_VIEW.showLabels).toBe(false)
    expect(INITIAL_VIEW.lighting).toBe('key')
  })

  it('turns labels on and off', () => {
    const on = viewReducer(INITIAL_VIEW, { type: 'labels', on: true })
    expect(on.showLabels).toBe(true)
    expect(viewReducer(on, { type: 'labels', on: false }).showLabels).toBe(false)
  })

  it('switches lighting without disturbing anything else', () => {
    const selected = viewReducer(INITIAL_VIEW, { type: 'select', index: 2 })
    const flat = viewReducer(selected, { type: 'lighting', name: 'flat' })
    expect(flat.lighting).toBe('flat')
    expect(flat.selected).toBe(2)
  })

  it('resets both, like every other view setting', () => {
    const changed = viewReducer(
      viewReducer(INITIAL_VIEW, { type: 'labels', on: true }),
      { type: 'lighting', name: 'flat' },
    )
    const reset = viewReducer(changed, { type: 'reset' })
    expect(reset.showLabels).toBe(false)
    expect(reset.lighting).toBe('key')
  })

  it('flat lighting has no directional light at all', () => {
    /*
     * The whole point of the preset. If the key or the fill survived, relief
     * would still be partly shading and the check would prove nothing.
     */
    expect(LIGHTING.flat.key).toBe(0)
    expect(LIGHTING.flat.fill).toBe(0)
    expect(LIGHTING.flat.ambient).toBeGreaterThan(0)
  })

  it('keeps the measured key-light values from ADR-0069', () => {
    //: These are a measurement, not a preference: ambient 0.55 -> 0.12 with
    //: the key at 1.55 moved mean saturation 0.189 -> 0.229.
    expect(LIGHTING.key.ambient).toBeCloseTo(0.12, 6)
    expect(LIGHTING.key.key).toBeCloseTo(1.55, 6)
  })

  it('offers no preset that exaggerates relief', () => {
    /*
     * A raking light makes an extrusion look deeper than it is, and the third
     * dimension here was invented by the extrusion (ADR-0029). Guarded as a
     * test because it is the kind of thing added later as a nicety.
     */
    expect(Object.keys(LIGHTING).sort()).toEqual(['flat', 'key'])
  })
})
