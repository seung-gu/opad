"""In-memory implementation of VocabularyRepository for testing."""

from domain.model.cefr import Level
from domain.model.vocabulary import SavedWord


class FakeVocabularyRepository:
    def __init__(self):
        self.store: dict[str, SavedWord] = {}

    def save(self, word: SavedWord) -> bool:
        # Stores a copy, as a database would: changing the word later does not change what is stored
        self.store[word.id] = word.model_copy(deep=True)
        return True

    def get(self, word_id: str) -> SavedWord | None:
        word = self.store.get(word_id)
        return word.model_copy(deep=True) if word else None

    def find_duplicate(self, word: SavedWord) -> SavedWord | None:
        same = ("user_id", "article_id", "span_id")
        if not word.span_id:  # met outside OPAD
            same = ("user_id", "article_id", "language", "lemma", "sentence")
        for other in self.store.values():
            if all(getattr(other, field) == getattr(word, field) for field in same):
                return other.model_copy(deep=True)
        return None

    def find(
        self,
        user_id: str,
        language: str | None = None,
        lemma: str | None = None,
        article_id: str | None = None,
    ) -> list[SavedWord]:
        words = []
        for word in self.store.values():
            if word.user_id != user_id:
                continue
            if language and word.language != language:
                continue
            if lemma and word.lemma != lemma:
                continue
            if article_id and word.article_id != article_id:
                continue
            words.append(word.model_copy(deep=True))
        words.sort(key=lambda word: word.created_at, reverse=True)
        return words

    def delete(self, word_ids: list[str]) -> bool:
        for word_id in word_ids:
            self.store.pop(word_id, None)
        return True

    def find_lemmas(
        self,
        user_id: str,
        language: str,
        levels: list[Level] | None = None,
        limit: int = 50,
    ) -> list[str]:
        counts: dict[str, int] = {}
        latest: dict = {}
        for word in self.store.values():
            if word.user_id != user_id or word.language != language:
                continue
            if levels and word.level not in levels:
                continue
            counts[word.lemma] = counts.get(word.lemma, 0) + 1
            latest[word.lemma] = max(latest.get(word.lemma, word.created_at), word.created_at)

        ordered = sorted(counts, key=lambda lemma: (counts[lemma], latest[lemma]), reverse=True)
        return ordered[:limit]
