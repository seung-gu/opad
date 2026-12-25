"""VocabularyService: saving looked-up words, the cards made of them, deleting them, and the words a learner knows."""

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


def _save(service, word: Word, article_id: str = "a1", user_id: str = "u1", span_id: str = "s1", **index):
    lookup = WordLookup(word=word, index=MeaningIndex(**index), related_words=[word.lemma], level="A2")
    return service.save(user_id, lookup, article_id, word.lemma, f"Ein Satz mit {word.lemma}.", span_id)


def _save_outside(service, word: Word, sentence: str, user_id: str = "u1", **index):
    """Saves a word met outside OPAD, e.g. in a book: it has a sentence but no article."""
    lookup = WordLookup(word=word, index=MeaningIndex(**index))
    return service.save(user_id, lookup, None, word.lemma, sentence, None)


def _written(definition: str, pos: str = "noun") -> Word:
    """A word not in the dictionary: the LLM writes its meaning in other words each time."""
    entry = Entry(pos=pos, senses=(Sense(definition=definition),))
    return Word(language="German", lemma="Klötzchen", entries=(entry,), origin=Origin(source="llm"))


@pytest.fixture
def repo():
    return FakeVocabularyRepository()


@pytest.fixture
def service(repo):
    return VocabularyService(repo)


class TestSave:
    def test_a_saved_word_holds_the_entry_the_sense_and_the_place(self, service, repo):
        word = _save(service, BANK, entry=1)

        assert repo.get(word.id) == word
        assert (word.user_id, word.language, word.lemma, word.level, word.origin) == (
            "u1",
            "German",
            "Bank",
            "A2",
            ORIGIN,
        )
        assert word.entry == BANK.entries[1]
        assert (word.sense, word.subsense) == ("financial institution", None)
        assert (word.article_id, word.span_id, word.form) == ("a1", "s1", "Bank")
        assert word.sentence == "Ein Satz mit Bank."
        assert word.related_words == ["Bank"]

    def test_a_subsense_is_saved_with_its_sense(self, service):
        word = _save(service, ZUG, sense=0, subsense=0)

        assert (word.sense, word.subsense) == ("something pulled along", "train")
        assert word.meaning == "train"

    def test_the_same_place_again_replaces_the_word_keeping_its_id(self, service, repo):
        first = _save(service, BANK, span_id="s1", entry=0)
        second = _save(service, BANK, span_id="s1", entry=1)

        assert second.id == first.id
        [stored] = repo.store.values()
        assert stored.sense == "financial institution"
        assert stored.entry == BANK.entries[1]

    def test_the_same_sense_at_another_place_of_the_article_is_another_word(self, service, repo):
        first = _save(service, ZUG, span_id="s1", sense=1)
        second = _save(service, ZUG, span_id="s9", sense=1)

        assert second.id != first.id
        assert len(repo.store) == 2

    def test_the_same_span_of_another_article_or_user_is_another_word(self, service, repo):
        _save(service, ZUG, article_id="a1", user_id="u1")
        _save(service, ZUG, article_id="a2", user_id="u1")
        _save(service, ZUG, article_id="a1", user_id="u2")

        assert len(repo.store) == 3

    def test_a_word_met_outside_opad_is_saved_with_its_sentence_and_no_article(self, service, repo):
        word = _save_outside(service, ZUG, "Der Zug kommt.", sense=1)

        assert repo.get(word.id) == word
        assert (word.article_id, word.span_id) == (None, None)
        assert (word.form, word.sentence, word.sense) == ("Zug", "Der Zug kommt.", "procession")

    def test_outside_opad_the_same_sentence_again_replaces_the_word_keeping_its_id(self, service, repo):
        first = _save_outside(service, ZUG, "Der Zug kommt.", sense=0)
        second = _save_outside(service, ZUG, "Der Zug kommt.", sense=1)

        assert second.id == first.id
        [stored] = repo.store.values()
        assert stored.sense == "procession"

    def test_outside_opad_two_parts_of_one_verb_in_a_sentence_are_one_word(self, service, repo):
        prepare = ZUG.model_copy(update={"lemma": "sich vorbereiten"})
        sentence = "Ich bereite mich auf die Prüfung vor."
        for part in ("bereite", "vor"):
            service.save("u1", WordLookup(word=prepare), None, part, sentence, None)

        [stored] = repo.store.values()
        assert stored.form == "vor"

    def test_outside_opad_another_sentence_word_or_user_is_another_word(self, service, repo):
        sentence = "Der Zug hält an der Bank."
        _save_outside(service, ZUG, sentence)
        _save_outside(service, BANK, sentence)
        _save_outside(service, ZUG, "Der Zug kommt.")
        _save_outside(service, ZUG, sentence, user_id="u2")

        assert len(repo.store) == 4

    def test_the_same_sentence_in_an_article_and_outside_opad_is_two_words_of_one_card(self, service, repo):
        in_article = _save(service, ZUG)
        outside = _save_outside(service, ZUG, in_article.sentence)

        assert len(repo.store) == 2
        [card] = service.find_cards("u1")
        assert [word.id for word in card.words] == [outside.id, in_article.id]

    def test_store_failure_raises(self):
        repo = MagicMock()
        repo.find_duplicate.return_value = None
        repo.save.return_value = False

        with pytest.raises(DomainError):
            _save(VocabularyService(repo), ZUG)


