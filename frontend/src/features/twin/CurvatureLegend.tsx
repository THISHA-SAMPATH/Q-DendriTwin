import { QuantityValue } from '@/components/provenance/QuantityValue'

import { irregularColour, smoothColour, toCss, WELL_THEME } from './ramp'
import type { Twin } from './schemas'

/**
 * The legend for the surface colour.
 *
 * A sequential scale needs its ends named, or the colour is decoration. Both
 * ends are stated in words, and the numeric top of the ramp is rendered through
 * `QuantityValue` like every other figure, so it carries its provenance badge.
 *
 * The gradient is built from the same two colours the mesh uses, read from the
 * same functions, so the legend cannot drift from the surface it explains.
 *
 * It also says *where* the colour varies, which is not cosmetic. Curvature is a
 * property of the boundary, so only the sides of the slab carry the per-vertex
 * figure; the flat faces take the region's mean. Colouring the faces per vertex
 * made the renderer interpolate across the triangulation's fan, which drew the
 * ear clipper's working as though it were structure in the tissue.
 */
export function CurvatureLegend({ curvature }: { curvature: NonNullable<Twin['curvature']> }) {
  //: The key has to describe the geometry beside it, and that geometry is
  //: drawn for the well, not for the page (ADR-0076). Reading `useTheme()`
  //: here would put a pale-ramp key next to a dark-ramp object the moment the
  //: chrome went to paper.
  const low = toCss(smoothColour(WELL_THEME))
  const high = toCss(irregularColour(WELL_THEME))

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <span className="qdt-label text-[10px]">Surface colour · boundary curvature</span>
        <span className="text-[10px] text-ink-3">radians per pixel of outline</span>
      </div>

      {/* The bar is shown on the well, not on the panel. These are the exact
          colours the geometry is drawn in, and they were tuned against a dark
          plate: the irregular end is the accent mixed better than half way to
          white, which on paper would be a pale smear. A key that is legible
          but no longer the colours it describes is worse than no key. */}
      <div className="rounded-sm border border-well-border bg-well p-1.5">
        <div
          aria-hidden
          className="h-1.5 w-full rounded-full"
          style={{ background: `linear-gradient(to right, ${low}, ${high})` }}
        />
      </div>

      <div className="flex items-baseline justify-between gap-3 text-[11px]">
        <span className="text-ink-2">
          Smooth margin <span className="qdt-num text-ink-3">0</span>
        </span>
        <span className="flex items-baseline gap-1.5 text-ink-2">
          Irregular margin
          <QuantityValue quantity={curvature.reference} digits={3} showInterval={false} />
        </span>
      </div>

      <p className="m-0 text-[10px] leading-snug text-ink-3">
        The sides of the slab carry the margin point by point. The flat faces
        take the region&rsquo;s mean, because a face has no boundary and
        colouring one per vertex would draw the triangulation rather than the
        lesion.
      </p>
    </div>
  )
}
