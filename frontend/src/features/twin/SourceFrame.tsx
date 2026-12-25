/**
 * The frame the reconstruction was built from, beside the reconstruction.
 *
 * This is the evidence panel. Everything in the viewport next to it is
 * generated -- traced, simplified, triangulated and extruded -- and the only
 * way for a reader to judge whether that generated boundary is plausible is to
 * see the grey it was traced out of. Without this, the 3D object is a claim
 * with nothing to check it against.
 *
 * The mask overlay can be turned off, for the same reason it can in the
 * diagnostics panel: an outline that is always on is an outline nobody checks.
 * Here it matters more, because the reader is being asked to accept a *shape*.
 *
 * The bytes come from the local object URL the user chose, not from a re-fetch
 * of the API. A re-encode of their image is a different thing to be judging a
 * boundary against.
 */

import { MaskOverlay, MaskToggle } from '@/components/MaskOverlay'
import { useState } from 'react'

export function SourceFrame({
  sourceUrl,
  maskUrl,
  className,
}: {
  sourceUrl: string
  maskUrl: string | null
  className?: string
}) {
  const [showMask, setShowMask] = useState(true)

  return (
    <figure className={`m-0 flex flex-col gap-1.5 ${className ?? ''}`}>
      <figcaption className="qdt-label text-[10px] text-ink-3">
        Source frame
      </figcaption>

      <div className="relative overflow-hidden rounded-sm border border-well-border bg-well">
        <img
          src={sourceUrl}
          alt="The ultrasound frame this reconstruction was built from."
          className="block w-full object-contain"
        />
        <MaskOverlay maskUrl={maskUrl} show={showMask} />
      </div>

      {/* Smaller here than in diagnostics -- this frame is a thumbnail beside
          the reconstruction -- but the same words. */}
      <MaskToggle
        show={showMask}
        onChange={setShowMask}
        disabled={!maskUrl}
        className="gap-1.5 text-[10px]"
      />

      <p className="m-0 text-[10px] leading-relaxed text-ink-3">
        The object beside this was traced from the mask shown here. Everything
        in the third dimension was added by the extrusion and is not in this
        frame.
      </p>
    </figure>
  )
}
