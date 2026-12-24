/**
 * Response schemas for Module 3, mirroring `backend/app/schemas/screening.py`.
 *
 * Hand-written for the same reason as the security panel's: a schema that fails
 * loudly on a mismatch beats generated types that drift silently. Every shape
 * here was taken from a captured response in `__fixtures__/`, not from reading
 * the Python, so a field the API renames breaks a test rather than a user's
 * screen.
 */

import { z } from 'zod'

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

/** The four arms, in the order they are shown. Quantum first because it is the
 *  one under test; the controls follow in increasing feature fidelity. */
export const ARMS = [
  { id: 'quantum', label: 'Quantum kernel', features: '6-D PCA' },
  { id: 'rbf', label: 'RBF', features: '6-D PCA' },
  { id: 'tanimoto', label: 'Tanimoto', features: '2048-bit' },
  { id: 'linear', label: 'Linear', features: '2048-bit' },
] as const

export type ArmId = (typeof ARMS)[number]['id']

/** The three the ranking endpoint can serve. `linear` is benchmark-only. */
export const RANKING_BACKENDS = ['quantum', 'rbf', 'tanimoto'] as const
export type BackendId = (typeof RANKING_BACKENDS)[number]

const scoredCompoundSchema = z
  .object({
    rank: z.number(),
    source_id: z.string(),
    smiles: z.string(),
    score: quantitySchema,
    known_label: z.number().nullish(),
  })
  .transform((c) => ({
    rank: c.rank,
    sourceId: c.source_id,
    smiles: c.smiles,
    score: c.score,
    knownLabel: c.known_label,
  }))

const screeningSchema = z
  .object({
    target: z.string(),
    backend: z.string(),
    n_candidates: quantitySchema,
    compounds: z.array(scoredCompoundSchema),
    roc_auc: quantitySchema,
    enrichment_at_k: quantitySchema.nullish(),
    pca_explained_variance: quantitySchema.nullish(),
    n_qubits: quantitySchema.nullish(),
    circuit_depth: quantitySchema.nullish(),
    wall_clock_s: quantitySchema.nullish(),
    source: z.string(),
    note: z.string(),
  })
  .transform((s) => ({
    target: s.target,
    backend: s.backend,
    nCandidates: s.n_candidates,
    compounds: s.compounds,
    rocAuc: s.roc_auc,
    enrichmentAtK: s.enrichment_at_k,
    pcaExplainedVariance: s.pca_explained_variance,
    nQubits: s.n_qubits,
    circuitDepth: s.circuit_depth,
    wallClockS: s.wall_clock_s,
    source: s.source,
    note: s.note,
  }))

const benchmarkArmSchema = z
  .object({
    arm: z.string(),
    mean_roc_auc: quantitySchema,
    n_splits: z.number(),
  })
  .transform((a) => ({
    arm: a.arm,
    meanRocAuc: a.mean_roc_auc,
    nSplits: a.n_splits,
  }))

const benchmarkPointSchema = z
  .object({
    train_size: z.string(),
    n_train: z.number(),
    arms: z.array(benchmarkArmSchema),
  })
  .transform((p) => ({
    trainSize: p.train_size,
    nTrain: p.n_train,
    arms: p.arms,
  }))

const benchmarkSchema = z
  .object({
    dataset: z.string(),
    split: z.string(),
    n_compounds: quantitySchema,
    n_active: quantitySchema,
    seeds: z.array(z.number()),
    points: z.array(benchmarkPointSchema),
    pca_explained_variance: quantitySchema,
    label_agreement_with_pic50: quantitySchema,
    kernel_shortcut_max_error: quantitySchema,
    n_qubits: quantitySchema.nullish(),
    circuit_depth: quantitySchema.nullish(),
    source: z.string(),
    note: z.string(),
  })
  .transform((b) => ({
    dataset: b.dataset,
    split: b.split,
    nCompounds: b.n_compounds,
    nActive: b.n_active,
    seeds: b.seeds,
    points: b.points,
    pcaExplainedVariance: b.pca_explained_variance,
    labelAgreementWithPic50: b.label_agreement_with_pic50,
    kernelShortcutMaxError: b.kernel_shortcut_max_error,
    nQubits: b.n_qubits,
    circuitDepth: b.circuit_depth,
    source: b.source,
    note: b.note,
  }))

const envelope = <T extends z.ZodTypeAny>(data: T) =>
  z.object({ data, run: runMetaSchema })

/**
 * One recorded 3D structure.
 *
 * Positions and bonds stay as plain arrays rather than being mapped into
 * objects: they go straight into typed buffers for the viewer, and turning
 * 2,000 numbers into 2,000 objects on the way is work with nothing to show for
 * it.
 */
const moleculeSchema = z
  .object({
    cid: z.string(),
    smiles: z.string(),
    formula: z.string(),
    elements: z.array(z.string()),
    positions: z.array(z.array(z.number()).length(3)),
    bonds: z.array(z.array(z.number()).length(3)),
    mmff_converged: z.boolean(),
    descriptors: z.record(z.string(), quantitySchema),
    method: z.string(),
    rdkit_version: z.string(),
    note: z.string(),
  })
  //: Checked here rather than trusted, because the failure is silent on
  //: screen: a bond pointing past the end of the atom list draws a stick to
  //: the origin, which looks like a structure rather than like an error.
  .refine((m) => m.elements.length === m.positions.length, {
    message: 'atom count does not match coordinate count',
  })
  .refine(
    (m) =>
      m.bonds.every(
        //: `.length(3)` above guarantees both are present; the index signature
        //: cannot express that, so they are read defensively rather than
        //: asserted away.
        ([first, second]) =>
          first !== undefined &&
          second !== undefined &&
          first < m.elements.length &&
          second < m.elements.length,
      ),
    {
      message: 'a bond refers to an atom that does not exist',
    },
  )
  .transform((m) => ({
    cid: m.cid,
    smiles: m.smiles,
    formula: m.formula,
    elements: m.elements,
    positions: m.positions,
    bonds: m.bonds,
    mmffConverged: m.mmff_converged,
    descriptors: m.descriptors,
    method: m.method,
    rdkitVersion: m.rdkit_version,
    note: m.note,
  }))

export type Molecule = z.output<typeof moleculeSchema>

export const screeningEnvelope = envelope(screeningSchema)
export const moleculeEnvelope = envelope(moleculeSchema)
export const benchmarkEnvelope = envelope(benchmarkSchema)

export type Screening = z.output<typeof screeningSchema>
export type Benchmark = z.output<typeof benchmarkSchema>
export type BenchmarkPoint = z.output<typeof benchmarkPointSchema>
export type ScoredCompound = z.output<typeof scoredCompoundSchema>
export type Quantity = z.output<typeof quantitySchema>
