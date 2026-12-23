/**
 * The HTTP boundary's error reporting.
 *
 * These exist because the envelope was being misread: `error` is a string and
 * `detail` is a list of `{code, message, field}`, but the parser expected an
 * object and FastAPI's `{loc, msg}`. Every failure in the app degraded to a
 * bare status line, so a user who picked the wrong file was told
 * "415 Unsupported Media Type" instead of what was wrong.
 */

import { afterEach, describe, expect, it, vi } from 'vitest'
import { z } from 'zod'

import { ApiError, apiGet } from './api'

const schema = z.object({ ok: z.boolean() })

function respondWith(status: number, body: unknown, json = true) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: false,
      status,
      statusText: 'Unsupported Media Type',
      json: json ? async () => body : async () => { throw new Error('not json') },
    }),
  )
}

afterEach(() => vi.unstubAllGlobals())

describe('readError', () => {
  it("uses the API's own sentence, not the status line", async () => {
    respondWith(415, {
      error: 'the upload is not an image this project can read.',
      detail: [{ code: 'unsupported_media', message: 'the upload is not an image this project can read.', field: null }],
      correlation_id: '42c2f3702e52',
    })

    const error = await apiGet('/api/diagnostics/analyse', schema).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toBe('the upload is not an image this project can read.')
    expect((error as ApiError).message).not.toContain('415')
    expect((error as ApiError).code).toBe('unsupported_media')
    expect((error as ApiError).status).toBe(415)
  })

  it('names the field when the detail identifies one', async () => {
    respondWith(422, {
      error: 'value is not a valid integer',
      detail: [{ code: 'invalid_field', message: 'value is not a valid integer', field: 'top_k' }],
      correlation_id: 'abc',
    })
    const error = (await apiGet('/api/x', schema).catch((e: unknown) => e)) as ApiError
    expect(error.message).toBe('top_k: value is not a valid integer')
  })

  it('falls back to the endpoint and status when the body explains nothing', async () => {
    // A proxy 502 has no envelope; then the path is the only useful clue.
    respondWith(502, null, false)
    const error = (await apiGet('/api/diagnostics/analyse', schema).catch((e: unknown) => e)) as ApiError
    expect(error.message).toContain('/api/diagnostics/analyse')
    expect(error.message).toContain('502')
  })

  it('reads a plain string detail', async () => {
    respondWith(404, { detail: 'no such run' })
    const error = (await apiGet('/api/x', schema).catch((e: unknown) => e)) as ApiError
    expect(error.message).toBe('no such run')
  })
})
