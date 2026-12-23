import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Make a scroll container reachable by keyboard, but only while it scrolls.
 *
 * A `div` with `overflow: auto` scrolls with the mouse wheel and with a
 * trackpad, and not at all with a keyboard. Nothing inside it is focusable
 * unless the content happens to contain a link or a control, so the content
 * below the fold is simply unreachable without a pointer. This application had
 * seven such containers and the panels are capped in height by design, so the
 * hidden fraction was most of each panel: measured at 1280x800, the
 * diagnostics body showed 503px of 962px.
 *
 * WCAG 2.1.1 (Keyboard) is the rule this breaks, and `tabindex="0"` is the
 * whole fix: a focusable element scrolls with the arrow keys, Page Up/Down,
 * Home and End, for free, from the browser.
 *
 * The reason this is a hook rather than a literal `tabIndex={0}` is the word
 * **while**. A tab stop that cannot scroll is a dead stop -- it takes a
 * keypress and does nothing, and five of them in a row is exactly the kind of
 * noise this interface already has too much of. So the attribute appears only
 * when the element actually overflows, which is checked on resize and whenever
 * its contents change.
 *
 * Returns the ref to attach, and the props to spread. Give `label` the name a
 * screen reader should read on focus.
 */
export function useScrollable<T extends HTMLElement>(label: string) {
  const ref = useRef<T | null>(null)
  const [overflows, setOverflows] = useState(false)

  const measure = useCallback(() => {
    const element = ref.current
    if (!element) return
    // A pixel of slack: sub-pixel layout makes scrollHeight exceed clientHeight
    // by a fraction on elements that do not actually scroll.
    setOverflows(element.scrollHeight - element.clientHeight > 1)
  }, [])

  useEffect(() => {
    const element = ref.current
    if (!element) return
    measure()

    // jsdom has neither observer, and the unit tests do not exercise layout.
    // Feature-detect rather than require a polyfill the browser never uses.
    const observers: { disconnect: () => void }[] = []

    if (typeof ResizeObserver !== 'undefined') {
      // The element itself, for viewport changes, and its first child, because
      // a container's own box does not change when its contents grow.
      const resize = new ResizeObserver(measure)
      resize.observe(element)
      if (element.firstElementChild) resize.observe(element.firstElementChild)
      observers.push(resize)
    }

    if (typeof MutationObserver !== 'undefined') {
      // Content arriving from a query, a panel switching out of its empty
      // state, a <details> opening: none of these resize the container.
      const mutation = new MutationObserver(measure)
      mutation.observe(element, {
        childList: true,
        subtree: true,
        characterData: true,
      })
      observers.push(mutation)
    }

    return () => observers.forEach((observer) => observer.disconnect())
  }, [measure])

  return {
    ref,
    overflows,
    props: overflows
      ? ({
          tabIndex: 0,
          // `group` and not `region`: a region is a landmark, and five more
          // landmarks would bury the three this page actually has.
          role: 'group',
          'aria-label': `${label}, scrollable`,
        } as const)
      : ({} as const),
  }
}
