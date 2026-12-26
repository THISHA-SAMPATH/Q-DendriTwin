import { lazy, Suspense, useEffect, useRef, useState } from 'react'

import { ViewportBoundary } from '@/components/ViewportBoundary'
import { moleculeEnvelope } from '@/features/pharmacology/schemas'
import { meshSchema } from '@/features/twin/schemas'

import type { StageContent } from './LandingScene'

const LandingScene = lazy(() =>
  import('./LandingScene').then((m) => ({ default: m.LandingScene })),
)

/** Parsed as strictly as the live endpoint is: a damaged buffer must not draw. */
function parse(kind: StageContent['kind'], raw: unknown): StageContent {
  return kind === 'lesion'
    ? { kind, mesh: meshSchema.parse(raw) }
    : { kind, molecule: moleculeEnvelope.parse(raw).data }
}

/**
 * One 3D object on the overview page.
 *
 * Nothing is fetched until the object is near the viewport, and it stops
 * drawing when scrolled away. It turns by itself, so it carries a pause button
 * (WCAG 2.2.2), and starts paused for a reader who prefers reduced motion.
 */
export function Stage3D({
  kind,
  src,
  name,
}: {
  kind: StageContent['kind']
  src: string
  /** What the object is, for the button's accessible name: "the lesion". */
  name: string
}) {
  const host = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(false)
  const [content, setContent] = useState<StageContent | null>(null)
  const [failed, setFailed] = useState(false)
  const [paused, setPaused] = useState(
    () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false,
  )

  useEffect(() => {
    const element = host.current
    if (!element) return
    const observer = new IntersectionObserver(
      ([entry]) => setVisible(entry?.isIntersecting ?? false),
      { rootMargin: '160px' },
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (!visible || content || failed) return
    const abort = new AbortController()
    fetch(src, { signal: abort.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`${src}: HTTP ${response.status}`)
        return response.json()
      })
      .then((raw) => setContent(parse(kind, raw)))
      .catch((error: unknown) => {
        if (abort.signal.aborted) return
        console.error('[qdt] overview asset failed', error)
        setFailed(true)
      })
    return () => abort.abort()
  }, [visible, content, failed, src, kind])

  const unavailable = (
    <p className="stage-note">
      The 3D view could not be drawn in this browser. The caption describes the
      same object.
    </p>
  )

  return (
    <div ref={host} className={`stage stage-${kind}`}>
      {failed ? (
        unavailable
      ) : (
        <ViewportBoundary fallback={unavailable}>
          {content ? (
            <>
              <div aria-hidden className="stage-canvas">
                <Suspense fallback={null}>
                  <LandingScene content={content} moving={!paused} visible={visible} />
                </Suspense>
              </div>
              <button
                type="button"
                className="stage-toggle"
                aria-label={`${paused ? 'Turn' : 'Pause'} ${name}`}
                onClick={() => setPaused((p) => !p)}
              >
                {paused ? 'Turn' : 'Pause'}
              </button>
            </>
          ) : null}
        </ViewportBoundary>
      )}
    </div>
  )
}
