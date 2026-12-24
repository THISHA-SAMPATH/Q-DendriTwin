/**
 * Thresholding a probability map, the way the server did it.
 *
 * The segmenter thresholds at model resolution and only then scales the result
 * up with nearest-neighbour. Doing it in that order here is what makes the
 * sweep honest: at the trained threshold the drawing is the served mask, pixel
 * for pixel, rather than something that merely resembles it.
 *
 * The map arrives as an 8-bit PNG, so a probability is only ever one of 256
 * values. Comparisons happen in those units -- `cut()` converts once -- rather
 * than in floats the file does not hold.
 */

/** The byte a probability compares against, matching the server's rounding. */
export function cut(threshold: number): number {
  return Math.round(clampThreshold(threshold) * 255)
}

export function clampThreshold(value: number): number {
  if (!Number.isFinite(value)) return 0.5
  return Math.min(1, Math.max(0, value))
}

/**
 * How many pixels of the model-resolution map are above a threshold.
 *
 * Reported as a share of the frame rather than a pixel count: the count is at
 * model resolution and would be mistaken for the area figure beside it, which
 * is at the scan's own resolution.
 */
export function shareAbove(grey: Uint8Array, threshold: number): number {
  if (grey.length === 0) return 0
  const limit = cut(threshold)
  let above = 0
  for (let i = 0; i < grey.length; i += 1) if (grey[i]! > limit) above += 1
  return above / grey.length
}

/**
 * The thresholds worth stepping through.
 *
 * A linear sweep spends most of its time where nothing changes. These are the
 * values a reader would actually compare: a span either side of the decision,
 * at a resolution the eye can follow.
 */
export function sweepSteps(count = 25): number[] {
  const first = 0.05
  const last = 0.95
  return Array.from(
    { length: count },
    (_, i) => first + ((last - first) * i) / (count - 1),
  )
}

/** The step nearest a threshold, so the marker can sit on the trained value. */
export function nearestStep(steps: number[], threshold: number): number {
  let best = 0
  for (let i = 1; i < steps.length; i += 1) {
    if (Math.abs(steps[i]! - threshold) < Math.abs(steps[best]! - threshold)) best = i
  }
  return best
}

/**
 * Whether a sweep tells a reader anything.
 *
 * If the mask barely moves across the span, the boundary is a confident one
 * and saying so is more use than an animation. The figure is the ratio of the
 * area at the low end to the area at the high end.
 */
export function sensitivity(grey: Uint8Array, low = 0.25, high = 0.75): number {
  const bottom = shareAbove(grey, high)
  if (bottom <= 0) return Number.POSITIVE_INFINITY
  return shareAbove(grey, low) / bottom
}