class TestFindWords:
    def test_the_words_of_the_article_newest_first(self, service):
        first = _save(service, ZUG, article_id="a1", span_id="s1")
        _save(service, SEE, article_id="a2", span_id="s1")
        last = _save(service, BANK, article_id="a1", span_id="s2")
        _save(service, BANK, article_id="a1", user_id="u2")

        assert service.find_words("u1", "a1") == [last, first]


class TestFindCards:
    def test_bank_two_entries_are_two_cards_with_their_own_forms(self, service):
        _save(service, BANK, article_id="a1", entry=0)
        _save(service, BANK, article_id="a2", entry=1)

        cards = service.find_cards("u1")

        assert sorted(card.entry.forms[0].text for card in cards) == ["Banken", "Bänke"]

    def test_see_two_entries_are_two_cards_with_their_own_gender(self, service):
        _save(service, SEE, span_id="s1", entry=0)
        _save(service, SEE, span_id="s2", entry=1)

        cards = service.find_cards("u1")

        assert sorted(card.entry.genders[0].article for card in cards) == ["der", "die"]

    def test_zug_a_subsense_and_a_sense_of_one_entry_are_one_card(self, service):
        _save(service, ZUG, article_id="a1", sense=0, subsense=0)
        _save(service, ZUG, article_id="a2", sense=1)

        [card] = service.find_cards("u1")

        assert {word.article_id: word.meaning for word in card.words} == {"a1": "train", "a2": "procession"}

    def test_by_sense_each_sense_of_an_entry_is_a_card(self, service):
        _save(service, ZUG, article_id="a1", sense=0, subsense=0)
        _save(service, ZUG, article_id="a2", sense=0)
        _save(service, ZUG, article_id="a3", sense=1)

        cards = service.find_cards("u1", unit="sense")

        assert [[word.article_id for word in card.words] for card in cards] == [["a2", "a1"], ["a3"]]

    def test_a_word_the_llm_wrote_twice_is_one_card(self, service):
        _save(service, _written("a small wooden block"), article_id="a1")
        _save(service, _written("a little block of wood"), article_id="a2")

        [card] = service.find_cards("u1")

        assert {word.article_id: word.meaning for word in card.words} == {
            "a1": "a small wooden block",
            "a2": "a little block of wood",
        }

    def test_most_saved_first_then_by_lemma(self, service):
        _save(service, SEE, article_id="a1", span_id="s1")
        _save(service, BANK, article_id="a1", span_id="s2")
        _save(service, ZUG, article_id="a1", span_id="s3", sense=1)
        _save(service, ZUG, article_id="a2", span_id="s3", sense=1)

        assert [card.lemma for card in service.find_cards("u1")] == ["Zug", "Bank", "See"]

    def test_of_a_language_and_the_users_own(self, service):
        english = Word(language="English", lemma="bank", entries=BANK.entries, origin=ORIGIN)
        _save(service, BANK, span_id="s1")
        _save(service, english, span_id="s2")
        _save(service, ZUG, user_id="u2")

        assert [card.lemma for card in service.find_cards("u1")] == ["Bank", "bank"]
        assert [card.lemma for card in service.find_cards("u1", language="English")] == ["bank"]

    def test_skip_and_limit_and_a_limit_of_zero_for_all(self, service):
        _save(service, BANK, span_id="s1")
        _save(service, SEE, span_id="s2")
        _save(service, ZUG, span_id="s3")

        assert [card.lemma for card in service.find_cards("u1", skip=1, limit=1)] == ["See"]
        assert len(service.find_cards("u1", limit=0)) == 3


