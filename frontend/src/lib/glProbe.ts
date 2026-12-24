/**
 * A development-only window onto what the GPU is holding.
 *
 * Three.js frees GPU memory when something calls `dispose()` on a geometry,
 * material or texture. React Three Fiber does that automatically for objects
 * it created declaratively, and does not for anything built by hand -- this
 * application builds its lesion geometry and its instanced molecular meshes
 * by hand. A leak there is invisible: the picture is correct, the tests pass,
 * and the page accumulates buffers until the browser drops the context.
 *
 * `renderer.info` already counts exactly this, but r3f keeps the renderer in
 * React state where a test cannot reach it. This registry is the smallest
 * thing that exposes it.
 *
 * Nothing here ships: every function returns immediately outside a dev build,
 * and the bundler drops the branch entirely, so the production bundle has no
 * registry, no global, and no reference to the renderers.
 */

export interface GLCounts {
  geometries: number
  textures: number
  programs: number
  calls: number
  triangles: number
}

interface Probe {
  info: {
    memory: { geometries: number; textures: number }
    programs?: unknown[] | null
    render: { calls: number; triangles: number }
  }
}

const REGISTRY = '__qdtGL'

type Registry = Map<string, Probe>

function registry(): Registry | null {
  if (!import.meta.env.DEV) return null
  const host = window as unknown as Record<string, unknown>
  if (!host[REGISTRY]) host[REGISTRY] = new Map<string, Probe>()
  return host[REGISTRY] as Registry
}

/** Call from a Canvas `onCreated`. The name identifies the viewport. */
export function registerRenderer(name: string, gl: unknown): void {
  registry()?.set(name, gl as Probe)
}

/**
 * Call when the viewport unmounts. The renderer is gone by then; leaving a
 * dead entry behind would make a disposed viewport look like a live one.
 */
export function unregisterRenderer(name: string): void {
  registry()?.delete(name)
}

/** What the named renderer currently holds, or null if it is not mounted. */
export function readCounts(name: string): GLCounts | null {
  const probe = registry()?.get(name)
  if (!probe) return null
  const { memory, programs, render } = probe.info
  return {
    geometries: memory.geometries,
    textures: memory.textures,
    programs: programs?.length ?? 0,
    calls: render.calls,
    triangles: render.triangles,
  }
}
