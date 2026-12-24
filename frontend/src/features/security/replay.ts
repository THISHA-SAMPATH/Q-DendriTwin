/**
 * Working out who was refused in a recorded round.
 *
 * Kept apart from the drawing because this is the part that can be wrong in a
 * way nobody would see: a replay that marks the wrong hospital as refused
 * still looks like a working animation.
 */

import type { Progression, RoundPoint } from './schemas'

export interface ClientState {
  name: string
  /** Whether the record names this client among the round's refusals. */
  refused: boolean
  /** The record's own reason, shown rather than paraphrased. */
  reason: string | null
}

/**
 * Each client's standing in one round.
 *
 * Refusals are matched by the name the reason string starts with -- the record
 * writes them as "hospital-B: refusing to derive a key from ...". A client the
 * reasons do not name is accepted.
 *
 * When the reasons do not match any known client, the extra refusals are still
 * reported through `unattributed` rather than being dropped or pinned on an
 * arbitrary node. A round that refused someone must never draw as though
 * everyone got through.
 */
export function clientsInRound(
  names: readonly string[],
  round: RoundPoint,
): { clients: ClientState[]; unattributed: number } {
  const reasons = round.rejectedReasons
  const matched = new Set<string>()

  const clients = names.map((name) => {
    const reason = reasons.find((text) => text.startsWith(`${name}:`)) ?? null
    if (reason !== null) matched.add(name)
    return { name, refused: reason !== null, reason }
  })

  const refusedCount = round.rejectedClients.value ?? 0
  return { clients, unattributed: Math.max(0, refusedCount - matched.size) }
}

/**
 * Client labels, falling back to numbers when the record does not name them.
 *
 * Never invents a name. "Client 2" is honest about knowing only the count;
 * "hospital-B" when the record did not say so would not be.
 */
export function clientLabels(progression: Progression): string[] {
  if (progression.clientNames.length > 0) return [...progression.clientNames]
  const total = progression.nClients.value ?? 0
  return Array.from({ length: Math.max(0, Math.round(total)) }, (_, i) => `Client ${i + 1}`)
}

/** Where a round's metric sits on the run's own scale, as 0..1. */
export function metricPosition(
  rounds: readonly RoundPoint[],
  index: number,
): number | null {
  const values = rounds
    .map((r) => r.globalMetric?.value)
    .filter((v): v is number => v !== null && v !== undefined)
  if (values.length === 0) return null
  const current = rounds[index]?.globalMetric?.value
  if (current === null || current === undefined) return null

  const low = Math.min(...values)
  const high = Math.max(...values)
  //: A flat run is not an error -- the honest condition plateaus -- so it maps
  //: to the top rather than dividing by zero.
  if (high === low) return 1
  return (current - low) / (high - low)
}

/** Total bytes across every round replayed so far, inclusive. */
export function bytesThrough(rounds: readonly RoundPoint[], index: number): number {
  let total = 0
  for (let i = 0; i <= index && i < rounds.length; i += 1) {
    total += rounds[i]?.bytesTransferred.value ?? 0
  }
  return total
}
