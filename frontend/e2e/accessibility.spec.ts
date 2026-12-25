import AxeBuilder from '@axe-core/playwright'
import { existsSync } from 'node:fs'

import { expect, test } from '@playwright/test'

/**
 * Accessibility, checked against the rendered application.
 *
 * An automated pass catches a specific and worthwhile class of defect --
 * contrast, names, roles, landmark structure -- and misses everything that
 * needs judgement. It is a floor, not a verdict, and the keyboard tests beside
 * it cover what a scanner cannot.
 *
 * The canvases are excluded by rule, not by accident: a WebGL canvas has no
 * accessible content to check, and both viewports are `aria-hidden` with a
 * figcaption carrying the description (ADR-0059, ADR-0061).
 */

const BUSI = 'D:/qdt/datasets/busi_raw'
const SCAN = `${BUSI}/malignant/malignant (1).png`

async function scan(page: import('@playwright/test').Page) {
  return new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze()
}

function describe(violations: Awaited<ReturnType<typeof scan>>['violations']) {
  return violations
    .map(
      (v) =>
        `${v.id} (${v.impact}): ${v.help}\n  ` +
        v.nodes.map((n) => n.target.join(' ')).join('\n  '),
    )
    .join('\n\n')
}

test.describe('the command centre', () => {
  test('has no automatically detectable WCAG 2.1 AA violations', async ({ page }) => {
    await page.goto('/command')
    await expect(page.getByRole('main')).toBeVisible({ timeout: 30_000 })
    const results = await scan(page)
    expect(describe(results.violations)).toBe('')
  })

  test('is still clean in the dark workspace theme', async ({ page }) => {
    /*
     * Since ADR-0076 paper is the default, so the scan above covers it and
     * this one covers the theme a reader has to ask for. Both are scanned,
     * because a contrast regression in whichever theme is not on screen is
     * the one nobody notices.
     */
    await page.goto('/command')
    await page.getByRole('button', { name: /dark workspace theme/i }).click()
    await expect(page.getByRole('main')).toBeVisible()
    const results = await scan(page)
    expect(describe(results.violations)).toBe('')
  })

  test('has exactly one main landmark and one h1', async ({ page }) => {
    await page.goto('/command')
    await expect(page.getByRole('main')).toHaveCount(1)
    await expect(page.locator('h1')).toHaveCount(1)
  })

  test('every panel is a named region', async ({ page }) => {
    //: Landmarks are how a screen-reader user moves between modules without
    //: reading through them.
    await page.goto('/command')
    for (const name of [/diagnostics/i, /bio-digital twin/i, /^security/i]) {
      await expect(page.getByRole('region', { name }).first()).toBeAttached()
    }
  })
})

test.describe('with a scan analysed', () => {
  test.skip(!existsSync(SCAN), `BUSI not present at ${BUSI}`)

  test('the populated panels are clean too', async ({ page }) => {
    //: The empty states were already covered above; this is the state the
    //: application spends its time in, with geometry, tables and figures.
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCAN)
    await expect(
      page.getByRole('group', { name: /viewport controls/i }),
    ).toBeVisible({ timeout: 30_000 })
    const results = await scan(page)
    expect(describe(results.violations)).toBe('')
  })
})

