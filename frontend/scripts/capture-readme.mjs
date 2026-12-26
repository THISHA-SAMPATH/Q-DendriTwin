/*
 * The README's landing figures.
 *
 * These were captured by hand before ADR-0079 and went stale the moment the
 * overview page was rebuilt: the README's lead image showed a hero that no
 * longer existed, with alt text describing a dendrite diagram the redesign had
 * moved to another section. A figure nobody can regenerate is a figure that
 * silently rots, so this is the generator that was missing.
 *
 * Reduced motion is deliberate. The two 3D stages rotate, so an unpaused
 * capture would be a different frame every run; `reducedMotion: 'reduce'`
 * makes them start still at the camera the scene sets, which is the intended
 * composition and the one a reduced-motion reader sees.
 *
 * Run with the dev server up:  node scripts/capture-readme.mjs
 */
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const OUT = 'C:/Users/Admin/Downloads/Q-DendriTwin/docs/images'
mkdirSync(OUT, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({
  //: 1280x800 at deviceScaleFactor 2 reproduces the 2560x1600 the existing
  //: figures were captured at, so a recapture drops in without the README's
  //: images changing size.
  viewport: { width: 1280, height: 800 },
  deviceScaleFactor: 2,
  reducedMotion: 'reduce',
})

await page.goto('http://localhost:5173/')

// ---- the hero, with the lesion drawn --------------------------------------
await page.locator('.stage-lesion canvas').waitFor({ state: 'visible', timeout: 60_000 })
//: The scene draws on demand; the counters and the picture only mean
//: something once a frame has actually been rendered.
await page.waitForTimeout(3000)
await page.screenshot({ path: `${OUT}/landing-hero.png` })
console.log('landing-hero.png')

// ---- the register ---------------------------------------------------------
const register = page.getByText(/of 45 registered claims/i)
await register.scrollIntoViewIfNeeded()
await page.waitForTimeout(1200)
await page.screenshot({ path: `${OUT}/landing-register.png` })
console.log('landing-register.png')

await browser.close()
