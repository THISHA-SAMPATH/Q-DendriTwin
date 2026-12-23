import { ArrowRight } from 'lucide-react'

import { QuantityValue } from '@/components/provenance/QuantityValue'
import { StatusPill } from '@/components/ui/StatusPill'
import { cn } from '@/lib/utils'

import type { QkdSession } from './schemas'

/**
 * The two abort criteria, side by side, with which one fired.
 *
 * This is the scientific point of the whole panel and the reason it is not just
 * a QBER gauge. The originating blueprint claims photon-number-splitting
 * attacks are caught because they "elevate QBER above 11%". They do not: a PNS
 * attacker introduces no errors at all, so QBER sits exactly where an honest
 * channel puts it. Measured over 1,400 simulated sessions, a QBER>11% rule
 * catches 0% of them and the decoy-state criterion catches 100%.
 *
 * A panel showing only QBER would therefore render a successful attack as a
 * healthy link. Both detectors are shown on every session, always, and when
 * they disagree the disagreement is the headline rather than a footnote.
 *
 * See ADR-0006 and docs/SECURITY_MODEL.md §3.
 */

const QBER_THRESHOLD = 0.11

interface DetectorRowProps {
  /** Stable hook for tests; the cards are otherwise only distinguishable by position. */
  testId: string
  name: string
  basis: string
  fired: boolean
  /** True when this detector is the reason the session was rejected. */
  decisive: boolean
  children: React.ReactNode
}

function DetectorRow({
  testId,
  name,
  basis,
  fired,
  decisive,
  children,
}: DetectorRowProps) {
  return (
    <div
      data-testid={testId}
      className={cn(
        'flex flex-col gap-1.5 rounded-sm border p-2',
        decisive ? 'border-accent/50 bg-surface-2' : 'border-hairline',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-[12px] font-medium text-ink-1">{name}</div>
          <div className="text-[11px] text-ink-3">{basis}</div>
        </div>
        <StatusPill status={fired ? 'critical' : 'good'}>
          {fired ? 'Fired' : 'Silent'}
        </StatusPill>
      </div>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">{children}</div>
    </div>
  )
}

export function DetectorComparison({ session }: { session: QkdSession }) {
  const { qberRuleWouldAbort, pnsFlagged, missedByQberRule, aborted } = session

  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <DetectorRow
          testId="detector-qber"
          name="QBER threshold"
          basis={`Aborts above ${(QBER_THRESHOLD * 100).toFixed(0)}% — the blueprint's rule`}
          fired={qberRuleWouldAbort}
          decisive={aborted && qberRuleWouldAbort}
        >
          <QuantityValue quantity={session.qber} digits={4} size="sm" />
        </DetectorRow>

        <DetectorRow
          testId="detector-decoy"
          name="Decoy-state bound"
          basis="Aborts when the key rate is non-positive — this platform's rule"
          fired={aborted}
          decisive={aborted && !qberRuleWouldAbort}
        >
          <QuantityValue quantity={session.y1Lower} digits={4} size="sm" />
        </DetectorRow>
      </div>

      {missedByQberRule ? (
        <div
          role="status"
          className="flex gap-2 rounded-sm border border-critical/60 bg-[var(--qdt-critical-wash)] p-2"
        >
          <ArrowRight
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-critical"
            aria-hidden="true"
          />
          <p className="text-[12px] leading-relaxed text-ink-1">
            <strong className="font-semibold text-critical">
              The QBER rule would have accepted this session.
            </strong>{' '}
            QBER is below the {(QBER_THRESHOLD * 100).toFixed(0)}% threshold and the
            channel still cannot produce a secure key.{' '}
            {pnsFlagged
              ? 'The decoy-state bound collapsed — this is the photon-number-splitting signature.'
              : 'Loss alone has driven the key rate to zero; no eavesdropper is required.'}
          </p>
        </div>
      ) : null}
    </div>
  )
}
