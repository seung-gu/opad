"""Vocabulary domain: values and entities, and what a vocabulary card does with its occurrences."""

import pytest
from pydantic import ValidationError

from domain.model.errors import PermissionDeniedError
from domain.model.vocabulary import (
    Entry,
    Occurrence,
    Origin,
    Sense,
    Subsense,
    VocabularyCard,
    first_definition,
)

ZUG = Entry(
    pos="noun",
    senses=(
        Sense(definition="procession", subsenses=(Subsense(definition="train"),)),
        Sense(definition="move in a game"),
    ),
)


def _card(**fields) -> VocabularyCard:
    return VocabularyCard(
        **{
            "user_id": "u1",
            "language": "German",
            "lemma": "Zug",
            "entry": ZUG,
            "origin": Origin(source="api"),
            **fields,
        }
    )


def _occurrence(**fields) -> Occurrence:
    return Occurrence(**{"article_id": "a1", "form": "Zug", "sentence": "Der Zug.", "meaning": "train", **fields})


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
        one = _occurrence()
        assert one.id
        assert _occurrence(id=one.id, sentence="Another sentence.") == one
        assert _occurrence() != one
        assert len({one, _occurrence(id=one.id)}) == 1

        one.sentence = "Changed."  # an entity changes
        assert one.sentence == "Changed."


API = Origin(source="api")
LLM = Origin(source="llm")


class TestMatches:
    def test_same_part_of_speech_and_first_sense(self):
        card = _card()
        assert card.matches(Entry(pos="noun", senses=(Sense(definition="procession"),)), API)

    def test_another_entry_of_the_same_word(self):
        card = _card()
        assert not card.matches(Entry(pos="noun", senses=(Sense(definition="draught of air"),)), API)
        assert not card.matches(Entry(pos="verb", senses=ZUG.senses), API)

    def test_the_llm_words_of_a_lemma_are_one_card_per_part_of_speech(self):
        # The LLM writes the meaning in other words each time
        card = _card(entry=Entry(pos="noun", senses=(Sense(definition="a small wooden toy"),)), origin=LLM)
        assert card.matches(Entry(pos="noun", senses=(Sense(definition="a toy made of wood"),)), LLM)
        assert not card.matches(Entry(pos="verb", senses=(Sense(definition="a toy made of wood"),)), LLM)

    def test_a_dictionary_entry_is_not_an_llm_card(self):
        card = _card(entry=Entry(pos="noun", senses=(Sense(definition="a small wooden toy"),)), origin=LLM)
        assert not card.matches(Entry(pos="noun", senses=(Sense(definition="toy"),)), API)

    def test_first_definition(self):
        assert first_definition(ZUG) == "procession"
        assert first_definition(Entry()) is None


class TestOccurrences:
    def test_add_puts_the_newest_first(self):
        card = _card()
        first = _occurrence(article_id="a1")
        second = _occurrence(article_id="a2")
        card.add(first)
        card.add(second)

        assert card.occurrences == [second, first]
        assert card.count == 2

    def test_same_meaning_in_the_same_article_replaces_it_keeping_its_id(self):
        card = _card()
        first = _occurrence(span_id="s1")
        card.add(first)
        card.add(_occurrence(span_id="s9", sentence="Der Zug fährt."))

        [only] = card.occurrences
        assert only.id == first.id
        assert (only.span_id, only.sentence) == ("s9", "Der Zug fährt.")

    def test_another_meaning_in_the_same_article_is_added(self):
        card = _card()
        card.add(_occurrence(meaning="train"))
        card.add(_occurrence(meaning="procession"))

        assert [o.meaning for o in card.occurrences] == ["procession", "train"]

    def test_on_an_llm_card_the_same_article_replaces_it_in_other_words(self):
        card = _card(origin=Origin(source="llm"))
        first = _occurrence(meaning="a small wooden block")
        card.add(first)
        card.add(_occurrence(meaning="a little block of wood"))

        [only] = card.occurrences
        assert only.id == first.id
        assert only.meaning == "a little block of wood"

    def test_remove(self):
        card = _card()
        keep, drop = _occurrence(article_id="a1"), _occurrence(article_id="a2")
        card.add(keep)
        card.add(drop)
        card.remove(drop.id)

        assert card.occurrences == [keep]

    def test_check_ownership(self):
        card = _card()
        card.check_ownership("u1")
        with pytest.raises(PermissionDeniedError):
            card.check_ownership("u2")
