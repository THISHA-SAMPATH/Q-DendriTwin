import { useQuery } from '@tanstack/react-query'

import { apiGet } from '@/lib/api'

import { reportEnvelope } from './schemas'

/**
 * A report is assembled from rows that do not change once written, so it is
 * cached indefinitely like the twin. The one thing that *can* change is whether
 * a reconstruction has been built since, which is why the panel invalidates
 * this key rather than polling for it.
 */
export function useReport(runId: string | null) {
  return useQuery({
    queryKey: ['report', runId],
    queryFn: () => apiGet(`/api/session/${runId}`, reportEnvelope),
    enabled: Boolean(runId),
    staleTime: Infinity,
    retry: false,
  })
}
