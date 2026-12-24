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
  moleculeEnvelope,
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

/**
 * The recorded structure of one compound.
 *
 * Fetched on selection rather than with the ranking: 25 structures is a
 * quarter-megabyte of coordinates to draw one of them, and a reader who never
 * opens a molecule should not pay for 25.
 */
export function useMolecule(cid: string | null) {
  return useQuery({
    queryKey: ['screening', 'molecule', cid],
    queryFn: () => apiGet(`${BASE}/molecule/${cid}`, moleculeEnvelope),
    enabled: cid !== null,
    staleTime: Infinity,
  })
}
