import { createContext, useContext } from 'react'

import type { RunMeta } from '@/types/provenance'

/**
 * The context object and its hook, kept apart from the provider component.
 *
 * Same reason as `components/ui/buttonVariants.ts`: a module that exports both
 * a component and a non-component breaks React Fast Refresh, so the provider
 * lives in RunProvider.tsx and everything non-component lives here.
 */
/**
 * What Module 1 has produced for Module 4 to reconstruct from.
 *
 * A bare run id is not enough, and the difference matters on screen. Three
 * states exist, not two: nothing analysed yet, a scan analysed whose segmenter
 * found nothing, and a scan with a mask on disk. Collapsing the middle one into
 * "no scan" made the twin tell a user who had just analysed a frame to go and
 * analyse a frame — which reads as the panel having missed what they did.
 *
 * The middle state is not rare. On `malignant (10)` of BUSI the real segmenter
 * localises nothing at all, and the held-out empty-mask rate is 3.1%.
 */
export type ScanState =
  | { status: 'none' }
  | { status: 'no_mask' }
  | { status: 'ready'; runId: string }

export interface RunContextValue {
  run: RunMeta | null
  publishRun: (run: RunMeta) => void
  /**
   * The diagnostics scan currently on screen.
   *
   * Kept apart from `run` on purpose. `run` is last-write-wins across every
   * module and answers "what produced what is on screen". This answers a
   * different and narrower question: "what can Module 4 reconstruct from".
   * Reusing `run` would break as soon as the twin published its own run — the
   * twin would then be asking the backend to reconstruct from itself, and get
   * a 404.
   *
   * This is the seam between Module 1 and Module 4, and the platform is
   * supposed to be one pipeline rather than four demos, so it is explicit.
   */
  scan: ScanState
  publishScan: (scan: ScanState) => void
}

export const RunContext = createContext<RunContextValue | null>(null)

export function useRun(): RunContextValue {
  const value = useContext(RunContext)
  if (!value) throw new Error('useRun must be used inside a RunProvider')
  return value
}
