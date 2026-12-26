import { describe, expect, it } from 'vitest'

import { RENDER_BUDGET } from '@/design/tokens'
import { moleculeEnvelope } from '@/features/pharmacology/schemas'
import { meshSchema } from '@/features/twin/schemas'

import lesionAsset from '../../public/data/hero-lesion.json'
import moleculeAsset from '../../public/data/molecule-bace45.json'
import { LESION, MOLECULE } from './landingAssets'

describe('the lesion on the overview page', () => {
  it('matches the figures printed beside it', () => {
    const mesh = meshSchema.parse(lesionAsset)
    //: One region: the caption describes a single lesion.
    expect(mesh.regions).toHaveLength(1)
    const region = mesh.regions[0]!
    expect(region.indices.length / 3).toBe(LESION.triangles)
    expect(region.positions.length / 3).toBe(LESION.vertices)
    expect(region.areaPx).toBe(LESION.areaPx)
    expect(LESION.triangles).toBeLessThanOrEqual(RENDER_BUDGET.maxTriangles)
  })
})

describe('the molecule on the overview page', () => {
  it('matches the figures printed beside it', () => {
    const { data } = moleculeEnvelope.parse(moleculeAsset)
    expect(data.cid).toBe(MOLECULE.cid)
    expect(data.elements).toHaveLength(MOLECULE.heavyAtoms)
    expect(data.bonds).toHaveLength(MOLECULE.bonds)
  })

  it('has no hydrogens, which is what the caption calls heavy atoms', () => {
    expect(moleculeEnvelope.parse(moleculeAsset).data.elements).not.toContain('H')
  })
})
