/**
 * The two 3D assets on the overview page, and the facts printed beside them.
 *
 * Both files are responses from the running platform saved verbatim, not models
 * made for the page. `landingAssets.test.ts` checks every figure here against
 * the shipped file, so regenerating an asset from another scan or compound
 * fails the build instead of leaving a caption describing something else.
 *
 * No Three.js in this module: the page reads it on first paint, and the
 * renderer loads after.
 */

/** `GET /api/twin/{run_id}/mesh` for a BUSI malignant frame. */
export const LESION = {
  src: '/data/hero-lesion.json',
  scan: 'malignant (1).png',
  triangles: 864,
  vertices: 1302,
  areaPx: 69_526,
} as const

/** `GET /api/screening/molecule/BACE_45`: rank 1 of the quantum kernel's list. */
export const MOLECULE = {
  src: '/data/molecule-bace45.json',
  cid: 'BACE_45',
  heavyAtoms: 40,
  bonds: 44,
} as const
