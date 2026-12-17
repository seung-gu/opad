import type { Metadata } from 'next'
import type { ReactNode } from 'react'
import { withAuth } from '@workos-inc/authkit-nextjs'
import { AuthKitProvider } from '@workos-inc/authkit-nextjs/components'
import './fonts.css'
import './globals.css'

export const metadata: Metadata = {
  title: 'One story a day',
  description: 'Educational reading materials for language learners',
}

/**
 * Root layout. Reads the AuthKit session on the server and hands it to the
 * provider, so pages know the signed-in user on the first render.
 */
export default async function RootLayout({ children }: { children: ReactNode }) {
  const { accessToken: _accessToken, ...initialAuth } = await withAuth()

  return (
    <html lang="en">
      <body className="bg-background text-foreground font-sans">
        <AuthKitProvider initialAuth={initialAuth}>{children}</AuthKitProvider>
      </body>
    </html>
  )
}
