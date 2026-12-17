import { redirect } from 'next/navigation'
import { getSignInUrl } from '@workos-inc/authkit-nextjs'
import { workosRedirectUri } from '@/lib/workos'

/**
 * Sends the browser to the AuthKit sign-in page (email code or Google).
 * New users sign up on the same page.
 *
 * Link here with a plain `<a href="/login">` or `location.assign`, not the
 * Next router: the answer is a redirect to another site.
 *
 * @returns A redirect to AuthKit
 */
export async function GET() {
  redirect(await getSignInUrl({ redirectUri: workosRedirectUri() }))
}
