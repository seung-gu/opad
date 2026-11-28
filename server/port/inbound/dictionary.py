"""DictionaryServicePort (lookup)."""

from abc import ABC, abstractmethod

from domain.model.vocabulary import LookupResult


class DictionaryServicePort(ABC):
    """Looking up a word in its sentence."""

    @abstractmethod
    async def lookup(
        self,
        word: str,
        sentence: str,
        language: str,
        user_id: str | None = None,
        article_id: str | None = None,
    ) -> LookupResult:
        """Lemma, definition and grammar of the word as used in the sentence."""
