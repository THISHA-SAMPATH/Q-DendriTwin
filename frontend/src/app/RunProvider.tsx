import { useCallback, useMemo, useState, type ReactNode } from 'react'

import type { RunMeta } from '@/types/provenance'

import { RunContext, type ScanState } from './runContext'

/**
 * Holds the most recent run, for the top rail.
 *
 * The rail's whole purpose is traceability: every screenshot of this
 * application is meant to carry the run id, commit and seed that produced the
 * figures in it. That only works if whichever panel last computed something can
 * say so. A context rather than props threaded through `CommandCentre` because
 * all four modules will publish here as they are wired, and each would
 * otherwise add another callback to the same two components.
 *
 * Deliberately last-write-wins and not persisted. It answers "what produced
 * what is on screen right now", which is a different question from the run
 * history the backend stores.
 */
export function RunProvider({ children }: { children: ReactNode }) {
  const [run, setRun] = useState<RunMeta | null>(null)
  const [scan, setScan] = useState<ScanState>({ status: 'none' })
  const [reconstructedRunId, setReconstructed] = useState<string | null>(null)

  const publishRun = useCallback((next: RunMeta) => setRun(next), [])
  const publishScan = useCallback((next: ScanState) => setScan(next), [])
  const publishReconstruction = useCallback((runId: string) => setReconstructed(runId), [])

  const value = useMemo(
    () => ({
      run,
      publishRun,
      scan,
      publishScan,
      reconstructedRunId,
      publishReconstruction,
    }),
    [run, publishRun, scan, publishScan, reconstructedRunId, publishReconstruction],
  )
  return <RunContext.Provider value={value}>{children}</RunContext.Provider>
}
