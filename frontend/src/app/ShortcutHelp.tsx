import { useCallback, useEffect, useRef } from 'react'

import { Button } from '@/components/ui/Button'

import { HELP_KEY, PANELS } from './panels'

interface ShortcutHelpProps {
  readonly open: boolean
  readonly onClose: () => void
}

/**
 * The shortcut list.
 *
 * Deliberately not a second dialog pattern: it borrows the provenance key's
 * treatment exactly -- same ghost trigger in the rail, same Escape, same
 * outside click, same panel surface -- because an instrument with two kinds of
 * popover has told the reader that one of them is decoration.
 *
 * The list is generated from `PANELS`, so a panel cannot be added without
 * appearing here, which is the same guarantee the provenance legend makes
 * about its labels.
 */
export function ShortcutHelp({ open, onClose }: ShortcutHelpProps) {
  const panel = useRef<HTMLDivElement>(null)

  const close = useCallback(() => onClose(), [onClose])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close()
    }
    const onClick = (event: MouseEvent) => {
      if (panel.current?.contains(event.target as Node)) return
      close()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open, close])

  useEffect(() => {
    if (open) panel.current?.focus()
  }, [open])

  if (!open) return null

  return (
    <div
      ref={panel}
      role="dialog"
      aria-label="Keyboard shortcuts"
      tabIndex={-1}
      className="absolute right-0 top-full z-30 mt-1 w-64 rounded-sm border border-line bg-surface-2 p-3 shadow-lg outline-none"
    >
      <p className="qdt-label mb-2 text-[10px] text-ink-3">Jump to a panel</p>

      <dl className="space-y-1.5">
        {PANELS.map((target) => (
          <div key={target.id} className="flex items-baseline justify-between gap-3">
            <dt className="text-[11px] text-ink-2">{target.label}</dt>
            <dd>
              <kbd className="qdt-num rounded-sm border border-line bg-surface-3 px-1.5 py-0.5 text-[10px] text-ink-1">
                {target.key}
              </kbd>
            </dd>
          </div>
        ))}
      </dl>

      <p className="mt-3 border-t border-line pt-2 text-[10px] leading-relaxed text-ink-3">
        <kbd className="qdt-num rounded-sm border border-line bg-surface-3 px-1 text-[10px]">
          {HELP_KEY}
        </kbd>{' '}
        opens this list,{' '}
        <kbd className="qdt-num rounded-sm border border-line bg-surface-3 px-1 text-[10px]">
          Esc
        </kbd>{' '}
        closes it. Keys are ignored while you are typing.
      </p>

      <div className="mt-3 flex justify-end">
        <Button variant="ghost" size="sm" onClick={close}>
          <span className="qdt-label text-[10px]">Close</span>
        </Button>
      </div>
    </div>
  )
}
