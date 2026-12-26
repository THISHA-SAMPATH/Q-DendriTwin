import { fileURLToPath, URL } from 'node:url'

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    // The FastAPI backend arrives in Milestone 2. Until then nothing is proxied,
    // which is deliberate: no panel should appear connected to a model that
    // does not exist.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    // Intel HD Graphics 4600 / 3.69 GB RAM: keep the main chunk small so the
    // 3D and charting libraries load only on the routes that need them.
    target: 'es2022',
    // Off, after measuring: the maps were 11 MB of a 13 MB `dist`, roughly
    // five sixths of everything deployed, and nothing consumed them. There is
    // no error-reporting service wired up to symbolicate a stack trace, and
    // the source they would reveal is already public under Apache-2.0 in this
    // repository -- so they bought no transparency the repository does not
    // already give, at the cost of most of the bundle.
    //
    // Set this to true while debugging a production-only fault; it is one
    // line and a rebuild.
    sourcemap: false,
    // No manualChunks. A manual chunk is emitted as a `modulepreload` link in
    // index.html, so grouping a library there makes it download on first paint
    // even when the only module importing it is lazily loaded. That cost this
    // project a 544 kB echarts preload once, and a 253 kB (gzipped) three.js
    // preload a second time -- the `three` group outlived the echarts one and
    // did the same thing to the twin viewer. Letting the dynamic imports in
    // TwinPanel and SecurityPanel create the splits keeps both off the initial
    // load entirely; `npm run build` prints the chunk list, and `dist/index.html`
    // should carry no modulepreload beyond the runtime.
  },
  test: {
    environment: 'jsdom',
    globals: true,
    css: true,
    //: `e2e/` belongs to Playwright, which shares the `.spec.ts` suffix. Left
    //: in, Vitest collects those files and fails on an import it cannot
    //: resolve -- a failure about tooling, not about the application.
    exclude: ['node_modules/**', 'dist/**', 'e2e/**'],
  },
})
