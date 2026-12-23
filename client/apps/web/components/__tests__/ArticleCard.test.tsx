import type { Article } from '@opad/libs'
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import ArticleCard from '../ArticleCard'

const generated: Article = {
  id: 'a1',
  language: 'German',
  level: 'B1',
  length: '400',
  topic: 'Fahrrad',
  start: 'find',
  status: 'completed',
  created_at: '2026-12-18T10:00:00Z',
  title: null,
  word_count: 412,
}

describe('ArticleCard', () => {
  it('shows an uploaded article by its title and marks it', () => {
    render(
      <ArticleCard
        article={{
          ...generated,
          title: 'Neue Wohnungen',
          topic: null,
          length: null,
          start: 'publish',
        }}
      />,
    )

    expect(screen.getByText('Neue Wohnungen')).toBeInTheDocument()
    expect(screen.getByText(/German · B1 · 412 words · .* · Uploaded/)).toBeInTheDocument()
  })

  it('shows a generated article by its topic, with the words counted and not the length asked for', () => {
    render(<ArticleCard article={generated} />)

    expect(screen.getByText('Fahrrad')).toBeInTheDocument()
    expect(screen.getByText(/412 words/)).toBeInTheDocument()
    expect(screen.queryByText(/400|Uploaded/)).not.toBeInTheDocument()
  })
})
