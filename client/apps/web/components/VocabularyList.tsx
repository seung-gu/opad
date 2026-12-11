'use client'

import { VocabularyCard as Card } from '@opad/libs'
import VocabularyCard from './VocabularyCard'

interface VocabularyListProps {
  cards: Card[]
  articleId: string
  onDelete: (occurrenceId: string) => void
}

/** The words saved from one article: a row for each place a word occurred in it, newest first. */
export default function VocabularyList({ cards, articleId, onDelete }: VocabularyListProps) {
  const rows = cards
    .flatMap((card) =>
      card.occurrences
        .filter((o) => o.article_id === articleId)
        .map((occurrence) => ({ card, occurrence })),
    )
    .sort((a, b) => b.occurrence.created_at.localeCompare(a.occurrence.created_at))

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
        {rows.map(({ card, occurrence }) => (
          <li key={occurrence.id} className="border-b border-border-card last:border-b-0">
            <VocabularyCard
              card={card}
              occurrence={occurrence}
              onDelete={() => onDelete(occurrence.id)}
            />
          </li>
        ))}
      </ul>
    </section>
  )
}
