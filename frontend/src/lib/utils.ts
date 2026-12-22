import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Merge Tailwind classes with later classes winning conflicts. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}

/**
 * Format a number for display in the interface.
 *
 * Telemetry digits must not jitter as values update, so callers pair this with
 * the `.qdt-num` class, which applies tabular figures.
 */
export function formatNumber(
  value: number,
  options: { digits?: number; compact?: boolean } = {},
): string {
  const { digits, compact = false } = options

  if (!Number.isFinite(value)) return '—'

  if (compact && Math.abs(value) >= 10_000) {
    return new Intl.NumberFormat('en-GB', {
      notation: 'compact',
      maximumFractionDigits: 1,
    }).format(value)
  }

  // Very small magnitudes (secure key rate per pulse, for instance) read better
  // in scientific notation than as a run of zeros.
  if (value !== 0 && Math.abs(value) < 1e-3) {
    return value.toExponential(2)
  }

  const resolved =
    digits ??
    (Number.isInteger(value) ? 0 : Math.abs(value) < 1 ? 3 : 2)

  return new Intl.NumberFormat('en-GB', {
    minimumFractionDigits: resolved,
    maximumFractionDigits: resolved,
  }).format(value)
}

/** Format a value as a percentage. Input is a fraction, not an already-scaled number. */
export function formatPercent(fraction: number, digits = 1): string {
  if (!Number.isFinite(fraction)) return '—'
  return `${(fraction * 100).toFixed(digits)}%`
}
