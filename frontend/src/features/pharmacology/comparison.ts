/**
 * The two judgements a side-by-side comparison makes.
 *
 * Both are small and both are easy to get subtly wrong, which is why they are
 * here rather than inline in the view: a rendered component can only be tested
 * through a query client and two network mocks, and these deserve to be tested
 * directly.
 *
 *   - **Ordering.** Whether the model's ranking of a pair agrees with the
 *     measured activity labels. Only one arrangement is a miss.
 *   - **Delta.** Whether two descriptor values can be subtracted at all, and
 *     the result when they can.
 */

import type { Molecule, Quantity, ScoredCompound } from './schemas'

/** How the assay labelled a compound, in words rather than 1 and 0. */
export function labelWord(label: number | null | undefined): string {
  if (label === 1) return 'active'
  if (label === 0) return 'inactive'
  return 'unlabelled'
}

export interface Ordering {
  /** The better-ranked of the pair. Rank 1 is the best. */
  higher: ScoredCompound
  lower: ScoredCompound
  /** Both carry a measured activity label, so the ordering can be scored. */
  scorable: boolean
  /** The model ranked a measured inactive above a measured active. */
  disagrees: boolean
}

/**
 * How the model's ordering of a pair stands against the assay.
 *
 * Only one arrangement is a miss: the better-ranked compound measured
 * inactive while the worse-ranked one measured active. Two actives or two
 * inactives say nothing about the ordering in either direction -- a ranking
 * that puts one active above another is not wrong, it is unjudged -- and an
 * unlabelled compound cannot be scored at all.
 */
export function ordering(a: ScoredCompound, b: ScoredCompound): Ordering {
  const higher = a.rank <= b.rank ? a : b
  const lower = higher === a ? b : a

  const labelled = (c: ScoredCompound) => c.knownLabel === 0 || c.knownLabel === 1
  const scorable = labelled(higher) && labelled(lower)

  return {
    higher,
    lower,
    scorable,
    disagrees: scorable && higher.knownLabel === 0 && lower.knownLabel === 1,
  }
}

export interface Delta {
  left: Quantity | undefined
  right: Quantity | undefined
  /** Right minus left, or null when the two cannot be subtracted. */
  value: number | null
}

/**
 * One descriptor of each molecule, and the difference where there is one.
 *
 * A difference needs both values present and both units the same. Subtracting
 * across units would produce a number that looks like a measurement and means
 * nothing, which is exactly the failure this project's provenance rules exist
 * to prevent -- so a mismatch yields null and the view renders a dash.
 */
export function delta(a: Molecule, b: Molecule, key: string): Delta {
  const left = a.descriptors[key]
  const right = b.descriptors[key]

  const comparable =
    left !== undefined &&
    right !== undefined &&
    typeof left.value === 'number' &&
    typeof right.value === 'number' &&
    left.unit === right.unit

  return {
    left,
    right,
    value: comparable ? (right.value as number) - (left.value as number) : null,
  }
}

/**
 * Every descriptor either molecule has, in a stable order.
 *
 * The union rather than one molecule's keys, so a descriptor computed for only
 * one of the pair is shown as missing instead of silently disappearing. Sorted
 * so the table does not reorder itself when the pair changes.
 */
export function descriptorKeys(a: Molecule, b: Molecule): string[] {
  return [
    ...new Set([...Object.keys(a.descriptors), ...Object.keys(b.descriptors)]),
  ].sort()
}
