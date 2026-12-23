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

import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'

import { apiGet } from '@/lib/api'

import { meshSchema, twinEnvelope } from './schemas'

export function useTwin(runId: string | null) {
  const client = useQueryClient()
  const query = useQuery({
    queryKey: ['twin', runId],
    queryFn: () => apiGet(`/api/twin/${runId}`, twinEnvelope),
    enabled: Boolean(runId),
    staleTime: Infinity,
    retry: false,
  })

  // Reconstructing is a write as far as the session report is concerned: it is
  // what sets `analyses.mesh_path`, and the report is assembled from that row.
  //
  // Without this the report sits on its own `staleTime: Infinity` cache entry,
  // fetched moments earlier while the twin was still building, and tells the
  // reader that no reconstruction has been requested -- directly beneath the
  // reconstruction. That was on screen before it was fixed.
  const built = query.data?.data.outcome === 'reconstructed'
  useEffect(() => {
    if (!runId || !built) return
    void client.invalidateQueries({ queryKey: ['report', runId] })
  }, [client, runId, built])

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
