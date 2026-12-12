import { fetchWithAuth } from '@/lib/api'

async function deleteAt(url: string): Promise<void> {
  const response = await fetchWithAuth(url, { method: 'DELETE' })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.error || errorData.detail || 'Failed to delete vocabulary')
  }
}

/**
 * Custom hook for deleting saved words.
 *
 * - deleteVocabulary: a whole vocabulary card, with every place the word occurred
 * - deleteOccurrence: one place the word occurred; the server deletes a card left with none
 *
 * Both throw an Error with a message when the deletion fails.
 *
 * @example
 * ```typescript
 * const { deleteVocabulary } = useVocabularyDelete()
 *
 * try {
 *   await deleteVocabulary(card.id)
 *   setCards(prev => prev.filter(c => c.id !== card.id))
 * } catch (error) {
 *   setError(error.message)
 * }
 * ```
 */
export function useVocabularyDelete() {
  const deleteVocabulary = (cardId: string) => deleteAt(`/api/dictionary/vocabularies/${cardId}`)
  const deleteOccurrence = (occurrenceId: string) =>
    deleteAt(`/api/dictionary/occurrences/${occurrenceId}`)

  return { deleteVocabulary, deleteOccurrence }
}
