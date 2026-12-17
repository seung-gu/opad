/**
 * WorkOS AuthKit settings read on the server at run time.
 */

// Read through a variable key: Next inlines `process.env.NEXT_PUBLIC_*` at build time,
// and the image is built without the WorkOS variables
const REDIRECT_URI_KEY = 'NEXT_PUBLIC_WORKOS_REDIRECT_URI'

/**
 * The AuthKit callback URL (`https://<web>/callback`), as registered in WorkOS.
 *
 * @returns The redirect URI from the environment
 */
export function workosRedirectUri(): string | undefined {
  return process.env[REDIRECT_URI_KEY]
}
