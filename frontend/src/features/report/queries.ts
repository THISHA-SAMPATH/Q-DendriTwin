import { useQuery } from '@tanstack/react-query'

import { apiGet } from '@/lib/api'

import { reportEnvelope } from './schemas'

/**
 * A report is assembled from recorded rows, and one of them is still being
 * written while the page is open: building a twin sets `analyses.mesh_path`.
 *
 * So `reconstructed` is part of the key, not a trigger to invalidate. Before
 * and after a reconstruction are two different answers from the server, and
 * treating them as two queries is what makes the panel correct regardless of
 * which request finishes first.
 */
export function useReport(runId: string | null, reconstructed = false) {
  return useQuery({
    queryKey: ['report', runId, reconstructed],
    queryFn: () => apiGet(`/api/session/${runId}`, reportEnvelope),
    enabled: Boolean(runId),
    staleTime: Infinity,
    retry: false,
  })
}
