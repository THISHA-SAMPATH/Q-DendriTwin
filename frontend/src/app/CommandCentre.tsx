import { DiagnosticsPanel } from '@/features/diagnostics/DiagnosticsPanel'
import { PharmacologyPanel } from '@/features/pharmacology/PharmacologyPanel'
import { SecurityPanel } from '@/features/security/SecurityPanel'
import { TwinPanel } from '@/features/twin/TwinPanel'

import { TopRail } from './TopRail'

/**
 * The four-panel command centre.
 *
 * Layout: the twin viewport is the largest panel, per the agreed design
 * direction. Below 1280px the grid collapses to one column with the twin first,
 * because on a narrow viewport the 3D view is the thing worth the vertical
 * space.
 *
 * No panel shows a figure yet. Every one renders its empty state until the
 * backend exists, which is deliberate — see components/ui/EmptyState.tsx.
 */
export function CommandCentre() {
  return (
    <div className="flex h-full flex-col bg-plane">
      <TopRail />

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
            // Wide: 12-column grid, twin given the most area.
            'xl:grid-cols-12 xl:grid-rows-[minmax(0,5fr)_minmax(0,7fr)]',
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
        </div>
      </main>
    </div>
  )
}
