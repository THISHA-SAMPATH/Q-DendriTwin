import { type ReactNode } from 'react'

import { cn } from '@/lib/utils'
import { useScrollable } from '@/lib/useScrollable'

/**
 * A panel of the command centre.
 *
 * Elevation is carried by a hairline ring rather than by luminance: adjacent
 * surfaces in this theme sit about 1.08:1 apart on purpose, which is how
 * instrument interfaces read. See docs/DESIGN_SYSTEM.md.
 */
export interface PanelProps {
  /** Shown in the header, in the all-caps label treatment. */
  label: string
  /** Optional short clarifier beside the label. */
  hint?: string
  /** Controls, toggles or status shown at the right of the header. */
  actions?: ReactNode
  children: ReactNode
  className?: string
  /** Fills the panel body with no padding — for a 3D viewport or an image. */
  bleed?: boolean
}

export function Panel({
  label,
  hint,
  actions,
  children,
  className,
  bleed = false,
}: PanelProps) {
  // The panel body is the scroll container, so it is the thing a keyboard user
  // has to be able to reach. One call here covers every panel.
  const body = useScrollable<HTMLDivElement>(label)

  return (
    <section
      aria-label={label}
      className={cn(
        // `h-full` is what keeps a panel inside its grid cell. Without it the
        // section takes its content's height, grid stretch does not override
        // that, and a panel with more content than its row track simply paints
        // over the panel below -- which is exactly what the security panel did
        // the first time one of these held real data.
        'relative flex h-full min-h-0 min-w-0 flex-col overflow-hidden',
        'rounded-[var(--radius-panel)] border border-hairline bg-surface-1',
        className,
      )}
    >
      {/* A <div>, not a <header>: a nested <header> is exposed as a second
          `banner` landmark in Chrome, and a page must have exactly one. */}
      <div
        className={cn(
          'flex shrink-0 items-center justify-between gap-3',
          'border-b border-hairline px-3 py-2',
        )}
      >
        <div className="flex min-w-0 items-baseline gap-2">
          {/* The label never truncates; the hint is the first thing to go. */}
          <h2 className="qdt-label shrink-0">{label}</h2>
          {hint ? (
            <span className="hidden truncate text-[11px] text-ink-3 sm:inline">
              {hint}
            </span>
          ) : null}
        </div>
        {actions ? (
          <div className="flex shrink-0 items-center gap-1.5">{actions}</div>
        ) : null}
      </div>

      <div
        ref={body.ref}
        {...body.props}
        className={cn(
          'min-h-0 flex-1 overflow-auto',
          // No focus ring here: the global `:focus-visible` in index.css gives
          // every element the house ring, and a local override only made this
          // one panel inconsistent with every other control.
          '',
          bleed ? 'p-0' : 'p-3',
        )}
      >
        {children}
      </div>
    </section>
  )
}
