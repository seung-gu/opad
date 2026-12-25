"""DictionaryServicePort: looking up a word in its sentence."""

from abc import ABC, abstractmethod

from domain.model.vocabulary import Word, WordLookup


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
    ) -> WordLookup:
        """The word the clicked one belongs to, and the meaning it has in the sentence."""

    @abstractmethod
    async def find(self, lemma: str, language: str) -> Word | None:
        """The word as the dictionary has it, for a caller that picks the meaning itself.

        None when the dictionary has nothing or fails.
        """
