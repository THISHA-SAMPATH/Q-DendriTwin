import { useEffect } from 'react'

import { HELP_KEY, PANELS } from './panels'

/**
 * Keys that jump between panels, and the one that explains them.
 *
 * Three rules keep a global key listener from becoming a hazard:
 *
 * 1. **Never while typing.** A bare digit must reach a text field, a select
 *    and anything `contenteditable`. Without this, typing a threshold into an
 *    input scrolls the page out from under the person typing.
 * 2. **Never with a modifier.** `Ctrl`/`Cmd`+1 switches browser tabs and
 *    `Alt`+1 is a Windows accelerator; intercepting them takes something that
 *    was never ours to take.
 * 3. **Never when a dialog is open.** The provenance key and the shortcut list
 *    both close on Escape and both trap their own keys; a digit pressed inside
 *    one should do nothing rather than scroll the page behind it.
 */
export function useShortcuts(onHelp: () => void, enabled = true): void {
  useEffect(() => {
    if (!enabled) return

    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return

      const target = event.target as HTMLElement | null
      const tag = target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return

      // Both checks, and the attribute one matters most. `isContentEditable`
      // is the obvious test and is false for a descendant in some engines and
      // unimplemented in jsdom, so a digit typed into a nested span inside an
      // editable region would scroll the page. `closest` walks up, and the
      // `:not` keeps `contenteditable="false"` from counting as editable.
      if (target?.isContentEditable) return
      if (target?.closest('[contenteditable]:not([contenteditable="false"])')) return

      if (target?.closest('[role="dialog"]')) return

      if (event.key === HELP_KEY) {
        event.preventDefault()
        onHelp()
        return
      }

      const panel = PANELS.find((candidate) => candidate.key === event.key)
      if (!panel) return

      const element = document.getElementById(panel.id)
      if (!element) return

      event.preventDefault()

      // Honour the system setting rather than the default smooth scroll: a
      // long jump animated past three panels is exactly what someone who asked
      // for reduced motion asked not to see.
      const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      element.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' })

      // Scrolling alone leaves a screen reader and the Tab order where they
      // were, so the jump would be visual only.
      element.focus({ preventScroll: true })
    }

    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onHelp, enabled])
}
