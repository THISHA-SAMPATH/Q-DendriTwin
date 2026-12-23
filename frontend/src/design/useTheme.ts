import { useEffect, useState } from 'react'

export type ThemeName = 'dark' | 'light'

/** The theme as it stands right now, outside React. */
export function currentTheme(): ThemeName {
  if (typeof document === 'undefined') return 'dark'
  return document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark'
}

/**
 * The active theme, as a value that re-renders when it changes.
 *
 * The theme lives in one place — `data-theme` on the document element — and the
 * top rail is what writes it. CSS follows automatically; canvas does not. A
 * WebGL scene has already baked its colours into vertex buffers and materials
 * by the time the attribute flips, so without this it keeps the dark theme's
 * palette on a white page.
 *
 * An observer rather than a context because the writer is a sibling component
 * holding local state, and a context would mean threading a provider through
 * the app to serve one panel. The attribute is the source of truth either way.
 */
export function useTheme(): ThemeName {
  const [theme, setTheme] = useState<ThemeName>(currentTheme)

  useEffect(() => {
    const target = document.documentElement
    const observer = new MutationObserver(() => setTheme(currentTheme()))
    observer.observe(target, { attributes: true, attributeFilter: ['data-theme'] })
    return () => observer.disconnect()
  }, [])

  return theme
}
