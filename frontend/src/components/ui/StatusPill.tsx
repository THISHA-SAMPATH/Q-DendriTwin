import {
  CircleCheck,
  CircleHelp,
  OctagonAlert,
  ShieldAlert,
  TriangleAlert,
} from 'lucide-react'
import { type ComponentType } from 'react'

import { cn } from '@/lib/utils'

/**
 * Security and safety state.
 *
 * Status colour is RESERVED for this component and is never reused as a series
 * colour. Every status ships with an icon AND a text label, so meaning is never
 * carried by hue alone — this is what makes the amber and orange steps usable
 * despite sitting below 3:1 on the light report surface.
 */
export type Status = 'good' | 'warning' | 'serious' | 'critical' | 'unknown'

const STATUS_CONFIG: Record<
  Status,
  { icon: ComponentType<{ className?: string }>; classes: string; fallback: string }
> = {
  good: {
    icon: CircleCheck,
    classes: 'border-good/50 bg-[var(--qdt-good-wash)] text-good',
    fallback: 'Nominal',
  },
  warning: {
    icon: TriangleAlert,
    classes: 'border-warning/50 bg-[var(--qdt-warning-wash)] text-warning',
    fallback: 'Warning',
  },
  serious: {
    icon: ShieldAlert,
    classes: 'border-serious/50 bg-[var(--qdt-serious-wash)] text-serious',
    fallback: 'Serious',
  },
  critical: {
    icon: OctagonAlert,
    classes: 'border-critical/60 bg-[var(--qdt-critical-wash)] text-critical',
    fallback: 'Critical',
  },
  unknown: {
    icon: CircleHelp,
    classes: 'border-hairline bg-surface-2 text-ink-3',
    fallback: 'Unknown',
  },
}

export interface StatusPillProps {
  status: Status
  /** The visible label. Required in spirit: a status never renders icon-only. */
  children?: string
  className?: string
}

export function StatusPill({ status, children, className }: StatusPillProps) {
  const config = STATUS_CONFIG[status]
  const Icon = config.icon
  const label = children ?? config.fallback

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1 rounded-sm border px-1.5 py-0.5',
        'text-[11px] font-medium',
        config.classes,
        className,
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  )
}
