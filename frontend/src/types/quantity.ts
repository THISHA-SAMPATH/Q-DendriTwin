/**
 * The one `Quantity` schema, shared by every feature.
 *
 * It lived three times over — once per feature — until a backend change had to
 * be made in three places. ADR-0004 puts provenance in one renderer; the shape
 * it renders belongs in one place too.
 */

import { z } from 'zod'

import { PROVENANCE } from './provenance'

/** A `Quantity` as the API sends it, converted to this codebase's casing. */
export const quantitySchema = z
  .object({
    // Null means the backend did not measure this. It is not zero, and the
    // renderer shows it as "not measured" rather than as a figure. See
    // `Quantity.unmeasured` in backend/app/schemas/common.py.
    value: z.number().nullable(),
    unit: z.string().nullish(),
    provenance: z.enum(PROVENANCE),
    ci_low: z.number().nullish(),
    ci_high: z.number().nullish(),
    note: z.string().nullish(),
  })
  .refine((q) => q.value !== null || Boolean(q.note), {
    message: 'a quantity with no value must carry a note saying why',
  })
  .transform((q) => ({
    value: q.value,
    unit: q.unit,
    provenance: q.provenance,
    ciLow: q.ci_low,
    ciHigh: q.ci_high,
    note: q.note,
  }))

export type QuantityPayload = z.output<typeof quantitySchema>

/** Shown wherever a quantity has no value, in prose and in the renderer alike. */
export const NOT_MEASURED = 'not measured'

/**
 * A quantity as a percentage, for prose.
 *
 * Returns `NOT_MEASURED` rather than throwing or printing "NaN%" when the
 * backend did not measure it, so a sentence degrades to the truth instead of
 * to a wrong figure.
 */
export function asPercent(
  quantity: { value: number | null },
  digits = 1,
): string {
  if (quantity.value === null) return NOT_MEASURED
  return `${(quantity.value * 100).toFixed(digits)}%`
}

/**
 * The value of a quantity that must have one.
 *
 * Some figures are structural: a benchmark row without an AUC, or a QBER curve
 * point without a QBER, is a broken response rather than an unmeasured value.
 * This throws there instead of letting a substituted zero into a comparison —
 * the same reasoning as `QuantityValue` refusing to render an unlabelled
 * number, applied to arithmetic.
 */
export function requireValue(
  quantity: { value: number | null },
  what: string,
): number {
  if (quantity.value === null) {
    throw new Error(`${what} arrived with no value, which this view cannot be computed without.`)
  }
  return quantity.value
}
