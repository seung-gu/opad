"""Models at the edge of the vocabulary API.

Tests for:
- WordLookup: the search response, which the web sends back to save; its index must point into the word
- VocabularyRequest: the save request
- SavedWordResponse: a saved word as the API gives it, without the user id
- VocabularyCardResponse: a card as the API gives it, the word once and its saved words without it
"""

import pytest
from pydantic import ValidationError

from adapter.inbound.api.models.vocabulary import SavedWordResponse, VocabularyCardResponse, VocabularyRequest
from domain.model.vocabulary import (
    Entry,
    MeaningIndex,
    Origin,
    SavedWord,
    Sense,
    Subsense,
    Word,
    WordLookup,
    group_cards,
)

ZUG = Word(
    language="German",
    lemma="Zug",
    entries=(
        Entry(
            pos="noun",
            senses=(
                Sense(definition="procession", subsenses=(Subsense(definition="train"),)),
                Sense(definition="move in a game"),
            ),
        ),
    ),
    origin=Origin(source="api"),
)


class TestWordLookup:
    def test_entry_sense_and_meaning(self):
        lookup = WordLookup(word=ZUG, index=MeaningIndex(sense=0, subsense=0))

        assert lookup.entry == ZUG.entries[0]
        assert lookup.sense == ZUG.entries[0].senses[0]
        assert lookup.meaning == Subsense(definition="train")
        assert WordLookup(word=ZUG, index=MeaningIndex(sense=1)).meaning.definition == "move in a game"

    def test_index_defaults_to_the_first_sense(self):
        assert WordLookup(word=ZUG).meaning.definition == "procession"

    @pytest.mark.parametrize(
        "index",
        [
            {"entry": 1},
            {"entry": -1},
            {"sense": 2},
            {"sense": 1, "subsense": 0},
            {"sense": 0, "subsense": 1},
        ],
    )
    def test_an_index_outside_the_word_is_rejected(self, index):
        with pytest.raises(ValidationError):
            WordLookup(word=ZUG, index=MeaningIndex(**index))

    def test_a_word_without_entries_is_rejected(self):
        with pytest.raises(ValidationError):
            WordLookup(word=ZUG.model_copy(update={"entries": ()}))

    def test_round_trips_through_json(self):
        lookup = WordLookup(word=ZUG, index=MeaningIndex(subsense=0), related_words=["Zug"], level="A1")

        assert WordLookup.model_validate_json(lookup.model_dump_json()) == lookup


class TestVocabularyRequest:
    REQUEST = {"article_id": "a1", "form": "Zug", "sentence": "Du bist am Zug.", "span_id": "vocab-3"}

    def test_takes_the_search_response_as_it_came(self):
        lookup = WordLookup(word=ZUG, index=MeaningIndex(sense=1))
        request = VocabularyRequest.model_validate({**self.REQUEST, "lookup": lookup.model_dump(mode="json")})

        assert request.lookup == lookup
        assert request.span_id == "vocab-3"

    def test_needs_the_lookup(self):
        with pytest.raises(ValidationError):
            VocabularyRequest.model_validate(self.REQUEST)

    @pytest.mark.parametrize("span_id", [None, ""])
    def test_needs_the_place_in_the_article(self, span_id):
        lookup = WordLookup(word=ZUG).model_dump(mode="json")
        with pytest.raises(ValidationError):
            VocabularyRequest.model_validate({**self.REQUEST, "lookup": lookup, "span_id": span_id})


def _word(**fields) -> SavedWord:
    return SavedWord(
        **{
            "user_id": "u1",
            "language": "German",
            "article_id": "a1",
            "span_id": "s1",
            "form": "Zuges",
            "sentence": "Der Zug.",
            "lemma": "Zug",
            "entry": ZUG.entries[0],
            "sense": "procession",
            "subsense": "train",
            "related_words": ["Zuges"],
            "level": "A1",
            "origin": ZUG.origin,
            **fields,
        }
    )


class TestSavedWordResponse:
    def test_a_saved_word_without_its_user(self):
        word = _word()

        data = SavedWordResponse.from_word(word).model_dump(mode="json")

        assert "user_id" not in data
        assert data["id"] == word.id
        assert (data["lemma"], data["language"], data["level"]) == ("Zug", "German", "A1")
        assert data["entry"]["senses"][0]["subsenses"] == [{"definition": "train", "examples": []}]
        assert data["origin"]["source"] == "api"
        assert (data["sense"], data["subsense"]) == ("procession", "train")
        assert (data["article_id"], data["span_id"], data["form"]) == ("a1", "s1", "Zuges")
        assert data["related_words"] == ["Zuges"]


class TestVocabularyCardResponse:
    def test_a_card_with_its_saved_words(self):
        first = _word(article_id="a1")
        last = _word(article_id="a2", sense="move in a game", subsense=None, level="B1")
        [card] = group_cards([first, last])

        data = VocabularyCardResponse.from_card(card).model_dump(mode="json")

        assert "user_id" not in data
        assert data["id"] == card.id
        assert (data["lemma"], data["language"], data["level"]) == ("Zug", "German", card.level)
        assert data["entry"]["senses"][0]["subsenses"] == [{"definition": "train", "examples": []}]
        assert data["origin"]["source"] == "api"
        assert [word["id"] for word in data["words"]] == [word.id for word in card.words]
        by_article = {word["article_id"]: word for word in data["words"]}
        assert (by_article["a1"]["sense"], by_article["a1"]["subsense"]) == ("procession", "train")
        assert (by_article["a2"]["sense"], by_article["a2"]["subsense"]) == ("move in a game", None)
        assert set(by_article["a1"]) == {"id", "article_id", "sentence", "sense", "subsense", "created_at"}
