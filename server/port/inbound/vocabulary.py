"""VocabularyServicePort: saving looked-up words, the vocabulary cards, and the words a learner knows."""

from abc import ABC, abstractmethod

from domain.model.cefr import Level
from domain.model.vocabulary import VocabularyCard, WordLookup


class VocabularyServicePort(ABC):
    """A learner's saved words."""

    @abstractmethod
    def save(
        self,
        user_id: str,
        lookup: WordLookup,
        article_id: str,
        form: str,
        sentence: str,
        span_id: str | None,
    ) -> VocabularyCard:
        """Save a looked-up word where it occurred. Returns the card of its entry, this occurrence first.

        Saving the same meaning from the same article again replaces that occurrence.
        Raises DomainError when the store fails.
        """

    @abstractmethod
    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        article_id: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        """The learner's cards, most occurrences first. With article_id, only the cards that occurred in that article."""

    @abstractmethod
    def delete(self, user_id: str, card_id: str) -> None:
        """Delete a card with all its occurrences. Raises NotFoundError, PermissionDeniedError or DomainError."""

    @abstractmethod
    def remove_occurrence(self, user_id: str, occurrence_id: str) -> None:
        """Remove one occurrence. A card left with none is deleted.

        Raises NotFoundError, PermissionDeniedError or DomainError.
        """

    @abstractmethod
    def find_known_words(self, user_id: str | None, language: str, level: Level | None) -> list[str]:
        """The learner's most-saved words, from A1 up to one level above the target level."""
