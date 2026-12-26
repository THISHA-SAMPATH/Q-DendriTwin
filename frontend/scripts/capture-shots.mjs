/*
 * Screenshots for the site itself. Only `twin.png` is consumed -- the overview
 * page renders it (src/app/Landing.tsx). The other captures below are a
 * developer convenience for looking at a panel at 2x without running the app;
 * they are deliberately NOT committed, because an image in `public/` ships to
 * every visitor whether or not a page references it. Two of them did exactly
 * that for a while, at 415 KB.
 *
 * Needs the API running with real adapters and BUSI present; override the scan
 * with QDT_SHOT_SCAN.
 */
import { chromium } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

// Resolved from this file, not written out: the absolute path that used to be
// here only existed on one laptop.
const OUT = resolve(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'shots')
const SCAN =
  process.env.QDT_SHOT_SCAN ?? 'D:/qdt/datasets/busi_raw/malignant/malignant (1).png'
mkdirSync(OUT, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({
  viewport: { width: 1500, height: 980 },
  deviceScaleFactor: 2,
})

await page.goto('http://localhost:5173/command')
await page.locator('input[type="file"]').waitFor({ state: 'attached' })
await page.locator('input[type="file"]').setInputFiles(SCAN)

// ---- the twin, with the new labels on -------------------------------------
const controls = page.getByRole('group', { name: /viewport controls/i })
await controls.waitFor({ state: 'visible', timeout: 60_000 })
await controls.getByRole('button', { name: /^labels$/i }).click()
await page.getByRole('button', { name: /^Region \d+ · [\d,]+ px²$/ }).first()
  .waitFor({ state: 'visible', timeout: 30_000 })
await page.waitForTimeout(2500)
const twin = page.getByRole('region', { name: /bio-digital twin/i })
await twin.screenshot({ path: `${OUT}/twin.png` })
console.log('twin.png')

// ---- diagnostics ----------------------------------------------------------
const diag = page.getByRole('region', { name: /diagnostic/i }).first()
if (await diag.count()) {
  await diag.screenshot({ path: `${OUT}/diagnostics.png` })
  console.log('diagnostics.png')
}

// ---- the molecular comparison --------------------------------------------
const pharm = page.getByRole('region', { name: /pharmacology|screening/i })
const first = pharm.getByRole('button', { name: /^BACE_\d+$/ }).first()
await first.waitFor({ state: 'visible', timeout: 60_000 })
const cid = (await first.textContent())?.trim() ?? ''
await first.click()
const structure = page.getByRole('region', { name: new RegExp(`Structure of ${cid}`, 'i') })
await structure.getByText(/computed descriptors/i).waitFor({ timeout: 60_000 })
await structure.getByRole('button', { name: /compare/i }).click()
const other = pharm.getByRole('button', { name: /^BACE_\d+$/ }).filter({ hasNotText: cid }).nth(1)
await other.click()
const comparison = page.getByRole('region', { name: /comparison of/i })
await comparison.getByText(/computed descriptors/i).waitFor({ timeout: 60_000 })
await page.waitForTimeout(3000)
await comparison.screenshot({ path: `${OUT}/molecules.png` })
console.log('molecules.png')

await browser.close()
