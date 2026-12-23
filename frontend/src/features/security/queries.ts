/**
 * Data access for the security panel.
 *
 * The session is a mutation rather than a query: running one is an action a
 * user takes, it is not idempotent in intent (the point is to see what a chosen
 * attack does), and it should never fire on mount or on a window focus. The
 * curve and the recorded round are queries — both are stable reference data.
 */

import { useMutation, useQuery } from '@tanstack/react-query'

import { apiGet, apiPost, query } from '@/lib/api'

import {
  federatedRoundEnvelope,
  keyRateCurveEnvelope,
  qkdSessionEnvelope,
  type AttackId,
} from './schemas'

const BASE = '/api/security'

export interface SessionParams {
  distanceKm: number
  pulses: number
  attack: AttackId
}

export function useQkdSession() {
  return useMutation({
    mutationKey: ['qkd', 'session'],
    mutationFn: ({ distanceKm, pulses, attack }: SessionParams) =>
      apiPost(`${BASE}/qkd/session`, qkdSessionEnvelope, {
        distance_km: distanceKm,
        pulses,
        attack,
      }),
  })
}

export function useKeyRateCurve(maxDistanceKm = 250) {
  return useQuery({
    queryKey: ['qkd', 'curve', maxDistanceKm],
    queryFn: () =>
      apiGet(
        `${BASE}/qkd/key-rate-curve${query({ max_distance_km: maxDistanceKm })}`,
        keyRateCurveEnvelope,
      ),
    // The curve is deterministic for a given channel, so it never goes stale
    // within a session. Refetching it would only cost this machine memory.
    staleTime: Infinity,
  })
}

export function useFederatedRound(eve: boolean) {
  return useQuery({
    queryKey: ['federated', 'round', eve],
    queryFn: () =>
      apiGet(
        `${BASE}/federated/round${query({ round_id: 'latest', eve })}`,
        federatedRoundEnvelope,
      ),
    staleTime: Infinity,
  })
}
