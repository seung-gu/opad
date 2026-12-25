'use client'

import { useState } from 'react'
import Link from 'next/link'
import { getLevelColor } from '@/lib/styleHelpers'
import { Entry, Origin, SavedWord, Sense, VocabularyCard as Card } from '@opad/libs'

export type VocabularyCardProps = { onDelete?: () => void } & (
  | // The whole card: every sense of the entry and every place the word was saved
  { card: Card; word?: undefined }
  // Under an article: the one saved word, with what it means in its sentence
  | { word: SavedWord; card?: undefined }
)

// What a saved word means in its sentence: the subsense when one was picked, else the sense
function meaningOf(word: { sense: string; subsense?: string | null }): string {
  return word.subsense ?? word.sense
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
    <p className="mt-auto pt-2 text-[8px] text-text-dim opacity-60">
      From{' '}
      <a href={origin.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
        Wiktionary
      </a>{' '}
      via{' '}
      <a
        href="https://freedictionaryapi.com"
        target="_blank"
        rel="noopener noreferrer"
        className="hover:underline"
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
            className="hover:underline"
          >
            {origin.license}
          </a>
        </>
      )}
    </p>
  )
}

// Whether a sense, or one of its subsenses, was met in a sentence
function isMet(sense: Sense, meanings: Set<string>): boolean {
  return (
    meanings.has(sense.definition) || sense.subsenses.some((sub) => meanings.has(sub.definition))
  )
}

function definitionClass(definition: string, meanings: Set<string>): string {
  return meanings.has(definition) ? 'text-foreground' : 'text-text-dim'
}

// A sense numbered as in the dictionary, with its subsenses (all, or only the ones met)
function SenseItem({
  sense,
  number,
  meanings,
  showAll,
}: Readonly<{ sense: Sense; number: number; meanings: Set<string>; showAll: boolean }>) {
  const subsenses = sense.subsenses
    .map((sub, i) => ({ sub, number: i + 1 }))
    .filter(({ sub }) => showAll || meanings.has(sub.definition))
  return (
    <li value={number} className={definitionClass(sense.definition, meanings)}>
      {sense.definition}
      {subsenses.length > 0 && (
        <ol className="mt-0.5 list-[lower-alpha] space-y-0.5 pl-5">
          {subsenses.map(({ sub, number }) => (
            <li key={number} value={number} className={definitionClass(sub.definition, meanings)}>
              {sub.definition}
            </li>
          ))}
        </ol>
      )}
    </li>
  )
}

// The senses met in a sentence; the other senses behind a button
function SenseList({ senses, meanings }: Readonly<{ senses: Sense[]; meanings: Set<string> }>) {
  const [expanded, setExpanded] = useState(false)
  // An LLM card has the entry of its newest word, with the one meaning written for it; when that
  // is not the meaning of any word shown, no sense is met, and all are shown
  const anyMet = senses.some((sense) => isMet(sense, meanings))
  const showAll = expanded || !anyMet
  // Numbered before the filter, so that a sense keeps its number in the dictionary
  const shown = senses
    .map((sense, i) => ({ sense, number: i + 1 }))
    .filter(({ sense }) => showAll || isMet(sense, meanings))

  let hiddenCount = 0
  for (const sense of senses) {
    if (isMet(sense, meanings)) {
      hiddenCount += sense.subsenses.filter((sub) => !meanings.has(sub.definition)).length
    } else {
      hiddenCount += 1 + sense.subsenses.length
    }
  }

  return (
    <>
      <ol className="mt-1 list-decimal space-y-1 pl-5 text-[14px]">
        {shown.map(({ sense, number }) => (
          <SenseItem
            key={number}
            sense={sense}
            number={number}
            meanings={meanings}
            showAll={showAll}
          />
        ))}
      </ol>
      {anyMet && hiddenCount > 0 && (
        <button
          type="button"
          className="mt-1 text-[12px] text-accent hover:opacity-80"
          onClick={() => setExpanded((prev) => !prev)}
        >
          {expanded ? 'Other senses −' : `Other senses (${hiddenCount}) +`}
        </button>
      )}
    </>
  )
}

