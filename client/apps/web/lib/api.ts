/**
 * Server-side helpers for the Next.js API Routes (`app/api/.../route.ts`)
 * that forward requests to the FastAPI backend.
 *
 * Browser code calls the `/api/*` routes with plain `fetch`: the AuthKit
 * session cookie goes along, and `fetchFromApi` turns it into the access
 * token the backend checks.
 */

import { withAuth } from '@workos-inc/authkit-nextjs'

const FALLBACK_BASE_URL = 'http://localhost:8001'

/**
 * Base URL of the FastAPI backend.
 *
 * Server-side only — uses `API_BASE_URL` (no NEXT_PUBLIC_ prefix), so the
 * value will be `undefined` (and fall back to localhost) if accidentally
 * imported from client code.
 */
export const apiBaseUrl: string = process.env.API_BASE_URL ?? FALLBACK_BASE_URL

const DEFAULT_TIMEOUT_MS = 30_000

export interface FetchFromApiOptions {
  /** HTTP method. Defaults to 'GET'. */
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  /** Request body. Stringify objects yourself (or pass a JSON string). */
  body?: BodyInit | null
  /** Extra headers merged after Content-Type and before Authorization. */
  headers?: Record<string, string>
  /** Timeout in milliseconds before aborting the fetch. Defaults to 30s. */
  timeoutMs?: number
}

/**
 * Forward a request from a Next.js API Route to the FastAPI backend.
 *
 * Handles three concerns that every proxy handler needs:
 *   1. Timeout via AbortController (default 30 s) — prevents hung connections
 *   2. The signed-in user's AuthKit access token as `Authorization: Bearer`
 *      (nothing when no one is signed in, so the backend answers 401)
 *   3. Friendly error messages that include the upstream URL on failure
 *
 * The function does not interpret the response; non-2xx statuses are returned
 * as-is so the caller can apply route-specific handling (404, 409, etc.).
 *
 * @example
 *   const res = await fetchFromApi(`${apiBaseUrl}/articles`)
 *
 * @example POST with body
 *   const res = await fetchFromApi(`${apiBaseUrl}/articles/generate`, {
 *     method: 'POST',
 *     body: JSON.stringify(inputs),
 *   })
 */
export async function fetchFromApi(
  url: string,
  options: FetchFromApiOptions = {},
): Promise<Response> {
  const {
    method = 'GET',
    body = null,
    headers: extraHeaders = {},
    timeoutMs = DEFAULT_TIMEOUT_MS,
  } = options

  const { accessToken } = await withAuth()

  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(url, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...extraHeaders,
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
      body,
      signal: controller.signal,
    })
    clearTimeout(timeoutId)
    return response
  } catch (fetchError: unknown) {
    clearTimeout(timeoutId)
    const error = fetchError instanceof Error ? fetchError : new Error('Unknown fetch error')
    const isTimeout = error.name === 'AbortError'
    const seconds = Math.round(timeoutMs / 1000)
    const errorMsg = isTimeout
      ? `Connection timeout: API server at ${apiBaseUrl} did not respond within ${seconds} seconds`
      : `Failed to connect to API server at ${apiBaseUrl}: ${error.message}`
    throw new Error(errorMsg)
  }
}
