'use client'

import { useState } from 'react'
import Link from 'next/link'
import { getLevelColor } from '@/lib/styleHelpers'
import { Entry, Occurrence, Origin, VocabularyCard as Card } from '@opad/libs'

export interface VocabularyCardProps {
  card: Card
  // Under an article: the one place shown, with what the word means in that sentence.
  // Without it the whole card is shown: every sense of the entry and every place the word occurred.
  occurrence?: Occurrence
  onDelete?: () => void
}

// Forms shown with a label; the rest (verb tenses) are shown as they are
const FORM_LABELS: Record<string, string> = { genitive: 'Gen.', plural: 'Pl.', feminine: 'Fem.' }

function formatForms(entry: Entry): string {
  const parts: string[] = []
  let auxiliary = ''
  for (const form of entry.forms) {
    if (form.name === 'auxiliary') {
      auxiliary = ` (${form.text})`
    } else if (FORM_LABELS[form.name]) {
      parts.push(`${FORM_LABELS[form.name]} ${form.text}`)
    } else {
      parts.push(form.text)
    }
  }
  if (parts.length === 0) {
    return ''
  }
  return parts.join(' · ') + auxiliary
}

// The dictionary's examples of the sense or subsense with this definition
function examplesOf(entry: Entry, meaning: string): string[] {
  for (const sense of entry.senses) {
    if (sense.definition === meaning) {
      return sense.examples
    }
    for (const sub of sense.subsenses) {
      if (sub.definition === meaning) {
        return sub.examples
      }
    }
  }
  return []
}

// Wiktionary's license and the dictionary API ask for the source to be shown wherever its text is
function Attribution({ origin }: Readonly<{ origin: Origin }>) {
  if (origin.source !== 'api' || !origin.url) {
    return null
  }
  return (
    <p className="mt-2 text-[11px] text-text-dim">
      From{' '}
      <a href={origin.url} target="_blank" rel="noopener noreferrer" className="underline">
        Wiktionary
      </a>{' '}
      via{' '}
      <a
        href="https://freedictionaryapi.com"
        target="_blank"
        rel="noopener noreferrer"
        className="underline"
      >
        FreeDictionaryAPI.com
      </a>
      {origin.license && origin.license_url && (
        <>
          {' · '}
          <a
            href={origin.license_url}
            target="_blank"
            rel="noopener noreferrer"
            className="underline"
          >
            {origin.license}
          </a>
        </>
      )}
    </p>
  )
}

export default function VocabularyCard({
  card,
  occurrence,
  onDelete,
}: Readonly<VocabularyCardProps>) {
  const [examplesExpanded, setExamplesExpanded] = useState(false)
  const { entry } = card
  const forms = formatForms(entry)

  const toggleExamples = () => setExamplesExpanded((prev) => !prev)

  const headword = (
    <div className="flex items-baseline gap-2 flex-wrap">
      {entry.genders.length > 0 && (
        <span className="text-[13px] text-text-dim">
          {entry.genders.map((gender) => gender.article).join('/')}
        </span>
      )}
      <span className="font-serif text-[19px] text-text-strong">{card.lemma}</span>
      {entry.phonetics && (
        <span className="font-mono text-[12px] text-text-dim">{entry.phonetics}</span>
      )}
      {occurrence && occurrence.form.toLowerCase() !== card.lemma.toLowerCase() && (
        <span className="text-[13px] text-text-dim">({occurrence.form})</span>
      )}
    </div>
  )

  const tags = (
    <div className="mt-0.5 flex flex-wrap items-baseline gap-2 text-[12px] text-text-dim">
      {entry.pos && <span>{entry.pos}</span>}
      {card.level && <span className={`px-1 ${getLevelColor(card.level)}`}>{card.level}</span>}
      {!occurrence && card.occurrences.length > 1 && (
        <span className="text-accent">×{card.occurrences.length}</span>
      )}
    </div>
  )

  const examplesButton = (
    <button
      type="button"
      className="text-[12px] text-accent hover:opacity-80"
      onClick={toggleExamples}
    >
      Examples {examplesExpanded ? '−' : '+'}
    </button>
  )

  const removeButton = onDelete && (
    <button
      onClick={onDelete}
      className="btn-remove text-[16px] leading-none"
      title="Remove from vocabulary"
      type="button"
    >
      −
    </button>
  )

  // Grid card used on the vocabulary page: every sense of the entry, the ones met in a sentence
  // marked, and every place the word occurred with what it means there
  if (!occurrence) {
    const meanings = new Set(card.occurrences.map((o) => o.meaning))
    const cardDetails = (
      <>
        {forms && <p className="text-[12px] text-text-dim">{forms}</p>}
        <ol className="mt-1 list-decimal space-y-1 pl-5 text-[14px]">
          {entry.senses.map((sense) => (
            <li
              key={sense.definition}
              className={meanings.has(sense.definition) ? 'text-foreground' : 'text-text-dim'}
            >
              {sense.definition}
              {sense.subsenses.length > 0 && (
                <ul className="mt-0.5 list-[lower-alpha] space-y-0.5 pl-5">
                  {sense.subsenses.map((sub) => (
                    <li
                      key={sub.definition}
                      className={meanings.has(sub.definition) ? 'text-foreground' : 'text-text-dim'}
                    >
                      {sub.definition}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
        <div className="mt-1.5">
          {examplesButton}
          {examplesExpanded && (
            <ul className="mt-1 space-y-2">
              {card.occurrences.map((o) => (
                <li key={o.id}>
                  <p className="text-[13px] text-foreground">{o.meaning}</p>
                  <p className="font-serif text-[14px] italic leading-relaxed text-text-dim">
                    {o.sentence}
                  </p>
                  <div className="flex items-baseline justify-between gap-3 text-[12px]">
                    <Link href={`/articles/${o.article_id}`} className="text-accent">
                      View in article
                    </Link>
                    <span className="text-text-dim">
                      {new Date(o.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </>
    )

    return (
      <div className="flex flex-col border border-border-card bg-card p-5 transition-colors hover:border-accent">
        <div className="flex items-start justify-between gap-2">
          <div>
            {headword}
            {tags}
          </div>
          {removeButton}
        </div>
        <div className="mt-3">{cardDetails}</div>
        <Attribution origin={card.origin} />
      </div>
    )
  }

  // List row used under an article, headword left: the meaning in this sentence, the sentence
  // and the dictionary's examples
  const occurrenceDetails = (
    <>
      <p className="text-[14px] text-foreground">{occurrence.meaning}</p>
      {forms && <p className="mt-1 text-[12px] text-text-dim">{forms}</p>}
      <div className="mt-1.5">
        {examplesButton}
        {examplesExpanded && (
          <div className="mt-1 space-y-0.5">
            {[occurrence.sentence, ...examplesOf(entry, occurrence.meaning).slice(0, 3)].map(
              (text) => (
                <p
                  key={text}
                  className="font-serif text-[14px] italic leading-relaxed text-text-dim"
                >
                  {text}
                </p>
              ),
            )}
          </div>
        )}
      </div>
    </>
  )

  return (
    <div className="grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[14rem_1fr]">
      <div className="flex items-start justify-between gap-2">
        <div>
          {headword}
          {tags}
        </div>
        <span className="sm:hidden">{removeButton}</span>
      </div>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          {occurrenceDetails}
          <Attribution origin={card.origin} />
        </div>
        <span className="hidden sm:block">{removeButton}</span>
      </div>
    </div>
  )
}