class TestDeleteWord:
    def test_deletes_the_one_word(self, service, repo):
        keep = _save(service, ZUG, article_id="a1")
        drop = _save(service, ZUG, article_id="a2")
        service.delete_word("u1", drop.id)

        assert list(repo.store) == [keep.id]

    def test_another_users_word(self, service, repo):
        word = _save(service, ZUG)

        with pytest.raises(PermissionDeniedError):
            service.delete_word("u2", word.id)
        assert word.id in repo.store

    def test_not_found(self, service):
        with pytest.raises(NotFoundError):
            service.delete_word("u1", "missing")

    def test_store_failure_raises(self):
        repo = MagicMock()
        repo.get.return_value = _save(VocabularyService(FakeVocabularyRepository()), ZUG)
        repo.delete.return_value = False

        with pytest.raises(DomainError):
            VocabularyService(repo).delete_word("u1", "w1")


class TestDeleteCard:
    def test_deletes_every_word_of_the_card_and_no_other(self, service, repo):
        first = _save(service, BANK, article_id="a1", entry=0)
        _save(service, BANK, article_id="a2", entry=0)
        money = _save(service, BANK, article_id="a3", entry=1)
        zug = _save(service, ZUG, article_id="a1", span_id="s2")
        other_user = _save(service, BANK, article_id="a1", user_id="u2", entry=0)

        service.delete_card("u1", first.id)

        assert set(repo.store) == {money.id, zug.id, other_user.id}

    def test_any_word_of_the_card_tells_the_card(self, service, repo):
        _save(service, ZUG, article_id="a1", sense=1)
        newest = _save(service, ZUG, article_id="a2", sense=0, subsense=0)

        service.delete_card("u1", newest.id)

        assert repo.store == {}

    def test_by_sense_only_the_words_of_that_sense(self, service, repo):
        train = _save(service, ZUG, article_id="a1", sense=0, subsense=0)
        procession = _save(service, ZUG, article_id="a2", sense=1)

        service.delete_card("u1", train.id, unit="sense")

        assert list(repo.store) == [procession.id]

    def test_an_llm_card(self, service, repo):
        first = _save(service, _written("a small wooden block"), article_id="a1")
        _save(service, _written("a little block of wood"), article_id="a2")
        verb = _save(service, _written("to stack blocks", pos="verb"), article_id="a3")

        service.delete_card("u1", first.id)

        assert list(repo.store) == [verb.id]

    def test_another_users_card(self, service, repo):
        word = _save(service, ZUG)

        with pytest.raises(PermissionDeniedError):
            service.delete_card("u2", word.id)
        assert word.id in repo.store

    def test_not_found(self, service):
        with pytest.raises(NotFoundError):
            service.delete_card("u1", "missing")

    def test_store_failure_raises(self):
        word = _save(VocabularyService(FakeVocabularyRepository()), ZUG)
        repo = MagicMock()
        repo.get.return_value = word
        repo.find.return_value = [word]
        repo.delete.return_value = False

        with pytest.raises(DomainError):
            VocabularyService(repo).delete_card("u1", word.id)


# ── find_known_words ─────────────────────────────────────


def test_find_known_words_counts_saved_words_by_lemma(service):
    _save(service, BANK, article_id="a1", entry=0)
    _save(service, BANK, article_id="a2", entry=1)
    _save(service, ZUG, article_id="a1", span_id="s2", sense=1)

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
