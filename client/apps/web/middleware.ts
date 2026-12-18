import type { NextFetchEvent, NextRequest } from 'next/server'
import { authkitProxy } from '@workos-inc/authkit-nextjs'
import { workosRedirectUri } from '@/lib/workos'

/**
 * Reads and refreshes the AuthKit session cookie on every page and `/api/*` call,
 * so `withAuth()` works in server code. Pages stay public: each page decides
 * whether it needs a signed-in user.
 *
 * @param request - The incoming request
 * @param event - The Next.js fetch event
 * @returns The AuthKit middleware response
 */
export default function middleware(request: NextRequest, event: NextFetchEvent) {
  return authkitProxy({ redirectUri: workosRedirectUri() })(request, event)
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|woff2?)$).*)',
  ],
}