export default function VocabularyCard(props: Readonly<VocabularyCardProps>) {
  const { card, word, onDelete } = props
  const [examplesExpanded, setExamplesExpanded] = useState(false)
  // A saved word has its own entry; a card has the entry of its newest saved word
  const { lemma, entry, level, origin } = props.word ?? props.card
  const forms = formatForms(entry)

  const toggleExamples = () => setExamplesExpanded((prev) => !prev)

  const headword = (
    <div className="flex items-baseline gap-2 flex-wrap">
      {entry.genders.length > 0 && (
        <span className="text-[13px] text-text-dim">
          {entry.genders.map((gender) => gender.article).join('/')}
        </span>
      )}
      <span className="font-serif text-[19px] text-text-strong">{lemma}</span>
      {entry.phonetics && (
        <span className="font-mono text-[12px] text-text-dim">{entry.phonetics}</span>
      )}
      {word && word.form.toLowerCase() !== lemma.toLowerCase() && (
        <span className="text-[13px] text-text-dim">({word.form})</span>
      )}
    </div>
  )

  const tags = (
    <div className="mt-0.5 flex flex-wrap items-baseline gap-2 text-[12px] text-text-dim">
      {entry.pos && <span>{entry.pos}</span>}
      {level && <span className={`px-1 ${getLevelColor(level)}`}>{level}</span>}
      {card && card.words.length > 1 && <span className="text-accent">×{card.words.length}</span>}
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

  // Grid card used on the vocabulary page: the senses met in a sentence, the other senses of the
  // entry behind a button, and every place the word was saved with what it means there
  if (card) {
    const meanings = new Set(card.words.map(meaningOf))
    // A sentence saved twice with the same meaning (it is in two articles) is shown once, as last saved
    const savedLike = (w: (typeof card.words)[number]) =>
      card.words.filter(
        (other) => other.sentence === w.sentence && meaningOf(other) === meaningOf(w),
      )
    const examples = card.words.filter((w) => savedLike(w)[0] === w)
    // The one shown may have been saved outside OPAD, and an earlier one from an article: link to that
    const articleOf = (w: (typeof card.words)[number]) =>
      savedLike(w).find((other) => other.article_id)?.article_id
    const cardDetails = (
      <>
        {forms && <p className="text-[12px] text-text-dim">{forms}</p>}
        <SenseList senses={entry.senses} meanings={meanings} />
        <div className="mt-1.5">
          {examplesButton}
          {examplesExpanded && (
            <ul className="mt-1 space-y-2">
              {examples.map((o) => (
                <li key={o.id}>
                  <p className="text-[13px] text-foreground">{meaningOf(o)}</p>
                  <p className="font-serif text-[14px] italic leading-relaxed text-text-dim">
                    {o.sentence}
                  </p>
                  <div className="flex items-baseline justify-between gap-3 text-[12px]">
                    {articleOf(o) && (
                      <Link href={`/articles/${articleOf(o)}`} className="text-accent">
                        View in article
                      </Link>
                    )}
                    <span className="ml-auto text-text-dim">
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
        <Attribution origin={origin} />
      </div>
    )
  }

  // List row used under an article, headword left: the meaning in this sentence, the sentence
  // and the dictionary's examples
  const wordDetails = (
    <>
      <p className="text-[14px] text-foreground">{meaningOf(word)}</p>
      {forms && <p className="mt-1 text-[12px] text-text-dim">{forms}</p>}
      <div className="mt-1.5">
        {examplesButton}
        {examplesExpanded && (
          <div className="mt-1 space-y-0.5">
            {[word.sentence, ...examplesOf(entry, meaningOf(word)).slice(0, 3)].map((text) => (
              <p key={text} className="font-serif text-[14px] italic leading-relaxed text-text-dim">
                {text}
              </p>
            ))}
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
          {wordDetails}
          <Attribution origin={origin} />
        </div>
        <span className="hidden sm:block">{removeButton}</span>
      </div>
    </div>
  )
}
