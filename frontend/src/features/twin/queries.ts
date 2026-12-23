/**
 * Data access for the twin.
 *
 * Queries, not mutations: a reconstruction is a pure function of a mask that
 * never changes, so it is safe to cache, safe to refetch and safe to fire on
 * mount. The mask is what it is for the life of the run directory, which is why
 * `staleTime` is Infinity — refetching would spend CPU on an Intel iGPU machine
 * to get a byte-identical answer.
 *
 * The buffers are fetched only once the envelope has said there are some, so a
 * scan with no lesion never downloads an empty mesh.
 */

import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'

import { useRun } from '@/app/runContext'
import { apiGet } from '@/lib/api'

import { meshSchema, twinEnvelope } from './schemas'

export function useTwin(runId: string | null) {
  const { publishReconstruction } = useRun()
  const query = useQuery({
    queryKey: ['twin', runId],
    queryFn: () => apiGet(`/api/twin/${runId}`, twinEnvelope),
    enabled: Boolean(runId),
    staleTime: Infinity,
    retry: false,
  })

  // Reconstructing is a write as far as the session report is concerned: it is
  // what sets `analyses.mesh_path`, and the report is assembled from that row.
  // Announcing it puts the fact in the report's query key, so the report that
  // mentions a reconstruction is a different query from the one that cannot.
  // See `RunContextValue.reconstructedRunId` for why this is not an
  // invalidation.
  const built = query.data?.data.outcome === 'reconstructed'
  useEffect(() => {
    if (!runId || !built) return
    publishReconstruction(runId)
  }, [publishReconstruction, runId, built])

  return query
}

export function useTwinMesh(meshUrl: string | null) {
  return useQuery({
    queryKey: ['twin', 'mesh', meshUrl],
    queryFn: () => apiGet(meshUrl as string, meshSchema),
    enabled: Boolean(meshUrl),
    staleTime: Infinity,
    retry: false,
  })
}
