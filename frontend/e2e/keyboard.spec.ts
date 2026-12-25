import { expect, test } from '@playwright/test'

/**
 * Every scrollable region must be reachable and scrollable by keyboard.
 *
 * A `div` with `overflow: auto` takes the mouse wheel and ignores the
 * keyboard. Nothing inside these containers is focusable unless the content
 * happens to hold a control, so whatever sat below the fold could not be read
 * without a pointer at all. The panels are deliberately capped in height
 * (ADR-0039), so the hidden fraction was most of each panel: at 1280x800 the
 * diagnostics body showed 503px of 962px, and seven containers had
 * `tabindex: null` between them.
 *
 * `tabindex="0"` is the entire fix -- the browser gives arrow keys, Page
 * Up/Down, Home and End to any focusable element for free. The thing worth
 * testing is therefore not the attribute but the behaviour, and with real
 * keypresses: a programmatic `.focus()` would pass against a build where Tab
 * never arrives, which is exactly the bug.
 *
 * These tests need no dataset: the empty command centre already overflows.
 */

const VIEWPORT = { width: 1280, height: 800 }

/** Press Tab until the active element matches, or give up. */
async function tabUntil(
  page: import('@playwright/test').Page,
  label: string,
  limit = 30,
) {
  for (let i = 0; i < limit; i += 1) {
    const current = await page.evaluate(() =>
      document.activeElement?.getAttribute('aria-label'),
    )
    if (current === label) return i
    await page.keyboard.press('Tab')
  }
  throw new Error(`"${label}" was not reachable within ${limit} Tab presses`)
}

test.beforeEach(async ({ page }) => {
  await page.setViewportSize(VIEWPORT)
  await page.goto('/command')
  //: Let the layout settle: the hook attaches tabindex only once the element
  //: has measured itself as overflowing.
  await expect(page.getByRole('heading', { name: 'Security' })).toBeVisible()
})

test('every container that scrolls is a tab stop, and every one that does not is not', async ({
  page,
}) => {
  const read = () =>
    page.evaluate(() =>
      [...document.querySelectorAll('.overflow-auto')].map((el) => ({
        scrolls: el.scrollHeight - el.clientHeight > 1,
        focusable: el.getAttribute('tabindex') === '0',
        label: el.getAttribute('aria-label'),
      })),
    )

  //: The attribute is attached by a measurement, not by the markup: the hook
  //: sets it once a ResizeObserver or MutationObserver reports the element
  //: overflowing. Panels whose contents arrive from a query therefore become
  //: focusable a frame or two after they become visible, so reading the DOM
  //: the instant a heading appears can catch one mid-measurement. Poll until
  //: every container agrees with itself rather than asserting on one snapshot.
  await expect
    .poll(async () => (await read()).filter((c) => c.scrolls !== c.focusable).length, {
      timeout: 10_000,
    })
    .toBe(0)

  const containers = await read()
  expect(containers.length).toBeGreaterThan(0)
  for (const container of containers) {
    //: Both directions matter. A scrollable region that is not focusable is
    //: unreachable; a non-scrollable one that IS focusable is a dead tab stop,
    //: and five of those in a row is its own defect.
    expect(
      container.focusable,
      `${container.label ?? '(unlabelled)'}: scrolls=${container.scrolls}`,
    ).toBe(container.scrolls)

    if (container.scrolls) {
      expect(container.label, 'a focusable region must be named').toBeTruthy()
    }
  }
})

test('Tab actually reaches a panel body, and arrows actually scroll it', async ({
  page,
}) => {
  //: The key-rate curve is lazy-loaded and arrives after first paint. Until it
  //: lands the panel's scrollHeight is still growing, so an End pressed early
  //: lands at the height of the moment and looks like a failure.
  await expect(page.locator('section[aria-label="Key rate against distance"] figure'))
    .toBeVisible()

  await page.keyboard.press('Tab')
  await tabUntil(page, 'Security, scrollable')

  const before = await page.evaluate(() => document.activeElement?.scrollTop)
  expect(before).toBe(0)

  //: Press, then poll: assert the behaviour settles rather than that one frame
  //: happened to be right.
  await page.keyboard.press('End')
  await expect
    .poll(
      async () =>
        page.evaluate(() => {
          const el = document.activeElement
          if (!el) return -1
          const max = el.scrollHeight - el.clientHeight
          return max > 0 && el.scrollTop >= max - 1 ? 1 : 0
        }),
      { message: 'End must reach the bottom of the focused panel' },
    )
    .toBe(1)

  await page.keyboard.press('Home')
  await expect
    .poll(async () => page.evaluate(() => document.activeElement?.scrollTop ?? -1), {
      message: 'Home must return to the top',
    })
    .toBe(0)
})

test('the focused region shows the house focus ring', async ({ page }) => {
  await page.keyboard.press('Tab')
  await tabUntil(page, 'Security, scrollable')

  const ring = await page.evaluate(() => {
    const el = document.activeElement
    if (!el) return null
    const style = getComputedStyle(el)
    return {
      focusVisible: el.matches(':focus-visible'),
      width: style.outlineWidth,
      style: style.outlineStyle,
    }
  })

  expect(ring?.focusVisible).toBe(true)
  expect(ring?.style).toBe('solid')
  expect(parseFloat(ring?.width ?? '0')).toBeGreaterThanOrEqual(2)
})

test('the scrollable regions do not become landmarks', async ({ page }) => {
  //: `role="group"`, never `role="region"`. A region is a landmark, and five
  //: more of them would bury the ones the page actually has.
  const roles = await page.evaluate(() =>
    [...document.querySelectorAll('.overflow-auto[tabindex="0"]')].map((el) =>
      el.getAttribute('role'),
    ),
  )
  expect(roles.length).toBeGreaterThan(0)
  for (const role of roles) {
    expect(role === 'group' || role === null).toBe(true)
  }
})
