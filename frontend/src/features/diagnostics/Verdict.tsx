import { AlertTriangle, CircleHelp } from 'lucide-react'

import { QuantityValue } from '@/components/provenance/QuantityValue'

import { asPercent } from '@/types/quantity'

import { DECISION_THRESHOLD, type Analysis } from './schemas'

/**
 * The classification, shown against the boundary it was read off.
 *
 * A label alone hides how close the call was. The malignant fixture classifies
 * at 0.662 and a lesion-free scan at 0.519 — both are "suspicious", and one of
 * them is a coin toss. The bar makes that visible, so a marginal call reads as
 * marginal rather than as a verdict.
 */
export function Verdict({ analysis }: { analysis: Analysis }) {
  const { classification } = analysis

  if (classification === null) {
    return (
      <div
        role="status"
        className="flex gap-2 rounded-sm border border-warning/60 bg-[var(--qdt-warning-wash)] p-2"
      >
        <CircleHelp aria-hidden className="mt-0.5 size-3.5 shrink-0 text-warning" />
        <div className="min-w-0 text-[12px] leading-relaxed text-ink-1">
          <p className="m-0 font-medium text-warning">No lesion localised</p>
          <p className="m-0 text-ink-2">
            The classifier was not run. This is not evidence that the scan is
            normal — on held-out data the segmenter found nothing for{' '}
            <span className="qdt-num">{asPercent(analysis.cohort.emptyMaskRate)}</span>{' '}
            of scans that did contain a lesion.
          </p>
        </div>
      </div>
    )
  }

  const confidence = classification.confidence.value
  const suspiciousLabel = classification.label === 'suspicious' 
  // The label is read off a 0.5 boundary, and `confidence` is reported as the
  // winning side's share. Map it back onto the full 0–1 scale so the bar shows
  // distance from the boundary rather than an always-high number.
  const suspicious = suspiciousLabel
  // With no model output there is no position on the scale, so no bar is drawn
  // rather than one drawn at a guessed place.
  const position = confidence === null ? null : suspicious ? confidence : 1 - confidence
  const marginal = position !== null && Math.abs(position - DECISION_THRESHOLD) < 0.1

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-2">
        <div className="flex flex-col gap-0.5">
          {/* The section heading above already says "Classification"; repeating
              it here just makes the reader read the same word twice. */}
          <span
            className={
              'text-[22px] leading-tight ' +
              (suspicious ? 'text-serious' : 'text-ink-1')
            }
          >
            {suspicious ? 'Suspicious' : 'Not suspicious'}
          </span>
        </div>
        <div className="flex flex-col gap-0.5">
          <span className="qdt-label text-[10px]">Model output</span>
          <QuantityValue quantity={classification.confidence} digits={3} />
          {/* Named here rather than only on the rail. The rail shows whichever
              module published last, so on a session where the security panel
              has since run, the rail's model is not the one that produced this
              number. The figure carries its own provenance. */}
          <span className="qdt-num text-[10px] text-ink-3">
            {classification.modelVersion}
          </span>
        </div>
      </div>

      {position !== null ? (
      <div>
        <div
          className="relative h-1.5 w-full overflow-hidden rounded-full bg-surface-2"
          role="img"
          aria-label={`Model output ${position.toFixed(3)} on a scale where ${DECISION_THRESHOLD} is the decision boundary.`}
        >
          <div
            className={'absolute inset-y-0 left-0 ' + (suspicious ? 'bg-serious' : 'bg-accent')}
            style={{ width: `${position * 100}%` }}
          />
          <div
            className="absolute inset-y-0 w-px bg-ink-2"
            style={{ left: `${DECISION_THRESHOLD * 100}%` }}
          />
        </div>
        <div className="mt-1 flex justify-between text-[10px] text-ink-3">
          <span>not suspicious</span>
          <span>boundary {DECISION_THRESHOLD}</span>
          <span>suspicious</span>
        </div>
      </div>
      ) : null}

      {marginal ? (
        <p
          role="status"
          className="m-0 flex gap-1.5 text-[11px] leading-relaxed text-warning"
        >
          <AlertTriangle aria-hidden className="mt-0.5 size-3 shrink-0" />
          This output sits close to the decision boundary; the label would flip
          on a small change to the image.
        </p>
      ) : null}
    </div>
  )
}
