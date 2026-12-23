import { FileText } from 'lucide-react'

import { analysedRunId, useRun } from '@/app/runContext'
import { QuantityValue } from '@/components/provenance/QuantityValue'
import { EmptyState } from '@/components/ui/EmptyState'
import { Panel } from '@/components/ui/Panel'
import { Problem } from '@/components/ui/Problem'
import { Skeleton } from '@/components/ui/Skeleton'
import { StatusPill, type Status } from '@/components/ui/StatusPill'

import { PipelineDiagram } from './PipelineDiagram'
import { useReport } from './queries'
import type { Report } from './schemas'

/**
 * Milestone 7 — what one pass through the platform produced.
 *
 * Every other panel reports what a module computed. This one reports what the
 * *platform* recorded, read back out of the database: no model runs, and a
 * figure that was never written down is shown as not recorded rather than
 * recomputed on the spot. That is the difference between a record and a second
 * opinion, and it is the only reason a report can be trusted after the fact.
 *
 * The module links are the substance here, not the scan summary. Four panels
 * side by side imply a pipeline; this says which parts of it exist.
 */

const OUTCOME_PILL: Record<Report['outcome'], { status: Status; label: string }> = {
  reconstructed: { status: 'unknown', label: 'Analysed and reconstructed' },
  analysed: { status: 'unknown', label: 'Analysed' },
  no_lesion_localised: { status: 'warning', label: 'Nothing localised' },
}

function Figure({
  label,
  children,
  hint,
}: {
  label: string
  children: React.ReactNode
  hint?: string
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="qdt-label text-[10px]">{label}</span>
      {children}
      {hint ? <span className="text-[10px] leading-snug text-ink-3">{hint}</span> : null}
    </div>
  )
}

function Summary({ report }: { report: Report }) {
  const { scan, diagnostics } = report

  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
      <Figure
        label="Frame digest"
        hint="first 12 characters of the upload's SHA-256"
      >
        <span className="font-mono text-xs text-ink-1">{scan.digest}</span>
      </Figure>
      <Figure label="Frame size">
        <span className="text-xs text-ink-1">
          <QuantityValue quantity={scan.width} digits={0} /> ×{' '}
          <QuantityValue quantity={scan.height} digits={0} />
        </span>
      </Figure>
      <Figure label="Verdict" hint={diagnostics.label ? undefined : 'no lesion was localised'}>
        <span className="text-xs text-ink-1">{diagnostics.label ?? '—'}</span>
      </Figure>
      <Figure label="Confidence">
        <QuantityValue quantity={diagnostics.confidence} digits={3} />
      </Figure>
      <Figure label="Rules recorded">
        <QuantityValue quantity={diagnostics.rulesRecorded} digits={0} />
      </Figure>
      <Figure label="Inference latency">
        <QuantityValue quantity={diagnostics.latencyMs} digits={0} />
      </Figure>
      <Figure
        label="Produced by"
        hint={
          diagnostics.adapters === 'fake'
            ? 'fixture adapters: every value is synthetic'
            : 'the trained models'
        }
      >
        <span className="text-xs text-ink-1">{diagnostics.adapters}</span>
      </Figure>
      <Figure label="Recorded at">
        <span className="text-xs text-ink-1">
          {new Date(scan.uploadedAt).toLocaleString()}
        </span>
      </Figure>
    </div>
  )
}

export function ReportPanel() {
  const { scan, reconstructedRunId } = useRun()
  const runId = analysedRunId(scan)
  const query = useReport(runId, Boolean(runId) && reconstructedRunId === runId)

  const body = () => {
    if (scan.status === 'none') {
      return (
        <EmptyState
          icon={FileText}
          title="No session to report"
          body="Analyse an ultrasound frame. The report is assembled from what the platform recorded for that scan, so there is nothing to read back until one has been."
        />
      )
    }

    if (query.isPending) return <Skeleton className="h-48" />

    if (query.error) {
      return (
        <>
          <Problem error={query.error} />
          <p className="mt-2 text-[11px] leading-relaxed text-ink-3">
            A run analysed before the platform began recording its scans has no
            rows to read back. Analyse a frame again.
          </p>
        </>
      )
    }

    const report = query.data.data

    return (
      <div className="flex flex-col gap-6">
        <p className="text-[11px] leading-relaxed text-ink-2">
          Assembled from what was written down for this scan — no model was run to
          produce it. A figure that was not recorded is shown as not recorded
          rather than recomputed.
        </p>

        <Summary report={report} />

        <section aria-labelledby="twin-link-heading" className="flex flex-col gap-1">
          <h3 id="twin-link-heading" className="qdt-label text-[11px]">
            Reconstruction
          </h3>
          <p className="text-[11px] leading-relaxed text-ink-2">{report.twin.note}</p>
        </section>

        <PipelineDiagram links={report.links} note={report.blueprintNote} />

        <p role="note" className="text-[10px] leading-relaxed text-ink-3">
          {report.disclaimer}
        </p>
      </div>
    )
  }

  const pill = query.data
    ? OUTCOME_PILL[query.data.data.outcome]
    : { status: 'unknown' as Status, label: 'No report' }

  return (
    <Panel
      label="Session Report"
      hint="Assembled from recorded rows · no model is run"
      actions={<StatusPill status={pill.status}>{pill.label}</StatusPill>}
    >
      {body()}
    </Panel>
  )
}
