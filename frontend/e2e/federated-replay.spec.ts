import { expect, test } from '@playwright/test'

/**
 * The federated replay, against the real recorded run.
 *
 * What makes this worth testing in a browser rather than in jsdom is the part
 * that is about honesty rather than mechanics: that the client the record
 * names as refused is the one drawn as refused, and that the payload falls by
 * exactly that client's share.
 */

async function openReplay(page: import('@playwright/test').Page) {
  await page.goto('/command')
  const replay = page.getByRole('region', { name: /federated run replay/i })
  await expect(replay).toBeVisible({ timeout: 30_000 })
  const federated = page.getByRole('region', { name: /federated aggregation/i })
  return { replay, federated }
}

test.describe('the federated replay', () => {
  test('replays the recorded run rather than claiming to be live', async ({ page }) => {
    const { replay } = await openReplay(page)
    const text = (await replay.textContent()) ?? ''
    expect(text).toMatch(/recorded run replayed, not a live federation/i)
  })

  test('starts at the first round and names every client', async ({ page }) => {
    const { replay } = await openReplay(page)
    await expect(replay.getByText('1/15')).toBeVisible()
    for (const name of ['hospital-A', 'hospital-B', 'hospital-C']) {
      await expect(replay.getByText(name, { exact: true })).toBeVisible()
    }
  })

  //: Scoped to the client rows, not the whole section: the explanatory note
  //: below contains the phrase "accepted or refused", so a region-wide text
  //: match counts prose as though it were a status.
  const status = (
    replay: import('@playwright/test').Locator,
    client: string,
  ) => replay.locator('li').filter({ hasText: client })

  test('accepts every client in the honest condition', async ({ page }) => {
    const { replay } = await openReplay(page)
    for (const name of ['hospital-A', 'hospital-B', 'hospital-C']) {
      await expect(status(replay, name).getByText('accepted')).toBeVisible()
      await expect(status(replay, name).getByText('refused')).toHaveCount(0)
    }
  })

  test('refuses exactly the client the record names, under attack', async ({ page }) => {
    //: The assertion that matters. Drawing the wrong hospital as refused would
    //: still look like a working animation.
    const { replay, federated } = await openReplay(page)
    await federated.getByRole('button', { name: /client attacked/i }).click()

    await expect(status(replay, 'hospital-B').getByText('refused')).toBeVisible()
    for (const name of ['hospital-A', 'hospital-C']) {
      await expect(status(replay, name).getByText('accepted')).toBeVisible()
      await expect(status(replay, name).getByText('refused')).toHaveCount(0)
    }
  })

  test('shows the record\u2019s own reason for the refusal', async ({ page }) => {
    const { replay, federated } = await openReplay(page)
    await federated.getByRole('button', { name: /client attacked/i }).click()
    const text = (await replay.textContent()) ?? ''
    expect(text).toMatch(/hospital-B: refusing to derive a key from an aborted session/i)
    expect(text).toMatch(/QBER/)
  })

  test('the payload falls by exactly one client\u2019s share when one is refused', async ({
    page,
  }) => {
    //: 504 bytes across three clients, 336 across two. This is the record's
    //: own evidence that the gate withheld an update rather than flagging it.
    const { replay, federated } = await openReplay(page)
    await expect(replay.getByText(/504 bytes through round 1/)).toBeVisible()
    await federated.getByRole('button', { name: /client attacked/i }).click()
    await expect(replay.getByText(/336 bytes through round 1/)).toBeVisible()
  })

  test('stepping the slider moves through the rounds and accumulates bytes', async ({
    page,
  }) => {
    const { replay } = await openReplay(page)
    await replay.getByRole('slider', { name: /^round$/i }).fill('4')
    await expect(replay.getByText('5/15')).toBeVisible()
    //: 504 x 5 rounds.
    await expect(replay.getByText(/2,520 bytes through round 5/)).toBeVisible()
  })

  test('the global metric changes as the run progresses', async ({ page }) => {
    const { replay } = await openReplay(page)
    const slider = replay.getByRole('slider', { name: /^round$/i })
    const first = (await replay.textContent()) ?? ''
    await slider.fill('14')
    const last = (await replay.textContent()) ?? ''
    expect(first).not.toBe(last)
    expect(last).toMatch(/0\.85/)
  })

  test('replay can be started and paused', async ({ page }) => {
    const { replay } = await openReplay(page)
    const play = replay.getByRole('button', { name: /replay/i })
    await expect(play).toHaveAttribute('aria-pressed', 'false')
    await play.click()
    const pause = replay.getByRole('button', { name: /pause/i })
    await expect(pause).toHaveAttribute('aria-pressed', 'true')
    await pause.click()
    await expect(replay.getByRole('button', { name: /replay/i })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
  })

  test('reset returns to the first round', async ({ page }) => {
    const { replay } = await openReplay(page)
    await replay.getByRole('slider', { name: /^round$/i }).fill('9')
    await expect(replay.getByText('10/15')).toBeVisible()
    await replay.getByRole('button', { name: /reset/i }).click()
    await expect(replay.getByText('1/15')).toBeVisible()
  })

  test('switching condition restarts the run rather than resuming mid-way', async ({
    page,
  }) => {
    //: The two arms are different recordings. Resuming the attacked run at
    //: round 10 because the honest one happened to be there compares nothing
    //: with nothing.
    const { replay, federated } = await openReplay(page)
    await replay.getByRole('slider', { name: /^round$/i }).fill('9')
    await expect(replay.getByText('10/15')).toBeVisible()
    await federated.getByRole('button', { name: /client attacked/i }).click()
    await expect(replay.getByText('1/15')).toBeVisible()
  })
})

test.describe('with reduced motion requested', () => {
  test.use({ reducedMotion: 'reduce' })

  test('draws no travelling markers but keeps every figure', async ({ page }) => {
    const { replay } = await openReplay(page)
    //: The marker carries nothing the row does not say in words, so it is
    //: removed rather than frozen at the start of the wire.
    await expect(replay.locator('.qdt-packet')).toHaveCount(3)
    for (const marker of await replay.locator('.qdt-packet').all()) {
      await expect(marker).toBeHidden()
    }
    await expect(replay.getByText(/504 bytes through round 1/)).toBeVisible()
    await expect(replay.getByText('1/15')).toBeVisible()
  })

  test('says what it changed, and still steps through rounds', async ({ page }) => {
    const { replay } = await openReplay(page)
    expect((await replay.textContent()) ?? '').toMatch(/motion is reduced/i)
    await replay.getByRole('slider', { name: /^round$/i }).fill('4')
    await expect(replay.getByText('5/15')).toBeVisible()
  })
})

test.describe('the abort sweep', () => {
  /**
   * The one piece of QKD motion, and deliberately the only one.
   *
   * No photons are animated crossing a channel. There is no channel: the BB84
   * here is a statistical simulation, and a drawing of light in flight would
   * suggest hardware that does not exist. The sweep marks a decision the
   * simulation actually made -- the gate refusing to derive a key.
   */
  async function runSession(
    page: import('@playwright/test').Page,
    attack: string,
  ) {
    await page.goto('/command')
    const security = page.getByRole('region', { name: /^security/i })
    await expect(security).toBeVisible({ timeout: 30_000 })
    await security.getByLabel(/eavesdropper/i).selectOption(attack)
    await security.getByRole('button', { name: /run session/i }).click()
    return security
  }

  test('marks an aborted session', async ({ page }) => {
    const security = await runSession(page, 'intercept_resend')
    await expect(security.getByText(/abort reason/i)).toBeVisible({ timeout: 30_000 })
    await expect(security.locator('.qdt-abort-sweep')).toHaveCount(1)
  })

  test('stays away when the session produces a key', async ({ page }) => {
    //: A sweep on a successful run would read as a failure that did not
    //: happen, which is worse than no animation at all.
    const security = await runSession(page, 'None')
    //: Two nodes say this -- the live region and the visible paragraph -- so
    //: the visible one is named rather than matched loosely.
    await expect(
      security.getByText(/session accepted: the estimated secure key rate/i),
    ).toBeVisible({ timeout: 30_000 })
    await expect(security.getByText(/abort reason/i)).toHaveCount(0)
    await expect(security.locator('.qdt-abort-sweep')).toHaveCount(0)
  })

  test('no photons are animated crossing a channel', async ({ page }) => {
    //: Guards a temptation rather than a bug. There is no quantum channel
    //: here; drawing light in flight would imply hardware that does not exist.
    //: The replay's update markers live in the same panel and are a different
    //: thing -- they stand for weight updates between hospitals, which really
    //: were sent or withheld -- so the assertion is that every marker in the
    //: panel belongs to the replay and none to the channel.
    const security = await runSession(page, 'intercept_resend')
    await expect(security.getByText(/abort reason/i)).toBeVisible({ timeout: 30_000 })

    const all = await security.locator('.qdt-packet').count()
    const inReplay = await security
      .getByRole('region', { name: /federated run replay/i })
      .locator('.qdt-packet')
      .count()
    expect(all).toBe(inReplay)

    expect((await security.textContent()) ?? '').toMatch(
      /no real cryptographic security|simulated/i,
    )
  })
})
