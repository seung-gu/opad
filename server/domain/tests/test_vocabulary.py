"""Vocabulary domain: values and entities, a saved word, and the cards made of saved words."""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from domain.model.errors import PermissionDeniedError
from domain.model.vocabulary import (
    Entry,
    Origin,
    SavedWord,
    Sense,
    Subsense,
    first_definition,
    group_cards,
)

ZUG = Entry(
    pos="noun",
    senses=(
        Sense(definition="procession", subsenses=(Subsense(definition="train"),)),
        Sense(definition="move in a game"),
    ),
)
API = Origin(source="api")
LLM = Origin(source="llm")
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _word(**fields) -> SavedWord:
    return SavedWord(
        **{
            "user_id": "u1",
            "language": "German",
            "article_id": "a1",
            "span_id": "vocab-1",
            "form": "Zug",
            "sentence": "Der Zug.",
            "lemma": "Zug",
            "entry": ZUG,
            "sense": "procession",
            "origin": API,
            **fields,
        }
    )


class TestValuesAndEntities:
    def test_a_value_cannot_change_and_equals_another_with_the_same_fields(self):
        with pytest.raises(ValidationError):
            ZUG.pos = "verb"
        with pytest.raises(AttributeError):
            ZUG.senses.append(Sense(definition="x"))  # lists of a value are tuples

        same = Entry(pos="noun", senses=tuple(ZUG.senses))
        assert same == ZUG
        assert hash(same) == hash(ZUG)

    def test_a_value_list_given_as_a_list_becomes_a_tuple(self):
        entry = Entry(senses=[Sense(definition="a", examples=["x"])])
        assert entry.senses == (Sense(definition="a", examples=("x",)),)

    def test_an_entity_is_who_it_is(self):
        one = _word()
        assert one.id
        assert _word(id=one.id, sentence="Another sentence.") == one
        assert _word() != one
        assert len({one, _word(id=one.id)}) == 1

        one.sentence = "Changed."  # an entity changes
        assert one.sentence == "Changed."


class TestSavedWord:
    def test_meaning_is_the_subsense_when_it_has_one(self):
        assert _word(sense="procession").meaning == "procession"
        assert _word(sense="procession", subsense="train").meaning == "train"

    def test_check_ownership(self):
        word = _word()
        word.check_ownership("u1")
        with pytest.raises(PermissionDeniedError):
            word.check_ownership("u2")

    def test_first_definition(self):
        assert first_definition(ZUG) == "procession"
        assert first_definition(Entry()) is None


class TestCardKey:
    def test_same_part_of_speech_and_first_sense_is_the_same_card(self):
        other_sense = _word(sense="move in a game", article_id="a2")
        assert _word().card_key() == other_sense.card_key()

    def test_another_entry_of_the_same_word_is_another_card(self):
        draught = Entry(pos="noun", senses=(Sense(definition="draught of air"),))
        verb = Entry(pos="verb", senses=ZUG.senses)
        assert _word().card_key() != _word(entry=draught, sense="draught of air").card_key()
        assert _word().card_key() != _word(entry=verb).card_key()

    def test_another_lemma_or_language_is_another_card(self):
        assert _word().card_key() != _word(lemma="Züge").card_key()
        assert _word().card_key() != _word(language="English").card_key()

    def test_by_sense_another_sense_is_another_card_and_its_subsense_is_not(self):
        procession = _word(sense="procession")
        train = _word(sense="procession", subsense="train")
        move = _word(sense="move in a game")

        assert procession.card_key("sense") == train.card_key("sense")
        assert procession.card_key("sense") != move.card_key("sense")

    def test_the_llm_words_of_a_lemma_are_one_card_per_part_of_speech(self):
        # The LLM writes the meaning in other words each time
        one = _word(entry=Entry(pos="noun", senses=(Sense(definition="a small wooden toy"),)), origin=LLM)
        other = _word(entry=Entry(pos="noun", senses=(Sense(definition="a toy made of wood"),)), origin=LLM)
        verb = _word(entry=Entry(pos="verb", senses=(Sense(definition="a toy made of wood"),)), origin=LLM)

        for unit in ("entry", "sense"):
            assert one.card_key(unit) == other.card_key(unit)
            assert one.card_key(unit) != verb.card_key(unit)

    def test_a_dictionary_word_is_not_on_the_llm_card(self):
        entry = Entry(pos="noun", senses=(Sense(definition="toy"),))
        assert _word(entry=entry, origin=LLM).card_key() != _word(entry=entry, origin=API).card_key()


class TestGroupCards:
    def test_the_words_of_an_entry_are_one_card_newest_first(self):
        first = _word(article_id="a1", created_at=NOW)
        second = _word(article_id="a2", sense="move in a game", created_at=NOW + timedelta(days=1))

        [card] = group_cards([first, second])

        assert card.words == (second, first)
        assert card.count == 2
        assert (card.language, card.lemma) == ("German", "Zug")

    def test_by_sense_each_sense_is_a_card(self):
        procession = _word(sense="procession", created_at=NOW)
        train = _word(sense="procession", subsense="train", created_at=NOW + timedelta(days=1))
        move = _word(sense="move in a game", created_at=NOW + timedelta(days=2))

        cards = group_cards([procession, train, move], "sense")

        assert [card.words for card in cards] == [(move,), (train, procession)]

    def test_another_entry_is_another_card(self):
        draught = Entry(pos="noun", senses=(Sense(definition="draught of air"),))
        cards = group_cards([_word(), _word(entry=draught, sense="draught of air")])

        assert len(cards) == 2

    def test_a_card_has_the_newest_entry_and_the_oldest_level_and_id(self):
        # The dictionary added a sense between the two saves
        longer = Entry(pos="noun", senses=(*ZUG.senses, Sense(definition="draught of air")))
        first = _word(level="A2", created_at=NOW)
        last = _word(entry=longer, level="B1", origin=Origin(source="api", url="u"), created_at=NOW + timedelta(days=1))

        [card] = group_cards([first, last])

        assert card.entry == longer
        assert card.origin.url == "u"
        assert card.level == "A2"
        assert card.id == first.id

    def test_no_words_no_cards(self):
        assert group_cards([]) == []
