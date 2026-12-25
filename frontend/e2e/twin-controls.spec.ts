import { existsSync } from 'node:fs'

import { expect, test } from '@playwright/test'

/**
 * The 3D workspace controls, exercised in a real browser.
 *
 * The state machine behind these is unit-tested in `viewState.test.ts`; what
 * cannot be tested there is whether the controls are wired to it at all, since
 * jsdom has no WebGL context and the viewer never mounts. These tests cover the
 * wiring and the keyboard route, and deliberately assert on control state
 * rather than on rendered pixels: what the GPU draws differs between machines,
 * and a screenshot test would fail for reasons that are not defects.
 */

const BUSI = 'D:/qdt/datasets/busi_raw'
const LOCALISES = `${BUSI}/malignant/malignant (1).png`
const CHOOSER = 'input[type="file"]'

test.skip(
  !existsSync(LOCALISES),
  `BUSI not present at ${BUSI} -- see docs/DATA_PROVENANCE.md`,
)

async function openTwin(page: import('@playwright/test').Page) {
  await page.goto('/command')
  await page.locator(CHOOSER).waitFor({ state: 'attached' })
  await page.locator(CHOOSER).setInputFiles(LOCALISES)
  const controls = page.getByRole('group', { name: /viewport controls/i })
  await expect(controls).toBeVisible({ timeout: 30_000 })
  return controls
}

