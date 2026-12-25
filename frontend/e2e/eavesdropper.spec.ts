import { expect, test } from '@playwright/test'

/**
 * The eavesdropper journey: choose an attack, run a session, read the verdict.
 *
 * This is the module where the platform contradicts its own blueprint, and the
 * contradiction is the project's one clearly positive result. The blueprint
 * asserts that eavesdropping is caught because it "elevates QBER above 11%".
 * For photon-number splitting that is simply false -- Eve keeps one photon from
 * a multi-photon pulse and introduces no errors at all, so QBER does not move.
 *
 * A test that only checked "an attack causes an abort" would pass while the
 * interface quietly told that lie, which is why the PNS case here asserts on
 * *which* rule fired rather than on the abort.
 *
 * No scan is uploaded. Module 2 does not depend on Module 1 -- the blueprint
 * draws an arrow between them and no such arrow is implemented (ADR-0032).
 */

const SECURITY = /security/i

async function runSession(
  page: import('@playwright/test').Page,
  attack: string,
  distanceKm: string,
) {
  await page.goto('/command')
  const panel = page.getByRole('region', { name: SECURITY })
  //: Scoped to the controls: "distance" also appears in the chart region's
  //: label ("Key rate against distance"), which getByLabel matches too.
  const controls = panel.getByRole('region', { name: /session parameters/i })

  await controls.getByLabel(/eavesdropper/i).selectOption({ label: attack })
  await controls.getByLabel(/distance/i).selectOption(distanceKm)
  await controls.getByRole('button', { name: /run session/i }).click()

  //: The simulation runs server-side over millions of pulses; the panel shows
  //: an outcome only once it returns.
  await expect(panel.getByText(/no session run yet/i)).toBeHidden()
  return panel
}

test('an honest channel at short range establishes a key', async ({ page }) => {
  //: The control. Without it, "an attack aborts the session" would also pass on
  //: an interface that aborted unconditionally.
  const panel = await runSession(page, 'None', '10')

  await expect(panel.getByText(/key established/i)).toBeVisible()
  await expect(panel.getByText(/abort reason/i)).toHaveCount(0)
})

test('intercept-resend is caught, and QBER is what catches it', async ({ page }) => {
  const panel = await runSession(page, 'Intercept-resend', '10')

  await expect(panel.getByText(/^aborted$/i).first()).toBeVisible()
  await expect(panel.getByText(/abort reason/i)).toBeVisible()

  //: Eve measures in a random basis and resends, driving QBER toward 25%. This
  //: is the case the blueprint describes correctly.
  await expect(panel.getByTestId('detector-qber')).toContainText(/abort/i)
})

test('photon-number splitting is invisible to the blueprint rule', async ({ page }) => {
  const panel = await runSession(page, 'Photon-number split', '10')

  //: The finding, stated three ways on the page. All three have to hold: the
  //: session is refused, the refusal is attributed to the decoy-state bound,
  //: and the QBER rule is named as having been fooled.
  await expect(panel.getByText(/qber blind/i)).toBeVisible()
  //: `.first()`: the sentence is inside a <strong> within a <p>, so the text
  //: matches both the emphasis and its paragraph.
  await expect(
    panel.getByText(/the qber rule would have accepted this session/i).first(),
  ).toBeVisible()
  await expect(panel.getByTestId('detector-decoy')).toBeVisible()

  //: And it must not be sold as a quantum-security guarantee.
  const text = (await panel.textContent()) ?? ''
  expect(text).not.toMatch(/provably secure|unconditionally secure/i)
})

test('a beam-splitter tap fires no rule at all', async ({ page }) => {
  //: Indistinguishable from loss. Neither criterion fires; the key rate simply
  //: falls. An interface that flagged this would be claiming a detection it
  //: cannot make.
  const panel = await runSession(page, 'Beam-splitter', '10')

  await expect(panel.getByText(/key established/i)).toBeVisible()
  await expect(
    panel.getByText(/the qber rule would have accepted this session/i),
  ).toHaveCount(0)
})
