import { DiagnosticsPanel } from '@/features/diagnostics/DiagnosticsPanel'
import { PharmacologyPanel } from '@/features/pharmacology/PharmacologyPanel'
import { ReportPanel } from '@/features/report/ReportPanel'
import { SecurityPanel } from '@/features/security/SecurityPanel'
import { TwinPanel } from '@/features/twin/TwinPanel'

import { useScrollable } from '@/lib/useScrollable'

import { RunProvider } from './RunProvider'
import { useRun } from './runContext'
import { TopRail } from './TopRail'
import { useReady } from './useReady'

/**
 * The command centre: four module panels, then what the session produced.
 *
 * Layout: the twin viewport is the largest panel, per the agreed design
 * direction. Below 1280px the grid collapses to one column with the twin first,
 * because on a narrow viewport the 3D view is the thing worth the vertical
 * space.
 *
 * The session report is a full-width row beneath the four rather than a fifth
 * tile among them, and that is the point of it. Four panels side by side imply
 * a pipeline — a frame goes in on the left, compounds come out on the right —
 * and only one of the blueprint's four arrows exists. The report sits under the
 * arrangement it has to correct, where a reader reaches it after forming that
 * impression rather than before.
 *
 * Panels that are not yet wired render their empty state rather than a
 * placeholder figure, which is deliberate — see components/ui/EmptyState.tsx.
 */
function Rail() {
  const { run, runSource } = useRun()
  const ready = useReady()

  // Undetermined while the first request is in flight, so the rail shows
  // "not connected" rather than flashing a red "unreachable" on every load.
  const reachable = ready.isPending ? null : ready.isSuccess && ready.data.ready

  return <TopRail run={run} runSource={runSource} backendReachable={reachable} />
}

export function CommandCentre() {
  return (
    <RunProvider>
      <CommandCentreLayout />
    </RunProvider>
  )
}

function CommandCentreLayout() {
  // The page scroller, now that the grid can grow past the viewport (ADR-0039).
  // It takes the ref and the tabIndex but NOT the hook's `role="group"`: this
  // element is the `main` landmark and must stay one.
  const page = useScrollable<HTMLElement>('Command centre')

  return (
    <div className="flex h-full flex-col bg-plane">
      <Rail />

      <main
        ref={page.ref}
        tabIndex={page.overflows ? 0 : undefined}
        className="min-h-0 flex-1 overflow-auto p-2"
        aria-label="Command centre"
      >
        {/* The panels are h2s; the page needs exactly one h1 above them. */}
        <h1 className="sr-only">
          Q-DendriTwin clinical command centre — research demonstration, not a
          medical device
        </h1>

        <div
          className={[
            // `min-h-full`, never `h-full`. The report row is content-sized,
            // and a grid pinned to the viewport height has to take that space
            // from somewhere: with `h-full` the two fraction rows absorbed the
            // whole deficit and resolved to 0px at 1280x800, so a session that
            // had actually produced a result rendered as the report alone with
            // all four module panels gone and no way to scroll to them. The
            // grid now starts at the viewport height and grows past it; `main`
            // scrolls. See ADR-0039.
            'grid min-h-full gap-2',
            // Narrow: one column, twin first.
            'grid-cols-1 grid-rows-[auto]',
            // Wide: 12-column grid, twin given the most area. Both module
            // rows are bounded at each end. The floor is what the report can
            // never take back; the ceiling keeps a dashboard rather than a
            // long page, since an unbounded `1fr` in a grid with no definite
            // height resolves to the tallest panel's full content (1047px per
            // row, measured) and the four modules stop fitting together.
            'xl:grid-cols-12 xl:grid-rows-[minmax(22rem,34rem)_minmax(26rem,38rem)_auto]',
          ].join(' ')}
        >
          {/* No `order-*` utilities here, deliberately. These panels used to
              carry one set of orders below xl and another from xl up, which
              put the twin first on a narrow screen: the first thing a visitor
              met was an empty 3D box describing what would appear, with the
              only control that fills it below the fold. It also split visual
              order from DOM order, and tab order follows the DOM, so keyboard
              focus ran diagnostics-first while the eye ran twin-first (WCAG
              2.4.3). Source order is now the only order, at every width, and
              it follows the pipeline: scan, then what the scan produced. */}
          <div
            id="panel-diagnostics"
            tabIndex={-1}
            className="min-h-64 xl:col-span-7 xl:row-span-1 xl:min-h-[22rem]">
            <DiagnosticsPanel />
          </div>

          <div
            id="panel-security"
            tabIndex={-1}
            className="min-h-64 xl:col-span-5 xl:row-span-1 xl:min-h-[22rem]">
            <SecurityPanel />
          </div>

          <div
            id="panel-twin"
            tabIndex={-1}
            className="min-h-80 xl:col-span-7 xl:row-span-1 xl:min-h-[26rem]">
            <TwinPanel />
          </div>

          <div
            id="panel-pharmacology"
            tabIndex={-1}
            className="min-h-64 xl:col-span-5 xl:row-span-1 xl:min-h-[26rem]">
            <PharmacologyPanel />
          </div>

          <div
            id="panel-report"
            tabIndex={-1}
            className="xl:col-span-12">
            <ReportPanel />
          </div>
        </div>
      </main>
    </div>
  )
}
