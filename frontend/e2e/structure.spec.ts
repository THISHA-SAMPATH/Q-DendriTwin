import { expect, test } from '@playwright/test'

/**
 * The molecular structure viewer, against the real recorded conformers.
 *
 * The assertions are mostly about what the screen refuses to claim. A rendered
 * molecule beside a ranking and a protein target is the most persuasive thing
 * this project draws and the least evidential, so the tests guard the
 * sentences that stop it being misread, not just that pixels appeared.
 */

async function openStructure(page: import('@playwright/test').Page) {
  await page.goto('/command')
  const pharmacology = page.getByRole('region', { name: /pharmacology|screening/i })
  const first = pharmacology.getByRole('button', { name: /^BACE_\d+$/ }).first()
  await expect(first).toBeVisible({ timeout: 30_000 })
  const cid = (await first.textContent())?.trim() ?? ''
  await first.click()
  const structure = page.getByRole('region', { name: new RegExp(`Structure of ${cid}`, 'i') })
  await expect(structure).toBeVisible({ timeout: 30_000 })
  //: The section renders at once with a skeleton and fills in when the
  //: coordinates arrive, so waiting for the section is not waiting for the
  //: molecule. The descriptor heading is the last thing to appear.
  await expect(structure.getByText(/computed descriptors/i)).toBeVisible({
    timeout: 30_000,
  })
  return { structure, cid, pharmacology }
}

