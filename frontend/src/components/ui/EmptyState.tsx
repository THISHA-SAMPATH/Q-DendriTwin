import { type ComponentType, type ReactNode } from 'react'

import { cn } from '@/lib/utils'

/**
 * The honest default for every panel.
 *
 * Until the backend exists (Milestone 2), every operational panel renders this
 * rather than placeholder figures. A dashboard that shows invented numbers is
 * indistinguishable from one that works, which is exactly the failure mode
 * CLAUDE.md §4 and the project's integrity rules forbid.
 */
export interface EmptyStateProps {
  icon?: ComponentType<{ className?: string }>
  title: string
  /** One or two sentences on why it is empty and what fills it. */
  body?: ReactNode
  /** Which milestone delivers the data. Rendered as a small provenance-style note. */
  pending?: string
  action?: ReactNode
  className?: string
}

export function EmptyState({
  icon: Icon,
  title,
  body,
  pending,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex h-full min-h-32 flex-col items-center justify-center gap-2 px-6 py-8 text-center',
        className,
      )}
    >
      {Icon ? (
        <Icon className="h-5 w-5 text-ink-3" aria-hidden="true" />
      ) : null}

      <p className="text-[13px] font-medium text-ink-2">{title}</p>

      {body ? (
        <p className="max-w-[46ch] text-[12px] leading-relaxed text-ink-3">{body}</p>
      ) : null}

      {pending ? (
        <span className="qdt-label mt-1 rounded-sm border border-dashed border-hairline-strong px-1.5 py-px text-[9px]">
          {pending}
        </span>
      ) : null}

      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  )
}
