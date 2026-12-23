import { QuantityValue } from '@/components/provenance/QuantityValue'

import { asPercent, NOT_MEASURED } from '@/types/quantity'

import type { Cohort } from './schemas'

/**
 * Measured held-out performance, shown with every result.
 *
 * Not behind a disclosure and not on another screen. A per-image confidence of
 * 0.998 means nothing without the cohort it came from: this checkpoint is 80.6%
 * accurate on held-out data where always guessing the majority class scores
 * 67.4%, and its masks reach a mean Dice of 0.718 against the blueprint's 0.75
 * target. Those are the numbers that give the one above it a scale.
 */
export function CohortPanel({ cohort }: { cohort: Cohort }) {
  // Stated only when both figures are known, rather than computed from a
  // substituted zero.
  const margin =
    cohort.accuracy.value === null || cohort.baseRate.value === null
      ? null
      : (cohort.accuracy.value - cohort.baseRate.value) * 100

  return (
    <div className="flex flex-col gap-2">
      <dl className="m-0 grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3">
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Held-out accuracy</dt>
          <dd className="m-0">
            <QuantityValue quantity={cohort.accuracy} digits={3} />
          </dd>
        </div>
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Majority class</dt>
          <dd className="m-0">
            <QuantityValue quantity={cohort.baseRate} digits={3} showInterval={false} />
          </dd>
        </div>
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Mask Dice (mean)</dt>
          <dd className="m-0">
            <QuantityValue quantity={cohort.diceMean} digits={3} showInterval={false} />
          </dd>
        </div>
      </dl>

      <p className="m-0 text-[11px] leading-relaxed text-ink-3">
        Measured on {cohort.nTest.value ?? NOT_MEASURED} held-out scans from one
        public dataset collected at a single centre. Always answering with the
        majority class scores{' '}
        <span className="qdt-num text-ink-2">{asPercent(cohort.baseRate)}</span>
        {margin === null ? (
          '.'
        ) : (
          <>
            , so the accuracy above is{' '}
            <span className="qdt-num text-ink-2">{margin.toFixed(1)}</span> points of
            real signal.
          </>
        )}{' '}
        Mean Dice is below the 0.75 the blueprint targeted.
      </p>
    </div>
  )
}
