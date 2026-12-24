import { ScanLine, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useRun } from '@/app/runContext'
import { asPercent, NOT_MEASURED } from '@/types/quantity'
import { QuantityValue } from '@/components/provenance/QuantityValue'
import { Button } from '@/components/ui/Button'
import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { Problem } from '@/components/ui/Problem'
import { SectionHeading } from '@/components/ui/SectionHeading'
import { Skeleton } from '@/components/ui/Skeleton'
import { StatusPill, type Status } from '@/components/ui/StatusPill'

import { CohortPanel } from './CohortPanel'
import { RuleList } from './RuleList'
import { ScanPicker } from './ScanPicker'
import { ScanView } from './ScanView'
import { ThresholdSweep } from './ThresholdSweep'
import { Verdict } from './Verdict'
import { useAnalyse } from './queries'
import type { Analysis } from './schemas'

/**
 * Module 1 — segmentation, classification and Boolean rules.
 *
 * **Not a diagnostic device, and the panel is built so that cannot be
 * forgotten.** Three things are always on screen with any result: the measured
 * held-out performance, the majority-class rate it has to beat, and the fact
 * that this model has no way to report a normal scan.
 *
 * That last one is not hypothetical. On a BUSI scan containing no lesion, this
 * checkpoint segments a region anyway and classifies it `suspicious` at 0.519.
 * A panel that showed that result without the standing caveat would be
 * presenting a false positive as a finding.
 */

function verdictPill(analysis: Analysis | undefined): { status: Status; label: string } {
  if (!analysis) return { status: 'unknown', label: 'No scan' }
  if (analysis.outcome === 'no_lesion_localised') {
    return { status: 'warning', label: 'Nothing localised' }
  }
  if (!analysis.anyRuleFired) return { status: 'warning', label: 'Classified · unexplained' }
  return { status: 'unknown', label: 'Classified' }
}

/** What a screen reader is told when an analysis finishes. */
function announce(analysis: Analysis): string {
  if (analysis.outcome === 'no_lesion_localised') {
    return (
      'No lesion localised. The classifier was not run. This is not evidence ' +
      'that the scan is normal.'
    )
  }
  const label = analysis.classification?.label === 'suspicious' ? 'suspicious' : 'not suspicious'
  const output = analysis.classification?.confidence.value?.toFixed(3) ?? NOT_MEASURED
  const rules = analysis.anyRuleFired
    ? ''
    : ' No extracted rule fires for this case, so no rule explains the result.'
  return `Classified ${label}, model output ${output}.${rules} Research demonstration, not a diagnosis.`
}