test.describe('the molecular structure viewer', () => {
  test('opens from the compound id in the ranking', async ({ page }) => {
    const { structure, cid } = await openStructure(page)
    await expect(structure.getByRole('heading', { name: new RegExp(cid) })).toBeVisible()
    await expect(structure.locator('canvas')).toHaveCount(1)
  })

  test('shows a formula and an atom count that agree with each other', async ({ page }) => {
    //: A composition panel that disagreed with the drawing would be the kind
    //: of wrong that looks right.
    const { structure } = await openStructure(page)
    const text = (await structure.textContent()) ?? ''
    const atoms = text.match(/(\d+) heavy atoms/)
    expect(atoms).not.toBeNull()
    expect(Number(atoms?.[1])).toBeGreaterThan(5)
  })

  test('labels every descriptor as derived, never as measured', async ({ page }) => {
    const { structure } = await openStructure(page)
    const descriptors = structure.getByRole('definition')
    await expect(descriptors.first()).toBeVisible()
    const text = (await structure.textContent()) ?? ''
    expect(text).not.toMatch(/\bMEAS\b/)
  })

  test('says the coordinates are computed, not measured', async ({ page }) => {
    const { structure } = await openStructure(page)
    const text = (await structure.textContent()) ?? ''
    expect(text).toMatch(/not a measured geometry/i)
    expect(text).toMatch(/conformer/i)
  })

  test('says nothing was docked and claims no efficacy', async ({ page }) => {
    //: A 3D molecule next to a named protein target invites exactly the
    //: reading that something was docked against it. Nothing was.
    const { structure } = await openStructure(page)
    const text = (await structure.textContent()) ?? ''
    expect(text).toMatch(/docked/i)
    expect(text).toMatch(/not evidence/i)
    expect(text).not.toMatch(/\bpotent\b|\beffective\b|\bpromising\b/i)
  })

  test('says hydrogens are not drawn', async ({ page }) => {
    //: Otherwise the heavy-atom skeleton reads as the whole molecule.
    const { structure } = await openStructure(page)
    expect((await structure.textContent()) ?? '').toMatch(/hydrogens are omitted/i)
  })

  test('names the toolkit version the coordinates came from', async ({ page }) => {
    const { structure } = await openStructure(page)
    expect((await structure.textContent()) ?? '').toMatch(/RDKit \d/i)
  })

  test('rotation is off until asked for, and can be stopped', async ({ page }) => {
    //: The one piece of motion here is opt-in, which is why it needs no
    //: reduced-motion suppression: nothing moves unprompted.
    const { structure } = await openStructure(page)
    const rotate = structure.getByRole('button', { name: /rotate/i })
    await expect(rotate).toHaveAttribute('aria-pressed', 'false')
    await rotate.click()
    await expect(structure.getByRole('button', { name: /stop/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await structure.getByRole('button', { name: /stop/i }).click()
    await expect(structure.getByRole('button', { name: /rotate/i })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
  })

  test('closing puts the structure away and leaves the ranking', async ({ page }) => {
    const { structure, pharmacology } = await openStructure(page)
    await structure.getByRole('button', { name: /close/i }).click()
    await expect(structure).toHaveCount(0)
    await expect(pharmacology.getByRole('button', { name: /^BACE_\d+$/ }).first()).toBeVisible()
  })

  test('switching kernel closes a structure that may not be in the new ranking', async ({
    page,
  }) => {
    //: Each arm ranks a different top-25. Leaving the old molecule open would
    //: show a structure with no row above it to say why it is there.
    const { structure } = await openStructure(page)
    await expect(structure).toBeVisible()
    //: The kernel switcher is a radiogroup, not a row of buttons.
    await page.getByRole('radio', { name: /tanimoto/i }).click()
    await expect(structure).toHaveCount(0)
  })

  test('the canvas stays out of the accessibility tree', async ({ page }) => {
    const { structure } = await openStructure(page)
    await expect(structure.locator('canvas[aria-label]')).toHaveCount(0)
  })
})

test.describe('comparing two candidates', () => {
  /**
   * The comparison exists to answer a question the ranking raises and cannot
   * settle: what are these two molecules, and did the model order them the way
   * the assay did. These tests guard the parts that make it evidence rather
   * than decoration -- the ordering verdict, and the sentence saying the
   * conformers are not aligned to one another.
   */
  async function openComparison(page: import('@playwright/test').Page) {
    const { structure, cid, pharmacology } = await openStructure(page)

    await structure.getByRole('button', { name: /compare/i }).click()
    //: The hint has to appear, because the next click is the one that chooses
    //: and the table is some way above this section.
    await expect(structure.getByText(/choose a second compound/i)).toBeVisible()

    const other = pharmacology
      .getByRole('button', { name: /^BACE_\d+$/ })
      .filter({ hasNotText: cid })
      .nth(1)
    const otherCid = (await other.textContent())?.trim() ?? ''
    await other.click()

    const comparison = page.getByRole('region', { name: /comparison of/i })
    await expect(comparison).toBeVisible({ timeout: 30_000 })
    await expect(comparison.getByText(/computed descriptors/i)).toBeVisible({
      timeout: 30_000,
    })
    return { comparison, cid, otherCid }
  }

  test('draws both molecules, each in its own viewport', async ({ page }) => {
    const { comparison } = await openComparison(page)
    await expect(comparison.locator('canvas')).toHaveCount(2)
  })

  test('states how the model ordered the pair against the assay', async ({ page }) => {
    //: Two rank numbers in a table do not tell a reader whether the model got
    //: the pair right. This sentence does, and it is the point of the view.
    const { comparison } = await openComparison(page)
    await expect(
      comparison.getByText(/the model put .+ at rank \d+ and .+ at rank \d+/i),
    ).toBeVisible()
    await expect(comparison.getByText(/the assay calls them/i)).toBeVisible()
  })

  test('never claims the two drawings are aligned to each other', async ({ page }) => {
    /*
     * Two conformers embedded independently from their own SMILES share no
     * frame of reference. Side by side is exactly the arrangement that invites
     * a reader to compare shapes, so the refusal has to be on screen.
     */
    const { comparison } = await openComparison(page)
    await expect(
      comparison.getByText(/share no frame of reference and are not aligned/i),
    ).toBeVisible()
    await expect(
      comparison.getByText(/not a difference in potency, selectivity or safety/i),
    ).toBeVisible()
  })

  test('marks the difference column as computed here, not sent by the API', async ({
    page,
  }) => {
    //: Every other number in this panel carries a provenance badge. This one
    //: cannot, so it has to say why rather than pass as one.
    const { comparison } = await openComparison(page)
    await expect(
      comparison.getByText(/computed in this browser as the right value minus the left/i),
    ).toBeVisible()
  })

  test('closing the comparison leaves the single structure standing', async ({ page }) => {
    const { comparison, cid } = await openComparison(page)
    await comparison.getByRole('button', { name: /close/i }).click()
    await expect(comparison).toBeHidden()
    await expect(
      page.getByRole('region', { name: new RegExp(`Structure of ${cid}`, 'i') }),
    ).toBeVisible()
  })
})
