import { VocabularyCard } from '@opad/libs'

export type VocabularySort = 'frequency' | 'recent' | 'alphabetical'

export const VOCABULARY_SORTS: { value: VocabularySort; label: string }[] = [
  { value: 'frequency', label: 'Frequency' },
  { value: 'recent', label: 'Recent' },
  { value: 'alphabetical', label: 'A–Z' },
]

/**
 * Orders vocabulary cards for display.
 *
 * - frequency: most saved first, ties broken alphabetically (mirrors the
 *   backend's own `count desc, lemma asc`, so it is the default)
 * - recent: most recently saved first, by the card's newest occurrence
 * - alphabetical: by lemma, accent-insensitive so German umlauts sort with
 *   their base letter rather than after z
 *
 * Returns a new array; the input is left alone.
 */
export function sortVocabularies(
  entries: VocabularyCard[],
  sort: VocabularySort,
): VocabularyCard[] {
  const byLemma = (a: VocabularyCard, b: VocabularyCard) =>
    a.lemma.localeCompare(b.lemma, undefined, { sensitivity: 'base' })
  // Occurrences come newest first
  const lastSaved = (card: VocabularyCard) => Date.parse(card.occurrences[0]?.created_at ?? '')

  const sorted = [...entries]

  if (sort === 'alphabetical') {
    return sorted.sort(byLemma)
  }

  if (sort === 'recent') {
    return sorted.sort((a, b) => {
      const diff = lastSaved(b) - lastSaved(a)
      // Unparseable or identical timestamps fall back to a stable order
      return Number.isNaN(diff) || diff === 0 ? byLemma(a, b) : diff
    })
  }

  return sorted.sort((a, b) => b.occurrences.length - a.occurrences.length || byLemma(a, b))
}
