import { FlaskConical } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Panel } from '@/components/ui/Panel'
import { Problem } from '@/components/ui/Problem'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'
import { StatusPill } from '@/components/ui/StatusPill'

import { BackendControl } from './BackendControl'
import { BenchmarkTable } from './BenchmarkTable'
import { RankingTable } from './RankingTable'
import { ComparisonView } from './ComparisonView'
import { StructureView } from './StructureView'
import { useBenchmark, useRanking } from './queries'
import type { BackendId } from './schemas'
import { armVerdict } from './verdict'

/** Split for the same reason as the security panel's chart: ECharts is larger
 *  than the rest of the application, and this one starts below the fold. */
const BenchmarkChart = lazy(() =>
  import('./BenchmarkChart').then((m) => ({ default: m.BenchmarkChart })),
)

/**
 * Module 3 — the quantum kernel benchmark.
 *
 * This panel reports a **negative result**, and it is built to report it
 * plainly. The quantum kernel was beaten by every classical control at every
 * training-set size; the headline says so, the chart shows the four arms
 * together, and the controls are never hidden behind a toggle. A panel that
 * showed the quantum arm alone would be a win over an opponent that was never
 * fielded.
 *
 * It does not publish a run to the top rail. Both of its requests are recorded
 * reference data fetched on mount, so publishing would overwrite the id of
 * whatever session the user deliberately ran in the security panel.
 *
 * A rank here is similarity to measured actives in one assay. It is not a
 * binding affinity and not evidence of efficacy — see
 * docs/SCIENTIFIC_LIMITATIONS.md §4.
 */
