"""Port for vocabulary data access: the words a learner saved, one per place."""

from typing import Protocol

from domain.model.cefr import Level
from domain.model.vocabulary import SavedWord


class VocabularyRepository(Protocol):
    """Protocol for vocabulary data access. A saved word is stored alone; cards are made from them when read."""

    def save(self, word: SavedWord) -> bool:
        """Insert a saved word, or replace the one with its ID. Returns False on failure."""
        ...

    def get(self, word_id: str) -> SavedWord | None:
        """Get a saved word by its ID."""
        ...

    def find_duplicate(self, word: SavedWord) -> SavedWord | None:
        """The word the user saved before that this one replaces: the one at the same place of the article, or
        for a word met outside OPAD, the same lemma saved from the same sentence."""
        ...

    def find(
        self,
        user_id: str,
        language: str | None = None,
        lemma: str | None = None,
        article_id: str | None = None,
    ) -> list[SavedWord]:
        """The user's saved words, newest first: of a language, of a lemma, or saved from an article."""
        ...

    def delete(self, word_ids: list[str]) -> bool:
        """Delete the saved words with these IDs. Returns False on failure."""
        ...

    def find_lemmas(
        self,
        user_id: str,
        language: str,
        levels: list[Level] | None = None,
        limit: int = 50,
    ) -> list[str]:
        """Lemmas of the user's saved words, most saved first, then most recent.

        With levels, only words at those levels count.
        """
        ...
