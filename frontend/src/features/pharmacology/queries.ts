/**
 * Data access for the pharmacology panel.
 *
 * Both are queries, and both are recorded results rather than live computation
 * (ADR-0020), so neither goes stale within a session. The ranking takes a
 * backend because switching arms is the point of the panel; the benchmark takes
 * nothing because it *is* the whole comparison.
 */

import { useQuery } from '@tanstack/react-query'

import { apiGet, query } from '@/lib/api'

import {
  benchmarkEnvelope,
  screeningEnvelope,
  type BackendId,
} from './schemas'

const BASE = '/api/screening'

export function useRanking(backend: BackendId, topK = 25) {
  return useQuery({
    queryKey: ['screening', 'ranking', backend, topK],
    queryFn: () =>
      apiGet(
        `${BASE}/ranking${query({ backend, top_k: topK })}`,
        screeningEnvelope,
      ),
    staleTime: Infinity,
  })
}

export function useBenchmark() {
  return useQuery({
    queryKey: ['screening', 'benchmark'],
    queryFn: () => apiGet(`${BASE}/benchmark`, benchmarkEnvelope),
    staleTime: Infinity,
  })
}