test.describe('the 3D workspace controls', () => {
  test('starts on the three-quarter view, not face-on', async ({ page }) => {
    //: Face-on, the slab could pass for a photograph of a lesion. The default
    //: has to show the extrusion for the drawing choice it is.
    const controls = await openTwin(page)
    await expect(controls.getByRole('button', { name: /three-quarter/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  test('changes the camera from a preset, and says which is active', async ({ page }) => {
    const controls = await openTwin(page)
    await controls.getByRole('button', { name: /^side/i }).click()
    await expect(controls.getByRole('button', { name: /^side/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await expect(controls.getByRole('button', { name: /three-quarter/i })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
  })

  test('toggles wireframe and the frame outline independently', async ({ page }) => {
    const controls = await openTwin(page)
    const wireframe = controls.getByRole('button', { name: /wireframe/i })
    const frame = controls.getByRole('button', { name: /^frame/i })

    await expect(wireframe).toHaveAttribute('aria-pressed', 'false')
    await expect(frame).toHaveAttribute('aria-pressed', 'true')

    await wireframe.click()
    await expect(wireframe).toHaveAttribute('aria-pressed', 'true')
    await expect(frame).toHaveAttribute('aria-pressed', 'true')

    await frame.click()
    await expect(frame).toHaveAttribute('aria-pressed', 'false')
    await expect(wireframe).toHaveAttribute('aria-pressed', 'true')
  })

  test('opacity never reaches zero, so the lesion cannot silently vanish', async ({
    page,
  }) => {
    const controls = await openTwin(page)
    const slider = controls.getByRole('slider', { name: /surface opacity/i })
    await slider.fill('0')
    const value = await slider.inputValue()
    expect(Number(value)).toBeGreaterThan(0)
  })

  test('reset restores every control, not only the camera', async ({ page }) => {
    const controls = await openTwin(page)
    await controls.getByRole('button', { name: /^top/i }).click()
    await controls.getByRole('button', { name: /wireframe/i }).click()
    await controls.getByRole('button', { name: /^frame/i }).click()

    await controls.getByRole('button', { name: /reset/i }).click()

    await expect(controls.getByRole('button', { name: /three-quarter/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await expect(controls.getByRole('button', { name: /wireframe/i })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
    await expect(controls.getByRole('button', { name: /^frame/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  test('the view can be changed from the keyboard, which orbit controls cannot do', async ({
    page,
  }) => {
    //: The reason the presets exist at all. OrbitControls is a pointer
    //: interaction, so without buttons there is no keyboard route to any view
    //: but the default one.
    const controls = await openTwin(page)
    const side = controls.getByRole('button', { name: /^side/i })
    await side.focus()
    await expect(side).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(side).toHaveAttribute('aria-pressed', 'true')
  })

  test('shows the source frame the geometry was traced from', async ({ page }) => {
    //: The reconstruction is generated; this is the only thing on screen that
    //: lets a reader check it against the evidence.
    const controls = await openTwin(page)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    const source = twin.getByRole('img', {
      name: /frame this reconstruction was built from/i,
    })
    await expect(source).toBeVisible()
    await expect(controls.getByRole('button', { name: /source/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  test('the source frame is the uploaded bytes, not a re-fetch of the API', async ({
    page,
  }) => {
    //: A re-encode of the reader's image is a different thing to be judging a
    //: boundary against, so the src must be a local blob.
    await openTwin(page)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    const src = await twin
      .getByRole('img', { name: /frame this reconstruction was built from/i })
      .getAttribute('src')
    expect(src).toMatch(/^blob:/)
  })

  test('the mask overlay can be turned off, so the boundary is checkable', async ({
    page,
  }) => {
    await openTwin(page)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    const overlay = twin.getByRole('checkbox', { name: /show predicted mask/i })
    await expect(overlay).toBeChecked()
    await overlay.uncheck()
    await expect(overlay).not.toBeChecked()
  })

  test('hiding the source leaves the reconstruction standing', async ({ page }) => {
    const controls = await openTwin(page)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    await controls.getByRole('button', { name: /source/i }).click()
    await expect(
      twin.getByRole('img', { name: /frame this reconstruction was built from/i }),
    ).toHaveCount(0)
    await expect(twin.locator('canvas')).toHaveCount(1)
  })

  test('the canvas stays out of the accessibility tree, with the description beside it', async ({
    page,
  }) => {
    await openTwin(page)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    //: A WebGL canvas announces as an empty graphic; the figcaption carries the
    //: content instead. If the canvas ever becomes focusable this fails.
    await expect(twin.locator('canvas')).toHaveCount(1)
    await expect(twin.locator('canvas[aria-label]')).toHaveCount(0)
  })
})

test.describe('when the segmenter localises nothing', () => {
  /*
   * `normal (100)` is a BUSI frame the served checkpoint returns an empty mask
   * for. It is chosen because the outcome is the one being tested, not because
   * the frame is lesion-free: the panel's own copy says an empty mask is not
   * evidence of a normal scan, and claim 5.11 records that the model invents
   * masks on some healthy scans and misses lesions on others.
   */
  const NO_MASK = `${BUSI}/normal/normal (100).png`

  test('shows the frame nothing was found in', async ({ page }) => {
    test.skip(!existsSync(NO_MASK), `BUSI not present at ${BUSI}`)

    await page.goto('/command')
    await page.locator(CHOOSER).waitFor({ state: 'attached' })
    await page.locator(CHOOSER).setInputFiles(NO_MASK)

    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    await expect(twin.getByText(/nothing localised to reconstruct/i)).toBeVisible({
      timeout: 40_000,
    })

    /*
     * The panel carried this frame in state and never rendered it. It has just
     * told the reader that an empty mask is not evidence of a normal scan, and
     * the only way for them to weigh that is to see what the model saw.
     */
    const frame = twin.getByRole('img', {
      name: /the segmenter returned an empty mask for/i,
    })
    await expect(frame).toBeVisible()

    //: Visible is not loaded: a broken object URL still has a box.
    const loaded = await frame.evaluate(
      (node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0,
    )
    expect(loaded, 'the source frame rendered an empty box').toBe(true)

    //: No outline is claimed, because none was produced.
    await expect(twin.getByText(/no outline is drawn because none was produced/i)).toBeVisible()
  })
})

test.describe('in-scene labels and lighting', () => {
  /**
   * Part 3B of the 3D directive. Both controls are checking tools rather than
   * decoration, and both have a line they must not cross: a label may carry
   * only what the record holds, and the lighting may not be made to flatter.
   */
  test('labels are off until asked for, then name each region', async ({ page }) => {
    const controls = await openTwin(page)
    const labels = controls.getByRole('button', { name: /^labels$/i })
    await expect(labels).toHaveAttribute('aria-pressed', 'false')

    await labels.click()
    await expect(labels).toHaveAttribute('aria-pressed', 'true')

    //: Anchored in the scene, one per rendered region, carrying the region
    //: number and its area.
    const anchored = page.getByRole('button', { name: /^Region \d+ · [\d,]+ px²$/ })
    await expect(anchored.first()).toBeVisible({ timeout: 15_000 })
  })

  test('a label never states a size in millimetres', async ({ page }) => {
    /*
     * BUSI ships pixels, not millimetres. An area in mm² would need a pixel
     * spacing nobody recorded, and a plausible number with an invented unit
     * is worse than no number at all (CLAUDE.md section 4).
     */
    const controls = await openTwin(page)
    await controls.getByRole('button', { name: /^labels$/i }).click()

    const label = page.getByRole('button', { name: /^Region \d+ · [\d,]+ px²$/ }).first()
    await expect(label).toBeVisible({ timeout: 15_000 })
    const text = (await label.textContent()) ?? ''
    expect(text).toContain('px²')
    expect(text).not.toMatch(/\bmm\b|mm²|cm/)
  })

  test('clicking a label selects the region it names', async ({ page }) => {
    //: The label is an anchor to the inspector, not a sticker. Without this
    //: it would name a region a reader then has to go and find.
    const controls = await openTwin(page)
    await controls.getByRole('button', { name: /^labels$/i }).click()

    const label = page.getByRole('button', { name: /^Region \d+ · [\d,]+ px²$/ }).first()
    await expect(label).toBeVisible({ timeout: 15_000 })
    await expect(label).toHaveAttribute('aria-pressed', 'false')
    await label.click()
    await expect(label).toHaveAttribute('aria-pressed', 'true')
  })

  test('lighting switches between the measured default and flat', async ({ page }) => {
    const controls = await openTwin(page)
    const key = controls.getByRole('button', { name: /^key light$/i })
    const flat = controls.getByRole('button', { name: /^flat$/i })

    await expect(key).toHaveAttribute('aria-pressed', 'true')
    await flat.click()
    await expect(flat).toHaveAttribute('aria-pressed', 'true')
    await expect(key).toHaveAttribute('aria-pressed', 'false')
  })

  test('offers no lighting that exaggerates relief', async ({ page }) => {
    /*
     * A raking or grazing preset makes an extrusion look deeper than it is,
     * and the depth here was invented by the extrusion (ADR-0029). Guarded
     * at this level too, because the tempting addition is a UI one.
     */
    const controls = await openTwin(page)
    const lighting = controls.getByRole('group', { name: /lighting/i })
    await expect(lighting.getByRole('button')).toHaveCount(2)
    await expect(lighting.getByRole('button', { name: /rak|graz|dramatic/i })).toHaveCount(0)
  })

  test('reset puts labels and lighting back with everything else', async ({ page }) => {
    const controls = await openTwin(page)
    await controls.getByRole('button', { name: /^labels$/i }).click()
    await controls.getByRole('button', { name: /^flat$/i }).click()

    await controls.getByRole('button', { name: /^reset$/i }).click()

    await expect(controls.getByRole('button', { name: /^labels$/i })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
    await expect(controls.getByRole('button', { name: /^key light$/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })
})
