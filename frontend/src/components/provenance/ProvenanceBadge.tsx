import { cn } from '@/lib/utils'
import { PROVENANCE_META, type Provenance } from '@/types/provenance'

/**
 * The visual grammar of provenance.
 *
 * Each label gets a distinct, non-colour treatment so it survives greyscale
 * printing, colour-blindness and forced-colors mode. Identity is never carried
 * by hue alone — see docs/DESIGN_SYSTEM.md.
 */
const BADGE_STYLE: Record<Provenance, string> = {
  measured: 'hidden',
  derived: 'border-hairline text-ink-2',
  simulated: 'border-dotted border-warning/60 text-warning',
  synthetic: 'qdt-hatch border-serious/60 text-serious',
  illustrative: 'border-dashed border-accent-muted text-accent',
}

export interface ProvenanceBadgeProps {
  provenance: Provenance
  /** Render the full word rather than the abbreviation. */
  expanded?: boolean
  className?: string
}

export function ProvenanceBadge({
  provenance,
  expanded = false,
  className,
}: ProvenanceBadgeProps) {
  const meta = PROVENANCE_META[provenance]

  // `measured` needs no badge: it is the baseline the others deviate from.
  if (!meta.badge) return null

  return (
    <span
      className={cn(
        'qdt-label inline-flex shrink-0 items-center rounded-sm border px-1 py-px',
        'text-[9px] leading-none tracking-[0.1em]',
        BADGE_STYLE[provenance],
        className,
      )}
      title={meta.description}
    >
      {expanded ? meta.label : meta.short}
    </span>
  )
}