test.describe('the keyboard', () => {
  test('reaches the file chooser without a pointer', async ({ page }) => {
    await page.goto('/command')
    const chooser = page.locator('input[type="file"]')
    await chooser.focus()
    await expect(chooser).toBeFocused()
  })

  test('every control shows where focus is', async ({ page }) => {
    //: A visible focus ring is the whole keyboard experience. This walks the
    //: first stretch of the tab order and asserts each stop is both focusable
    //: and visibly outlined.
    await page.goto('/command')
    await expect(page.getByRole('main')).toBeVisible({ timeout: 30_000 })

    for (let step = 0; step < 15; step += 1) {
      await page.keyboard.press('Tab')
      const outlined = await page.evaluate(() => {
        const el = document.activeElement
        if (!el || el === document.body) return null
        const style = getComputedStyle(el)
        const ring =
          style.outlineStyle !== 'none' ||
          style.boxShadow !== 'none' ||
          style.borderColor !== 'transparent'
        return { tag: el.tagName, ring }
      })
      if (outlined === null) continue
      expect(outlined.ring, `${outlined.tag} at tab stop ${step}`).toBe(true)
    }
  })

  test('no control is reachable only by pointer in the twin workspace', async ({
    page,
  }) => {
    test.skip(!existsSync(SCAN), `BUSI not present at ${BUSI}`)
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCAN)
    const controls = page.getByRole('group', { name: /viewport controls/i })
    await expect(controls).toBeVisible({ timeout: 30_000 })

    //: Every viewport control is a real button or input. The 3D view itself
    //: is pointer-only -- OrbitControls has no keyboard binding -- which is
    //: exactly why the presets exist (ADR-0059).
    for (const button of await controls.getByRole('button').all()) {
      await button.focus()
      await expect(button).toBeFocused()
    }
  })
})

test.describe('interface vocabulary', () => {
  /**
   * One control, one name.
   *
   * The diagnostics view and the twin's source frame show the same predicted
   * mask from the same run. They had drifted to "Show predicted mask" and
   * "Mask overlay" -- two names for one thing, which is how an interface stops
   * being learnable. This asserts they stay in step.
   */
  const SCAN = 'D:/qdt/datasets/busi_raw/malignant/malignant (1).png'
  test.skip(!existsSync(SCAN), 'BUSI not present')

  test('the mask toggle is named the same in both panels', async ({ page }) => {
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCAN)
    await expect(
      page.getByRole('group', { name: /viewport controls/i }),
    ).toBeVisible({ timeout: 30_000 })

    const toggles = page.getByRole('checkbox', { name: /show predicted mask/i })
    await expect(toggles).toHaveCount(2)
    //: And no stragglers under the old name.
    await expect(page.getByRole('checkbox', { name: /mask overlay/i })).toHaveCount(0)
  })

  test('both toggles drive their own view independently', async ({ page }) => {
    //: Shared name, shared component -- but not shared state. Turning the mask
    //: off in diagnostics must not blank it in the twin, where it is the
    //: evidence the reconstruction was traced from.
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCAN)
    const twin = page.getByRole('region', { name: /bio-digital twin/i })
    await expect(
      page.getByRole('group', { name: /viewport controls/i }),
    ).toBeVisible({ timeout: 30_000 })

    const inTwin = twin.getByRole('checkbox', { name: /show predicted mask/i })
    await expect(inTwin).toBeChecked()
    const inDiagnostics = page
      .getByRole('region', { name: /diagnostics/i })
      .getByRole('checkbox', { name: /show predicted mask/i })
    await inDiagnostics.uncheck()
    await expect(inTwin).toBeChecked()
  })
})

