import { QuantityValue } from '@/components/provenance/QuantityValue'
import { asPercent } from '@/types/quantity'

import type { KeyRateCurve } from './schemas'
import { useScrollable } from '@/lib/useScrollable'

/**
 * The curve as a table.
 *
 * A canvas chart is invisible to a screen reader and unreadable under forced
 * colours, so the same data is available as markup. Kept in a `<details>` so it
 * costs no space for a sighted reader who already has the chart, and the whole
 * table is in the accessibility tree either way.
 */
export function CurveTable({ curve }: { curve: KeyRateCurve }) {
  const table = useScrollable<HTMLDivElement>('Key rate table')
  return (
    <details className="group">
      <summary
        className={
          'cursor-pointer list-none text-[11px] text-ink-3 transition-colors ' +
          'hover:text-ink-2 focus-visible:outline-2 focus-visible:outline-offset-2 ' +
          'focus-visible:outline-accent'
        }
      >
        <span className="group-open:hidden">Show curve as a table</span>
        <span className="hidden group-open:inline">Hide table</span>
      </summary>

      <div
        ref={table.ref}
        {...table.props}
        className="mt-2 max-h-56 overflow-auto"
      >
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">
            Simulated secure key rate, QBER and single-photon yield bound by
            fibre distance.
          </caption>
          <thead className="sticky top-0 bg-surface-1">
            <tr className="border-b border-hairline">
              {['Distance', 'Key rate', 'QBER', 'Secure'].map((heading) => (
                <th
                  key={heading}
                  scope="col"
                  className="qdt-label px-1 py-1 text-[10px] font-medium"
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {curve.points.map((point) => (
              <tr key={point.distanceKm.value} className="border-b border-hairline/60">
                <th
                  scope="row"
                  className="qdt-num px-1 py-1 text-[11px] font-normal text-ink-2"
                >
                  {point.distanceKm.value} km
                </th>
                <td className="px-1 py-1">
                  <QuantityValue
                    quantity={point.keyRate}
                    size="sm"
                    showInterval={false}
                  />
                </td>
                <td className="qdt-num px-1 py-1 text-[11px] text-ink-2">
                  {asPercent(point.qber, 2)}
                </td>
                <td className="px-1 py-1 text-[11px] text-ink-2">
                  {point.secure ? 'yes' : 'no'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
