import { useState } from 'react'

import { asPercent } from '@/types/quantity'

import type { Analysis } from './schemas'

/**
 * The uploaded scan with the predicted mask over it.
 *
 * The overlay can be turned off, and that is not a convenience: a reader
 * judging whether a boundary is plausible needs to see the scan underneath it,
 * and an outline that is always on is an outline nobody checks.
 *
 * The scan is drawn from a local object URL rather than re-fetched, so the
 * image the user chose is the image they see. The mask comes from the API,
 * which is the only part the model produced.
 */
export function ScanView({
  analysis,
  objectUrl,
}: {
  analysis: Analysis
  objectUrl: string
}) {
  const [showMask, setShowMask] = useState(true)
  const { maskUrl, areaFraction, synthetic } = analysis.segmentation

  return (
    <figure className="m-0 flex flex-col gap-2">
      {/* The frame sizes itself to the image rather than the column: ultrasound
          frames are usually portrait, and a full-width black box around one is
          mostly letterbox. */}
      <div className="relative mx-auto w-fit overflow-hidden rounded-sm border border-hairline bg-black">
        <img
          src={objectUrl}
          alt="The ultrasound frame that was uploaded."
          className="block max-h-56 w-auto max-w-full object-contain"
        />
        {maskUrl && showMask ? (
          <img
            src={maskUrl}
            // Decorative: the boundary it marks is described in the caption and
            // quantified in the figures beside it, so announcing the bitmap
            // twice would add nothing.
            alt=""
            aria-hidden
            className="pointer-events-none absolute inset-0 block size-full opacity-45 mix-blend-screen"
            style={{ filter: 'sepia(1) saturate(6) hue-rotate(120deg)' }}
          />
        ) : null}
      </div>

      <div className="flex items-center justify-between gap-2">
        <label className="flex cursor-pointer items-center gap-2 text-[11px] text-ink-2">
          <input
            type="checkbox"
            checked={showMask}
            disabled={!maskUrl}
            onChange={(event) => setShowMask(event.target.checked)}
            className="size-3 accent-accent"
          />
          Show predicted mask
        </label>
        {synthetic ? (
          <span className="qdt-label text-[10px] text-warning">synthetic mask</span>
        ) : null}
      </div>

      <figcaption className="sr-only">
        {maskUrl
          ? `The uploaded scan with the model's predicted lesion mask drawn over it,
             covering ${asPercent(areaFraction, 2)} of the frame.`
          : 'The uploaded scan. The model localised no lesion, so no mask is drawn.'}
      </figcaption>
    </figure>
  )
}
