import { cn, formatNumber } from '@/lib/utils'
import {
  isProvenance,
  PROVENANCE_META,
  type Quantity,
  type Provenance,
} from '@/types/provenance'

import { NOT_MEASURED } from '@/types/quantity'

import { ProvenanceBadge } from './ProvenanceBadge'

/**
 * The ONLY way a number renders in this application.
 *
 * ADR-0004 makes provenance a type rather than a convention. This component is
 * where that rule becomes real: a value whose provenance is missing or
 * unrecognised does not render as a number at all. It renders as a visible
 * defect, and in development it throws.
 *
 * The reason is blunt: an unlabelled number in a scientific interface is worse
 * than no number, because the reader has no way to tell a measurement from a
 * simulation. Failing loudly is the correct behaviour.
 */

/** Styling applied to the value itself, so provenance is legible without the badge too. */
const VALUE_STYLE: Record<Provenance, string> = {
  measured: '',
  derived: 'border-b border-hairline-strong',
  simulated: 'border-l-2 border-dotted border-warning/60 pl-1.5',
  synthetic: 'qdt-hatch px-1 -mx-1 rounded-sm',
  illustrative: 'italic',
}

export interface QuantityValueProps {
  quantity: Quantity
  /** Decimal places. Omitted, a sensible default is chosen from the magnitude. */
  digits?: number
  /** Show the confidence interval beside the value when the quantity carries one. */
  showInterval?: boolean
  /** Spell the provenance out instead of abbreviating it. */
  expandedBadge?: boolean
  /** Larger treatment, for a panel's headline figure. */
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

const SIZE_STYLE = {
  sm: 'text-[13px]',
  md: 'text-base',
  lg: 'text-[28px] leading-tight',
} as const

export function QuantityValue({
  quantity,
  digits,
  showInterval = true,
  expandedBadge = false,
  size = 'md',
  className,
}: QuantityValueProps) {
  if (!quantity || !isProvenance(quantity.provenance)) {
    const detail = `QuantityValue received a value without a valid provenance label: ${JSON.stringify(
      quantity,
    )}`

    if (import.meta.env.DEV) {
      // Fail loudly in development. This is a bug in the caller, not a display edge case.
      throw new Error(detail)
    }

    return (
      <span
        role="alert"
        title={detail}
        className={cn(
          'qdt-label inline-flex items-center rounded-sm border border-critical px-1',
          'text-critical',
          className,
        )}
      >
        UNLABELLED VALUE
      </span>
    )
  }

  const { value, unit, provenance, ciLow, ciHigh, note } = quantity
  const meta = PROVENANCE_META[provenance]

  // A quantity the backend did not measure. Rendering 0, a dash, or "NaN"
  // would all read as a figure; the note says why there is none, and the
  // schema guarantees there is a note.
  if (value === null) {
    return (
      <span
        className={cn('inline-flex flex-wrap items-baseline gap-1.5', className)}
        data-provenance={provenance}
        data-testid="quantity"
        data-unmeasured="true"
      >
        <span
          className={cn('text-ink-3', SIZE_STYLE[size] === SIZE_STYLE.lg ? 'text-base' : 'text-[13px]')}
          title={note ?? undefined}
        >
          {NOT_MEASURED}
        </span>
        {note ? <span className="sr-only">{note}</span> : null}
      </span>
    )
  }

  const hasInterval =
    showInterval &&
    typeof ciLow === 'number' &&
    typeof ciHigh === 'number' &&
    Number.isFinite(ciLow) &&
    Number.isFinite(ciHigh)

  const describedBy = note ? `${meta.label}. ${note}` : meta.description

  return (
    <span
      className={cn('inline-flex flex-wrap items-baseline gap-1.5', className)}
      data-provenance={provenance}
      data-testid="quantity"
    >
      <span
        className={cn('qdt-num text-ink-1', SIZE_STYLE[size], VALUE_STYLE[provenance])}
        title={describedBy}
      >
        {formatNumber(value, { digits })}
        {unit ? (
          <span className="ml-1 text-[0.85em] font-normal text-ink-2">{unit}</span>
        ) : null}
      </span>

      {hasInterval ? (
        <span className="qdt-num text-[11px] text-ink-3">
          [{formatNumber(ciLow, { digits })}–{formatNumber(ciHigh, { digits })}]
        </span>
      ) : null}

      <ProvenanceBadge provenance={provenance} expanded={expandedBadge} />

      {/* Screen readers get the provenance as words, never as a visual cue alone. */}
      <span className="sr-only">{describedBy}</span>
    </span>
  )
}
