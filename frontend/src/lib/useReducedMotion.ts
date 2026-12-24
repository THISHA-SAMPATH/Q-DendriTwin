import { useEffect, useState } from 'react'

export const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)'

/**
 * Whether the reader has asked their system for less motion.
 *
 * Subscribes rather than reading once: the setting can change while the page
 * is open, and a replay that keeps animating after someone turns the
 * preference on is exactly the thing the preference exists to stop.
 *
 * Defaults to `false` where `matchMedia` is unavailable, which is the same
 * answer a browser with no preference set gives.
 */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() => {
    if (typeof window === 'undefined') return false
    return window.matchMedia?.(REDUCED_MOTION_QUERY).matches ?? false
  })

  useEffect(() => {
    const media = window.matchMedia?.(REDUCED_MOTION_QUERY)
    if (!media) return
    const update = () => setReduced(media.matches)
    update()
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [])

  return reduced
}
