/**
 * What one selected region is made of.
 *
 * Deliberately narrow about units. The scan carries no physical calibration --
 * BUSI ships pixels, not millimetres -- so everything here is in pixels or is
 * a pure count. Printing an area in mm² would need a pixel spacing nobody
 * recorded, and a plausible number with an invented unit is worse than no
 * number at all (CLAUDE.md section 4).
 *
 * Triangle and vertex counts are exact, because they are properties of the
 * geometry rather than measurements of a patient.
 */

import { X } from 'lucide-react'

import { Button } from '@/components/ui/Button'

import type { Mesh, Twin } from './schemas'

export function RegionInspector({
  twin,
  mesh,
  index,
  onClear,
}: {
  twin: Twin
  mesh: Mesh
  index: number
  onClear: () => void
}) {
  const region = mesh.regions[index]
  if (!region) return null

  const vertices = region.positions.length / 3
  const triangles = region.indices.length / 3
  const frameArea =
    (twin.frame.width.value ?? 0) * (twin.frame.height.value ?? 0)
  const share = frameArea > 0 ? region.areaPx / frameArea : null

  // The curvature this region actually carries, not the scale's reference:
  // the legend shows the ramp, this shows where this region sits on it.
  const curvature = region.curvature
  let meanCurvature: number | null = null
  if (curvature.length > 0) {
    let total = 0
    for (const value of curvature) total += value
    meanCurvature = total / curvature.length
  }

  return (
    <section
      aria-label={`Region ${index + 1} of ${mesh.regions.length}`}
      className="mt-2 flex flex-col gap-1.5 rounded-sm border border-grid bg-surface-2 px-2.5 py-2"
    >
      <header className="flex items-center justify-between gap-2">
        <h4 className="m-0 text-[11px] font-medium tracking-wide text-ink-1 uppercase">
          Region {index + 1} of {mesh.regions.length}
        </h4>
        <Button size="sm" variant="ghost" onClick={onClear} title="Clear the selection">
          <X aria-hidden size={13} />
          Clear
        </Button>
      </header>

      <dl className="m-0 grid grid-cols-2 gap-x-4 gap-y-1 text-[11px] sm:grid-cols-4">
        <Row label="Mask area" value={`${region.areaPx.toLocaleString()} px`} />
        <Row label="Triangles" value={triangles.toLocaleString()} />
        <Row label="Vertices" value={vertices.toLocaleString()} />
        <Row
          label="Share of frame"
          value={share === null ? 'not available' : `${(share * 100).toFixed(2)}%`}
        />
        <Row
          label="Mean curvature"
          value={
            meanCurvature === null ? 'not available' : `${meanCurvature.toFixed(3)} rad/px`
          }
        />
        <Row label="Method" value="traced · simplified · ear-clipped · extruded" />
      </dl>

      <p className="m-0 text-[10px] leading-relaxed text-ink-3">
        Counts are exact properties of the generated geometry. Areas are in
        pixels of the source frame because the scan carries no physical
        calibration; no millimetre figure can be derived from it, so none is
        shown.
      </p>
    </section>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col">
      <dt className="m-0 text-ink-3">{label}</dt>
      <dd className="m-0 tabular-nums text-ink-1">{value}</dd>
    </div>
  )
}
