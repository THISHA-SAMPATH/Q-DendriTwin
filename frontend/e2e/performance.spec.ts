import { existsSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

/**
 * Performance, measured rather than assumed.
 *
 * The target machine is an 8GB laptop on Intel integrated graphics with no
 * CUDA, so the numbers here are budgets, not trivia. Each test states the
 * figure it measured when it was written, so a regression reads as a changed
 * number rather than a vague slowdown.
 */

const BUSI = 'D:/qdt/datasets/busi_raw'
const SCANS = [
  `${BUSI}/malignant/malignant (1).png`,
  `${BUSI}/benign/benign (1).png`,
  `${BUSI}/malignant/malignant (2).png`,
  `${BUSI}/benign/benign (2).png`,
]

/** Reads `renderer.info` through the dev-only registry in lib/glProbe. */
const gpu = (page: Page, name: string) =>
  page.evaluate((viewport) => {
    const registry = (window as unknown as Record<string, unknown>).__qdtGL as
      | Map<string, { info: Record<string, any> }>
      | undefined
    const renderer = registry?.get(viewport)
    if (!renderer) return null
    const { memory, programs, render } = renderer.info
    return {
      geometries: memory.geometries as number,
      textures: memory.textures as number,
      programs: (programs?.length ?? 0) as number,
      calls: render.calls as number,
      triangles: render.triangles as number,
    }
  }, name)

async function analyse(page: Page, scan: string) {
  await page.locator('input[type="file"]').setInputFiles(scan)
  await expect(page.getByRole('group', { name: /viewport controls/i })).toBeVisible({
    timeout: 40_000,
  })
  //: The scene draws on demand, so the counters only mean something once a
  //: frame has actually been rendered.
  await page.waitForTimeout(2200)
}

test.describe('the twin viewport', () => {
  test.skip(!existsSync(SCANS[0]!), `BUSI not present at ${BUSI}`)

  test('releases its GPU resources when the scan changes', async ({ page }) => {
    /*
     * The leak this guards against is invisible by eye: the picture stays
     * correct and the buffers accumulate until the browser drops the context.
     * React Three Fiber disposes what it created declaratively; this scene
     * builds its geometry by hand, so the disposal is ours to get right.
     *
     * Measured over four scans: 2 geometries, 1 texture, 2 programs, flat.
     */
    await page.goto('/command')
    const readings = []
    for (const scan of SCANS) {
      await analyse(page, scan)
      readings.push(await gpu(page, 'twin'))
    }

    const first = readings[0]
    expect(first, 'the probe found no renderer').not.toBeNull()
    for (const [index, reading] of readings.entries()) {
      expect(reading, `scan ${index}`).not.toBeNull()
      expect(reading!.geometries, `geometries after scan ${index}`).toBe(
        first!.geometries,
      )
      expect(reading!.textures, `textures after scan ${index}`).toBe(first!.textures)
      expect(reading!.programs, `programs after scan ${index}`).toBe(first!.programs)
    }
  })

  test('draws the scene in a handful of calls', async ({ page }) => {
    //: Measured at 2 draw calls: the lesion and the frame outline. Instanced
    //: or merged geometry is what keeps this flat as lesions get complex, and
    //: a jump here means something started drawing per-region.
    await page.goto('/command')
    await analyse(page, SCANS[0]!)
    const info = await gpu(page, 'twin')
    expect(info!.calls).toBeLessThanOrEqual(8)
  })

  test('stays inside its stated triangle budget', async ({ page }) => {
    //: The panel subtitle promises "<= 8,000 triangles" to the reader. That
    //: is a claim on screen, so it gets a test. Measured: 156-1,164 across
    //: the four scans, well inside it.
    await page.goto('/command')
    for (const scan of SCANS) {
      await analyse(page, scan)
      const info = await gpu(page, 'twin')
      expect(info!.triangles, `triangles for ${scan.split('/').pop()}`).toBeLessThanOrEqual(
        8_000,
      )
      expect(info!.triangles, 'an empty scene would mean nothing was drawn').toBeGreaterThan(0)
    }
  })

  test('the molecular viewport stays inside the same triangle budget', async ({
    page,
  }) => {
    /*
     * The twin has had a budget and a test since Module 4; the molecular
     * viewport had neither, and a comment in MoleculeViewer.tsx asserted it
     * stayed inside the same 8,000 that the twin works to. It did not:
     * BACE_45's 40 heavy atoms and 44 bonds drew 15,488 triangles at 16x12
     * spheres with capped cylinders. At 12x8 and open-ended it draws 7,248,
     * measured through the same registry the twin's test reads. ADR-0070.
     */
    await page.goto('/command')
    const pharmacology = page.getByRole('region', { name: /pharmacology|screening/i })
    const first = pharmacology.getByRole('button', { name: /^BACE_\d+$/ }).first()
    await expect(first).toBeVisible({ timeout: 30_000 })
    const cid = (await first.textContent())?.trim() ?? ''
    await first.click()
    const structure = page.getByRole('region', {
      name: new RegExp(`Structure of ${cid}`, 'i'),
    })
    await expect(structure.getByText(/computed descriptors/i)).toBeVisible({
      timeout: 30_000,
    })
    //: The scene draws on demand, so the counters only mean something once a
    //: frame has actually been rendered.
    await expect(structure.locator('canvas')).toHaveCount(1)
    await page.waitForTimeout(500)

    const info = await gpu(page, 'molecule')
    expect(info, 'no molecular renderer was registered').not.toBeNull()
    expect(info!.triangles, `triangles for ${cid}`).toBeLessThanOrEqual(8_000)
    expect(info!.triangles, 'an empty scene would mean nothing was drawn').toBeGreaterThan(0)
    //: Instanced per element and per bond, so the call count must not grow
    //: with the number of atoms.
    expect(info!.calls, 'draw calls').toBeLessThanOrEqual(8)
  })

  test('holds its frame budget while being orbited', async ({ page }) => {
    /*
     * `frameloop="demand"` means nothing renders at rest, so the cost has to
     * be measured during a drag -- the one time this scene is continuously
     * redrawn. Measured: 16.7ms median, 16.8ms at p95, one frame over 33ms
     * out of 162.
     *
     * Read that figure for what it is. Playwright's Chromium runs WebGL on
     * SwiftShader -- `ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device
     * (Subzero)), SwiftShader driver)` -- so this is a software rasteriser,
     * not the Intel HD 4600 the project targets, and it cannot settle a claim
     * about that GPU. E17 measures the same drag on the real adapter. The
     * assertion is loose enough for a loaded CI machine and tight enough to
     * catch a scene that has stopped being cheap.
     */
    await page.goto('/command')
    await analyse(page, SCANS[0]!)

    const box = await page.locator('canvas').nth(1).boundingBox()
    expect(box, 'no twin canvas to orbit').not.toBeNull()

    await page.evaluate(() => {
      const host = window as unknown as Record<string, any>
      host.__frames = []
      host.__sampling = true
      let last = performance.now()
      const tick = (now: number) => {
        host.__frames.push(now - last)
        last = now
        if (host.__sampling) requestAnimationFrame(tick)
      }
      requestAnimationFrame(tick)
    })

    const cx = box!.x + box!.width / 2
    const cy = box!.y + box!.height / 2
    await page.mouse.move(cx, cy)
    await page.mouse.down()
    for (let step = 0; step < 40; step += 1) {
      await page.mouse.move(cx + Math.sin(step / 4) * 70, cy + Math.cos(step / 4) * 40)
      await page.waitForTimeout(16)
    }
    await page.mouse.up()

    const stats = await page.evaluate(() => {
      const host = window as unknown as Record<string, any>
      host.__sampling = false
      //: The first few frames include the drag starting up.
      const frames: number[] = host.__frames.slice(5).sort((a: number, b: number) => a - b)
      return {
        count: frames.length,
        median: frames[Math.floor(frames.length / 2)]!,
        slow: frames.filter((ms) => ms > 50).length,
      }
    })

    expect(stats.count, 'no frames were sampled').toBeGreaterThan(30)
    expect(stats.median, 'median frame time').toBeLessThan(34)
    expect(stats.slow / stats.count, 'share of frames over 50ms').toBeLessThan(0.15)
  })
})

test.describe('the overview page stages', () => {
  /*
   * Triangle counts, draw calls and whether a renderer draws at all are
   * properties of the scene, not of the adapter, so they are measurable here
   * even though Playwright renders on SwiftShader. The frame times are not,
   * and are deliberately absent: E23 measures those on the real Intel HD 4600
   * (16.70ms median for both stages, nothing over 33.4ms).
   */

  test('each stage stays inside the triangle budget and draws in few calls', async ({
    page,
  }) => {
    //: Measured: lesion 864 triangles in 1 call, compound 7,248 in 4. The
    //: compound figure is the same one ADR-0070 brought the instrument's
    //: viewport down to, and it is the one that was over budget before.
    await page.goto('/')

    const lesion = page.locator('.stage-lesion')
    await expect(lesion.locator('canvas')).toBeVisible({ timeout: 30_000 })
    await page.waitForTimeout(800)
    const lesionInfo = await gpu(page, 'landing-lesion')
    expect(lesionInfo, 'no lesion renderer was registered').not.toBeNull()
    expect(lesionInfo!.triangles).toBeLessThanOrEqual(8_000)
    expect(lesionInfo!.triangles, 'an empty scene would mean nothing drew').toBeGreaterThan(0)
    expect(lesionInfo!.calls, 'lesion draw calls').toBeLessThanOrEqual(4)

    const molecule = page.locator('.stage-molecule')
    await molecule.scrollIntoViewIfNeeded()
    await expect(molecule.locator('canvas')).toBeVisible({ timeout: 30_000 })
    await page.waitForTimeout(800)
    const moleculeInfo = await gpu(page, 'landing-molecule')
    expect(moleculeInfo, 'no compound renderer was registered').not.toBeNull()
    expect(moleculeInfo!.triangles).toBeLessThanOrEqual(8_000)
    expect(moleculeInfo!.calls, 'compound draw calls').toBeLessThanOrEqual(8)
  })

  test('a stage scrolled out of view stops drawing', async ({ page }) => {
    /*
     * The page's whole performance argument rests on this: two stages are
     * affordable because only the one being looked at costs anything. If the
     * IntersectionObserver wiring breaks, nothing looks wrong -- both scenes
     * stay correct and the laptop quietly renders two rotating objects for
     * ever. Measured on the real adapter: 0 frames across 165 ticks (E23).
     */
    await page.goto('/')
    await expect(page.locator('.stage-lesion canvas')).toBeVisible({ timeout: 30_000 })
    await page.waitForTimeout(800)

    await page.locator('.stage-molecule').scrollIntoViewIfNeeded()
    await expect(page.locator('.stage-molecule canvas')).toBeVisible({ timeout: 30_000 })
    await page.waitForTimeout(1200)

    const drawn = await page.evaluate(async () => {
      const registry = (window as unknown as Record<string, unknown>).__qdtGL as
        | Map<string, { info: { render: { frame: number } } }>
        | undefined
      const read = () => registry?.get('landing-lesion')?.info.render.frame ?? null
      const before = read()
      await new Promise((resolve) => setTimeout(resolve, 1500))
      const after = read()
      return before === null || after === null ? null : after - before
    })

    expect(drawn, 'the lesion renderer was not registered').not.toBeNull()
    expect(drawn, 'the off-screen stage kept drawing').toBe(0)
  })
})

test.describe('with WebGL unavailable', () => {
  /**
   * The regression this exists for was severe and silent.
   *
   * `THREE.WebGLRenderer: Error creating WebGL context` escaped as a React
   * render error, and with nothing catching it the entire tree unmounted:
   * zero landmarks, an empty `<main>`. Not a broken viewport -- no diagnosis,
   * no security panel, no molecular results. On the target machine, where a
   * blocklisted driver or an exhausted context pool is ordinary, the whole
   * application was one GPU failure away from a blank page.
   */
  test.skip(!existsSync(SCANS[0]!), `BUSI not present at ${BUSI}`)

  async function withoutWebGL(browser: import('@playwright/test').Browser) {
    const context = await browser.newContext()
    const page = await context.newPage()
    await page.addInitScript(() => {
      HTMLCanvasElement.prototype.getContext = new Proxy(
        HTMLCanvasElement.prototype.getContext,
        {
          apply(target, self, args: unknown[]) {
            if (String(args[0]).includes('webgl')) return null
            return Reflect.apply(target as never, self, args as never)
          },
        },
      ) as typeof HTMLCanvasElement.prototype.getContext
    })
    return { context, page }
  }

  test('the application still renders', async ({ browser }) => {
    const { context, page } = await withoutWebGL(browser)
    const crashes: string[] = []
    page.on('pageerror', (error) => crashes.push(String(error)))

    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCANS[0]!)
    await expect(page.getByText(/classification/i).first()).toBeVisible({ timeout: 40_000 })
    await page.waitForTimeout(4000)

    expect(crashes.join(' | '), 'an uncaught error reached the page').toBe('')
    await expect(page.getByRole('main')).not.toBeEmpty()
    await context.close()
  })

  test('says why the viewport is missing, and keeps the figures', async ({ browser }) => {
    //: The picture is illustrative (ADR-0029) and every number it stands for
    //: is printed beside it, so losing it costs a reader nothing -- provided
    //: the text survives and the absence is explained rather than blank.
    const { context, page } = await withoutWebGL(browser)
    await page.goto('/command')
    await page.locator('input[type="file"]').setInputFiles(SCANS[0]!)
    await expect(page.getByText(/classification/i).first()).toBeVisible({ timeout: 40_000 })
    await page.waitForTimeout(4000)

    const main = (await page.getByRole('main').textContent()) ?? ''
    expect(main).toMatch(/could not create a WebGL context/i)
    expect(main, 'the geometry figures must survive').toMatch(/triangles/i)
    expect(main, 'the diagnosis must survive').toMatch(/model output/i)
    await context.close()
  })
})
