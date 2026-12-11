"""VocabularyService: saving looked-up words onto cards, deleting them, and the words a learner knows."""

from unittest.mock import MagicMock

import pytest

from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.errors import DomainError, NotFoundError, PermissionDeniedError
from domain.model.language import GERMAN
from domain.model.vocabulary import Entry, Form, MeaningIndex, Origin, Sense, Subsense, Word, WordLookup
from services.vocabulary_service import VocabularyService

ORIGIN = Origin(source="api", url="https://en.wiktionary.org/wiki/x", license="CC BY-SA 4.0")

# Bank: two noun entries with their own plural
BANK = Word(
    language="German",
    lemma="Bank",
    entries=(
        Entry(
            pos="noun",
            genders=(GERMAN.gender("die"),),
            forms=(Form(name="plural", text="Bänke"),),
            senses=(Sense(definition="bench"),),
        ),
        Entry(
            pos="noun",
            genders=(GERMAN.gender("die"),),
            forms=(Form(name="plural", text="Banken"),),
            senses=(Sense(definition="financial institution"),),
        ),
    ),
    origin=ORIGIN,
)

# See: der See (lake) and die See (sea)
SEE = Word(
    language="German",
    lemma="See",
    entries=(
        Entry(pos="noun", genders=(GERMAN.gender("der"),), senses=(Sense(definition="lake"),)),
        Entry(pos="noun", genders=(GERMAN.gender("die"),), senses=(Sense(definition="sea"),)),
    ),
    origin=ORIGIN,
)

# Zug: one entry; its first sense has a subsense
ZUG = Word(
    language="German",
    lemma="Zug",
    entries=(
        Entry(
            pos="noun",
            genders=(GERMAN.gender("der"),),
            senses=(
                Sense(definition="something pulled along", subsenses=(Subsense(definition="train"),)),
                Sense(definition="procession"),
            ),
        ),
    ),
    origin=ORIGIN,
)


def _save(service, word: Word, article_id: str = "a1", user_id: str = "u1", span_id: str | None = "s1", **index):
    lookup = WordLookup(word=word, index=MeaningIndex(**index), related_words=[word.lemma], level="A2")
    return service.save(user_id, lookup, article_id, word.lemma, f"Ein Satz mit {word.lemma}.", span_id)


@pytest.fixture
def repo():
    return FakeVocabularyRepository()


@pytest.fixture
def service(repo):
    return VocabularyService(repo)


class TestSave:
    def test_a_new_card_holds_the_entry_and_the_occurrence(self, service, repo):
        card = _save(service, BANK, entry=1)

        assert repo.get(card.id) is not None
        assert (card.user_id, card.language, card.lemma, card.level, card.origin) == (
            "u1",
            "German",
            "Bank",
            "A2",
            ORIGIN,
        )
        assert card.entry == BANK.entries[1]
        [occurrence] = card.occurrences
        assert (occurrence.article_id, occurrence.form, occurrence.meaning, occurrence.span_id) == (
            "a1",
            "Bank",
            "financial institution",
            "s1",
        )
        assert occurrence.related_words == ["Bank"]

    def test_bank_two_entries_are_two_cards_with_their_own_forms(self, service, repo):
        bench = _save(service, BANK, article_id="a1", entry=0)
        money = _save(service, BANK, article_id="a2", entry=1)

        assert bench.id != money.id
        assert len(repo.store) == 2
        assert repo.get(bench.id).entry.forms == (Form(name="plural", text="Bänke"),)
        assert repo.get(money.id).entry.forms == (Form(name="plural", text="Banken"),)

    def test_see_two_entries_are_two_cards_with_their_own_gender(self, service):
        lake = _save(service, SEE, entry=0)
        sea = _save(service, SEE, entry=1)

        assert lake.id != sea.id
        assert (lake.entry.genders, sea.entry.genders) == ((GERMAN.gender("der"),), (GERMAN.gender("die"),))

    def test_zug_a_subsense_and_a_sense_of_one_entry_are_one_card(self, service, repo):
        first = _save(service, ZUG, article_id="a1", sense=0, subsense=0)
        second = _save(service, ZUG, article_id="a2", sense=1)

        assert second.id == first.id
        [card] = repo.store.values()
        assert card.count == 2
        assert {o.article_id: o.meaning for o in card.occurrences} == {"a1": "train", "a2": "procession"}

    def test_a_word_the_llm_wrote_twice_is_one_card(self, service, repo):
        # Not in the dictionary: the LLM writes its meaning in other words each time
        def written(definition: str) -> Word:
            entry = Entry(pos="noun", senses=(Sense(definition=definition),))
            return Word(language="German", lemma="Klötzchen", entries=(entry,), origin=Origin(source="llm"))

        first = _save(service, written("a small wooden block"), article_id="a1")
        second = _save(service, written("a little block of wood"), article_id="a2")

        assert second.id == first.id
        [card] = repo.store.values()
        assert {o.article_id: o.meaning for o in card.occurrences} == {
            "a1": "a small wooden block",
            "a2": "a little block of wood",
        }

        again = _save(service, written("a tiny piece of wood"), article_id="a1")
        assert again.id == first.id
        [card] = repo.store.values()
        assert {o.article_id: o.meaning for o in card.occurrences} == {
            "a1": "a tiny piece of wood",
            "a2": "a little block of wood",
        }

    def test_the_saved_occurrence_comes_first(self, service):
        _save(service, ZUG, article_id="a1", sense=1)
        card = _save(service, ZUG, article_id="a2", sense=1)

        assert card.occurrences[0].article_id == "a2"

    def test_same_meaning_from_the_same_article_replaces_the_occurrence(self, service, repo):
        first = _save(service, ZUG, span_id="s1", sense=1)
        second = _save(service, ZUG, span_id="s9", sense=1)

        [occurrence] = repo.get(first.id).occurrences
        assert occurrence.id == first.occurrences[0].id
        assert occurrence.span_id == "s9"
        assert second.count == 1

    def test_another_meaning_from_the_same_article_is_added(self, service, repo):
        card = _save(service, ZUG, sense=0, subsense=0)
        _save(service, ZUG, sense=1)

        assert repo.get(card.id).count == 2

    def test_a_card_is_the_users_own(self, service, repo):
        _save(service, ZUG, user_id="u1")
        _save(service, ZUG, user_id="u2")

        assert len(repo.store) == 2

    def test_store_failure_raises(self):
        repo = MagicMock()
        repo.find_by_lemma.return_value = []
        repo.save.return_value = False

        with pytest.raises(DomainError):
            _save(VocabularyService(repo), ZUG)


