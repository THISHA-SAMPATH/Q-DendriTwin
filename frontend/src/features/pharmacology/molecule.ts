/**
 * Ball-and-stick geometry, as plain data.
 *
 * Kept out of the canvas component for the same reason the twin's geometry is:
 * jsdom has no WebGL context, so anything inside a react-three-fiber component
 * cannot be unit-tested. The arithmetic that decides where an atom sits and
 * which way a bond points is exactly the arithmetic worth testing.
 */

/**
 * CPK colouring, the convention every chemist already reads.
 *
 * Not a design choice to be harmonised with the rest of the palette: a chemist
 * reading oxygen as red and nitrogen as blue is reading a hundred years of
 * convention, and recolouring them to match a teal interface would make the
 * structure *less* legible to the only people qualified to check it. The
 * shades below are the standard hues lifted slightly for contrast against a
 * dark viewport.
 *
 * Radii are in angstroms, roughly a quarter of the van der Waals radius, which
 * is the usual ball-and-stick proportion: large enough to read an element,
 * small enough that the bonds remain visible.
 */
const ELEMENTS: Record<string, { color: string; radius: number }> = {
  C: { color: '#909599', radius: 0.42 },
  N: { color: '#4b7fe8', radius: 0.4 },
  O: { color: '#e05a4f', radius: 0.38 },
  S: { color: '#ddb53a', radius: 0.48 },
  F: { color: '#6fcf7f', radius: 0.35 },
  Cl: { color: '#4cae62', radius: 0.46 },
  Br: { color: '#b06a3b', radius: 0.5 },
  I: { color: '#9b6bc4', radius: 0.54 },
  P: { color: '#e8912f', radius: 0.48 },
}

/** Anything outside the table, drawn visibly rather than silently skipped. */
const UNKNOWN = { color: '#c08ad0', radius: 0.44 }

export function elementStyle(symbol: string): { color: string; radius: number } {
  return ELEMENTS[symbol] ?? UNKNOWN
}

/** Whether this element has a known style, so the viewer can say when it does not. */
export function isKnownElement(symbol: string): boolean {
  return symbol in ELEMENTS
}

export type Vec3 = [number, number, number]

/**
 * The molecule's centroid, so it can be drawn about the origin.
 *
 * Conformer coordinates come out of the embedding wherever the embedding put
 * them; without this the molecule orbits a point off to one side.
 */
export function centroid(positions: readonly number[][]): Vec3 {
  if (positions.length === 0) return [0, 0, 0]
  let x = 0
  let y = 0
  let z = 0
  for (const p of positions) {
    x += p[0] ?? 0
    y += p[1] ?? 0
    z += p[2] ?? 0
  }
  const n = positions.length
  return [x / n, y / n, z / n]
}

/**
 * How far the furthest atom sits from the centre, for framing the camera.
 *
 * The radius of the atom itself is not included: the caller pads the distance,
 * and double-padding pushes small molecules into the far distance.
 */
export function boundingRadius(positions: readonly number[][], centre: Vec3): number {
  let largest = 0
  for (const p of positions) {
    const dx = (p[0] ?? 0) - centre[0]
    const dy = (p[1] ?? 0) - centre[1]
    const dz = (p[2] ?? 0) - centre[2]
    largest = Math.max(largest, Math.hypot(dx, dy, dz))
  }
  //: A single-atom structure has radius 0 and would divide by zero downstream.
  return largest > 0 ? largest : 1
}

export interface BondPlacement {
  /** Midpoint of the bond, where the cylinder is centred. */
  midpoint: Vec3
  /** Centre-to-centre distance, which is the cylinder's length. */
  length: number
  /** Unit vector from the first atom toward the second. */
  direction: Vec3
  /** 1, 2, 3, or 4 for aromatic. */
  order: number
}

/**
 * Where to put the cylinder for one bond.
 *
 * Returns null for a zero-length bond. Two atoms at identical coordinates
 * cannot happen in a converged conformer, but a malformed file would otherwise
 * produce a NaN direction, and a NaN in a transform matrix makes the whole
 * instanced mesh disappear -- the molecule would vanish rather than one stick.
 */
export function placeBond(
  from: readonly number[],
  to: readonly number[],
  order: number,
): BondPlacement | null {
  const dx = (to[0] ?? 0) - (from[0] ?? 0)
  const dy = (to[1] ?? 0) - (from[1] ?? 0)
  const dz = (to[2] ?? 0) - (from[2] ?? 0)
  const length = Math.hypot(dx, dy, dz)
  if (length === 0 || !Number.isFinite(length)) return null

  return {
    midpoint: [
      ((from[0] ?? 0) + (to[0] ?? 0)) / 2,
      ((from[1] ?? 0) + (to[1] ?? 0)) / 2,
      ((from[2] ?? 0) + (to[2] ?? 0)) / 2,
    ],
    length,
    direction: [dx / length, dy / length, dz / length],
    order,
  }
}

/**
 * How thick to draw a bond.
 *
 * Double and triple bonds are drawn thicker rather than as two or three
 * parallel sticks. Parallel sticks are the prettier convention and need a
 * reference plane per bond to decide which way to offset them; at this density
 * of atoms they also read as clutter. Thickness carries the same information
 * without inventing a geometry the structure does not specify.
 *
 * Aromatic bonds (order 4) sit between single and double, which is what an
 * aromatic bond physically is, rather than being rounded to one or the other.
 */
export function bondRadius(order: number): number {
  if (order === 2) return 0.11
  if (order === 3) return 0.13
  if (order === 4) return 0.095
  return 0.08
}

/** Atom indices bonded to the given atom, for the inspector. */
export function neighbours(
  bonds: readonly number[][],
  index: number,
): { index: number; order: number }[] {
  const found: { index: number; order: number }[] = []
  for (const bond of bonds) {
    const [first, second, order] = bond
    if (first === undefined || second === undefined) continue
    if (first === index) found.push({ index: second, order: order ?? 1 })
    else if (second === index) found.push({ index: first, order: order ?? 1 })
  }
  return found
}

/** Counts per element, highest first, for a formula-like summary. */
export function elementCounts(elements: readonly string[]): [string, number][] {
  const counts = new Map<string, number>()
  for (const symbol of elements) counts.set(symbol, (counts.get(symbol) ?? 0) + 1)
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
}

/**
 * Readable names for the descriptor keys the API sends.
 *
 * The API's keys are snake_case and mean nothing on screen. This lives here
 * rather than in a component because two views now render descriptors -- one
 * structure, and two side by side -- and a label that differs between them
 * would make the same number look like two different quantities.
 */
export const DESCRIPTOR_LABELS: Record<string, string> = {
  molecular_weight: 'Molecular weight',
  clogp: 'cLogP',
  tpsa: 'Polar surface area',
  h_donors: 'H-bond donors',
  h_acceptors: 'H-bond acceptors',
  rotatable_bonds: 'Rotatable bonds',
}

/** The label for a descriptor key, falling back to the key itself. */
export function descriptorLabel(key: string): string {
  return DESCRIPTOR_LABELS[key] ?? key
}
