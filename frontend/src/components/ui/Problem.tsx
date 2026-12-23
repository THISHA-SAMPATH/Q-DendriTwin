import { TriangleAlert } from 'lucide-react'

import { ApiError, ContractError } from '@/lib/api'

/**
 * A failed request, reported rather than papered over.
 *
 * The rule this enforces: when a request fails, the panel shows nothing where a
 * number would go. No last-known value, no zero, no placeholder that reads like
 * data. A contract failure says so in as many words, because a response whose
 * shape changed is a different problem from a server that is down, and the two
 * need different fixes.
 */
export function Problem({ error }: { error: unknown }) {
  const isContract = error instanceof ContractError
  const message =
    error instanceof ApiError || isContract
      ? error.message
      : error instanceof Error
        ? error.message
        : 'The request failed for an unknown reason.'

  return (
    <div
      role="alert"
      className="flex gap-2 rounded-sm border border-critical/60 bg-[var(--qdt-critical-wash)] p-2"
    >
      <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-critical" aria-hidden="true" />
      <div className="min-w-0 text-[12px] leading-relaxed text-ink-1">
        <p className="m-0 font-medium text-critical">
          {isContract ? 'The API returned an unexpected shape' : 'The request failed'}
        </p>
        <p className="m-0 break-words text-ink-2">{message}</p>
        {isContract ? (
          <p className="m-0 mt-1 text-ink-3">
            No value is shown rather than a guess at what was meant.
          </p>
        ) : null}
      </div>
    </div>
  )
}