class TestDelete:
    def test_deletes_the_card(self, service, repo):
        card = _save(service, ZUG)
        service.delete("u1", card.id)

        assert repo.store == {}

    def test_another_users_card(self, service, repo):
        card = _save(service, ZUG)

        with pytest.raises(PermissionDeniedError):
            service.delete("u2", card.id)
        assert card.id in repo.store

    def test_not_found(self, service):
        with pytest.raises(NotFoundError):
            service.delete("u1", "missing")

    def test_store_failure_raises(self):
        repo = MagicMock()
        repo.get.return_value = _save(VocabularyService(FakeVocabularyRepository()), ZUG)
        repo.delete.return_value = False

        with pytest.raises(DomainError):
            VocabularyService(repo).delete("u1", "c1")


class TestRemoveOccurrence:
    def test_removes_one(self, service, repo):
        _save(service, ZUG, article_id="a1", sense=1)
        card = _save(service, ZUG, article_id="a2", sense=1)
        service.remove_occurrence("u1", card.occurrences[0].id)

        [left] = repo.get(card.id).occurrences
        assert left.article_id == "a1"

    def test_removing_the_last_deletes_the_card(self, service, repo):
        card = _save(service, ZUG)
        service.remove_occurrence("u1", card.occurrences[0].id)

        assert repo.store == {}

    def test_another_users_occurrence(self, service, repo):
        card = _save(service, ZUG)

        with pytest.raises(PermissionDeniedError):
            service.remove_occurrence("u2", card.occurrences[0].id)
        assert repo.get(card.id).count == 1

    def test_not_found(self, service):
        with pytest.raises(NotFoundError):
            service.remove_occurrence("u1", "missing")


class TestFindCards:
    def test_most_occurrences_first_and_by_article(self, service):
        _save(service, SEE, article_id="a1", entry=0)
        _save(service, ZUG, article_id="a1", sense=1)
        _save(service, ZUG, article_id="a2", sense=1)

        assert [c.lemma for c in service.find_cards("u1")] == ["Zug", "See"]
        # A card that occurred in the article comes whole, with its other occurrences
        [card] = service.find_cards("u1", article_id="a2")
        assert card.lemma == "Zug"
        assert card.count == 2


# ── find_known_words ─────────────────────────────────────


def test_find_known_words_counts_occurrences_by_lemma(service):
    _save(service, BANK, article_id="a1", entry=0)
    _save(service, BANK, article_id="a2", entry=1)
    _save(service, ZUG, article_id="a1", sense=1)

    assert service.find_known_words("u1", "German", "B1") == ["Bank", "Zug"]


def test_asks_for_a1_to_one_level_above_and_at_most_50():
    vocab = MagicMock()
    vocab.find_lemmas.return_value = ["Haus", "Arbeit"]

    assert VocabularyService(vocab).find_known_words("u1", "German", "B1") == ["Haus", "Arbeit"]
    vocab.find_lemmas.assert_called_once_with(
        user_id="u1", language="German", levels=["A1", "A2", "B1", "B2"], limit=50
    )


def test_no_level_asks_for_all_levels():
    vocab = MagicMock()
    VocabularyService(vocab).find_known_words("u1", "German", None)
    assert vocab.find_lemmas.call_args.kwargs["levels"] == ["A1", "A2", "B1", "B2", "C1", "C2"]


def test_no_user_language_or_repository_gives_nothing():
    vocab = MagicMock()
    assert VocabularyService(vocab).find_known_words(None, "German", "B1") == []
    assert VocabularyService(vocab).find_known_words("u1", "", "B1") == []
    assert VocabularyService(None).find_known_words("u1", "German", "B1") == []
    vocab.find_lemmas.assert_not_called()


def test_repository_returning_none_gives_nothing():
    vocab = MagicMock()
    vocab.find_lemmas.return_value = None
    assert VocabularyService(vocab).find_known_words("u1", "German", "B1") == []
