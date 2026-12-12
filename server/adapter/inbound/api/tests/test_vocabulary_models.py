"""Models at the edge of the vocabulary API.

Tests for:
- WordLookup: the search response, which the web sends back to save; its index must point into the word
- VocabularyRequest: the save request
- VocabularyCardResponse: a card as the API gives it, without the user id
"""

import pytest
from pydantic import ValidationError

from adapter.inbound.api.models.vocabulary import VocabularyCardResponse, VocabularyRequest
from domain.model.vocabulary import (
    Entry,
    MeaningIndex,
    Occurrence,
    Origin,
    Sense,
    Subsense,
    VocabularyCard,
    Word,
    WordLookup,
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
    def test_entry_and_meaning(self):
        lookup = WordLookup(word=ZUG, index=MeaningIndex(sense=0, subsense=0))

        assert lookup.entry == ZUG.entries[0]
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
    def test_takes_the_search_response_as_it_came(self):
        lookup = WordLookup(word=ZUG, index=MeaningIndex(sense=1))
        request = VocabularyRequest.model_validate(
            {
                "lookup": lookup.model_dump(mode="json"),
                "article_id": "a1",
                "form": "Zug",
                "sentence": "Du bist am Zug.",
            }
        )

        assert request.lookup == lookup
        assert request.span_id is None

    def test_needs_the_lookup(self):
        with pytest.raises(ValidationError):
            VocabularyRequest.model_validate({"article_id": "a1", "form": "Zug", "sentence": "s"})


class TestVocabularyCardResponse:
    def test_a_card_without_its_user(self):
        card = VocabularyCard(
            user_id="u1", language="German", lemma="Zug", entry=ZUG.entries[0], level="A1", origin=ZUG.origin
        )
        card.add(Occurrence(article_id="a1", form="Zug", sentence="Der Zug.", meaning="train", span_id="s1"))

        data = VocabularyCardResponse.from_card(card).model_dump(mode="json")

        assert "user_id" not in data
        assert data["id"] == card.id
        assert (data["lemma"], data["language"], data["level"]) == ("Zug", "German", "A1")
        assert data["entry"]["senses"][0]["subsenses"] == [{"definition": "train", "examples": []}]
        assert data["origin"]["source"] == "api"
        [occurrence] = data["occurrences"]
        assert occurrence["id"] == card.occurrences[0].id
        assert (occurrence["article_id"], occurrence["meaning"], occurrence["span_id"]) == ("a1", "train", "s1")
