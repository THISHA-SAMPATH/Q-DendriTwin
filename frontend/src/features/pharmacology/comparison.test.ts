/**
 * The two judgements the comparison makes, tested directly.
 *
 * The ordering verdict is the one that can embarrass this project: it is the
 * view telling a reader that the model got a pair wrong. It has to be right
 * about which arrangement counts as wrong, and silent about the arrangements
 * that prove nothing either way.
 */

import { describe, expect, it } from 'vitest'

import { delta, descriptorKeys, labelWord, ordering } from './comparison'

import type { Molecule, Quantity, ScoredCompound } from './schemas'

function quantity(value: number | null, unit: string | null = null): Quantity {
  return {
    value,
    unit,
    provenance: 'derived',
    ciLow: null,
    ciHigh: null,
    note: null,
  } as unknown as Quantity
}

function compound(
  rank: number,
  knownLabel: number | null,
  sourceId = `BACE_${rank}`,
): ScoredCompound {
  return {
    rank,
    sourceId,
    smiles: 'C',
    score: quantity(1),
    knownLabel,
  } as unknown as ScoredCompound
}

function molecule(descriptors: Record<string, Quantity>): Molecule {
  return { cid: 'BACE_1', descriptors } as unknown as Molecule
}

describe('labelWord', () => {
  it('says what the assay measured, never a number', () => {
    expect(labelWord(1)).toBe('active')
    expect(labelWord(0)).toBe('inactive')
  })

  it('does not invent a label where none was recorded', () => {
    // A missing label is not an inactive one. Reading null as 0 would turn
    // every unassayed compound into a measured negative.
    expect(labelWord(null)).toBe('unlabelled')
    expect(labelWord(undefined)).toBe('unlabelled')
  })
})

describe('ordering', () => {
  it('puts the better rank first whichever side it was given on', () => {
    const a = compound(7, 0)
    const b = compound(2, 1)
    expect(ordering(a, b).higher).toBe(b)
    expect(ordering(b, a).higher).toBe(b)
    expect(ordering(a, b).lower).toBe(a)
  })

  it('calls it wrong when a measured inactive outranks a measured active', () => {
    // The only arrangement that is a miss, and the reason this view exists.
    const verdict = ordering(compound(7, 0), compound(8, 1))
    expect(verdict.scorable).toBe(true)
    expect(verdict.disagrees).toBe(true)
  })

  it('does not call it wrong when the active is on top', () => {
    const verdict = ordering(compound(1, 1), compound(9, 0))
    expect(verdict.scorable).toBe(true)
    expect(verdict.disagrees).toBe(false)
  })

  it('stays silent on two actives or two inactives', () => {
    // Ranking one active above another is not an error: the labels do not
    // order them. Calling this a disagreement would invent a failure.
    expect(ordering(compound(1, 1), compound(2, 1)).disagrees).toBe(false)
    expect(ordering(compound(1, 0), compound(2, 0)).disagrees).toBe(false)
  })

  it('refuses to score a pair when either label is missing', () => {
    const verdict = ordering(compound(3, null), compound(4, 1))
    expect(verdict.scorable).toBe(false)
    expect(verdict.disagrees).toBe(false)
  })
})

describe('delta', () => {
  const a = molecule({ mw: quantity(554.71, 'g/mol'), clogp: quantity(2.83) })
  const b = molecule({ mw: quantity(437.49, 'g/mol'), clogp: quantity(4.25) })

  it('subtracts left from right, so the sign reads as a change', () => {
    expect(delta(a, b, 'mw').value).toBeCloseTo(-117.22, 2)
    expect(delta(a, b, 'clogp').value).toBeCloseTo(1.42, 2)
  })

  it('refuses to subtract across different units', () => {
    // A number that looks like a measurement and means nothing is exactly
    // what this project's provenance rules exist to prevent.
    const grams = molecule({ mw: quantity(554.71, 'g/mol') })
    const daltons = molecule({ mw: quantity(437.49, 'Da') })
    expect(delta(grams, daltons, 'mw').value).toBeNull()
  })

  it('refuses to subtract when a value is missing', () => {
    const missing = molecule({ mw: quantity(null, 'g/mol') })
    expect(delta(a, missing, 'mw').value).toBeNull()
    expect(delta(a, molecule({}), 'mw').value).toBeNull()
  })

  it('still hands back both source values when it cannot subtract', () => {
    // The cell shows a dash for the difference, not for the two values that
    // were actually recorded.
    const result = delta(a, molecule({}), 'mw')
    expect(result.left?.value).toBe(554.71)
    expect(result.right).toBeUndefined()
  })
})

describe('descriptorKeys', () => {
  it('keeps a descriptor only one molecule has', () => {
    const keys = descriptorKeys(
      molecule({ mw: quantity(1), tpsa: quantity(2) }),
      molecule({ mw: quantity(3) }),
    )
    expect(keys).toEqual(['mw', 'tpsa'])
  })

  it('orders them the same way whichever molecule is on the left', () => {
    // Otherwise the table reorders itself when the reader swaps sides.
    const x = molecule({ tpsa: quantity(1), clogp: quantity(2) })
    const y = molecule({ mw: quantity(3) })
    expect(descriptorKeys(x, y)).toEqual(descriptorKeys(y, x))
  })
})
