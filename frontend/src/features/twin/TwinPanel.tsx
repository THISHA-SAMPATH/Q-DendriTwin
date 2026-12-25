import { ViewportBoundary } from '@/components/ViewportBoundary'
import { Box, TriangleAlert } from 'lucide-react'
import { lazy, Suspense, useReducer, useState } from 'react'

import { useRun, type ScanState } from '@/app/runContext'
import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { Problem } from '@/components/ui/Problem'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'
import { StatusPill, type Status } from '@/components/ui/StatusPill'
import { RENDER_BUDGET } from '@/design/tokens'

import { CurvatureLegend } from './CurvatureLegend'
import { RegionInspector } from './RegionInspector'
import { SourceFrame } from './SourceFrame'
import { ViewControls } from './ViewControls'
import { TwinStats } from './TwinStats'
import { useTwin, useTwinMesh } from './queries'
import type { Mesh, Twin } from './schemas'
import { INITIAL_VIEW, viewReducer } from './viewState'

/**
 * Module 4 — the 3D bio-digital twin.
 *
 * **The picture is the integrity problem here.** A shaded object rotating on a
 * dark background looks like a scan of a body, and it is nothing of the kind:
 * it is one 2D segmentation mask extruded into a slab. Module 1's risk was a
 * number meaning more than it should; this panel's risk is a *picture* meaning
 * more than it should, and the arrangement below is the answer to it.
 *
 * So the caveat sits above the viewport rather than below it. A reader who
 * never scrolls has still been told that the depth is invented, and the panel
 * scrolls inside a fixed grid row — the same reasoning that moved the "cannot
 * report a normal scan" notice up in the diagnostics panel.
 *
 * The viewer is lazily loaded. Three.js and the R3F reconciler are around
 * 600 kB, and a session that never analyses a scan should not pay for them on
 * first paint.
 */

const TwinViewer = lazy(() =>
  import('./TwinViewer').then((module) => ({ default: module.TwinViewer })),
)

function pill(
  twin: Twin | undefined,
  scan: ScanState,
  pending: boolean,
): { status: Status; label: string } {
  if (pending) return { status: 'unknown', label: 'Reconstructing' }
  if (scan.status === 'no_mask') return { status: 'warning', label: 'Nothing localised' }
  if (!twin) return { status: 'unknown', label: 'No geometry' }
  if (twin.outcome === 'no_geometry') return { status: 'warning', label: 'Nothing to render' }
  const dropped = twin.regions.dropped.value ?? 0
  if (dropped > 0) return { status: 'warning', label: `${dropped} region(s) not drawn` }
  return { status: 'unknown', label: 'Illustrative geometry' }
}

/** What a screen reader is told in place of the canvas. */
function describe(twin: Twin, mesh: Mesh): string {
  const regions = mesh.regions.length
  const triangles = twin.geometry?.triangles.value ?? 0
  const depth = twin.geometry?.thickness.value ?? 0
  return (
    `An illustrative three-dimensional view of ${regions} segmented ` +
    `region${regions === 1 ? '' : 's'}, drawn with ${triangles} triangles. ` +
    `Each region is the outline of a lesion mask extruded to a slab ` +
    `${depth.toFixed(0)} pixels deep. That depth is invented: a B-mode ` +
    `ultrasound frame carries no information about the third dimension. The ` +
    `surface is coloured by boundary curvature. The figures that follow give ` +
    `the same reconstruction numerically.`
  )
}

