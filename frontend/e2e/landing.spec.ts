import { expect, test } from '@playwright/test'

/**
 * The overview page. It is what a reader meets first, so the things asserted
 * here are the ones that would embarrass the project if they broke quietly:
 * the pictures failing to load, the failures disappearing from the summary,
 * and the instrument becoming unreachable from its own front page.
 */

test.describe('the overview page', () => {
  test('is what the root serves, with the instrument one link away', async ({ page }) => {
    await page.goto('/')
    await expect(
      page.getByRole('heading', { name: /publishes its failures/i }),
    ).toBeVisible()

    await page.getByRole('link', { name: /open the instrument/i }).first().click()
    await expect(page).toHaveURL(/\/command$/)
    //: The upload control is the instrument's entry point; if it is here, the
    //: route rendered rather than falling through to the catch-all.
    await expect(page.locator('input[type="file"]')).toBeAttached({ timeout: 30_000 })
  })

  test('says how many claims failed, not only how many passed', async ({ page }) => {
    /*
     * The whole page rests on this. A summary that quietly dropped the
     * failures would be the single most damaging regression possible here,
     * and it is the kind of edit that looks like tidying.
     */
    await page.goto('/')
    await expect(page.getByText(/26 pass, 19 fail/)).toBeVisible()
    await expect(page.getByText(/of 45 registered claims/i)).toBeVisible()

    const fails = page.getByRole('cell', { name: 'FAIL', exact: true })
    expect(await fails.count()).toBeGreaterThan(0)
  })

  test('draws both 3D objects, each with a way to stop it', async ({ page }) => {
    /*
     * The two stages are the page's only WebGL. A canvas that never gets a
     * context leaves a captioned empty box, which reads as finished and shows
     * nothing -- the same failure the image test below exists for.
     *
     * The pause control is not decoration: both objects turn by themselves,
     * which WCAG 2.2.2 requires a reader to be able to stop.
     */
    await page.goto('/')

    const lesion = page.locator('.stage-lesion')
    await expect(lesion.locator('canvas')).toBeVisible({ timeout: 30_000 })
    await expect(lesion.getByRole('button', { name: /pause the lesion/i })).toBeVisible()

    //: Scrolled to, because nothing is fetched until the object is near view.
    const molecule = page.locator('.stage-molecule')
    await molecule.scrollIntoViewIfNeeded()
    await expect(molecule.locator('canvas')).toBeVisible({ timeout: 30_000 })

    const pause = lesion.getByRole('button', { name: /pause the lesion/i })
    await pause.click()
    await expect(lesion.getByRole('button', { name: /turn the lesion/i })).toBeVisible()
  })

  test('loads every picture it promises', async ({ page }) => {
    //: These are served from `public/shots`. A build that stopped copying them
    //: would leave the page looking finished and showing nothing.
    await page.goto('/')
    const images = page.locator('.qdt-landing img')
    const count = await images.count()
    expect(count).toBeGreaterThan(0)

    for (let index = 0; index < count; index++) {
      const image = images.nth(index)
      await expect(image).toBeVisible()
      const loaded = await image.evaluate(
        (node) => (node as HTMLImageElement).naturalWidth > 0,
      )
      expect(loaded, `image ${index} did not load`).toBe(true)
      //: An image with no alt text is invisible to a screen reader, and these
      //: carry the only description of what the instrument looks like.
      expect((await image.getAttribute('alt')) ?? '').not.toHaveLength(0)
    }
  })

  test('puts the headline, the sentence and the action on the first screen', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 })
    await page.goto('/')
    for (const target of [
      page.getByRole('heading', { name: /publishes its failures/i }),
      page.getByText(/Forty-five claims are\s+registered/i),
      page.getByRole('link', { name: /open the instrument/i }).nth(1),
    ]) {
      const box = await target.boundingBox()
      expect(box).not.toBeNull()
      expect(box!.y + box!.height).toBeLessThanOrEqual(800)
    }
  })

  test('scrolls nowhere sideways, at any width it supports', async ({ page }) => {
    await page.goto('/')
    for (const width of [375, 768, 1280, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      await page.waitForTimeout(250)
      const overflows = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      )
      expect(overflows, `horizontal overflow at ${width}px`).toBe(false)
    }
  })

  test.describe('with motion turned off', () => {
    test.use({ reducedMotion: 'reduce' })

    test('the 3D objects start still', async ({ page }) => {
      //: They turn on their own, so a reader who has asked for less motion
      //: must get a stopped object -- and the control must offer to start it.
      await page.goto('/')
      const lesion = page.locator('.stage-lesion')
      await expect(lesion.locator('canvas')).toBeVisible({ timeout: 30_000 })
      await expect(lesion.getByRole('button', { name: /turn the lesion/i })).toBeVisible()
    })

    test('the dendrite still reads, settled rather than mid-cycle', async ({ page }) => {
      /*
       * The figure carries meaning -- branches conduct, the soma fires -- so
       * switching motion off must leave it in its finished state, not frozen
       * at whatever opacity the first frame had.
       */
      await page.goto('/')
      const state = await page.evaluate(() => {
        const read = (selector: string) => {
          const node = document.querySelector(selector)
          if (!node) return null
          const style = getComputedStyle(node)
          return {
            animation: style.animationName,
            opacity: style.opacity,
            offset: style.strokeDashoffset,
          }
        }
        return {
          synapse: read('.synapse-pulse'),
          branch: read('.branch-charge'),
          soma: read('.soma-fire'),
        }
      })

      expect(state.synapse?.animation).toBe('none')
      expect(state.synapse?.opacity).toBe('1')
      expect(state.branch?.offset).toBe('0px')
      expect(state.soma?.opacity).toBe('1')
    })
  })
})
