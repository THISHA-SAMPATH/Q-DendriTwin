/**
 * Response schemas for Module 2, mirroring `backend/app/schemas/security.py`.
 *
 * Written by hand rather than generated: the generated OpenAPI client is a
 * Milestone 6 item, and until then a hand-written schema that *fails loudly* on
 * a mismatch is better than generated types that silently drift. Every field
 * here is asserted against the live API by `queries.test.ts`.
 */

import { z } from 'zod'

import { quantitySchema } from '@/types/quantity'

/** A `Quantity` as the API sends it, converted to this codebase's casing. */
const runMetaSchema = z
  .object({
    run_id: z.string(),
    git_sha: z.string(),
    seed: z.number(),
    model_version: z.string().nullish(),
    adapters: z.string(),
    created_at: z.string(),
  })
  .transform((r) => ({
    runId: r.run_id,
    gitSha: r.git_sha,
    seed: r.seed,
    modelVersion: r.model_version,
    adapters: r.adapters,
    createdAt: r.created_at,
  }))

/** `Envelope[T]` — payload plus the run that produced it. */
function envelope<T extends z.ZodTypeAny>(data: T) {
  return z.object({ data, run: runMetaSchema })
}

export const qkdSessionSchema = z
  .object({
    distance_km: quantitySchema,
    pulses: quantitySchema,
    attack: z.string().nullable(),
    qber: quantitySchema,
    y1_lower: quantitySchema,
    e1_upper: quantitySchema,
    key_rate: quantitySchema,
    secure: z.boolean(),
    aborted: z.boolean(),
    abort_reason: z.string().nullable(),
    pns_flagged: z.boolean(),
    qber_rule_would_abort: z.boolean(),
    missed_by_qber_rule: z.boolean(),
    interpretation: z.string(),
  })
  .transform((s) => ({
    distanceKm: s.distance_km,
    pulses: s.pulses,
    attack: s.attack,
    qber: s.qber,
    y1Lower: s.y1_lower,
    e1Upper: s.e1_upper,
    keyRate: s.key_rate,
    secure: s.secure,
    aborted: s.aborted,
    abortReason: s.abort_reason,
    pnsFlagged: s.pns_flagged,
    qberRuleWouldAbort: s.qber_rule_would_abort,
    missedByQberRule: s.missed_by_qber_rule,
    interpretation: s.interpretation,
  }))

export const keyRateCurveSchema = z
  .object({
    points: z.array(
      z
        .object({
          distance_km: quantitySchema,
          transmittance: quantitySchema,
          gain_signal: quantitySchema,
          qber: quantitySchema,
          y1_lower: quantitySchema,
          key_rate: quantitySchema,
          secure: z.boolean(),
        })
        .transform((p) => ({
          distanceKm: p.distance_km,
          transmittance: p.transmittance,
          gainSignal: p.gain_signal,
          qber: p.qber,
          y1Lower: p.y1_lower,
          keyRate: p.key_rate,
          secure: p.secure,
        })),
    ),
    cutoff_low_km: quantitySchema.nullable(),
    cutoff_high_km: quantitySchema.nullable(),
    qber_at_cutoff: quantitySchema.nullable(),
    note: z.string(),
  })
  .transform((c) => ({
    points: c.points,
    cutoffLowKm: c.cutoff_low_km,
    cutoffHighKm: c.cutoff_high_km,
    qberAtCutoff: c.qber_at_cutoff,
    note: c.note,
  }))

export const federatedRoundSchema = z
  .object({
    round_id: z.string(),
    eve: z.boolean(),
    accepted_clients: quantitySchema,
    rejected_clients: quantitySchema,
    global_metric: quantitySchema.nullable(),
    rejected_reasons: z.array(z.string()),
    source: z.string(),
    note: z.string(),
  })
  .transform((r) => ({
    roundId: r.round_id,
    eve: r.eve,
    acceptedClients: r.accepted_clients,
    rejectedClients: r.rejected_clients,
    globalMetric: r.global_metric,
    rejectedReasons: r.rejected_reasons,
    source: r.source,
    note: r.note,
  }))

export const qkdSessionEnvelope = envelope(qkdSessionSchema)
export const keyRateCurveEnvelope = envelope(keyRateCurveSchema)
export const federatedRoundEnvelope = envelope(federatedRoundSchema)

export type QkdSession = z.infer<typeof qkdSessionSchema>
export type KeyRateCurve = z.infer<typeof keyRateCurveSchema>
export type FederatedRound = z.infer<typeof federatedRoundSchema>
export type RunMetaDto = z.infer<typeof runMetaSchema>

/** Attacks the API accepts, with the label and explanation the UI shows. */
export const ATTACKS = [
  {
    id: null,
    label: 'None',
    description: 'An honest channel. Loss and dark counts only.',
  },
  {
    id: 'intercept_resend',
    label: 'Intercept-resend',
    description:
      'Eve measures in a random basis and resends. Drives QBER toward 25%, so QBER monitoring catches it.',
  },
  {
    id: 'pns',
    label: 'Photon-number split',
    description:
      'Eve keeps one photon from multi-photon pulses. Introduces NO errors, so QBER does not move — only the decoy-state bound catches it.',
  },
  {
    id: 'beam_splitter',
    label: 'Beam-splitter',
    description:
      'Eve taps a share of the light. Indistinguishable from loss: no rule fires, and the key rate simply falls.',
  },
] as const

export type AttackId = (typeof ATTACKS)[number]['id']
