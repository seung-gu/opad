import React from 'react'
import { describe, it, expect } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import VocabularyCard from '../VocabularyCard'
import { Sense, VocabularyCard as Card } from '@opad/libs'

function sense(definition: string, subsenses: string[] = []): Sense {
  return {
    definition,
    examples: [],
    subsenses: subsenses.map((sub) => ({ definition: sub, examples: [] })),
  }
}

function card(senses: Sense[], meanings: string[]): Card {
  return {
    id: 'c1',
    language: 'German',
    lemma: 'abschneiden',
    level: 'B2',
    entry: { forms: [], genders: [], phonetics: null, pos: 'verb', senses },
    occurrences: meanings.map((meaning, i) => ({
      id: `o${i}`,
      article_id: 'a1',
      created_at: '2026-02-06T00:00:00Z',
      form: 'schneidet',
      meaning,
      related_words: null,
      sentence: 'Er schneidet gut ab.',
      span_id: null,
    })),
    origin: {
      source: 'api',
      url: 'https://en.wiktionary.org/wiki/abschneiden',
      license: 'CC BY-SA 4.0',
      license_url: 'https://creativecommons.org/licenses/by-sa/4.0/',
      pending: false,
    },
  }
}

const SENSES = [
  sense('to cut off'),
  sense('to truncate'),
  sense('to shorten'),
  sense('to amputate'),
  sense('to score, to perform'),
]

describe('VocabularyCard senses', () => {
  it('shows only the sense met, with its number in the dictionary', () => {
    render(<VocabularyCard card={card(SENSES, ['to score, to perform'])} />)

    expect(screen.getByText('to score, to perform').closest('li')).toHaveAttribute('value', '5')
    expect(screen.queryByText('to cut off')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Other senses (4) +' })).toBeInTheDocument()
  })

  it('shows every sense once the button is pressed', () => {
    render(<VocabularyCard card={card(SENSES, ['to score, to perform'])} />)

    fireEvent.click(screen.getByRole('button', { name: 'Other senses (4) +' }))

    expect(screen.getByText('to cut off')).toBeInTheDocument()
    expect(screen.getByText('to amputate')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Other senses −' })).toBeInTheDocument()
  })

  it('shows the sense of a subsense met, with only that subsense', () => {
    const senses = [sense('procession', ['train', 'platoon']), sense('draught')]
    render(<VocabularyCard card={card(senses, ['platoon'])} />)

    expect(screen.getByText('procession')).toBeInTheDocument()
    expect(screen.getByText('platoon').closest('li')).toHaveAttribute('value', '2')
    expect(screen.queryByText('train')).not.toBeInTheDocument()
    expect(screen.queryByText('draught')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Other senses (2) +' })).toBeInTheDocument()
  })

  it('has no button when every sense is met', () => {
    render(<VocabularyCard card={card([sense('to report')], ['to report'])} />)

    expect(screen.getByText('to report')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Other senses/ })).not.toBeInTheDocument()
  })

  it('shows every sense when none is met', () => {
    // An LLM card whose first occurrence was removed: the meanings left are not in its entry
    render(<VocabularyCard card={card([sense('to report')], ['to tell about something'])} />)

    expect(screen.getByText('to report')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Other senses/ })).not.toBeInTheDocument()
  })
})
