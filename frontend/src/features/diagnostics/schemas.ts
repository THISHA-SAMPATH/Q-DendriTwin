/**
 * Response schemas for Module 1, mirroring `backend/app/schemas/diagnostics.py`.
 *
 * Shapes taken from captured responses in `__fixtures__/`, which cover all four
 * branches the API can take: a benign scan where no rule fires, a malignant one
 * where a rule does, a lesion-free scan that is still classified, and a scan
 * where nothing was localised at all.
 */

import { z } from 'zod'

import { PROVENANCE } from '@/types/provenance'
import { quantitySchema } from '@/types/quantity'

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

/** The decision boundary the classifier's label is read off. */
export const DECISION_THRESHOLD = 0.5

export const OUTCOMES = ['classified', 'no_lesion_localised'] as const
export type Outcome = (typeof OUTCOMES)[number]

const ruleSchema = z.object({
  expression: z.string(),
  rank: z.number(),
  support: quantitySchema,
  fidelity: quantitySchema,
  fired: z.boolean(),
})

const segmentationSchema = z
  .object({
    area_px: quantitySchema,
    area_fraction: quantitySchema,
    latency_ms: quantitySchema,
    width: quantitySchema,
    height: quantitySchema,
    mask_url: z.string().nullish(),
    probability_url: z.string().nullish(),
    //: Null together with probability_url, never on its own: a sweep with no
    //: marked threshold could not say which mask the result came from. A
    //: Quantity, not a bare number: it is shown to a reader, so it carries
    //: where it came from.
    threshold: quantitySchema.nullish(),
    model_version: z.string(),
    synthetic: z.boolean(),
  })
  .transform((s) => ({
    areaPx: s.area_px,
    areaFraction: s.area_fraction,
    latencyMs: s.latency_ms,
    width: s.width,
    height: s.height,
    maskUrl: s.mask_url ?? null,
    probabilityUrl: s.probability_url ?? null,
    threshold: s.threshold ?? null,
    modelVersion: s.model_version,
    synthetic: s.synthetic,
  }))

const classificationSchema = z
  .object({
    label: z.string(),
    confidence: quantitySchema,
    latency_ms: quantitySchema,
    //: The segmentation beside it has always named its model. This did not,
    //: so the platform's most consequential figure -- the verdict and its
    //: confidence -- was the one with no model attached to it anywhere.
    model_version: z.string(),
    synthetic: z.boolean(),
  })
  .transform((c) => ({
    label: c.label,
    confidence: c.confidence,
    latencyMs: c.latency_ms,
    modelVersion: c.model_version,
    synthetic: c.synthetic,
  }))

const cohortSchema = z
  .object({
    n_test: quantitySchema,
    accuracy: quantitySchema,
    base_rate: quantitySchema,
    roc_auc: quantitySchema,
    dice_mean: quantitySchema,
    dice_median: quantitySchema,
    rule_fidelity_capped: quantitySchema,
    empty_mask_rate: quantitySchema,
    normal_false_positive_area: quantitySchema,
    source: z.string(),
  })
  .transform((c) => ({
    nTest: c.n_test,
    accuracy: c.accuracy,
    baseRate: c.base_rate,
    rocAuc: c.roc_auc,
    diceMean: c.dice_mean,
    diceMedian: c.dice_median,
    ruleFidelityCapped: c.rule_fidelity_capped,
    emptyMaskRate: c.empty_mask_rate,
    normalFalsePositiveArea: c.normal_false_positive_area,
    source: c.source,
  }))

const analysisSchema = z
  .object({
    outcome: z.enum(OUTCOMES),
    segmentation: segmentationSchema,
    classification: classificationSchema.nullish(),
    rules: z.array(ruleSchema),
    any_rule_fired: z.boolean(),
    features: z.record(z.string(), z.number()).nullish(),
    feature_provenance: z.enum(PROVENANCE),
    feature_scaling: z.string(),
    cohort: cohortSchema,
    note: z.string(),
  })
  .transform((a) => ({
    outcome: a.outcome,
    segmentation: a.segmentation,
    classification: a.classification ?? null,
    rules: a.rules,
    anyRuleFired: a.any_rule_fired,
    features: a.features ?? null,
    featureProvenance: a.feature_provenance,
    featureScaling: a.feature_scaling,
    cohort: a.cohort,
    note: a.note,
  }))

export const analysisEnvelope = z.object({
  data: analysisSchema,
  run: runMetaSchema,
})

export type Analysis = z.output<typeof analysisSchema>
export type DecisionRule = z.output<typeof ruleSchema>
export type Cohort = z.output<typeof cohortSchema>
