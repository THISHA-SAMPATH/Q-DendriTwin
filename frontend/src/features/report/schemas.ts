/**
 * The session report's shape.
 *
 * `links` is the part worth being strict about. Each entry is one arrow in the
 * blueprint's diagram and a statement of whether it exists, and the status is a
 * closed set — if the backend ever invents a value the UI has no styling or
 * wording for, it should fail at the boundary rather than render it.
 *
 * `available` is the third state, added in ADR-0043 with both. An arrow can
 * exist and carry this scan's data, exist and carry nothing because this scan
 * gave it nothing to carry, or not exist. Two states collapsed the first two,
 * and the report claimed the twin was "reconstructed from the mask this
 * analysis produced" on scans where no mask was produced.
 */

import { z } from 'zod'

import { quantitySchema } from '@/types/quantity'

export const LINK_STATES = ['connected', 'available', 'not_connected'] as const

const scan = z
  .object({
    digest: z.string(),
    media_type: z.string(),
    width: quantitySchema,
    height: quantitySchema,
    source_dataset: z.string().nullable(),
    uploaded_at: z.string(),
  })
  .transform((s) => ({
    digest: s.digest,
    mediaType: s.media_type,
    width: s.width,
    height: s.height,
    sourceDataset: s.source_dataset,
    uploadedAt: s.uploaded_at,
  }))

const diagnostics = z
  .object({
    label: z.string().nullable(),
    confidence: quantitySchema,
    latency_ms: quantitySchema,
    mask_available: z.boolean(),
    rules_recorded: quantitySchema,
    adapters: z.string(),
  })
  .transform((d) => ({
    label: d.label,
    confidence: d.confidence,
    latencyMs: d.latency_ms,
    maskAvailable: d.mask_available,
    rulesRecorded: d.rules_recorded,
    adapters: d.adapters,
  }))

const twin = z.object({
  built: z.boolean(),
  mesh_available: z.boolean(),
  note: z.string(),
})

const link = z.object({
  source: z.string(),
  target: z.string(),
  status: z.enum(LINK_STATES),
  detail: z.string(),
})

export const reportSchema = z
  .object({
    outcome: z.enum(['reconstructed', 'analysed', 'no_lesion_localised']),
    scan,
    diagnostics,
    twin,
    links: z.array(link),
    blueprint_note: z.string(),
    disclaimer: z.string(),
  })
  .transform((r) => ({
    outcome: r.outcome,
    scan: r.scan,
    diagnostics: r.diagnostics,
    twin: { built: r.twin.built, meshAvailable: r.twin.mesh_available, note: r.twin.note },
    links: r.links,
    blueprintNote: r.blueprint_note,
    disclaimer: r.disclaimer,
  }))

export const reportEnvelope = z.object({
  data: reportSchema,
  run: z.object({
    run_id: z.string(),
    git_sha: z.string(),
    seed: z.number(),
    model_version: z.string().nullish(),
    adapters: z.string(),
    created_at: z.string(),
  }),
})

export type Report = z.infer<typeof reportSchema>
export type PipelineLink = z.infer<typeof link>
