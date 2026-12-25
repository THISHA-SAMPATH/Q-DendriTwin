import { existsSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

/**
 * The threshold sweep, against the real segmenter.
 *
 * What is worth testing in a browser rather than in jsdom is the part about
 * honesty: that the sweep starts on the threshold the result actually came
 * from, that it says which value that was, and that it never appears when the
 * adapter had no probabilities to show.
 */

const SCAN = 'D:/qdt/datasets/busi_raw/malignant/malignant (1).png'

async function openSweep(page: Page) {
  await page.goto('/command')
  await page.locator('input[type="file"]').setInputFiles(SCAN)
  const sweep = page.getByRole('region', { name: /threshold sweep/i })
  await expect(sweep).toBeVisible({ timeout: 60_000 })
  return sweep
}

test.describe('the threshold sweep', () => {
  test.skip(!existsSync(SCAN), 'BUSI not present')

  test('opens on the threshold the mask was made at', async ({ page }) => {
    //: The first thing on screen must be the boundary the result came from.
    //: Opening anywhere else would show a reader a mask the model did not use
    //: and label it with the model's verdict.
    const sweep = await openSweep(page)
    await expect(sweep.getByText(/trained/).first()).toBeVisible()
    expect((await sweep.textContent()) ?? '').toMatch(/0\.6/)
  })

  test('names the threshold as a training choice, not a property of the scan', async ({
    page,
  }) => {
    const sweep = await openSweep(page)
    expect((await sweep.textContent()) ?? '').toMatch(
      /chosen during training and not a property of this scan/i,
    )
  })

  test('reports how far the mask actually moves', async ({ page }) => {
    //: Measured across 11 BUSI scans as 9-25%. The figure leads; the
    //: animation is there so a reader can check it.
    const sweep = await openSweep(page)
    const text = (await sweep.textContent()) ?? ''
    expect(text).toMatch(/grows this mask by/i)
    expect(text).toMatch(/saturated/i)
  })

  test('the marked area falls as the threshold rises', async ({ page }) => {
    //: The direction is the invariant. A sweep that moved the other way would
    //: mean the map was being read inverted, which would look plausible.
    const sweep = await openSweep(page)
    const slider = sweep.getByRole('slider', { name: /^threshold$/i })

    const share = async () => {
      const text = (await sweep.textContent()) ?? ''
      const match = /marks\s*([\d.]+)%/.exec(text)
      expect(match, `no share in: ${text.slice(0, 120)}`).not.toBeNull()
      return Number(match![1])
    }

    await slider.fill('0')
    const low = await share()
    await slider.fill('24')
    const high = await share()
    expect(low).toBeGreaterThan(high)
  })

  test('stepping the slider stops playback rather than fighting it', async ({ page }) => {
    const sweep = await openSweep(page)
    await sweep.getByRole('button', { name: /sweep/i }).click()
    await expect(sweep.getByRole('button', { name: /pause/i })).toBeVisible()
    await sweep.getByRole('slider', { name: /^threshold$/i }).fill('10')
    await expect(sweep.getByRole('button', { name: /^sweep$/i })).toBeVisible()
  })

  test('returns to the trained threshold on request', async ({ page }) => {
    const sweep = await openSweep(page)
    await sweep.getByRole('slider', { name: /^threshold$/i }).fill('2')
    await expect(sweep.getByText(/· trained/)).toHaveCount(0)
    await sweep.getByRole('button', { name: /trained/i }).click()
    await expect(sweep.getByText(/· trained/)).toBeVisible()
  })

  test('the slider announces its value to a screen reader', async ({ page }) => {
    const sweep = await openSweep(page)
    const slider = sweep.getByRole('slider', { name: /^threshold$/i })
    await expect(slider).toHaveAttribute('aria-valuetext', /the trained threshold/)
    await slider.fill('0')
    await expect(slider).toHaveAttribute('aria-valuetext', /^0\.\d+$/)
  })

  test('the canvas stays out of the accessibility tree', async ({ page }) => {
    //: Same treatment as the 3D viewports: a canvas has nothing a screen
    //: reader can use, and the figures beneath carry the same content.
    const sweep = await openSweep(page)
    const canvas = sweep.locator('canvas')
    await expect(canvas).toHaveCount(1)
    await expect(canvas).toHaveAttribute('aria-hidden', 'true')
  })
})

test.describe('with the fake adapter', () => {
  test('no sweep is offered, because there are no probabilities', async ({ page }) => {
    /*
     * The strongest assertion here. The fake adapter draws its masks rather
     * than inferring them, so it has no probability map; rendering a
     * plausible gradient would be fabricating a model output, which is the
     * one thing this project must never do.
     *
     * Skipped unless the API is running on fakes, since the dev server is
     * normally pointed at the real adapters.
     */
    await page.goto('/command')
    const response = await page.request.get('http://127.0.0.1:8000/api/meta/health')
    const health = await response.json().catch(() => null)
    const adapters = JSON.stringify(health ?? {})
    test.skip(!adapters.includes('fake'), 'API is running on the real adapters')

    await page.locator('input[type="file"]').setInputFiles(SCAN)
    await expect(page.getByText(/classification/i).first()).toBeVisible({ timeout: 40_000 })
    await expect(page.getByRole('region', { name: /threshold sweep/i })).toHaveCount(0)
  })
})
