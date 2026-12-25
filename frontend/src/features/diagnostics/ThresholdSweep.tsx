import { Pause, Play, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { useReducedMotion } from '@/lib/useReducedMotion'
import {
  nearestStep,
  sensitivity,
  shareAbove,
  sweepSteps,
} from './threshold'

/**
 * How much of this boundary is a decision.
 *
 * The segmenter emits a probability for every pixel and then throws it away:
 * `probability > threshold` turns a continuous surface into a hard edge, and
 * from that point on the mask looks exactly as certain as a hand tracing. It
 * is not. This is the one thing in the module a still picture cannot show.
 *
 * So the sweep is not an animation of the result arriving -- that would be
 * decoration, and the directive is explicit about not adding motion to make a
 * screen look busy. It animates the *parameter*, which is the part a reader
 * cannot otherwise interrogate.
 *
 * Fidelity is the whole point. The server thresholds at model resolution and
 * only then scales up with nearest-neighbour; this does the same, in the same
 * order, in the same 8-bit units. At the trained threshold the drawing here is
 * the served mask pixel for pixel, and a backend test asserts exactly that. A
 * sweep that merely resembled the mask would be worse than none: a reader
 * would have no way to tell which boundary produced the result.
 *
 * Keyed by `probabilityUrl` in the panel, so a new scan remounts this rather
 * than resetting itself from an effect. The first thing on screen is then
 * always the boundary the result actually came from.
 *
 * What the sweep is worth was measured rather than guessed: across all 647
 * BUSI lesion scans the mean Dice at the trained 0.60 is 0.7552 against a best
 * of 0.7576 at 0.40 -- a gap of 0.0024, which is noise. The threshold was
 * chosen sensibly, and saying so is part of the job. See ADR-0065 and
 * `experiments/e15_threshold_sensitivity.py`.
 */

const FRAME_MS = 110

export function ThresholdSweep({
  probabilityUrl,
  threshold,
  frameWidth,
  frameHeight,
}: {
  probabilityUrl: string
  threshold: number
  frameWidth: number
  frameHeight: number
}) {
  const canvas = useRef<HTMLCanvasElement | null>(null)
  const [grey, setGrey] = useState<Uint8Array | null>(null)
  const [size, setSize] = useState<{ w: number; h: number } | null>(null)
  const [failed, setFailed] = useState(false)

  const steps = useMemo(() => sweepSteps(), [])
  const trained = useMemo(() => nearestStep(steps, threshold), [steps, threshold])
  const [index, setIndex] = useState(trained)
  const [playing, setPlaying] = useState(false)
  const reducedMotion = useReducedMotion()

  //: Read the map once into a plain array. Re-reading pixel data on every
  //: frame would make the sweep cost scale with the number of steps for no
  //: benefit -- the bytes never change.
  useEffect(() => {
    let cancelled = false
    const image = new Image()
    image.crossOrigin = 'anonymous'
    image.onload = () => {
      if (cancelled) return
      const scratch = document.createElement('canvas')
      scratch.width = image.naturalWidth
      scratch.height = image.naturalHeight
      const context = scratch.getContext('2d', { willReadFrequently: true })
      if (!context) {
        setFailed(true)
        return
      }
      context.drawImage(image, 0, 0)
      const { data } = context.getImageData(0, 0, scratch.width, scratch.height)
      //: The map is greyscale, so the red channel is the probability.
      const values = new Uint8Array(data.length / 4)
      for (let i = 0; i < values.length; i += 1) values[i] = data[i * 4]!
      setGrey(values)
      setSize({ w: scratch.width, h: scratch.height })
    }
    image.onerror = () => {
      if (!cancelled) setFailed(true)
    }
    image.src = probabilityUrl
    return () => {
      cancelled = true
    }
  }, [probabilityUrl])

  const draw = useCallback(
    (value: number) => {
      const target = canvas.current
      if (!target || !grey || !size) return
      const context = target.getContext('2d')
      if (!context) return

      const image = context.createImageData(size.w, size.h)
      const limit = Math.round(value * 255)
      for (let i = 0; i < grey.length; i += 1) {
        const inside = grey[i]! > limit
        const at = i * 4
        //: The same green the mask overlay uses, so the sweep and the still
        //: mask are visibly the same quantity.
        image.data[at] = inside ? 94 : 0
        image.data[at + 1] = inside ? 234 : 0
        image.data[at + 2] = inside ? 164 : 0
        image.data[at + 3] = inside ? 150 : 0
      }

      const scratch = document.createElement('canvas')
      scratch.width = size.w
      scratch.height = size.h
      scratch.getContext('2d')?.putImageData(image, 0, 0)

      context.clearRect(0, 0, target.width, target.height)
      //: Nearest-neighbour, matching the server's upscale. Smoothing here
      //: would round off the staircase the real mask actually has.
      context.imageSmoothingEnabled = false
      context.drawImage(scratch, 0, 0, target.width, target.height)
    },
    [grey, size],
  )

  useEffect(() => {
    draw(steps[index]!)
  }, [draw, index, steps])

  useEffect(() => {
    if (!playing) return
    const timer = window.setInterval(() => {
      setIndex((current) => {
        if (current >= steps.length - 1) {
          //: Stops at the end rather than looping. A loop invites a reader to
          //: watch it rather than read it, and there is nothing periodic
          //: about a threshold.
          setPlaying(false)
          return current
        }
        return current + 1
      })
    }, FRAME_MS)
    return () => window.clearInterval(timer)
  }, [playing, steps.length])

  const value = steps[index]!
  const share = grey ? shareAbove(grey, value) : 0
  const atTrained = index === trained
  const spread = grey ? sensitivity(grey) : null

  if (failed) {
    return (
      <p className="m-0 text-[11px] leading-relaxed text-ink-3">
        The probability map could not be read, so the threshold cannot be swept
        here. The mask above is unaffected.
      </p>
    )
  }

  return (
    <section
      aria-label="Threshold sweep"
      className="flex flex-col gap-2 border-t border-hairline pt-2"
    >
      <div className="flex items-baseline justify-between gap-2">
        <span className="qdt-label text-[10px]">Where the boundary was drawn</span>
        <span className="qdt-num text-[11px] text-ink-2">
          {value.toFixed(2)}
          {atTrained ? ' · trained' : null}
        </span>
      </div>

      {/* Sized like the scan above it, not full-bleed: these are two views of
          one frame and a reader compares them by eye. Left to fill the panel,
          a portrait scan pushed everything else below the fold. */}
      <div className="relative mx-auto w-fit overflow-hidden rounded-sm border border-well-border bg-well">
        <canvas
          ref={canvas}
          width={frameWidth}
          height={frameHeight}
          //: Described by the figures below rather than announced as a bitmap.
          aria-hidden
          className="block max-h-56 w-auto max-w-full object-contain"
        />
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setPlaying((on) => !on)}
          aria-pressed={playing}
          disabled={!grey}
        >
          {playing ? (
            <Pause className="h-3 w-3" aria-hidden="true" />
          ) : (
            <Play className="h-3 w-3" aria-hidden="true" />
          )}
          <span className="qdt-label text-[10px]">{playing ? 'Pause' : 'Sweep'}</span>
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setPlaying(false)
            setIndex(trained)
          }}
          disabled={atTrained && !playing}
        >
          <RotateCcw className="h-3 w-3" aria-hidden="true" />
          <span className="qdt-label text-[10px]">Trained</span>
        </Button>

        <label className="flex flex-1 items-center gap-2 text-[10px] text-ink-2">
          <span className="sr-only">Threshold</span>
          <input
            type="range"
            min={0}
            max={steps.length - 1}
            step={1}
            value={index}
            aria-label="Threshold"
            aria-valuetext={`${value.toFixed(2)}${atTrained ? ', the trained threshold' : ''}`}
            onChange={(event) => {
              setPlaying(false)
              setIndex(Number(event.target.value))
            }}
            className="w-full accent-accent"
          />
        </label>
      </div>

      {/* The measured figure leads and the sweep serves it, rather than the
          other way round.

          The wording is per-scan rather than a flat claim about the model,
          and that is a correction the data forced. Measured over all 647 BUSI
          lesion scans (e15), the median ratio is 1.18 -- but p95 is 2.0, the
          maximum is 13.5, and on 13 scans nothing survives 0.75 at all. An
          earlier version said "saturated, so the boundary is stable" on every
          scan, which on a scan that doubles would have read "grows by 100% ...
          so the boundary is stable". */}
      <p className="m-0 text-[11px] leading-relaxed text-ink-2">
        {spread === null || !Number.isFinite(spread) ? (
          <>
            Nothing survives the upper threshold on this scan, so the sweep
            cannot be summarised as a ratio — the mask disappears inside the
            range. 13 of 647 BUSI lesion scans behave this way. Step it to see
            where it goes.
          </>
        ) : spread < 1.5 ? (
          <>
            Halving the threshold from 0.75 to 0.25 grows this mask by{' '}
            <span className="qdt-num">{((spread - 1) * 100).toFixed(0)}%</span>.
            This scan&rsquo;s probability surface is saturated — nearly every
            pixel is close to 0 or 1 — so the boundary here is stable, and the
            threshold is not where its uncertainty lives. That is the typical
            case: the median across BUSI is 18%.
          </>
        ) : (
          <>
            Halving the threshold from 0.75 to 0.25 grows this mask by{' '}
            <span className="qdt-num">{((spread - 1) * 100).toFixed(0)}%</span>,
            well above the 18% median across BUSI. On this scan the boundary is
            substantially a choice rather than a reading, and the mask drawn
            above is one of several the model would support.
          </>
        )}
      </p>

      <p className="m-0 text-[11px] leading-relaxed text-ink-3">
        At <span className="qdt-num">{value.toFixed(2)}</span> the model marks{' '}
        <span className="qdt-num">{(share * 100).toFixed(1)}%</span> of the
        frame. The mask above was made at{' '}
        <span className="qdt-num">{threshold.toFixed(2)}</span>, chosen during
        training and not a property of this scan.
      </p>

      {reducedMotion ? (
        <p className="m-0 text-[10px] leading-relaxed text-ink-3">
          Motion is reduced, so the sweep steps only when you move the slider.
        </p>
      ) : null}
    </section>
  )
}
