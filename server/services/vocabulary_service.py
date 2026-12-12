"""Vocabulary: saving looked-up words, the vocabulary cards, and the words a learner already knows."""

from domain.model.cefr import CEFRLevel, Level
from domain.model.errors import DomainError, NotFoundError
from domain.model.vocabulary import Occurrence, VocabularyCard, WordLookup
from port.inbound.vocabulary import VocabularyServicePort
from port.outbound.repository.vocabulary import VocabularyRepository

_KNOWN_WORDS_LIMIT = 50


class VocabularyService(VocabularyServicePort):
    def __init__(self, vocab: VocabularyRepository | None):
        self.vocab = vocab

    def save(
        self,
        user_id: str,
        lookup: WordLookup,
        article_id: str,
        form: str,
        sentence: str,
        span_id: str | None,
    ) -> VocabularyCard:
        word = lookup.word
        card = None
        for existing in self.vocab.find_by_lemma(user_id, word.language, word.lemma):
            if existing.matches(lookup.entry, word.origin):
                card = existing
                break
        if card is None:
            card = VocabularyCard(
                user_id=user_id,
                language=word.language,
                lemma=word.lemma,
                entry=lookup.entry,
                level=lookup.level,
                origin=word.origin,
            )

        card.add(
            Occurrence(
                article_id=article_id,
                form=form,
                sentence=sentence,
                meaning=lookup.meaning.definition,
                related_words=lookup.related_words,
                span_id=span_id,
            )
        )
        if not self.vocab.save(card):
            raise DomainError("Failed to save the vocabulary")
        return card

    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        article_id: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        return self.vocab.find_cards(user_id, language=language, article_id=article_id, skip=skip, limit=limit)

    def delete(self, user_id: str, card_id: str) -> None:
        card = self.vocab.get(card_id)
        if not card:
            raise NotFoundError("Vocabulary not found")
        card.check_ownership(user_id)
        if not self.vocab.delete(card_id):
            raise DomainError("Failed to delete the vocabulary")

    def remove_occurrence(self, user_id: str, occurrence_id: str) -> None:
        card = self.vocab.get_by_occurrence(occurrence_id)
        if not card:
            raise NotFoundError("Vocabulary not found")
        card.check_ownership(user_id)
        card.remove(occurrence_id)

        if card.occurrences:
            done = self.vocab.save(card)
        else:
            done = self.vocab.delete(card.id)
        if not done:
            raise DomainError("Failed to delete the vocabulary")

    def find_known_words(self, user_id: str | None, language: str, level: Level | None) -> list[str]:
        """The learner's most-saved words, from A1 up to one level above the target level."""
        if not user_id or not language or not self.vocab:
            return []

        words = self.vocab.find_lemmas(
            user_id=user_id,
            language=language,
            levels=CEFRLevel.range(CEFRLevel.next(level)),
            limit=_KNOWN_WORDS_LIMIT,
        )
        return words if words else []
