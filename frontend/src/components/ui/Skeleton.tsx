import { cn } from '@/lib/utils'

/**
 * Loading placeholder shaped like the content it replaces.
 *
 * No spinners anywhere in this interface: progress is determinate and driven by
 * real job state, and a skeleton matches the final layout so nothing shifts
 * when data arrives.
 */
export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        'animate-pulse rounded-sm bg-surface-2',
        className,
      )}
    />
  )
}

/** A skeleton row shaped like a value and its label. */
export function SkeletonStat({ className }: { className?: string }) {
  return (
    <div className={cn('space-y-1.5', className)}>
      <Skeleton className="h-2.5 w-20" />
      <Skeleton className="h-5 w-28" />
    </div>
  )
}
