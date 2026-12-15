import React from 'react'
import { beforeEach, describe, it, expect, vi } from 'vitest'
import { fireEvent, render, waitFor } from '@testing-library/react'
import MarkdownViewer from '../MarkdownViewer'
import { SavedWord, WordLookup } from '@opad/libs'
import { fetchWithAuth } from '@/lib/api'

vi.mock('@/lib/api', () => ({
  fetchWithAuth: vi.fn(),
}))

const fetchMock = vi.mocked(fetchWithAuth)

// The words of the sentence get the span ids vocab-0 (Er), vocab-1 (fängt), vocab-2 (früh), vocab-3 (an)
const CONTENT = 'Er fängt früh an.'

const ORIGIN = { source: 'llm' as const, url: null, license: null, license_url: null }

// anfangen, saved at "fängt": its prefix "an" is highlighted with it
const SAVED: SavedWord = {
  id: 'w1',
  language: 'German',
  article_id: 'a1',
  span_id: 'vocab-1',
  form: 'fängt',
  sentence: CONTENT,
  lemma: 'anfangen',
  entry: {
    pos: 'verb',
    genders: [],
    phonetics: null,
    forms: [],
    senses: [{ definition: 'to begin', examples: [], subsenses: [] }],
  },
  sense: 'to begin',
  subsense: null,
  related_words: ['fängt', 'an'],
  level: 'A1',
  origin: ORIGIN,
  created_at: '2026-12-01T00:00:00Z',
}

const LOOKUP: WordLookup = {
  word: {
    language: 'German',
    lemma: 'früh',
    entries: [
      {
        pos: 'adjective',
        genders: [],
        phonetics: null,
        forms: [],
        senses: [{ definition: 'early', examples: [], subsenses: [] }],
      },
    ],
    origin: ORIGIN,
  },
  index: { entry: 0, sense: 0, subsense: null },
  related_words: null,
  level: 'A1',
}

function json(data: unknown): Response {
  return { ok: true, json: async () => data, text: async () => '' } as Response
}

function viewer(words: SavedWord[], onAddVocabulary = vi.fn()) {
  const { container } = render(
    <MarkdownViewer
      content={CONTENT}
      language="German"
      articleId="a1"
      words={words}
      onAddVocabulary={onAddVocabulary}
    />,
  )
  const span = (id: string) => container.querySelector(`[data-span-id="${id}"]`) as HTMLElement
  const popup = () => container.querySelector('.word-definition')
  return { span, popup, onAddVocabulary }
}

describe('MarkdownViewer saved words', () => {
  beforeEach(() => {
    fetchMock.mockReset()
  })

  it('highlights the saved place and its related words', () => {
    const { span } = viewer([SAVED])

    expect(span('vocab-1')).toHaveClass('vocab-saved')
    expect(span('vocab-3')).toHaveClass('vocab-saved')
    expect(span('vocab-2')).not.toHaveClass('vocab-saved')
  })

  it('shows the word saved at a place without looking it up again', async () => {
    const { span, popup } = viewer([SAVED])

    fireEvent.click(span('vocab-1'))

    await waitFor(() => expect(popup()).toHaveTextContent('anfangen: to begin'))
    expect(popup()?.querySelector('button')).toHaveTextContent('−')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows the saved word at a related word of it too', async () => {
    const { span, popup } = viewer([SAVED])

    fireEvent.click(span('vocab-3'))

    await waitFor(() => expect(popup()).toHaveTextContent('anfangen: to begin'))
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows the word saved at a span there, not one it is a related word of', async () => {
    // Saved at "an" on its own before, and after it in the list
    const an = { ...SAVED, id: 'w9', span_id: 'vocab-3', form: 'an', lemma: 'an', sense: 'on' }
    const { span, popup } = viewer([an, SAVED])

    fireEvent.click(span('vocab-3'))

    await waitFor(() => expect(popup()).toHaveTextContent('an: on'))
  })

  it('removes the saved word with its id', async () => {
    fetchMock.mockResolvedValue(json({}))
    const { span, popup } = viewer([SAVED])

    fireEvent.click(span('vocab-3'))
    await waitFor(() => expect(popup()).not.toBeNull())
    fireEvent.click(popup()?.querySelector('button') as HTMLElement)

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith('/api/dictionary/vocabulary/w1', { method: 'DELETE' }),
    )
  })

  it('looks up a word that is not saved, and saves it at its span', async () => {
    const saved = { ...SAVED, id: 'w2', span_id: 'vocab-2', lemma: 'früh' }
    fetchMock.mockResolvedValueOnce(json(LOOKUP)).mockResolvedValueOnce(json(saved))
    const { span, popup, onAddVocabulary } = viewer([SAVED])

    fireEvent.click(span('vocab-2'))

    await waitFor(() => expect(popup()).toHaveTextContent('früh: early'))
    expect(fetchMock.mock.calls[0][0]).toBe('/api/dictionary/search')
    const button = popup()?.querySelector('button') as HTMLElement
    expect(button).toHaveTextContent('+')

    fireEvent.click(button)

    await waitFor(() => expect(onAddVocabulary).toHaveBeenCalledWith(saved))
    const [url, init] = fetchMock.mock.calls[1]
    expect(url).toBe('/api/dictionary/vocabularies')
    expect(JSON.parse(init?.body as string)).toMatchObject({
      article_id: 'a1',
      form: 'früh',
      sentence: CONTENT,
      span_id: 'vocab-2',
    })
  })
})
