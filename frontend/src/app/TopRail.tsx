import { Moon, Sun } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { StatusPill } from '@/components/ui/StatusPill'
import { cn } from '@/lib/utils'
import type { RunMeta } from '@/types/provenance'

/**
 * The persistent 48px rail.
 *
 * Its job is traceability: every screenshot of this application carries the run
 * id, the commit, the model version and the measured latency, so any figure a
 * reader sees can be traced back to a reproducible run.
 */

function Field({
  label,
  value,
  title,
  mono = true,
}: {
  label: string
  value: string
  /** The full value, when `value` is an abbreviation of it. */
  title?: string
  mono?: boolean
}) {
  return (
    <div className="flex min-w-0 flex-col justify-center leading-none">
      <span className="qdt-label text-[9px]">{label}</span>
      <span
        className={cn(
          'truncate text-[12px] text-ink-1',
          mono && 'qdt-num',
        )}
        title={title ?? undefined}
      >
        {value}
      </span>
    </div>
  )
}

export interface TopRailProps {
  run?: RunMeta | null
  /** Whether the API is reachable. Unknown until Milestone 2 ships the backend. */
  backendReachable?: boolean | null
}

export function TopRail({ run = null, backendReachable = null }: TopRailProps) {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  const toggleTheme = useCallback(() => {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }, [])

  const backendStatus =
    backendReachable === null
      ? ('unknown' as const)
      : backendReachable
        ? ('good' as const)
        : ('critical' as const)

  const backendLabel =
    backendReachable === null
      ? 'API not connected'
      : backendReachable
        ? 'API online'
        : 'API unreachable'

  return (
    <header
      className={cn(
        'flex h-[var(--qdt-rail-h)] shrink-0 items-stretch gap-4',
        'border-b border-hairline bg-surface-1 px-3',
      )}
    >
      <div className="flex items-center gap-2 pr-2">
        <div
          aria-hidden="true"
          className="h-4 w-1 rounded-full bg-accent"
        />
        <div className="flex flex-col justify-center leading-none">
          <span className="text-[13px] font-semibold tracking-tight text-ink-1">
            Q-DendriTwin
          </span>
          <span className="qdt-label text-[9px]">Clinical Instrument</span>
        </div>
      </div>

      <div className="hidden min-w-0 flex-1 items-stretch gap-5 md:flex">
        {/* A 36-character UUID crowds every other field off the rail and is
            not readable anyway. Eight characters is enough to find the row,
            and the full id stays available on hover and in the API response. */}
        <Field
          label="Run"
          value={run ? run.runId.slice(0, 8) : '—'}
          title={run?.runId}
        />
        <Field label="Commit" value={run?.gitSha?.slice(0, 7) ?? '—'} />
        <Field label="Model" value={run?.modelVersion ?? '—'} />
        <Field label="Seed" value={run ? String(run.seed) : '—'} />
      </div>

      <div className="ml-auto flex items-center gap-2">
        <StatusPill status={backendStatus}>{backendLabel}</StatusPill>
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleTheme}
          aria-label={
            theme === 'dark'
              ? 'Switch to the light report theme'
              : 'Switch to the dark workspace theme'
          }
          title={
            theme === 'dark'
              ? 'Switch to the light report theme'
              : 'Switch to the dark workspace theme'
          }
        >
          {theme === 'dark' ? (
            <Sun className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Moon className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </Button>
      </div>
    </header>
  )
}
