import { existsSync } from 'node:fs'

import { expect, test } from '@playwright/test'

/**
 * The journey a person actually takes, against the real models.
 *
 * Two scans, chosen deliberately. One where the segmenter finds a lesion and
 * the chain runs to the end, and one where it finds nothing -- because the
 * second is where an interface is tempted to lie, and where this platform's
 * claim to honesty is either true or it is not.
 */

const BUSI = 'D:/qdt/datasets/busi_raw'
const LOCALISES = `${BUSI}/malignant/malignant (1).png`
//: Which scan the segmenter fails on is a property of the served checkpoint,
//: not of the interface, and this fixture has now chased that twice: it was
//: malignant (10) for v1, moved to (11) for v2, and (11) is localised by v1.
//: malignant (13) is missed by BOTH checkpoints, so the test no longer breaks
//: on a swap in either direction (ADR-0057). The behaviour under test -- that
//: an absence is reported as an absence -- is what must not change. If this
//: fails after a model swap, check whether the new model localises this scan
//: before editing the test: a passing lesion is good news, not a broken test.
const FINDS_NOTHING = `${BUSI}/malignant/malignant (13).png`

//: The dataset lives outside the repository (ADR-0003), so a clone has no
//: fixtures. Skipping loudly beats failing for a reason that is not a defect.
test.skip(
  !existsSync(LOCALISES) || !existsSync(FINDS_NOTHING),
  `BUSI not present at ${BUSI} -- see docs/DATA_PROVENANCE.md`,
)

const CHOOSER = 'input[type="file"]'

async function analyse(page: import('@playwright/test').Page, file: string) {
  await page.goto('/command')
  await page.locator(CHOOSER).waitFor({ state: 'attached' })
  await page.locator(CHOOSER).setInputFiles(file)
}

test.describe('A scan the segmenter can localise', () => {
  test('runs the whole chain and says so without overstating it', async ({ page }) => {
    await analyse(page, LOCALISES)

    const diagnostics = page.getByRole('region', { name: /diagnostics/i })
    await expect(diagnostics.getByText(/suspicious|benign/i).first()).toBeVisible()

    //: The twin is the one blueprint arrow that is real (ADR-0032). If it
    //: stops reconstructing, the platform has no implemented link left.
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    await expect(twin.getByText(/triangles/i).first()).toBeVisible()

    const report = page.getByRole('region', { name: /session report/i })
    await expect(report.getByText(/analysed and reconstructed/i)).toBeVisible()

    //: The honesty claim, stated as a number the user can check.
    await expect(report.getByText(/1 of 4 links/i)).toBeVisible()
  })

  test('never puts a compound beside a lesion verdict', async ({ page }) => {
    await analyse(page, LOCALISES)
    const report = page.getByRole('region', { name: /session report/i })
    await expect(report.getByText(/analysed and reconstructed/i)).toBeVisible()

    //: ADR-0032. The screener targets BACE-1; the scans are breast ultrasound.
    //: Presenting a ranked compound inside a scan's report would assert a
    //: therapeutic relationship that does not exist. The report must carry no
    //: SMILES string, no rank and no score -- and it must say why, which is
    //: why the word "compound" itself is expected to appear.
    const text = (await report.textContent()) ?? ''
    expect(text).not.toMatch(/SMILES/i)
    expect(text).toMatch(/no therapeutic relationship/i)
    await expect(report.getByRole('table')).toHaveCount(0)
  })
})

test.describe('A scan the segmenter cannot localise', () => {
  test('refuses to report a verdict it does not have', async ({ page }) => {
    await analyse(page, FINDS_NOTHING)

    const report = page.getByRole('region', { name: /session report/i })
    await expect(report.getByText(/nothing localised/i)).toBeVisible()

    //: Not "benign", not 0.0, not a blank that reads as negative. The absence
    //: has to be labelled as an absence.
    await expect(report.getByText(/not measured|not recorded/i).first()).toBeVisible()

    //: The sentence that matters more than any other on this page.
    await expect(
      report.getByText(/not evidence that a scan is free of disease/i),
    ).toBeVisible()
  })

  test('offers no reconstruction and explains the refusal', async ({ page }) => {
    await analyse(page, FINDS_NOTHING)
    const report = page.getByRole('region', { name: /session report/i })
    await expect(report.getByText(/nothing localised/i)).toBeVisible()
    await expect(report.getByText(/no mask to reconstruct from/i)).toBeVisible()
  })
})

test('the page loads clean and is navigable by heading', async ({ page }) => {
  const errors: string[] = []
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))
  page.on('pageerror', (e) => errors.push(e.message))

  await page.goto('/command')
  await page.locator(CHOOSER).waitFor({ state: 'attached' })

  await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1)
  expect(errors).toEqual([])
})
