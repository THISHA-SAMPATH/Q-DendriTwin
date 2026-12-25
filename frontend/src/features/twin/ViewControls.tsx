/**
 * The viewport's controls.
 *
 * Deliberately a strip above the canvas rather than an overlay floating on it:
 * controls drawn over a 3D scene have to fight the scene for contrast, and the
 * usual answer -- a translucent dark pill with a blur behind it -- is the
 * glassmorphism the design direction rules out. A strip in the panel's own
 * surface needs no scrim, stays legible in both themes, and does not cover the
 * geometry it is there to change.
 *
 * Every control is a real button or input, so the whole viewport is reachable
 * from the keyboard. That is not a nicety here: OrbitControls is pointer-only,
 * so before these existed the view could not be changed from the keyboard at
 * all.
 */

import { Box, Grid3x3, Image, Maximize2, RotateCcw, Sun, Tag } from 'lucide-react'

import { Button } from '@/components/ui/Button'

import {
  CAMERA_PRESETS,
  LIGHTING,
  OPACITY,
  type LightingName,
  type PresetName,
  type ViewAction,
  type ViewState,
} from './viewState'

const PRESET_ORDER: PresetName[] = ['three-quarter', 'front', 'side', 'top']

const LIGHTING_ORDER: LightingName[] = ['key', 'flat']

export function ViewControls({
  view,
  dispatch,
  onFullscreen,
  fullscreen,
  regionCount,
  hasSource,
}: {
  view: ViewState
  dispatch: (action: ViewAction) => void
  onFullscreen: () => void
  fullscreen: boolean
  regionCount: number
  /** Whether a source frame exists to show; the control is hidden if not. */
  hasSource: boolean
}) {
  return (
    <div
      className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-grid px-2 py-1.5"
      role="group"
      aria-label="Viewport controls"
    >
      <div className="flex items-center gap-1" role="group" aria-label="Camera view">
        {PRESET_ORDER.map((name) => {
          const preset = CAMERA_PRESETS[name]
          const active = view.preset === name
          return (
            <Button
              key={name}
              size="sm"
              variant={active ? 'secondary' : 'ghost'}
              aria-pressed={active}
              title={preset.hint}
              onClick={() => dispatch({ type: 'preset', preset: name })}
            >
              {preset.label}
            </Button>
          )
        })}
      </div>

      <span aria-hidden className="h-4 w-px bg-grid" />

      <Button
        size="sm"
        variant={view.wireframe ? 'secondary' : 'ghost'}
        aria-pressed={view.wireframe}
        title="Draw the triangle edges instead of the shaded surface"
        onClick={() => dispatch({ type: 'wireframe', on: !view.wireframe })}
      >
        <Grid3x3 aria-hidden size={13} />
        Wireframe
      </Button>

      <Button
        size="sm"
        variant={view.showFrame ? 'secondary' : 'ghost'}
        aria-pressed={view.showFrame}
        title="The scan frame outline, which shows how much of the image the lesion filled"
        onClick={() => dispatch({ type: 'frame', on: !view.showFrame })}
      >
        <Box aria-hidden size={13} />
        Frame
      </Button>

      {hasSource ? (
        <Button
          size="sm"
          variant={view.showSource ? 'secondary' : 'ghost'}
          aria-pressed={view.showSource}
          title="The ultrasound frame this geometry was traced from"
          onClick={() => dispatch({ type: 'source', on: !view.showSource })}
        >
          <Image aria-hidden size={13} />
          Source
        </Button>
      ) : null}

      {/* Hidden when there is nothing to label. A disabled control for a
          scene with no regions is a control explaining an absence. */}
      {regionCount > 0 ? (
        <Button
          size="sm"
          variant={view.showLabels ? 'secondary' : 'ghost'}
          aria-pressed={view.showLabels}
          title="Label each region in the scene with its area in pixels"
          onClick={() => dispatch({ type: 'labels', on: !view.showLabels })}
        >
          <Tag aria-hidden size={13} />
          Labels
        </Button>
      ) : null}

      {/* Lighting is a checking tool, not a look. `Flat` removes the
          directional light, so relief that survives is curvature and relief
          that vanishes was shading. */}
      <div className="flex items-center gap-1" role="group" aria-label="Lighting">
        <Sun aria-hidden size={13} className="text-ink-3" />
        {LIGHTING_ORDER.map((name) => (
          <Button
            key={name}
            size="sm"
            variant={view.lighting === name ? 'secondary' : 'ghost'}
            aria-pressed={view.lighting === name}
            title={
              name === 'flat'
                ? 'Remove the directional light: what is left is the curvature colour with no shading on it'
                : 'The measured default lighting'
            }
            onClick={() => dispatch({ type: 'lighting', name })}
          >
            {LIGHTING[name].label}
          </Button>
        ))}
      </div>

      <label className="flex items-center gap-1.5 text-[11px] text-ink-3">
        Opacity
        <input
          type="range"
          className="h-1 w-20 accent-[var(--qdt-accent)]"
          min={OPACITY.min}
          max={OPACITY.max}
          step={OPACITY.step}
          value={view.opacity}
          aria-label="Surface opacity"
          onChange={(event) =>
            dispatch({ type: 'opacity', value: Number(event.target.value) })
          }
        />
        <span className="w-7 tabular-nums text-ink-2">
          {Math.round(view.opacity * 100)}%
        </span>
      </label>

      <span aria-hidden className="h-4 w-px bg-grid" />

      <Button
        size="sm"
        variant="ghost"
        title="Back to the default view, and clear wireframe, opacity, labels, lighting and any selection"
        onClick={() => dispatch({ type: 'reset' })}
      >
        <RotateCcw aria-hidden size={13} />
        Reset
      </Button>

      <Button
        size="sm"
        variant="ghost"
        aria-pressed={fullscreen}
        title={fullscreen ? 'Leave the full-width workspace' : 'Open the workspace full width'}
        onClick={onFullscreen}
      >
        <Maximize2 aria-hidden size={13} />
        {fullscreen ? 'Exit' : 'Expand'}
      </Button>

      {/* Said once, here, rather than on each region: a viewer who cannot
          select anything should learn that from the controls, not by clicking
          the geometry and getting nothing. */}
      <p className="m-0 ml-auto text-[10px] text-ink-3">
        {regionCount > 1
          ? `${regionCount} regions · click one to inspect it`
          : 'click the lesion to inspect it'}
      </p>
    </div>
  )
}
