import { NextRequest, NextResponse } from 'next/server'
import { apiBaseUrl, fetchFromApi } from '@/lib/api'

// Prevent static optimization - only run at request time
export const dynamic = 'force-dynamic'
export const fetchCache = 'force-no-store'

/**
 * Get token usage summary from FastAPI.
 *
 * Query parameters:
 * - days: Number of days to look back (default: 30, range: 1-365)
 *
 * Flow:
 * 1. Call FastAPI GET /usage/me with query params
 * 2. Return usage summary response
 */
export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams

    // Extract query parameters
    const days = searchParams.get('days') || '30'

    // Build query string
    const queryParams = new URLSearchParams()
    queryParams.set('days', days)

    const url = `${apiBaseUrl}/usage/me?${queryParams.toString()}`

    // Call FastAPI to get usage summary
    const response = await fetchFromApi(url)

    if (!response.ok) {
      if (response.status === 401) {
        return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
      }
      const errorData = await response.json().catch(() => ({}))
      return NextResponse.json(
        { error: errorData.detail || `Failed to fetch usage data` },
        { status: response.status },
      )
    }

    const usageData = await response.json()
    return NextResponse.json(usageData)
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : 'Failed to fetch usage data'
    console.error('Error fetching usage:', message)
    return NextResponse.json({ error: message }, { status: 500 })
  }
}