test.describe('responsive layout', () => {
  /**
   * No horizontal scroll at any supported width.
   *
   * A page that scrolls sideways on a phone is the defect a build check never
   * catches: TypeScript compiles, tests pass, and the application is still
   * unusable with one thumb. At 375px the rail ran 58px past the viewport and
   * took the whole document with it.
   */
  const SCAN = 'D:/qdt/datasets/busi_raw/malignant/malignant (1).png'

  const WIDTHS = [
    { name: 'phone', width: 375, height: 812 },
    { name: 'large phone', width: 414, height: 896 },
    { name: 'tablet', width: 768, height: 1024 },
    { name: 'laptop', width: 1280, height: 800 },
  ]

  for (const { name, width, height } of WIDTHS) {
    test(`does not scroll sideways on a ${name} (${width}px)`, async ({ page }) => {
      await page.setViewportSize({ width, height })
      await page.goto('/command')
      await expect(page.getByRole('main')).toBeVisible({ timeout: 30_000 })

      const overflow = await page.evaluate(() => {
        const de = document.documentElement
        const culprits = [...document.querySelectorAll('*')]
          .filter((el) => {
            const r = el.getBoundingClientRect()
            return r.width > 0 && r.right > de.clientWidth + 1
          })
          .slice(0, 5)
          .map((el) => `${el.tagName}.${String(el.className).slice(0, 40)}`)
        return { scrollWidth: de.scrollWidth, clientWidth: de.clientWidth, culprits }
      })

      expect(
        overflow.culprits.join(', ') || 'none',
        `overflowing at ${width}px`,
      ).toBe('none')
      expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.clientWidth + 1)
    })
  }

  test('does not scroll sideways on a phone with a scan analysed', async ({ page }) => {
    //: The populated state is wider: geometry figures, a ranking table and
    //: two charts that the empty state never renders.
    test.skip(!existsSync(SCAN), 'BUSI not present')
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCAN)
    await expect(
      page.getByRole('group', { name: /viewport controls/i }),
    ).toBeVisible({ timeout: 30_000 })

    const de = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }))
    expect(de.scrollWidth).toBeLessThanOrEqual(de.clientWidth + 1)
  })

  test('the full brand and label return on a laptop', async ({ page }) => {
    //: What gives way on a phone must come back when there is room, or the
    //: narrow layout has quietly become the only layout.
    await page.setViewportSize({ width: 1280, height: 800 })
    await page.goto('/command')
    await expect(page.getByText('Clinical Instrument')).toBeVisible({ timeout: 30_000 })
    await expect(
      page.getByRole('button', { name: /provenance key/i }).getByText('Provenance key'),
    ).toBeVisible()
  })

  test('the legend button keeps its name when its label is hidden', async ({ page }) => {
    //: The label collapses to sr-only rather than being removed, so the
    //: button is called the same thing on a phone as on a laptop. A screen
    //: reader hears "Provenance key" at both widths; only the pixels differ.
    //: Asserted by width, not by toBeHidden: an sr-only element is clipped
    //: to a 1px box rather than removed, which Playwright still counts as
    //: visible. The button collapsing from ~125px to an icon is the real
    //: observable, and the role query finding it by name is the other half.
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto('/command')
    const button = page.getByRole('button', { name: /provenance key/i })
    await expect(button).toBeVisible({ timeout: 30_000 })

    const narrow = (await button.boundingBox())?.width ?? 0
    expect(narrow).toBeLessThan(48)

    await page.setViewportSize({ width: 1280, height: 800 })
    await expect(button.getByText('Provenance key')).toBeVisible()
    const wide = (await button.boundingBox())?.width ?? 0
    expect(wide).toBeGreaterThan(narrow)
  })
})

test.describe('getting past the ranked candidates with a keyboard', () => {
  /*
   * Every row's compound id is a button, so the ranking table is 25 tab stops.
   * A pointer user scrolls past it without noticing; a keyboard user presses
   * Tab 25 times. The skip link is the way out, and it is only worth having if
   * it stays hidden until it is needed and actually lands somewhere.
   */
  test('a skip link appears on focus and targets the end of the table', async ({
    page,
  }) => {
    await page.goto('/command')
    const link = page.getByRole('link', { name: /skip the \d+ ranked candidates/i })
    await expect(link).toBeAttached({ timeout: 30_000 })

    //: Present but visually collapsed. `sr-only` keeps the element in the
    //: layout at the 16x8 box its padding gives it, so the assertion is on
    //: size rather than on Playwright's notion of visibility. Measured: 16x8
    //: collapsed, 201x16 focused.
    const hidden = await link.boundingBox()
    expect(hidden, 'the skip link has no box at all').not.toBeNull()
    expect(hidden!.width, 'the skip link is already expanded before focus').toBeLessThan(24)

    await link.focus()
    const shown = await link.boundingBox()
    expect(shown!.width, 'the skip link stayed collapsed when focused').toBeGreaterThan(60)
    expect(shown!.height, 'the focused skip link has no height').toBeGreaterThan(10)

    //: The target has to exist and must not add another tab stop, which is the
    //: whole point of the link.
    const href = await link.getAttribute('href')
    expect(href).toMatch(/^#.+/)
    const target = page.locator(href!)
    await expect(target).toBeAttached()
    await expect(target).toHaveAttribute('tabindex', '-1')
  })
})
