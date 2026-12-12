"""Dictionary port — outbound interface for dictionary data sources."""

from typing import Protocol

from domain.model.vocabulary import Word


class DictionaryPort(Protocol):
    """Port for fetching a word from a dictionary."""

    async def fetch(self, lemma: str, language: str) -> Word | None:
        """The word with all its entries. None when the dictionary has nothing or fails."""
        ...
