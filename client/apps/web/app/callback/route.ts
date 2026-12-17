import type { NextRequest } from 'next/server'
import { handleAuth } from '@workos-inc/authkit-nextjs'
import { workosRedirectUri } from '@/lib/workos'

/**
 * AuthKit sends the browser here after sign-in: saves the session cookie and
 * goes to the home page.
 *
 * `baseURL` is the public origin of the redirect URI, so the redirect does not
 * point at the container's own address.
 *
 * @param request - The callback request from AuthKit
 * @returns A redirect that sets the session cookie
 */
export function GET(request: NextRequest) {
  const redirectUri = workosRedirectUri()
  return handleAuth({
    returnPathname: '/',
    baseURL: redirectUri ? new URL(redirectUri).origin : undefined,
  })(request)
}
