import { useQuery } from '@tanstack/react-query'
import { z } from 'zod'

import { apiGet } from '@/lib/api'

/**
 * Whether the API is reachable, for the top rail's status pill.
 *
 * `/api/ready` rather than `/api/health`: health answers "the process is up",
 * readiness answers "the database, the data root, the adapters and the model
 * artefacts are all present". A rail that reads green while the segmenter has
 * no weights on disk would be worse than one that reads nothing.
 */
const readySchema = z.object({
  ready: z.boolean(),
  checks: z.array(
    z.object({
      name: z.string(),
      ok: z.boolean(),
      detail: z.string().nullish(),
    }),
  ),
})

export function useReady() {
  return useQuery({
    queryKey: ['ready'],
    queryFn: () => apiGet('/api/ready', readySchema),
    refetchInterval: 30_000,
    retry: false,
    staleTime: 15_000,
  })
}
