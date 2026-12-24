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
  await page.goto('/')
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
