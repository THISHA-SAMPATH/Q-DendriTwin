import { expect, test } from '@playwright/test'

/**
 * The key-rate curve must never be read as the session that was just run.
 *
 * The curve is computed analytically from the channel model, and that model
 * has no attacker in it: `ChannelConfig` carries loss, dark counts and
 * misalignment, nothing else. So the curve is the honest channel and cannot be
 * anything else. That is a sound scientific choice -- a curve built from
 * sampled sessions would be dominated by finite-key noise -- but the panel did
 * not say so.
 *
 * The result was a direct contradiction on screen. Run a photon-number-split
 * attack and the header read `Aborted · QBER blind` with the session's own
 * QBER, while ~200px below it a caption read "QBER is still only 6.9%" about a
 * different channel entirely. In a product whose whole argument is that every
 * number carries its provenance, that was the one unlabelled number, sitting
 * inside the panel making the argument.
 *
 * These tests do not need BUSI: Module 2 is self-contained.
 */

const NOT_THE_SESSION = /this curve is not the session you just ran/i

async function runSession(
  page: import('@playwright/test').Page,
  attack: string,
  distanceKm: string,
) {
  await page.goto('/command')
  //: Scoped to the panel: "Distance" also names a column in the curve table.
  const params = page.locator('section[aria-label="Session parameters"]')
  await params.getByLabel('Eavesdropper').selectOption(attack)
  await params.getByLabel('Distance').selectOption(distanceKm)
  await params.getByRole('button', { name: 'Run session' }).click()
  //: The session is a real simulation over millions of pulses, so it is not
  //: instant. Wait for the outcome rather than a fixed delay.
  await expect(page.getByText(/session aborted|key established/i)).toBeVisible({
    timeout: 60_000,
  })
}

test('the curve names its channel in the heading, always', async ({ page }) => {
  await page.goto('/command')
  await expect(
    page.getByRole('heading', { name: /key rate · distance · honest channel/i }),
  ).toBeVisible()
})

test('an attacked session is explicitly separated from the curve', async ({ page }) => {
  await runSession(page, 'pns', '150')

  const note = page.getByRole('note').filter({ hasText: NOT_THE_SESSION })
  await expect(note).toBeVisible()
  //: Names the attack that was actually run, so the correction cannot be read
  //: as boilerplate.
  await expect(note).toContainText(/photon-number split/i)

  //: The correction must precede the figure it corrects. Below the chart it
  //: fell under the panel's scroll fold and was read second or not at all.
  const section = page.locator('section[aria-label="Key rate against distance"]')
  const noteBox = await note.boundingBox()
  const figureBox = await section.locator('figure').boundingBox()
  expect(noteBox).not.toBeNull()
  expect(figureBox).not.toBeNull()
  expect(
    noteBox!.y,
    'the correction must sit above the chart it corrects',
  ).toBeLessThan(figureBox!.y)
})

test('the cutoff caption is scoped to the honest channel', async ({ page }) => {
  await runSession(page, 'pns', '150')

  //: The 6.9% figure is the honest channel's QBER at cutoff, not this
  //: session's. It may only appear with that scope attached.
  const caption = page.getByText(/stops producing key between/i)
  await expect(caption).toContainText(/with no eavesdropper/i)
})

test('an honest session shows no correction, because none is needed', async ({
  page,
}) => {
  await runSession(page, '', '50')

  //: The note is a correction, not a disclaimer. Showing it when the session
  //: and the curve agree would be the same noise the panel is already too
  //: fond of, and would train the reader to skip it.
  await expect(page.getByText(NOT_THE_SESSION)).toHaveCount(0)
})
