import { DiagnosticsPanel } from '@/features/diagnostics/DiagnosticsPanel'
import { PharmacologyPanel } from '@/features/pharmacology/PharmacologyPanel'
import { ReportPanel } from '@/features/report/ReportPanel'
import { SecurityPanel } from '@/features/security/SecurityPanel'
import { TwinPanel } from '@/features/twin/TwinPanel'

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
  const { run } = useRun()
  const ready = useReady()

  // Undetermined while the first request is in flight, so the rail shows
  // "not connected" rather than flashing a red "unreachable" on every load.
  const reachable = ready.isPending ? null : ready.isSuccess && ready.data.ready

  return <TopRail run={run} backendReachable={reachable} />
}

export function CommandCentre() {
  return (
    <RunProvider>
      <CommandCentreLayout />
    </RunProvider>
  )
}

function CommandCentreLayout() {
  return (
    <div className="flex h-full flex-col bg-plane">
      <Rail />

      <main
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
            'grid h-full min-h-0 gap-2',
            // Narrow: one column, twin first.
            'grid-cols-1 grid-rows-[auto]',
            // Wide: 12-column grid, twin given the most area. The third row
            // is content-sized: the report is prose and should not be given a
            // fraction of the viewport it then scrolls inside.
            'xl:grid-cols-12 xl:grid-rows-[minmax(0,5fr)_minmax(0,7fr)_auto]',
          ].join(' ')}
        >
          <div className="order-2 min-h-64 xl:order-1 xl:col-span-7 xl:row-span-1 xl:min-h-0">
            <DiagnosticsPanel />
          </div>

          <div className="order-3 min-h-64 xl:order-2 xl:col-span-5 xl:row-span-1 xl:min-h-0">
            <SecurityPanel />
          </div>

          <div className="order-1 min-h-80 xl:order-3 xl:col-span-7 xl:row-span-1 xl:min-h-0">
            <TwinPanel />
          </div>

          <div className="order-4 min-h-64 xl:col-span-5 xl:row-span-1 xl:min-h-0">
            <PharmacologyPanel />
          </div>

          <div className="order-5 xl:col-span-12">
            <ReportPanel />
          </div>
        </div>
      </main>
    </div>
  )
}
