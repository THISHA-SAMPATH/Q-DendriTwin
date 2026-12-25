import { Keyboard, Moon, Printer, Sun } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { ProvenanceLegend } from '@/components/provenance/ProvenanceLegend'

import { HELP_KEY } from './panels'
import { ShortcutHelp } from './ShortcutHelp'
import { useShortcuts } from './useShortcuts'
import { StatusPill } from '@/components/ui/StatusPill'
import { cn } from '@/lib/utils'
import type { RunSource } from './runContext'
import type { RunMeta } from '@/types/provenance'

/**
 * The persistent 48px rail.
 *
 * Its job is traceability: every screenshot of this application carries the run
 * id, the commit, the model version and the seed, so any figure a reader sees
 * can be traced back to a reproducible run.
 *
 * With four modules publishing into one slot, "a run" was ambiguous and the
 * rail did not admit it -- the id changed whenever another panel recomputed,
 * and nothing said which panel that was. The run field now names its source,
 * because the first question anyone asks a provenance rail is "which run?"
 * and an unlabelled id does not answer it. See ADR-0044.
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
  /** Which module produced `run`. Shown beside the id, never implied. */
  runSource?: RunSource | null
  /** Whether the API is reachable. Unknown until Milestone 2 ships the backend. */
  backendReachable?: boolean | null
}

export function TopRail({
  run = null,
  runSource = null,
  backendReachable = null,
}: TopRailProps) {
  /*
   * Paper is the default since ADR-0076: the instrument now sits on the same
   * surface as the overview page a reader arrives from. The dark workspace is
   * still here, one click away, and it is still the better surface for a long
   * session on a dim screen -- what it is no longer is the only option, or the
   * first impression.
   *
   * Either way the imagery is unaffected. The scan, the mask, the geometry and
   * the molecules sit in a dark well under both themes.
   */
  const [theme, setTheme] = useState<'dark' | 'light'>('light')
  const [shortcutsOpen, setShortcutsOpen] = useState(false)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  // `?` from anywhere on the page. The listener is global, so it does not
  // matter that it is registered from the rail.
  const openShortcuts = useCallback(() => setShortcutsOpen(true), [])
  useShortcuts(openShortcuts)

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
        'flex h-[var(--qdt-rail-h)] shrink-0 items-stretch',
        'border-b border-hairline bg-surface-1',
        //: The rail is a fixed height, so it cannot wrap; at 375px the
        //: brand plus the four controls ran past the viewport and put the
        //: whole page into horizontal scroll. The padding and gap give the
        //: last 16px back on a phone rather than any control giving way.
        'gap-2 px-2 sm:gap-4 sm:px-3',
      )}
    >
      <div className="flex shrink-0 items-center gap-2 sm:pr-2">
        <div
          aria-hidden="true"
          className="h-4 w-1 rounded-full bg-accent"
        />
        <div className="flex flex-col justify-center leading-none">
          <span className="text-[13px] font-semibold tracking-tight text-ink-1">
            Q-DendriTwin
          </span>
          {/* The widest thing in the brand block at 118px, and a tagline.
              Below 640px the four controls beside it are function and this is
              decoration, so this is what gives way. The wordmark still names
              the application, and the subtitle returns with the room for it. */}
          <span className="qdt-label max-sm:hidden text-[9px]">Clinical Instrument</span>
        </div>
      </div>

      <div className="hidden min-w-0 flex-1 items-stretch gap-5 md:flex">
        {/* A 36-character UUID crowds every other field off the rail and is
            not readable anyway. Eight characters is enough to find the row,
            and the full id stays available on hover and in the API response. */}
        <Field
          label={runSource ? `Run · ${runSource}` : 'Run'}
          value={run ? run.runId.slice(0, 8) : '—'}
          title={run?.runId}
        />
        <Field label="Commit" value={run?.gitSha?.slice(0, 7) ?? '—'} />
        {/* An em dash here used to mean two different things -- no run at all,
            and a run that did not record its model -- and the second was the
            common case. The second no longer happens (every route that uses a
            model now records it), so a dash means only "nothing has run". */}
        {/* Model versions carry what they were trained on, so they run long:
            `unet-v1-busi-deduplicated-train-split` is 37 characters and needs
            266px. Measured, it does not truncate at 1280px and shows 78% of
            itself at 768px, the narrowest width where these fields appear at
            all. The full value is on hover, the same treatment the run id
            gets, and in the API response. */}
        <Field
          label="Model"
          value={run?.modelVersion ?? '—'}
          title={run?.modelVersion ?? undefined}
        />
        <Field label="Seed" value={run ? String(run.seed) : '—'} />
      </div>

      <div className="ml-auto flex items-center gap-2">
        <StatusPill status={backendStatus}>{backendLabel}</StatusPill>

        {/* The controls below act on the view rather than reporting anything
            about the run, so they are chrome and do not belong on paper. */}
        <div className="qdt-no-print flex items-center gap-1">
          <ProvenanceLegend />
          {/* Five panels on one scrolling page is right for comparing them and
              wrong for reaching the fourth. The digits are the lift; this
              button is how anyone finds out they exist, since an undiscoverable
              shortcut is decoration. */}
          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setShortcutsOpen((open) => !open)}
              aria-expanded={shortcutsOpen}
              aria-haspopup="dialog"
              aria-label={`Keyboard shortcuts (${HELP_KEY})`}
              title={`Keyboard shortcuts (${HELP_KEY})`}
            >
              <Keyboard className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
            <ShortcutHelp
              open={shortcutsOpen}
              onClose={() => setShortcutsOpen(false)}
            />
          </div>
          {/* The print stylesheet has existed since Milestone 6 and nothing
              could reach it: there was no print control anywhere in the
              application, so the only way to use it was the browser's own
              menu. A reader who wants this on paper or as a PDF is the most
              likely reader a research instrument has. */}
          <Button
            variant="ghost"
            size="icon"
            onClick={() => window.print()}
            aria-label="Print this report, or save it as a PDF"
            title="Print this report, or save it as a PDF"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label={
              theme === 'dark'
                ? 'Switch to the paper theme'
                : 'Switch to the dark workspace theme'
            }
            title={
              theme === 'dark'
                ? 'Switch to the paper theme'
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
      </div>
    </header>
  )
}
