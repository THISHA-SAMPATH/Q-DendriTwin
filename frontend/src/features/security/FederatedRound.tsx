import { Users } from 'lucide-react'

import { QuantityValue } from '@/components/provenance/QuantityValue'
import { cn } from '@/lib/utils'

import type { FederatedRound as FederatedRoundData } from './schemas'

/**
 * The recorded federated round.
 *
 * `source` is rendered, not hidden. These figures are read from a recorded
 * experiment run rather than computed per request — one round retrains every
 * client and takes minutes — and a reader who assumes they are live would
 * misunderstand what they are looking at (ADR-0020).
 */
export function FederatedRound({
  round,
  eve,
  onEveChange,
}: {
  round: FederatedRoundData
  eve: boolean
  onEveChange: (value: boolean) => void
}) {
  const rejected = (round.rejectedClients.value ?? 0) > 0

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-[12px] text-ink-2">
          <Users className="h-3.5 w-3.5 text-ink-3" aria-hidden="true" />
          Federated round
        </div>

        {/* A segmented control, not a toggle switch: both states are named, so
            neither reads as "off". */}
        <div
          role="group"
          aria-label="Federated condition"
          className="flex rounded-sm border border-hairline-strong"
        >
          {[
            { value: false, label: 'Honest' },
            { value: true, label: 'Client attacked' },
          ].map((option) => (
            <button
              key={option.label}
              type="button"
              aria-pressed={eve === option.value}
              onClick={() => onEveChange(option.value)}
              className={cn(
                'px-2 py-0.5 text-[11px] transition-colors',
                'first:rounded-l-sm last:rounded-r-sm',
                'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent',
                eve === option.value
                  ? 'bg-surface-3 text-ink-1'
                  : 'text-ink-3 hover:text-ink-2',
              )}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <dl className="grid grid-cols-3 gap-2">
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Accepted</dt>
          <dd className="m-0">
            <QuantityValue quantity={round.acceptedClients} digits={0} size="sm" />
          </dd>
        </div>
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Rejected</dt>
          <dd className="m-0">
            <QuantityValue quantity={round.rejectedClients} digits={0} size="sm" />
          </dd>
        </div>
        <div className="flex flex-col gap-0.5">
          <dt className="qdt-label text-[10px]">Global AUC</dt>
          <dd className="m-0">
            {round.globalMetric ? (
              <QuantityValue quantity={round.globalMetric} digits={3} size="sm" />
            ) : (
              <span className="text-[13px] text-ink-3">—</span>
            )}
          </dd>
        </div>
      </dl>

      {rejected ? (
        <ul className="m-0 flex list-none flex-col gap-1 p-0">
          {round.rejectedReasons.map((reason) => (
            <li
              key={reason}
              className="rounded-sm border border-hairline bg-surface-2 p-1.5 text-[11px] leading-relaxed text-ink-2"
            >
              {reason}
            </li>
          ))}
        </ul>
      ) : null}

      <p className="text-[11px] leading-relaxed text-ink-3">
        <span className="qdt-label mr-1 text-[10px] text-ink-3">Source</span>
        <code className="qdt-num text-[11px] text-ink-2">{round.source}</code> —{' '}
        {round.note}
      </p>
    </div>
  )
}
