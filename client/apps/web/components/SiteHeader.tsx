'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useAuth } from '@workos-inc/authkit-nextjs/components'

const NAV = [
  { label: 'Articles', href: '/articles' },
  { label: 'Vocabulary', href: '/vocabulary' },
  { label: 'Usage', href: '/usage' },
]

/**
 * Masthead shared by every page.
 *
 * `title` fills the left slot; the home page leaves it out because its hero
 * already carries the name. The signed-in user is shown by name, or by email
 * when WorkOS has no name for them.
 */
export default function SiteHeader({ title }: Readonly<{ title?: string }>) {
  const pathname = usePathname()
  const { user, signOut } = useAuth()
  const userName = [user?.firstName, user?.lastName].filter(Boolean).join(' ')

  return (
    <header className="border-b-[3px] border-double border-border-card">
      <div
        className={`mx-auto flex max-w-5xl flex-wrap items-baseline gap-y-2 px-6 py-5 ${
          title ? 'justify-between' : 'justify-end'
        }`}
      >
        {title && (
          <Link
            href="/"
            className="font-serif text-[17px] italic text-text-dim transition-colors hover:text-accent"
          >
            {title}
          </Link>
        )}

        <nav className="flex flex-wrap items-baseline justify-end gap-x-5 gap-y-1 text-[13px]">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`whitespace-nowrap transition-colors hover:text-accent ${
                pathname === item.href ? 'text-accent' : 'text-text-dim'
              }`}
            >
              {item.label}
            </Link>
          ))}
          {user ? (
            <span className="flex items-baseline gap-3 whitespace-nowrap">
              <span className="text-foreground">{userName || user.email}</span>
              <button
                type="button"
                onClick={() => signOut()}
                className="text-text-dim transition-colors hover:text-accent"
              >
                Sign out
              </button>
            </span>
          ) : (
            <a href="/login" className="whitespace-nowrap text-accent">
              Sign in
            </a>
          )}
        </nav>
      </div>
    </header>
  )
}
