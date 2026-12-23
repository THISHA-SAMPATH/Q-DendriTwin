/**
 * Provenance — the backbone of this project's scientific-integrity rules.
 *
 * Every quantitative value that crosses the API boundary carries one of these
 * labels, and the UI refuses to render a number without one. See ADR-0004 in
 * docs/DECISIONS.md and docs/SCIENTIFIC_LIMITATIONS.md §1.
 *
 * This mirrors the backend `Provenance` enum exactly. When the backend lands in
 * Milestone 2 this file is replaced by the generated OpenAPI client types, and
 * the generated enum must match these five values.
 */

export const PROVENANCE = [
  'measured',
  'derived',
  'simulated',
  'synthetic',
  'illustrative',
] as const

export type Provenance = (typeof PROVENANCE)[number]

export function isProvenance(value: unknown): value is Provenance {
  return typeof value === 'string' && (PROVENANCE as readonly string[]).includes(value)
}

/** A number that knows where it came from. */
export interface Quantity {
  /** `null` when the backend did not measure this. Not the same as zero. */
  value: number | null
  unit?: string | null
  provenance: Provenance
  /** Lower bound of a confidence interval, when one is meaningful. */
  ciLow?: number | null
  /** Upper bound of a confidence interval. */
  ciHigh?: number | null
  /** Short clarification shown in the tooltip, e.g. how a synthetic value was made. */
  note?: string | null
}

/** Metadata that makes any screenshot traceable back to a reproducible run. */
export interface RunMeta {
  runId: string
  gitSha: string
  seed: number
  modelVersion?: string | null
  createdAt: string
}

interface ProvenanceDescriptor {
  readonly label: string
  readonly short: string
  readonly description: string
  /** Whether this provenance requires a visible badge. Only `measured` does not. */
  readonly badge: boolean
}

export const PROVENANCE_META: Readonly<Record<Provenance, ProvenanceDescriptor>> = {
  measured: {
    label: 'Measured',
    short: 'MEAS',
    description: 'Measured directly from a real source.',
    badge: false,
  },
  derived: {
    label: 'Derived',
    short: 'DERIV',
    description: 'Computed from measured or provided data.',
    badge: true,
  },
  simulated: {
    label: 'Simulated',
    short: 'SIM',
    description:
      'Produced by a software simulation of a physical process. Not a measurement of anything real.',
    badge: true,
  },
  synthetic: {
    label: 'Synthetic',
    short: 'SYNTH',
    description:
      'Artificially generated. Has no real-world counterpart and must not be read as data.',
    badge: true,
  },
  illustrative: {
    label: 'Illustrative',
    short: 'ILLUS',
    description:
      'A visual or explanatory representation, not a quantitative result.',
    badge: true,
  },
}
