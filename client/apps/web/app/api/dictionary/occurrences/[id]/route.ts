import { NextRequest, NextResponse } from 'next/server'
import { apiBaseUrl, fetchFromApi } from '@/lib/api'

// Prevent static optimization
export const dynamic = 'force-dynamic'
export const fetchCache = 'force-no-store'

/**
 * Delete one occurrence of a saved word
 */
export async function DELETE(request: NextRequest, props: { params: Promise<{ id: string }> }) {
  const params = await props.params
  try {
    const occurrenceId = params.id

    // Forward request to FastAPI
    const response = await fetchFromApi(`${apiBaseUrl}/dictionary/occurrences/${occurrenceId}`, {
      method: 'DELETE',
      authorization: request.headers.get('Authorization'),
    })

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ error: 'Unknown error' }))
      return NextResponse.json(errorData, { status: response.status })
    }

    const data = await response.json()
    return NextResponse.json(data)
  } catch (error: unknown) {
    console.error('[Occurrence API] Error:', error)
    const message = error instanceof Error ? error.message : String(error)
    return NextResponse.json({ error: 'Internal server error', message }, { status: 500 })
  }
}
