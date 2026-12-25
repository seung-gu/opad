import React from 'react'
import { describe, it, expect } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import VocabularyCard from '../VocabularyCard'
import { SavedWord, Sense, VocabularyCard as Card } from '@opad/libs'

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
    words: meanings.map((meaning, i) => {
      // A meaning is a sense, or a subsense under its sense
      const parent = senses.find((s) => s.subsenses.some((sub) => sub.definition === meaning))
      return {
        id: `w${i}`,
        article_id: `a${i}`,
        created_at: '2026-02-06T00:00:00Z',
        sentence: 'Er schneidet gut ab.',
        sense: parent ? parent.definition : meaning,
        subsense: parent ? meaning : null,
      }
    }),
    origin: {
      source: 'api',
      url: 'https://en.wiktionary.org/wiki/abschneiden',
      license: 'CC BY-SA 4.0',
      license_url: 'https://creativecommons.org/licenses/by-sa/4.0/',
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
    // A meaning that is not in the card's entry: the dictionary reworded it since the word was saved
    render(<VocabularyCard card={card([sense('to report')], ['to tell about something'])} />)

    expect(screen.getByText('to report')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Other senses/ })).not.toBeInTheDocument()
  })
})

describe('VocabularyCard examples', () => {
  it('shows a sentence saved twice with the same meaning once', () => {
    render(<VocabularyCard card={card(SENSES, ['to cut off', 'to cut off', 'to shorten'])} />)

    fireEvent.click(screen.getByRole('button', { name: 'Examples +' }))

    // The same sentence from two articles, and once more with another meaning
    expect(screen.getAllByText('Er schneidet gut ab.')).toHaveLength(2)
    expect(screen.getByText('×3')).toBeInTheDocument()
  })
})

describe('VocabularyCard links', () => {
  it('links an example to its article, and has no link for a word met outside OPAD', () => {
    const abschneiden = card(SENSES, ['to cut off', 'to shorten'])
    abschneiden.words[1].article_id = null
    render(<VocabularyCard card={abschneiden} />)

    fireEvent.click(screen.getByRole('button', { name: 'Examples +' }))

    expect(screen.getAllByText('Er schneidet gut ab.')).toHaveLength(2)
    const [link, ...others] = screen.getAllByRole('link', { name: 'View in article' })
    expect(link).toHaveAttribute('href', '/articles/a0')
    expect(others).toHaveLength(0)
  })

  it('keeps the link when the same sentence was saved again outside OPAD', () => {
    const abschneiden = card(SENSES, ['to cut off', 'to cut off'])
    abschneiden.words[0].article_id = null
    render(<VocabularyCard card={abschneiden} />)

    fireEvent.click(screen.getByRole('button', { name: 'Examples +' }))

    expect(screen.getAllByText('Er schneidet gut ab.')).toHaveLength(1)
    expect(screen.getByRole('link', { name: 'View in article' })).toHaveAttribute(
      'href',
      '/articles/a1',
    )
  })
})

describe('VocabularyCard of one saved word', () => {
  const word: SavedWord = {
    id: 'w1',
    language: 'German',
    article_id: 'a1',
    span_id: 'vocab-3',
    form: 'Zuges',
    sentence: 'Die Ankunft des Zuges.',
    lemma: 'Zug',
    entry: {
      forms: [],
      genders: [{ name: 'masculine', article: 'der' }],
      phonetics: null,
      pos: 'noun',
      senses: [
        {
          definition: 'procession',
          examples: [],
          subsenses: [{ definition: 'train', examples: ['Der Zug fährt ab.'] }],
        },
      ],
    },
    sense: 'procession',
    subsense: 'train',
    related_words: null,
    level: 'A1',
    origin: { source: 'llm', url: null, license: null, license_url: null },
    created_at: '2026-02-06T00:00:00Z',
  }

  it('shows the meaning in its sentence, the form, and the examples of that meaning', () => {
    render(<VocabularyCard word={word} />)

    expect(screen.getByText('train')).toBeInTheDocument()
    expect(screen.queryByText('procession')).not.toBeInTheDocument()
    expect(screen.getByText('(Zuges)')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Examples +' }))

    expect(screen.getByText('Die Ankunft des Zuges.')).toBeInTheDocument()
    expect(screen.getByText('Der Zug fährt ab.')).toBeInTheDocument()
  })
})
