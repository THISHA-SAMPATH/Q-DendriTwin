import { QuantityValue } from '@/components/provenance/QuantityValue'

import { ARMS, type Benchmark } from './schemas'
import { useScrollable } from '@/lib/useScrollable'

/**
 * The benchmark as a table.
 *
 * Same reason as the security panel's curve table: a canvas chart is invisible
 * to a screen reader and unreadable under forced colours. It also carries the
 * figure the chart cannot — the exact mean and its spread — which is what anyone
 * checking the claim actually needs.
 */
export function BenchmarkTable({ benchmark }: { benchmark: Benchmark }) {
  const table = useScrollable<HTMLDivElement>('Benchmark table')
  return (
    <details className="group">
      <summary
        className={
          'cursor-pointer list-none text-[11px] text-ink-3 transition-colors ' +
          'hover:text-ink-2 focus-visible:outline-2 focus-visible:outline-offset-2 ' +
          'focus-visible:outline-accent'
        }
      >
        <span className="group-open:hidden">Show benchmark as a table</span>
        <span className="hidden group-open:inline">Hide table</span>
      </summary>

      <div
        ref={table.ref}
        {...table.props}
        className="mt-2 max-h-56 overflow-auto"
      >
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">
            Mean ROC-AUC by kernel and training-set size, over{' '}
            {benchmark.seeds.length} scaffold-grouped splits of {benchmark.dataset}.
          </caption>
          <thead className="sticky top-0 bg-surface-1">
            <tr className="border-b border-hairline">
              <th scope="col" className="qdt-label px-1 py-1 text-[10px] font-medium">
                Train
              </th>
              {ARMS.map((arm) => (
                <th
                  key={arm.id}
                  scope="col"
                  className="qdt-label px-1 py-1 text-[10px] font-medium"
                >
                  {arm.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {benchmark.points.map((point) => (
              <tr key={point.nTrain} className="border-b border-hairline/50">
                <th
                  scope="row"
                  className="px-1 py-1 font-mono text-[11px] font-normal text-ink-2"
                >
                  {point.nTrain}
                </th>
                {ARMS.map((arm) => {
                  const found = point.arms.find((a) => a.arm === arm.id)
                  return (
                    <td key={arm.id} className="px-1 py-1">
                      {found ? (
                        <QuantityValue
                          quantity={found.meanRocAuc}
                          digits={3}
                          size="sm"
                          showInterval={false}
                        />
                      ) : (
                        <span className="text-[11px] text-ink-3">—</span>
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
