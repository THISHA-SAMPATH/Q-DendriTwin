/**
 * The arithmetic behind the ball-and-stick drawing.
 *
 * These are the failures that would show as a plausible-looking but wrong
 * molecule: a bond pointing the wrong way, a structure orbiting a point off to
 * one side, a NaN that silently removes every stick at once.
 */

import { describe, expect, it } from 'vitest'

import {
  boundingRadius,
  bondRadius,
  centroid,
  elementCounts,
  elementStyle,
  isKnownElement,
  neighbours,
  placeBond,
} from './molecule'

describe('element styling', () => {
  it('uses CPK conventions, which chemists already read', () => {
    //: Oxygen red and nitrogen blue are not a palette choice to harmonise
    //: with the interface. Recolouring them would make the structure less
    //: legible to the only people qualified to check it.
    expect(elementStyle('O').color).toMatch(/^#e0/i)
    expect(elementStyle('N').color).toMatch(/^#4b/i)
  })

  it('draws an unknown element visibly instead of dropping the atom', () => {
    const style = elementStyle('Uuo')
    expect(style.radius).toBeGreaterThan(0)
    expect(style.color).toMatch(/^#/)
  })

  it('reports whether an element is known, so the viewer can say so', () => {
    expect(isKnownElement('C')).toBe(true)
    expect(isKnownElement('Uuo')).toBe(false)
  })

  it('gives every element in this dataset a style of its own', () => {
    //: The BACE compounds contain exactly these six.
    const present = ['C', 'N', 'O', 'S', 'F', 'Cl']
    for (const symbol of present) expect(isKnownElement(symbol), symbol).toBe(true)
    const colors = new Set(present.map((s) => elementStyle(s).color))
    expect(colors.size).toBe(present.length)
  })
})

describe('centring', () => {
  it('finds the centroid so the molecule orbits itself', () => {
    expect(centroid([[0, 0, 0], [2, 0, 0], [1, 3, 0]])).toEqual([1, 1, 0])
  })

  it('survives an empty structure instead of returning NaN', () => {
    expect(centroid([])).toEqual([0, 0, 0])
  })

  it('handles coordinates far from the origin, which is where embeddings land', () => {
    expect(centroid([[100, 50, -20], [102, 50, -20]])).toEqual([101, 50, -20])
  })
})

describe('bounding radius', () => {
  it('measures the furthest atom from the centre', () => {
    expect(boundingRadius([[3, 4, 0], [0, 0, 0]], [0, 0, 0])).toBe(5)
  })

  it('never returns zero, which would divide by zero when framing', () => {
    expect(boundingRadius([[1, 1, 1]], [1, 1, 1])).toBe(1)
    expect(boundingRadius([], [0, 0, 0])).toBe(1)
  })
})

describe('bond placement', () => {
  it('centres the cylinder between the two atoms', () => {
    const bond = placeBond([0, 0, 0], [0, 4, 0], 1)
    expect(bond?.midpoint).toEqual([0, 2, 0])
    expect(bond?.length).toBe(4)
  })

  it('points from the first atom toward the second, as a unit vector', () => {
    const bond = placeBond([1, 0, 0], [4, 4, 0], 1)
    expect(bond?.direction[0]).toBeCloseTo(0.6)
    expect(bond?.direction[1]).toBeCloseTo(0.8)
    expect(Math.hypot(...(bond?.direction ?? [0, 0, 0]))).toBeCloseTo(1)
  })

  it('reverses direction when the atoms are given the other way round', () => {
    const forward = placeBond([0, 0, 0], [0, 0, 2], 1)
    const back = placeBond([0, 0, 2], [0, 0, 0], 1)
    expect(back?.direction[2]).toBeCloseTo(-(forward?.direction[2] ?? 0))
    expect(back?.midpoint).toEqual(forward?.midpoint)
  })

  it('refuses a zero-length bond rather than producing NaN', () => {
    //: A NaN in an instanced transform matrix removes the ENTIRE mesh, so one
    //: malformed bond would make every stick in the molecule disappear.
    expect(placeBond([1, 1, 1], [1, 1, 1], 1)).toBeNull()
  })

  it('refuses a bond with a non-finite coordinate', () => {
    expect(placeBond([0, 0, 0], [Number.NaN, 0, 0], 1)).toBeNull()
  })

  it('carries the bond order through for drawing', () => {
    expect(placeBond([0, 0, 0], [1, 0, 0], 4)?.order).toBe(4)
  })
})

describe('bond thickness', () => {
  it('draws higher orders thicker', () => {
    expect(bondRadius(2)).toBeGreaterThan(bondRadius(1))
    expect(bondRadius(3)).toBeGreaterThan(bondRadius(2))
  })

  it('places aromatic between single and double, which is what it is', () => {
    //: Rounding an aromatic bond to single or double would state something the
    //: structure does not say.
    expect(bondRadius(4)).toBeGreaterThan(bondRadius(1))
    expect(bondRadius(4)).toBeLessThan(bondRadius(2))
  })
})

describe('neighbours', () => {
  const bonds = [
    [0, 1, 1],
    [1, 2, 2],
    [3, 1, 4],
  ]

  it('finds bonds recorded in either direction', () => {
    const found = neighbours(bonds, 1)
    expect(found.map((n) => n.index).sort()).toEqual([0, 2, 3])
  })

  it('carries each bond order with its neighbour', () => {
    expect(neighbours(bonds, 2)).toEqual([{ index: 1, order: 2 }])
    expect(neighbours(bonds, 3)).toEqual([{ index: 1, order: 4 }])
  })

  it('returns nothing for an atom with no bonds', () => {
    expect(neighbours(bonds, 9)).toEqual([])
  })
})

describe('element counts', () => {
  it('orders by how many there are, then alphabetically', () => {
    expect(elementCounts(['C', 'O', 'C', 'N', 'C', 'O'])).toEqual([
      ['C', 3],
      ['O', 2],
      ['N', 1],
    ])
  })

  it('is empty for an empty structure', () => {
    expect(elementCounts([])).toEqual([])
  })
})
