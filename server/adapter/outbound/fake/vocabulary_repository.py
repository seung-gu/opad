"""In-memory implementation of VocabularyRepository for testing."""

from domain.model.cefr import Level
from domain.model.vocabulary import VocabularyCard


class FakeVocabularyRepository:
    def __init__(self):
        self.store: dict[str, VocabularyCard] = {}

    # ── cards ─────────────────────────────────────────────────

    def save(self, card: VocabularyCard) -> bool:
        # Stores a copy, as a database would: changing the card later does not change what is stored
        self.store[card.id] = card.model_copy(deep=True)
        return True

    def get(self, card_id: str) -> VocabularyCard | None:
        card = self.store.get(card_id)
        return card.model_copy(deep=True) if card else None

    def get_by_occurrence(self, occurrence_id: str) -> VocabularyCard | None:
        for card in self.store.values():
            for occurrence in card.occurrences:
                if occurrence.id == occurrence_id:
                    return card.model_copy(deep=True)
        return None

    def find_by_lemma(self, user_id: str, language: str, lemma: str) -> list[VocabularyCard]:
        cards = []
        for card in self.store.values():
            if card.user_id == user_id and card.language == language and card.lemma == lemma:
                cards.append(card.model_copy(deep=True))
        return cards

    def delete(self, card_id: str) -> bool:
        return self.store.pop(card_id, None) is not None

    # ── queries ───────────────────────────────────────────────

    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        article_id: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        cards = []
        for card in self.store.values():
            if card.user_id != user_id:
                continue
            if language and card.language != language:
                continue
            if article_id and article_id not in [o.article_id for o in card.occurrences]:
                continue
            card = card.model_copy(deep=True)
            card.occurrences.sort(key=lambda o: o.created_at, reverse=True)
            cards.append(card)

        cards.sort(key=lambda c: (-c.count, c.lemma))
        end = skip + limit if limit > 0 else None
        return cards[skip:end]

    def find_lemmas(
        self,
        user_id: str,
        language: str,
        levels: list[Level] | None = None,
        limit: int = 50,
    ) -> list[str]:
        counts: dict[str, int] = {}
        latest: dict = {}
        for card in self.store.values():
            if card.user_id != user_id or card.language != language or not card.occurrences:
                continue
            if levels and card.level not in levels:
                continue
            newest = max(o.created_at for o in card.occurrences)
            counts[card.lemma] = counts.get(card.lemma, 0) + card.count
            latest[card.lemma] = max(latest.get(card.lemma, newest), newest)

        ordered = sorted(counts, key=lambda lemma: (counts[lemma], latest[lemma]), reverse=True)
        return ordered[:limit]
