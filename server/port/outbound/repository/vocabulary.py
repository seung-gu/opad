"""Port for vocabulary data access: vocabulary cards, each with its occurrences."""

from typing import Protocol

from domain.model.cefr import Level
from domain.model.vocabulary import VocabularyCard


class VocabularyRepository(Protocol):
    """Protocol for vocabulary data access. Cards come and go whole, with all their occurrences."""

    def save(self, card: VocabularyCard) -> bool:
        """Insert or replace a card and its occurrences; occurrences no longer on the card are removed.

        Returns False on failure.
        """
        ...

    def get(self, card_id: str) -> VocabularyCard | None:
        """Get a card by its ID."""
        ...

    def get_by_occurrence(self, occurrence_id: str) -> VocabularyCard | None:
        """The card one of whose occurrences has this ID."""
        ...

    def find_by_lemma(self, user_id: str, language: str, lemma: str) -> list[VocabularyCard]:
        """The user's cards of this word: one per entry saved."""
        ...

    def delete(self, card_id: str) -> bool:
        """Delete a card with its occurrences. Returns True if deleted, False if not found or on failure."""
        ...

    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        article_id: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        """The user's cards, most occurrences first, then by lemma.

        With article_id, only the cards that occurred in that article. A limit of 0 returns all.
        """
        ...

    def find_lemmas(
        self,
        user_id: str,
        language: str,
        levels: list[Level] | None = None,
        limit: int = 50,
    ) -> list[str]:
        """Lemmas of the user's cards, most occurrences first, then most recent.

        With levels, only cards at those levels count.
        """
        ...
