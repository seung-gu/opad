import { NextRequest, NextResponse } from 'next/server'
import { apiBaseUrl, fetchFromApi } from '@/lib/api'

// Prevent static optimization - only run at request time
export const dynamic = 'force-dynamic'
export const fetchCache = 'force-no-store'

/**
 * Get token usage records for a specific article from FastAPI.
 *
 * Flow:
 * 1. Call FastAPI GET /usage/articles/{article_id}
 * 2. Return token usage records
 */
export async function GET(_request: NextRequest, props: { params: Promise<{ id: string }> }) {
  const params = await props.params
  try {
    const { id: articleId } = params

    const url = `${apiBaseUrl}/usage/articles/${articleId}`

    // Call FastAPI to get article usage
    const response = await fetchFromApi(url)

    if (!response.ok) {
      if (response.status === 401) {
        return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
      }
      if (response.status === 403) {
        return NextResponse.json(
          { error: "You don't have permission to access this article's usage" },
          { status: 403 },
        )
      }
      if (response.status === 404) {
        return NextResponse.json({ error: 'Article not found' }, { status: 404 })
      }
      const errorData = await response.json().catch(() => ({}))
      return NextResponse.json(
        { error: errorData.detail || 'Failed to fetch article usage' },
        { status: response.status },
      )
    }

    const usageData = await response.json()
    return NextResponse.json(usageData)
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : 'Failed to fetch article usage'
    console.error('Error fetching article usage:', message)
    return NextResponse.json({ error: message }, { status: 500 })
  }
}
