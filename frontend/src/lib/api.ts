/**
 * The HTTP boundary.
 *
 * Two jobs, both of which exist because the alternative is worse:
 *
 * 1. **Validate every response against a schema.** The provenance rule is only
 *    as good as the data entering the UI. `QuantityValue` throws on an
 *    unlabelled number, but it throws deep inside a render; catching the shape
 *    here means a contract break is reported once, at the boundary, naming the
 *    field.
 *
 * 2. **Convert snake_case to camelCase.** The backend speaks snake_case and this
 *    codebase speaks camelCase. Converting in one typed place is an
 *    anti-corruption layer; converting ad hoc at each call site is how
 *    `ci_low` quietly becomes `undefined` and a confidence interval stops
 *    rendering with no error anywhere.
 */

import type { z } from 'zod'

/** Thrown for any non-2xx response, carrying what the API said went wrong. */
export class ApiError extends Error {
  // Fields are declared and assigned explicitly rather than as constructor
  // parameter properties: this project builds with `erasableSyntaxOnly`, which
  // bans the syntax that needs emitted code to work.
  readonly status: number
  readonly code: string | undefined

  constructor(status: number, message: string, code?: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

/** Thrown when a 2xx response does not match its schema. */
export class ContractError extends Error {
  readonly path: string

  constructor(path: string, message: string) {
    super(message)
    this.name = 'ContractError'
    this.path = path
  }
}

/**
 * The API's error envelope, as `ErrorEnvelope` in backend/app/schemas/common.py:
 * a human-readable `error` string, a list of structured `detail` entries, and a
 * correlation id that ties the response to a log line.
 */
interface ErrorBody {
  error?: string
  detail?: Array<{ code?: string; message?: string; field?: string | null }> | string
  correlation_id?: string
}

async function readError(response: Response, path: string): Promise<ApiError> {
  // The status line is the fallback, not the answer. The API explains itself in
  // the body, and "415 Unsupported Media Type" tells a reader who picked the
  // wrong file nothing they can act on, where "the upload is not an image this
  // project can read" tells them exactly what to do.
  // When the body says nothing (a proxy 502, say), the endpoint is the only
  // useful clue, so it stays in the message. When the API does explain itself,
  // its sentence stands alone -- a path in front of it is noise to a reader.
  let message = `${path} — ${response.status} ${response.statusText}`
  let code: string | undefined

  try {
    const body = (await response.json()) as ErrorBody
    const first = Array.isArray(body.detail) ? body.detail[0] : undefined

    if (typeof body.error === 'string' && body.error) {
      message = body.error
      code = first?.code
      // A detail naming a field says which input was wrong; the summary does not.
      if (first?.field) message = `${first.field}: ${message}`
    } else if (typeof body.detail === 'string') {
      message = body.detail
    } else if (first?.message) {
      message = first.field ? `${first.field}: ${first.message}` : first.message
      code = first.code
    }
  } catch {
    // A non-JSON error body is not itself an error worth reporting; the status
    // line already says what happened.
  }

  return new ApiError(response.status, message, code)
}

async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body && !(init.body instanceof FormData)
        ? { 'Content-Type': 'application/json' }
        : {}),
      ...init?.headers,
    },
  })

  if (!response.ok) throw await readError(response, path)

  const parsed = schema.safeParse(await response.json())
  if (!parsed.success) {
    const issue = parsed.error.issues[0]
    const where = issue?.path.join('.') || '(root)'
    throw new ContractError(
      path,
      `${path} returned a body this build does not understand: ${where} — ${
        issue?.message ?? 'unknown issue'
      }. The API and the frontend are out of step.`,
    )
  }
  return parsed.data
}

export function apiGet<T>(path: string, schema: z.ZodType<T>): Promise<T> {
  return request(path, schema)
}

export function apiPost<T>(
  path: string,
  schema: z.ZodType<T>,
  body: unknown,
): Promise<T> {
  return request(path, schema, { method: 'POST', body: JSON.stringify(body) })
}

/**
 * POST a single file as multipart form data.
 *
 * No `Content-Type` is set on purpose: the browser has to write the header
 * itself so it can append the multipart boundary. Setting it by hand produces a
 * body the server cannot parse, with an error that points at the server.
 */
export function apiPostFile<T>(
  path: string,
  schema: z.ZodType<T>,
  file: File,
  field = 'file',
): Promise<T> {
  const body = new FormData()
  body.append(field, file)
  return request(path, schema, { method: 'POST', body })
}

/** Build a query string, omitting null and undefined. */
export function query(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined) search.set(key, String(value))
  }
  const rendered = search.toString()
  return rendered ? `?${rendered}` : ''
}
