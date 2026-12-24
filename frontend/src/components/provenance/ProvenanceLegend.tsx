import { KeyRound, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { ProvenanceBadge } from '@/components/provenance/ProvenanceBadge'
import { PROVENANCE, PROVENANCE_META } from '@/types/provenance'

/**
 * A key for the provenance grammar.
 *
 * ADR-0004 makes provenance a type: every number crossing the API carries one
 * of five labels, and the badge encodes it with border style and texture
 * rather than hue, so it survives greyscale printing and colour-blindness.
 *
 * That grammar was unreadable. A reader met `DERIV`, `SIM`, `SYNTH` and a
 * hatched border with nowhere to look them up — the meanings lived in a
 * `title` attribute, which is invisible on touch, unreachable by keyboard in
 * most browsers, and never seen on paper. The most distinctive thing this
 * platform does was also the least legible thing on screen.
 *
 * It renders the real `ProvenanceBadge` rather than restating its classes.
 * A legend that copies the styles it documents is a second source of truth,
 * and the first time the badge changes the legend starts lying. This one
 * cannot drift: it is the same component the panels use.
 *
 * `measured` is listed even though it has no badge, because its absence is
 * itself the signal — the baseline the other four deviate from — and a reader
 * cannot infer that from four present badges.
 */
export function ProvenanceLegend() {
  const [open, setOpen] = useState(false)
  const panel = useRef<HTMLDivElement | null>(null)
  const trigger = useRef<HTMLButtonElement | null>(null)

  const close = useCallback(() => {
    setOpen(false)
    trigger.current?.focus()
  }, [])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close()
    }
    const onClick = (event: MouseEvent) => {
      const target = event.target as Node
      if (panel.current?.contains(target) || trigger.current?.contains(target)) return
      setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open, close])

  return (
    <div className="relative">
      <Button
        ref={trigger}
        variant="ghost"
        size="sm"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="dialog"
        title="What the provenance labels on every number mean"
      >
        {/* The icon is the whole control on a phone, where the four header
            buttons plus the brand ran 39px past a 375px viewport and put the
            entire page into horizontal scroll. The words stay in the DOM as
            screen-reader text, so the button keeps its accessible name instead
            of needing an aria-label that could drift from the visible label. */}
        <KeyRound className="h-3.5 w-3.5 shrink-0 sm:hidden" aria-hidden="true" />
        <span className="qdt-label max-sm:sr-only text-[10px]">Provenance key</span>
      </Button>

      {open ? (
        <div
          ref={panel}
          role="dialog"
          aria-label="Provenance key"
          className={
            'absolute right-0 top-[calc(100%+6px)] z-50 w-[23rem] rounded-md ' +
            'border border-hairline bg-surface-1 p-3 shadow-lg'
          }
        >
          <div className="mb-2 flex items-start justify-between gap-2">
            <p className="m-0 text-[11px] leading-relaxed text-ink-2">
              Every number this platform renders carries one of five labels.
              They are encoded by border and texture, never by colour alone.
            </p>
            <Button variant="ghost" size="icon" onClick={close} aria-label="Close the provenance key">
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>

          <dl className="m-0 flex flex-col gap-2">
            {PROVENANCE.map((provenance) => {
              const meta = PROVENANCE_META[provenance]
              return (
                <div key={provenance} className="flex gap-2">
                  <dt className="flex w-[4.5rem] shrink-0 items-start pt-px">
                    {meta.badge ? (
                      <ProvenanceBadge provenance={provenance} />
                    ) : (
                      <span className="qdt-label text-[9px] text-ink-3">no badge</span>
                    )}
                  </dt>
                  <dd className="m-0 min-w-0 text-[11px] leading-relaxed">
                    <span className="text-ink-1">{meta.label}</span>
                    <span className="text-ink-2"> — {meta.description}</span>
                  </dd>
                </div>
              )
            })}
          </dl>

          <p className="mt-2 mb-0 border-t border-hairline pt-2 text-[10px] leading-relaxed text-ink-3">
            A value with no badge is measured. Simulated and synthetic values
            are not observations of anything real, whatever the figure around
            them looks like.
          </p>
        </div>
      ) : null}
    </div>
  )
}
