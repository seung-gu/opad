'use client'

import { SavedWord } from '@opad/libs'
import VocabularyCard from './VocabularyCard'

interface VocabularyListProps {
  words: SavedWord[]
  onDelete: (wordId: string) => void
}

/** The words saved from one article: a row for each, newest first. */
export default function VocabularyList({ words, onDelete }: VocabularyListProps) {
  const rows = [...words].sort((a, b) => b.created_at.localeCompare(a.created_at))

  if (rows.length === 0) {
    return null
  }

  return (
    <section className="border-t border-border-card pt-8">
      <div className="flex items-baseline justify-between">
        <h2 className="font-serif text-[19px] italic text-text-strong">Vocabulary</h2>
        <span className="text-[12px] text-text-dim">
          {rows.length} {rows.length === 1 ? 'word' : 'words'} from this article
        </span>
      </div>
      <ul className="mt-2">
        {rows.map((word) => (
          <li key={word.id} className="border-b border-border-card last:border-b-0">
            <VocabularyCard word={word} onDelete={() => onDelete(word.id)} />
          </li>
        ))}
      </ul>
    </section>
  )
}
