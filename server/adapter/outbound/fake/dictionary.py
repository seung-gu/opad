"""In-memory implementation of DictionaryPort for testing."""

from domain.model.vocabulary import Word


class FakeDictionaryAdapter:
    """Fake dictionary adapter that returns a preconfigured word."""

    def __init__(self, word: Word | None = None):
        self.word = word
        self.last_lemma: str | None = None
        self.last_language: str | None = None

    async def fetch(self, lemma: str, language: str) -> Word | None:
        self.last_lemma = lemma
        self.last_language = language
        return self.word