export function DiagnosticsPanel() {
  const analyse = useAnalyse()
  const { publishRun, publishScan } = useRun()
  const [objectUrl, setObjectUrl] = useState<string | null>(null)
  const urlRef = useRef<string | null>(null)

  const analysis = analyse.data?.data

  //: Everything the sweep needs, or nothing. Derived here rather than tested
  //: inline so the JSX does not carry four null checks, and so the reason for
  //: each one stays written down.
  const segmentation = analysis?.segmentation
  const sweep =
    segmentation &&
    segmentation.probabilityUrl !== null &&
    segmentation.threshold?.value != null &&
    segmentation.width.value !== null &&
    segmentation.height.value !== null
      ? {
          probabilityUrl: segmentation.probabilityUrl,
          threshold: segmentation.threshold.value,
          frameWidth: segmentation.width.value,
          frameHeight: segmentation.height.value,
        }
      : null

  const run = analyse.data?.run

  useEffect(() => {
    if (run) publishRun(run, 'Diagnostics')
  }, [run, publishRun])

  // The twin reconstructs from this run's mask, so a run id is published only
  // when a mask actually exists. An analysis that localised nothing wrote no
  // mask, and offering its run id would have the twin ask for a file that is
  // not there — but "found nothing" is still a different state from "nothing
  // analysed", and the twin says so.
  useEffect(() => {
    if (!run || !analysis) return
    publishScan(
      analysis.segmentation.maskUrl
        ? {
            status: 'ready',
            runId: run.runId,
            sourceUrl: urlRef.current,
            maskUrl: analysis.segmentation.maskUrl,
          }
        : { status: 'no_mask', runId: run.runId, sourceUrl: urlRef.current },
    )
  }, [run, analysis, publishScan])

  // The object URL is the only resource this panel owns; released when it is
  // replaced and when the panel goes away, so repeated analyses do not leak a
  // blob each time.
  useEffect(() => {
    return () => {
      if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    }
  }, [])

  const pick = (file: File) => {
    // Retire the previous twin before the new analysis starts, so the viewport
    // cannot keep showing the last scan's lesion beside the new scan's verdict.
    //
    // The order of these two lines is load-bearing: the twin now reads this
    // object URL too, so the scan has to be retired BEFORE the URL behind it is
    // released. Reversed, the twin holds a revoked blob for one render and
    // shows a broken image where the source frame belongs.
    publishScan({ status: 'none' })
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    const next = URL.createObjectURL(file)
    urlRef.current = next
    setObjectUrl(next)
    analyse.mutate(file)
  }

  /**
   * Put the panel back to having analysed nothing.
   *
   * There was no way out of a scan. Once one was analysed the application
   * held it until the tab was reloaded, and a reader who opened the wrong
   * frame -- or who wanted the screen clean before showing it to someone --
   * had no control to say so. Reloading also discards the security and
   * pharmacology panels, which have nothing to do with the mistake.
   *
   * It retires the twin first, for the same reason `pick` does: the viewport
   * must not keep rendering a lesion whose verdict has gone.
   */
  const clear = () => {
    publishScan({ status: 'none' })
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    urlRef.current = null
    setObjectUrl(null)
    analyse.reset()
  }

  const { status, label } = verdictPill(analysis)
  const hasScan = Boolean(analysis) || analyse.isError

  return (
    <Panel
      label="Diagnostics"
      hint="Segmentation · classification · rules — research demonstration"
      actions={
        <div className="flex items-center gap-2">
          {hasScan ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={clear}
              className="qdt-no-print"
              title="Discard this scan and its results"
            >
              <span className="qdt-label text-[10px]">Clear scan</span>
            </Button>
          ) : null}
          <StatusPill status={status}>{label}</StatusPill>
        </div>
      }
    >
      <div className="flex flex-col gap-4">
        <ScanPicker onPick={pick} pending={analyse.isPending} />

        <p role="status" aria-live="polite" className="sr-only">
          {analyse.isPending ? 'Analysing the scan.' : analysis ? announce(analysis) : ''}
        </p>

        {analyse.isError ? <Problem error={analyse.error} /> : null}

        {analyse.isPending ? <Skeleton className="h-64" /> : null}

        {!analyse.isPending && analysis && objectUrl ? (
          <>
            <section className="flex flex-col gap-2" aria-label="Classification">
              <SectionHeading>Classification</SectionHeading>
              <Verdict analysis={analysis} />
            </section>

            {/* Directly under the verdict, not at the foot of the panel. The
                panel scrolls inside a fixed grid row, and this caveat matters
                most for the result a reader sees first -- a lesion-free scan
                that still comes back "suspicious". Last place is no place. */}
            <div
              role="note"
              className="flex gap-2 rounded-sm border border-serious/60 bg-[var(--qdt-serious-wash)] p-2"
            >
              <TriangleAlert aria-hidden className="mt-0.5 size-3.5 shrink-0 text-serious" />
              <p className="m-0 text-[11px] leading-relaxed text-ink-1">
                <strong className="font-semibold text-serious">
                  This model cannot report a normal scan.
                </strong>{' '}
                It has no &ldquo;no lesion&rdquo; output, and on held-out scans with no
                lesion it still marks{' '}
                <span className="qdt-num">
                  {asPercent(analysis.cohort.normalFalsePositiveArea, 2)}
                </span>{' '}
                of the frame on average. A result here is not a diagnosis and
                must not be read as one.
              </p>
            </div>

            <section className="flex flex-col gap-2" aria-label="Scan and mask">
              <ScanView analysis={analysis} objectUrl={objectUrl} />

              {/* Four conditions, all of them real. The adapter must have
                  produced probabilities at all -- the fake one draws its masks,
                  and a sweep over an invented gradient would be a fabricated
                  model output -- and the frame must have known dimensions,
                  since a Quantity may legitimately carry no value and a canvas
                  cannot be sized from a guess. */}
              {sweep !== null ? (
                <ThresholdSweep
                  key={sweep.probabilityUrl}
                  probabilityUrl={sweep.probabilityUrl}
                  threshold={sweep.threshold}
                  frameWidth={sweep.frameWidth}
                  frameHeight={sweep.frameHeight}
                />
              ) : null}
              <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Lesion area</span>
                  <QuantityValue
                    quantity={analysis.segmentation.areaPx}
                    digits={0}
                    showInterval={false}
                  />
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Of frame</span>
                  <QuantityValue
                    quantity={analysis.segmentation.areaFraction}
                    digits={4}
                    showInterval={false}
                  />
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="qdt-label text-[10px]">Segment time</span>
                  <QuantityValue
                    quantity={analysis.segmentation.latencyMs}
                    digits={0}
                    showInterval={false}
                  />
                </div>
              </div>
            </section>

            {analysis.rules.length > 0 ? (
              <section className="flex flex-col gap-2" aria-label="Decision rules">
                <SectionHeading>Decision rules</SectionHeading>
                <RuleList analysis={analysis} />
              </section>
            ) : null}

            <section className="flex flex-col gap-2" aria-label="Measured performance">
              <SectionHeading>Measured performance</SectionHeading>
              <CohortPanel cohort={analysis.cohort} />
            </section>


            <p className="m-0 text-[11px] leading-relaxed text-ink-3">{analysis.note}</p>
          </>
        ) : null}

        {!analyse.isPending && !analysis && !analyse.isError ? (
          <EmptyState
            icon={ScanLine}
            title="No scan analysed"
            body={
              <>
                Choose an ultrasound frame to produce a lesion mask, a
                classification and the Boolean rules behind it. Inference runs on
                CPU via ONNX Runtime. Trained on 389 images from one public
                dataset at one centre — a research demonstration, not a
                diagnostic device.
              </>
            }
          />
        ) : null}
      </div>
    </Panel>
  )
}