export function PharmacologyPanel() {
  const [backend, setBackend] = useState<BackendId>('quantum')
  //: The open structure, by compound id. Cleared when the backend changes:
  //: each arm ranks a different top-25, so a compound open in one may not
  //: appear in the next, leaving a structure on screen with no row above it
  //: to explain why it is there.
  const [structureCid, setStructureCid] = useState<string | null>(null)
  //: The second half of a comparison, and whether the next row click chooses
  //: it. Both clear with the backend for the same reason `structureCid` does,
  //: and a pair is only a pair within one ranking: the two margins come from
  //: one model on one run, so carrying a pair across arms would put two
  //: different models' numbers side by side as though they compared.
  const [compareCid, setCompareCid] = useState<string | null>(null)
  const [picking, setPicking] = useState(false)
  const benchmark = useBenchmark()
  const ranking = useRanking(backend)

  const comparison = benchmark.data?.data
  const screening = ranking.data?.data
  const verdict = comparison ? armVerdict(comparison) : null

  /*
   * Both halves resolved against the ranking that is on screen. Looking them
   * up rather than storing the rows means a pair can never outlive the
   * ranking it was made in: if either id is not in the current top-25, there
   * is no pair and the single view is shown instead.
   */
  const pair = (() => {
    if (structureCid === null || compareCid === null) return null
    const left = screening?.compounds.find((c) => c.sourceId === structureCid)
    const right = screening?.compounds.find((c) => c.sourceId === compareCid)
    return left && right ? { left, right } : null
  })()

  return (
    <Panel
      label="Molecular Screening"
      hint="Quantum kernel vs classical controls · BACE-1"
      actions={
        verdict ? (
          <StatusPill status={verdict.lostAt === verdict.sizes ? 'critical' : 'unknown'}>
            {verdict.lostAt === verdict.sizes
              ? 'No advantage found'
              : 'Mixed result'}
          </StatusPill>
        ) : undefined
      }
    >
      <div className="flex flex-col gap-4">
        <section className="flex flex-col gap-2" aria-label="Kernel benchmark">
          <SectionHeading>Benchmark</SectionHeading>

          {benchmark.isError ? <Problem error={benchmark.error} /> : null}

          {benchmark.isPending ? (
            <Skeleton className="h-52" />
          ) : comparison && verdict ? (
            <>
              <p className="m-0 text-[12px] leading-relaxed text-ink-1">
                The quantum kernel scored below{' '}
                <strong className="font-semibold">every</strong> classical control
                at {verdict.lostAt} of {verdict.sizes} training sizes. Its
                shortfall against the best control is{' '}
                <span className="qdt-num">{verdict.gapAtSmallest.toFixed(3)}</span>{' '}
                AUC at <span className="qdt-num">{verdict.smallest}</span> training
                compounds, narrowing to{' '}
                <span className="qdt-num">{verdict.gapAtLargest.toFixed(3)}</span>{' '}
                at <span className="qdt-num">{verdict.largest}</span> — it is
                relatively worst where data is scarcest, which is where an
                advantage was expected.
              </p>

              <Suspense fallback={<Skeleton className="h-52" />}>
                <BenchmarkChart benchmark={comparison} />
              </Suspense>

              <BenchmarkTable benchmark={comparison} />

              <div className="flex flex-wrap items-end gap-x-6 gap-y-2 border-t border-hairline pt-2">
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">PCA variance kept</span>
                  <QuantityValue
                    quantity={comparison.pcaExplainedVariance}
                    digits={3}
                    showInterval={false}
                  />
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Label agreement</span>
                  <QuantityValue
                    quantity={comparison.labelAgreementWithPic50}
                    digits={3}
                    showInterval={false}
                  />
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Kernel shortcut error</span>
                  <QuantityValue
                    quantity={comparison.kernelShortcutMaxError}
                    showInterval={false}
                  />
                </div>
              </div>

              <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                {comparison.note}
              </p>
            </>
          ) : null}
        </section>

        <section className="flex flex-col gap-2" aria-label="Ranked candidates">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SectionHeading>Ranked candidates</SectionHeading>
            <BackendControl
              backend={backend}
              onChange={(next) => {
                setBackend(next)
                setStructureCid(null)
                setCompareCid(null)
                setPicking(false)
              }}
            />
          </div>

          {ranking.isError ? <Problem error={ranking.error} /> : null}

          {ranking.isPending ? (
            <Skeleton className="h-40" />
          ) : screening ? (
            <>
              <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">ROC AUC</span>
                  <QuantityValue quantity={screening.rocAuc} size="lg" digits={3} />
                </div>
                {screening.nQubits ? (
                  <div className="flex flex-col gap-0.5">
                    <span className="qdt-label text-[10px]">Qubits</span>
                    <QuantityValue
                      quantity={screening.nQubits}
                      showInterval={false}
                    />
                  </div>
                ) : null}
                {screening.wallClockS ? (
                  <div className="flex flex-col gap-0.5">
                    <span className="qdt-label text-[10px]">Wall clock</span>
                    <QuantityValue
                      quantity={screening.wallClockS}
                      digits={1}
                      showInterval={false}
                    />
                  </div>
                ) : null}
              </div>

              <RankingTable
                screening={screening}
                selected={structureCid}
                compared={compareCid}
                onSelect={(cid) => {
                  /*
                   * While picking, the next row click chooses the other half
                   * of the pair -- except a click on the compound already
                   * open, which would compare a molecule with itself. That
                   * cancels instead, because it is far more likely to be a
                   * reader changing their mind than asking for a mirror.
                   */
                  if (picking) {
                    setPicking(false)
                    if (cid !== structureCid) setCompareCid(cid)
                    return
                  }
                  //: Opening a different structure ends any comparison: the
                  //: pair was about the two compounds in it.
                  setCompareCid(null)
                  setStructureCid(cid)
                }}
              />

              {pair ? (
                <ComparisonView
                  //: Keyed by the pair, for the same reason the single view is
                  //: keyed by compound: each side holds its own atom selection.
                  key={`${pair.left.sourceId}:${pair.right.sourceId}`}
                  left={pair.left}
                  right={pair.right}
                  onSwap={() => {
                    setStructureCid(pair.right.sourceId)
                    setCompareCid(pair.left.sourceId)
                  }}
                  onClear={() => setCompareCid(null)}
                />
              ) : structureCid ? (
                <StructureView
                  // Keyed by compound, so switching molecules remounts rather
                  // than reuses. A selection belongs to the molecule it was
                  // made in: carrying atom 31 from a 53-atom compound into a
                  // 40-atom one would highlight an unrelated atom, or none,
                  // with the inspector still describing the old one.
                  key={structureCid}
                  cid={structureCid}
                  picking={picking}
                  onCompare={() => setPicking((on) => !on)}
                  onClear={() => {
                    setStructureCid(null)
                    setPicking(false)
                  }}
                />
              ) : null}

              <p className="m-0 text-[11px] leading-relaxed text-ink-3">
                {screening.note}
              </p>
            </>
          ) : null}
        </section>

        {!benchmark.isPending && !comparison && !benchmark.isError ? (
          <p className="m-0 flex items-center gap-2 text-[12px] text-ink-3">
            <FlaskConical aria-hidden className="size-3.5" />
            No benchmark recorded.
          </p>
        ) : null}
      </div>
    </Panel>
  )
}
