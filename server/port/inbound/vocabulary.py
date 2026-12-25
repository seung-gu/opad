"""VocabularyServicePort: saving looked-up words, the vocabulary cards, and the words a learner knows."""

from abc import ABC, abstractmethod

from domain.model.cefr import Level
from domain.model.vocabulary import CardUnit, SavedWord, VocabularyCard, WordLookup


class VocabularyServicePort(ABC):
    """A learner's saved words."""

    @abstractmethod
    def save(
        self,
        user_id: str,
        lookup: WordLookup,
        article_id: str | None,
        form: str,
        sentence: str,
        span_id: str | None,
    ) -> SavedWord:
        """Save a looked-up word at the place it occurred. Returns the saved word.

        Saving at the same place again replaces the word saved there. A word met outside OPAD has no
        article_id and span_id; its place is its lemma and sentence.
        Raises DomainError when the store fails.
        """

    @abstractmethod
    def find_words(self, user_id: str, article_id: str) -> list[SavedWord]:
        """The words the learner saved from an article, newest first."""

    @abstractmethod
    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        unit: CardUnit = "entry",
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        """The learner's cards, most saved first, then by lemma: one per entry of a word, or per sense of it.

        A limit of 0 returns all.
        """

    @abstractmethod
    def delete_word(self, user_id: str, word_id: str) -> None:
        """Delete one saved word. Raises NotFoundError, PermissionDeniedError or DomainError."""

    @abstractmethod
    def delete_card(self, user_id: str, card_id: str, unit: CardUnit = "entry") -> None:
        """Delete a card: every saved word in it. The ID of any of its words tells the card.

        Raises NotFoundError, PermissionDeniedError or DomainError.
        """

    @abstractmethod
    def find_known_words(self, user_id: str | None, language: str, level: Level | None) -> list[str]:
        """The learner's most-saved words, from A1 up to one level above the target level."""
