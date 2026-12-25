import { existsSync } from 'node:fs'

import { expect, test } from '@playwright/test'

/**
 * The four module panels must survive a result.
 *
 * This is a regression test for a defect that only existed in the state that
 * matters. Empty, the command centre laid out correctly at every size. Once a
 * scan had been analysed the session report -- content-sized prose, ~780px --
 * shared a viewport-height grid with two fraction rows, and the fraction rows
 * paid for it: at 1280x800 they resolved to `0px 0px 780px`. All four module
 * panels had zero height and the page did not scroll, so there was no way to
 * reach them. The product rendered as its own footnote.
 *
 * 1280x800 and 1440x900 are the two commonest laptop sizes, which is the whole
 * reason this is worth a test rather than a comment. See ADR-0039.
 */

const BUSI = 'D:/qdt/datasets/busi_raw'
const LOCALISES = `${BUSI}/malignant/malignant (1).png`

//: The dataset lives outside the repository (ADR-0003), so a clone has no
//: fixtures. Skipping loudly beats failing for a reason that is not a defect.
test.skip(
  !existsSync(LOCALISES),
  `BUSI not present at ${BUSI} -- see docs/DATA_PROVENANCE.md`,
)

const CHOOSER = 'input[type="file"]'

//: The floor the grid promises is 22rem / 26rem. Asserting a little under it
//: leaves room for borders and the gap without blessing a real regression:
//: the defect this guards against produced 0-24px, not 340.
const FLOOR_PX = 340

const PANELS = [
  'Diagnostics',
  'Security',
  'Bio-Digital Twin',
  'Molecular Screening',
] as const

//: Both common laptop sizes, plus one that is merely tall enough to have
//: masked the defect during development -- which is how it survived to
//: Milestone 8.
const SIZES = [
  { width: 1280, height: 800 },
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
]

for (const size of SIZES) {
  test(`the module panels keep their height after a scan at ${size.width}x${size.height}`, async ({
    page,
  }) => {
    await page.setViewportSize(size)
    await page.goto('/command')
    await page.locator(CHOOSER).waitFor({ state: 'attached' })
    await page.locator(CHOOSER).setInputFiles(LOCALISES)

    //: Wait for the state that triggered the defect: a report exists, so the
    //: third grid row is carrying its full prose height.
    await expect(page.getByText(/analysed and reconstructed/i)).toBeVisible()

    for (const name of PANELS) {
      const panel = page.getByRole('region', { name })
      const box = await panel.boundingBox()

      expect(box, `${name} has no box at ${size.width}x${size.height}`).not.toBeNull()
      expect(
        box!.height,
        `${name} collapsed to ${Math.round(box!.height)}px at ${size.width}x${size.height}`,
      ).toBeGreaterThanOrEqual(FLOOR_PX)
    }
  })
}

test('every module panel is reachable once a report exists', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.goto('/command')
  await page.locator(CHOOSER).waitFor({ state: 'attached' })
  await page.locator(CHOOSER).setInputFiles(LOCALISES)
  await expect(page.getByText(/analysed and reconstructed/i)).toBeVisible()

  //: The defect was not only that the panels were short -- the page did not
  //: scroll either, so a short panel was a lost panel. Scrolling each heading
  //: into view asserts the escape route exists.
  for (const name of PANELS) {
    const heading = page.getByRole('heading', { name, exact: true })
    await heading.scrollIntoViewIfNeeded()
    await expect(heading).toBeInViewport()
  }
})
