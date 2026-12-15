"""Vocabulary: saving looked-up words, the vocabulary cards, and the words a learner already knows."""

from domain.model.cefr import CEFRLevel, Level
from domain.model.errors import DomainError, NotFoundError
from domain.model.vocabulary import CardUnit, SavedWord, VocabularyCard, WordLookup, group_cards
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
        span_id: str,
    ) -> SavedWord:
        word = SavedWord(
            user_id=user_id,
            language=lookup.word.language,
            article_id=article_id,
            span_id=span_id,
            form=form,
            sentence=sentence,
            lemma=lookup.word.lemma,
            entry=lookup.entry,
            sense=lookup.sense.definition,
            subsense=lookup.meaning.definition if lookup.index.subsense is not None else None,
            related_words=lookup.related_words,
            level=lookup.level,
            origin=lookup.word.origin,
        )
        # One word per place: the one saved there before is replaced, keeping its id
        existing = self.vocab.get_at(user_id, article_id, span_id)
        if existing:
            word.id = existing.id
        if not self.vocab.save(word):
            raise DomainError("Failed to save the vocabulary")
        return word

    def find_words(self, user_id: str, article_id: str) -> list[SavedWord]:
        return self.vocab.find(user_id, article_id=article_id)

    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        unit: CardUnit = "entry",
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        # Groups in memory, so every saved word of the user is read for one page of cards.
        # Move the grouping into the query when a vocabulary outgrows that.
        cards = group_cards(self.vocab.find(user_id, language=language), unit)
        cards.sort(key=lambda card: (-card.count, card.lemma))
        end = skip + limit if limit > 0 else None
        return cards[skip:end]

    def delete_word(self, user_id: str, word_id: str) -> None:
        word = self._get_owned(user_id, word_id)
        if not self.vocab.delete([word.id]):
            raise DomainError("Failed to delete the vocabulary")

    def delete_card(self, user_id: str, card_id: str, unit: CardUnit = "entry") -> None:
        word = self._get_owned(user_id, card_id)
        key = word.card_key(unit)
        same_lemma = self.vocab.find(user_id, language=word.language, lemma=word.lemma)
        word_ids = [other.id for other in same_lemma if other.card_key(unit) == key]
        if not self.vocab.delete(word_ids):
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

    def _get_owned(self, user_id: str, word_id: str) -> SavedWord:
        """The saved word with this ID. Raises NotFoundError, or PermissionDeniedError when it is not the user's."""
        word = self.vocab.get(word_id)
        if not word:
            raise NotFoundError("Vocabulary not found")
        word.check_ownership(user_id)
        return word
