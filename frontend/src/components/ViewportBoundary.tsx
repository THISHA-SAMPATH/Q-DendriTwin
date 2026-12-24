import { Component, type ReactNode } from 'react'

/**
 * Keeps a failing GPU from taking the application with it.
 *
 * Measured, not supposed: with WebGL unavailable, `THREE.WebGLRenderer: Error
 * creating WebGL context` escapes as a React render error, and because nothing
 * caught it the whole tree unmounted. The page went blank -- zero landmarks,
 * an empty `<main>`. Not a broken viewport: no diagnosis, no security panel,
 * no molecular results, on a machine that could have shown all three.
 *
 * React Three Fiber's own `fallback` prop does not cover this. It renders when
 * the Canvas reports itself unsupported; a renderer that throws mid-creation
 * is a different path, and only an error boundary catches a throw.
 *
 * This matters here more than it would elsewhere. The target machine is an
 * 8GB laptop on Intel integrated graphics with no CUDA, where a blocklisted
 * driver, a remote session, or simply too many live contexts are ordinary.
 * The 3D views are illustrative by design (ADR-0029): every number they
 * stand for is also printed beside them, so losing the picture costs a
 * reader nothing they cannot read in text -- but only if the text survives.
 */
export class ViewportBoundary extends Component<
  { children: ReactNode; fallback: ReactNode },
  { failed: boolean }
> {
  override state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  override componentDidCatch(error: unknown) {
    //: Logged rather than swallowed: a reader seeing the fallback deserves a
    //: developer able to find out why, and a context failure is worth knowing
    //: about even when the page survives it.
    console.error('[qdt] viewport failed, falling back to text', error)
  }

  override render() {
    return this.state.failed ? this.props.fallback : this.props.children
  }
}