export function TwinPanel() {
  const { scan } = useRun()
  const runId = scan.status === 'ready' ? scan.runId : null
  const reconstruction = useTwin(runId)
  const twin = reconstruction.data?.data
  const mesh = useTwinMesh(twin?.meshUrl ?? null)
  const [view, dispatch] = useReducer(viewReducer, INITIAL_VIEW)
  //: Read off the scan rather than re-derived here: the bytes beside the
  //: reconstruction must be the ones the reader chose, and the mask must be
  //: the one this very run produced.
  const sourceUrl = scan.status === 'none' ? null : scan.sourceUrl
  const maskUrl = scan.status === 'ready' ? scan.maskUrl : null
  const [fullscreen, setFullscreen] = useState(false)

  const { status, label } = pill(twin, scan, reconstruction.isPending && Boolean(runId))
  const loading = Boolean(runId) && (reconstruction.isPending || mesh.isPending)

  return (
    <Panel
      label="Bio-Digital Twin"
      hint={`Pseudo-volume · ≤ ${RENDER_BUDGET.maxTriangles.toLocaleString('en-GB')} triangles`}
      actions={<StatusPill status={status}>{label}</StatusPill>}
    >
      <div className="flex h-full min-h-0 flex-col gap-3">
        {reconstruction.isError ? <Problem error={reconstruction.error} /> : null}
        {mesh.isError ? <Problem error={mesh.error} /> : null}

        {/* Above the viewport, deliberately. See the component docstring. */}
        {twin && twin.outcome === 'reconstructed' ? (
          <div
            role="note"
            className="flex gap-2 rounded-sm border border-serious/60 bg-[var(--qdt-serious-wash)] p-2"
          >
            <TriangleAlert aria-hidden className="mt-0.5 size-3.5 shrink-0 text-serious" />
            <p className="m-0 text-[11px] leading-relaxed text-ink-1">
              <strong className="font-semibold text-serious">
                The depth of this object is invented.
              </strong>{' '}
              It is one 2D segmentation mask extruded to a slab, not a volumetric
              reconstruction. A single B-mode frame fixes a lesion&rsquo;s extent in
              two dimensions and measures nothing at all in the third.
            </p>
          </div>
        ) : null}

        {loading ? <Skeleton className="h-56" /> : null}

        {!loading && twin && twin.outcome === 'reconstructed' && twin.curvature && mesh.data ? (
          <>
            <div
              className={
                fullscreen
                  ? 'fixed inset-0 z-50 flex flex-col bg-surface-1 p-3'
                  : 'flex flex-col'
              }
            >
              <ViewControls
                view={view}
                dispatch={dispatch}
                fullscreen={fullscreen}
                onFullscreen={() => setFullscreen((open) => !open)}
                regionCount={mesh.data.regions.length}
                hasSource={sourceUrl !== null}
              />
              {/* The viewport keeps the room; the source frame is a narrow
                  column beside it. Equal halves would read as two renderings of
                  equal standing, and they are not: one is measured, the other
                  is generated from it. */}
              <div
                className={`flex min-h-0 gap-3 ${fullscreen ? 'flex-1' : ''} flex-col sm:flex-row`}
              >
                <div className={fullscreen ? 'min-h-0 flex-1' : 'min-h-56 flex-1'}>
<ViewportBoundary
                    fallback={
                      <p className="m-0 p-4 text-[11px] leading-relaxed text-ink-2">
                        This browser could not create a WebGL context, so the reconstruction
                        cannot be drawn. Every figure it stands for is listed below:
                        the geometry was never the only way to read this result.
                      </p>
                    }
                  >
                  <Suspense fallback={<Skeleton className="h-56" />}>
                    <TwinViewer
                      mesh={mesh.data}
                      frameWidth={twin.frame.width.value ?? 0}
                      frameHeight={twin.frame.height.value ?? 0}
                      description={describe(twin, mesh.data)}
                      view={view}
                      onSelect={(index) => dispatch({ type: 'select', index })}
                    />
                  </Suspense>
                  </ViewportBoundary>
                </div>
                {sourceUrl && view.showSource ? (
                  <SourceFrame
                    sourceUrl={sourceUrl}
                    maskUrl={maskUrl}
                    className="w-full shrink-0 self-start sm:w-40"
                  />
                ) : null}
              </div>
              {view.selected !== null ? (
                <RegionInspector
                  twin={twin}
                  mesh={mesh.data}
                  index={view.selected}
                  onClear={() => dispatch({ type: 'select', index: null })}
                />
              ) : null}
            </div>

            <CurvatureLegend curvature={twin.curvature} />

            <section className="flex flex-col gap-2" aria-label="Reconstruction measurements">
              <SectionHeading>Reconstruction</SectionHeading>
              <TwinStats twin={twin} />
            </section>

            <div className="flex flex-col gap-1.5">
              <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                <strong className="font-medium text-ink-2">Depth rule.</strong>{' '}
                {twin.geometry?.thicknessRule}
              </p>
              <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                <strong className="font-medium text-ink-2">No stiffness overlay.</strong>{' '}
                {twin.stiffness}
              </p>
              {/*
                Only when a hole was actually filled. Printed on every scan it
                would be boilerplate readers learn to skip, which is how a real
                caveat stops being read; the Holes filled figure above carries
                the zero case (ADR-0058).
              */}
              {(twin.regions.holesFound.value ?? 0) > 0 ? (
                <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                  <strong className="font-medium text-ink-2">
                    Enclosed background filled.
                  </strong>{' '}
                  {twin.regions.holesNote}
                </p>
              ) : null}
              <p className="m-0 text-[11px] leading-relaxed text-ink-3">{twin.note}</p>
            </div>
          </>
        ) : null}

        {!loading && twin && twin.outcome === 'no_geometry' ? (
          <>
            <EmptyState
              icon={Box}
              title="Nothing to render"
              body={
                <>
                  The segmenter localised no region in this scan large enough to
                  mesh. <strong>This is not evidence that the scan is normal</strong>{' '}
                  — see the diagnostic result for what the models concluded.
                </>
              }
            />
            <section className="flex flex-col gap-2" aria-label="Reconstruction measurements">
              <SectionHeading>Reconstruction</SectionHeading>
              <TwinStats twin={twin} />
            </section>
          </>
        ) : null}

        {/* "The segmenter found nothing" is a different thing from "you have
            not analysed anything", and telling a user who just analysed a frame
            to go and analyse a frame reads as the panel ignoring them. */}
        {scan.status === 'no_mask' ? (
          <>
            <EmptyState
              icon={Box}
              title="Nothing localised to reconstruct"
              body={
                <>
                  The segmenter found no lesion in this scan, so there is no
                  mask to extrude.{' '}
                  <strong>This is not evidence that the scan is normal</strong>{' '}
                  — on held-out scans that did contain a lesion the segmenter
                  returned an empty mask 3.1% of the time. The diagnostics panel
                  has the full result.
                </>
              }
            />

            {/* The frame itself, which this panel used to carry in state and
                never show. `SourceFrame` is not reused here: its caption says
                the object beside it was traced from this mask, and in this
                state there is no object and no mask. The reason for showing it
                is the same one that component gives, though -- the panel has
                just told the reader that an empty mask is not a normal scan,
                and the only way for them to weigh that is to look at the grey
                the model looked at. */}
            {sourceUrl ? (
              <figure className="m-0 flex flex-col gap-1.5">
                <figcaption className="qdt-label text-[10px] text-ink-3">
                  The frame nothing was found in
                </figcaption>
                <div className="overflow-hidden rounded-sm border border-well-border bg-well">
                  <img
                    src={sourceUrl}
                    alt="The ultrasound frame the segmenter returned an empty mask for. No lesion outline is drawn on it, because none was produced."
                    className="block w-full object-contain"
                  />
                </div>
                <p className="m-0 text-[10px] leading-relaxed text-ink-3">
                  No outline is drawn because none was produced. Judging whether
                  there is a lesion here is a radiologist's task, not this
                  panel's.
                </p>
              </figure>
            ) : null}
          </>
        ) : null}

        {scan.status === 'none' && !reconstruction.isError ? (
          <EmptyState
            icon={Box}
            title="No geometry to render"
            body={
              <>
                Analyse an ultrasound frame in the diagnostics panel. Its lesion
                mask becomes an extruded pseudo-volume, coloured by boundary
                curvature. The geometry is <strong>illustrative</strong>, not
                anatomy: a single 2D ultrasound slice does not establish
                three-dimensional structure, and no stiffness overlay is served
                because B-mode carries no elastography.
              </>
            }
          />
        ) : null}
      </div>
    </Panel>
  )
}
