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
 *
 * `no_mask` carries the run id as well, even though Module 4 has nothing to
 * reconstruct from it. The session report still exists for that run, and it is
 * the case where its wording matters most -- an empty segmentation is not
 * evidence that a scan is free of disease, and a panel that could not fetch the
 * report would leave the reader with silence instead of that sentence.
 */
export type ScanState =
  | { status: 'none' }
  | { status: 'no_mask'; runId: string; sourceUrl: string | null }
  | {
      status: 'ready'
      runId: string
      sourceUrl: string | null
      /**
       * Non-null by construction: `ready` *means* the segmenter wrote a mask,
       * and that is the only reason the twin has anything to reconstruct. The
       * type says so, so the twin never has to re-check what the state already
       * promises.
       */
      maskUrl: string
    }

/**
 * `sourceUrl` is a local object URL for the bytes the user chose, not a path
 * the API will serve back. The twin shows it beside the reconstruction so a
 * reader can check a generated boundary against the frame it came from, and it
 * has to be the same bytes: a re-fetched copy would be a re-encode of the
 * image, which is a different thing to be judging a boundary against.
 *
 * Its lifetime is owned by whichever panel created it. That panel publishes
 * `{ status: 'none' }` before revoking, so no consumer is left holding a URL
 * that has already been released -- the ordering is load-bearing, and
 * `DiagnosticsPanel.pick` says so at the point where it matters.
 */

/** The run id of whatever was analysed, whether or not it produced a mask. */
export function analysedRunId(scan: ScanState): string | null {
  return scan.status === 'none' ? null : scan.runId
}

/**
 * Which module produced the run the rail is showing.
 *
 * The rail answers "what produced what is on screen", and with four modules
 * publishing into one slot it could not: the id changed whenever another panel
 * recomputed, with nothing on screen saying which panel that was. A reader
 * asking a provenance rail "which run?" was shown an id and left to guess.
 */
export type RunSource = 'Diagnostics' | 'Security'

export interface RunContextValue {
  run: RunMeta | null
  /** Where `run` came from, so the rail can name it rather than imply it. */
  runSource: RunSource | null
  publishRun: (run: RunMeta, source: RunSource) => void
  /**
   * The diagnostics scan currently on screen.
   *
   * Kept apart from `run` on purpose. `run` is last-write-wins across every
   * module and answers "what produced the figures in the panel it names".
   * This answers a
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
  /**
   * The run whose reconstruction has been built, if any.
   *
   * The session report is assembled from `analyses`, and building a twin
   * *writes* to that row -- it is what sets `analyses.mesh_path`. So the report
   * is not immutable, and caching it as though it were is what put "No
   * reconstruction has been requested for this scan" directly beneath a
   * rendered twin in Milestone 7.
   *
   * That was first fixed by invalidating the report when the twin finished,
   * which is timing-bound and therefore wrong: when the report's own fetch is
   * still in flight at that moment, the stale response lands afterwards and
   * wins. The end-to-end suite caught exactly that on its first run.
   *
   * Putting the fact in the query key instead removes the race rather than
   * narrowing it. A report before reconstruction and a report after it are
   * genuinely two different answers, so they are two different queries.
   */
  reconstructedRunId: string | null
  publishReconstruction: (runId: string) => void
}

export const RunContext = createContext<RunContextValue | null>(null)

export function useRun(): RunContextValue {
  const value = useContext(RunContext)
  if (!value) throw new Error('useRun must be used inside a RunProvider')
  return value
}
