"""Tests for the Mongo vocabulary repository: the stored format, and what save, read and delete do."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import bson
from bson.codec_options import CodecOptions
from pymongo.errors import PyMongoError

from adapter.outbound.mongodb.connection import OCCURRENCES_COLLECTION_NAME, VOCABULARY_CARDS_COLLECTION_NAME
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from domain.model.language import GERMAN
from domain.model.vocabulary import Entry, Form, Occurrence, Origin, Sense, Subsense, VocabularyCard

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _repo() -> tuple[MongoVocabularyRepository, MagicMock, MagicMock]:
    cards, occurrences = MagicMock(), MagicMock()
    db = MagicMock()
    db.__getitem__.side_effect = {VOCABULARY_CARDS_COLLECTION_NAME: cards, OCCURRENCES_COLLECTION_NAME: occurrences}.get
    return MongoVocabularyRepository(db), cards, occurrences


def _card() -> VocabularyCard:
    entry = Entry(
        pos="noun",
        genders=(GERMAN.gender("der"),),
        forms=(Form(name="plural", text="Züge"),),
        senses=(
            Sense(definition="procession", examples=("Ein langer Zug.",), subsenses=(Subsense(definition="train"),)),
            Sense(definition="pull"),
        ),
    )
    card = VocabularyCard(
        user_id="u1",
        language="German",
        lemma="Zug",
        entry=entry,
        level="A2",
        origin=Origin(source="api", url="https://en.wiktionary.org/wiki/Zug", license="CC BY-SA 4.0"),
    )
    card.add(Occurrence(article_id="a1", form="Zug", sentence="Der Zug fährt.", meaning="train", created_at=NOW))
    later = NOW + timedelta(days=1)
    card.add(Occurrence(article_id="a2", form="Zuges", sentence="Des Zuges.", meaning="procession", created_at=later))
    return card


# A card and an occurrence as they are stored. The documents are the domain's dump, so a change to the
# domain changes this format: this test then fails, and the stored documents need moving to the new one.
CARD_DOC = {
    "_id": "c1",
    "user_id": "u1",
    "language": "German",
    "lemma": "Zug",
    "entry": {
        "pos": "noun",
        "genders": [{"name": "masculine", "article": "der"}],
        "phonetics": None,
        "forms": [{"name": "plural", "text": "Züge"}],
        "senses": [
            {
                "definition": "procession",
                "examples": ["Ein langer Zug."],
                "subsenses": [{"definition": "train", "examples": []}],
            }
        ],
    },
    "definition": "procession",
    "level": "A2",
    "origin": {
        "source": "api",
        "pending": False,
        "url": "https://en.wiktionary.org/wiki/Zug",
        "license": "CC BY-SA 4.0",
        "license_url": None,
    },
}
OCCURRENCE_DOC = {
    "_id": "o1",
    "card_id": "c1",
    "user_id": "u1",
    "article_id": "a1",
    "form": "Zug",
    "sentence": "Der Zug fährt.",
    "meaning": "train",
    "related_words": None,
    "span_id": None,
    "created_at": NOW,
}


def _as_stored(doc: dict) -> dict:
    """The document as Mongo keeps it: tuples become arrays."""
    return bson.decode(bson.encode(doc), codec_options=CodecOptions(tz_aware=True))


class TestStoredFormat:
    def test_a_stored_card_reads_and_writes_back_the_same(self):
        repo, cards, occurrences = _repo()
        cards.aggregate.return_value = [{**CARD_DOC, "occurrences": [OCCURRENCE_DOC]}]

        card = repo.get("c1")
        repo.save(card)

        assert card.entry.genders == (GERMAN.gender("der"),)
        assert card.entry.senses[0].subsenses[0].definition == "train"
        assert card.occurrences[0].meaning == "train"
        assert _as_stored(cards.replace_one.call_args.args[1]) == CARD_DOC
        [writes] = occurrences.bulk_write.call_args.args
        assert _as_stored(writes[0]._doc) == OCCURRENCE_DOC


class TestSave:
    def test_writes_the_card_without_its_occurrences(self):
        repo, cards, _ = _repo()
        card = _card()

        assert repo.save(card)

        query, doc = cards.replace_one.call_args.args
        assert query == {"_id": card.id}
        assert doc["_id"] == card.id
        assert "occurrences" not in doc
        assert doc["definition"] == "procession"  # the first sense, for the unique index
        assert doc["entry"]["genders"] == ({"name": "masculine", "article": "der"},)
        assert cards.replace_one.call_args.kwargs == {"upsert": True}

    def test_writes_each_occurrence_with_its_card_and_user(self):
        repo, _, occurrences = _repo()
        card = _card()

        repo.save(card)

        [writes] = occurrences.bulk_write.call_args.args
        docs = {w._doc["_id"]: w._doc for w in writes}
        assert set(docs) == {o.id for o in card.occurrences}
        for doc in docs.values():
            assert doc["card_id"] == card.id
            assert doc["user_id"] == "u1"

    def test_deletes_the_occurrences_no_longer_on_the_card(self):
        repo, _, occurrences = _repo()
        card = _card()
        removed = card.occurrences[0].id
        card.remove(removed)

        repo.save(card)

        occurrences.delete_many.assert_called_once_with(
            {"card_id": card.id, "_id": {"$nin": [o.id for o in card.occurrences]}}
        )

    def test_store_failure_returns_false(self):
        repo, cards, _ = _repo()
        cards.replace_one.side_effect = PyMongoError("down")

        assert repo.save(_card()) is False


def _joined(card: VocabularyCard) -> dict:
    """The card's documents as the $lookup in the read returns them, oldest occurrence first."""
    repo, cards, occurrences = _repo()
    repo.save(card)
    doc = cards.replace_one.call_args.args[1]
    [writes] = occurrences.bulk_write.call_args.args
    joined = sorted((w._doc for w in writes), key=lambda o: o["created_at"])
    return {**doc, "occurrences": joined, "count": len(joined)}


class TestRead:
    def test_a_card_reads_back_as_it_was_saved(self):
        card = _card()
        repo, cards, _ = _repo()
        cards.aggregate.return_value = [_joined(card)]

        read = repo.get(card.id)

        assert read.model_dump() == card.model_dump()
        assert [o.article_id for o in read.occurrences] == ["a2", "a1"]  # newest first

    def test_cards_of_an_article(self):
        repo, cards, occurrences = _repo()
        occurrences.distinct.return_value = ["c1", "c2"]
        cards.aggregate.return_value = []

        repo.find_cards("u1", article_id="a1")

        occurrences.distinct.assert_called_once_with("card_id", {"user_id": "u1", "article_id": "a1"})
        match = cards.aggregate.call_args.args[0][0]["$match"]
        assert match == {"user_id": "u1", "_id": {"$in": ["c1", "c2"]}}

    def test_get_by_occurrence_reads_its_card(self):
        card = _card()
        repo, cards, occurrences = _repo()
        occurrences.find_one.return_value = {"_id": "o1", "card_id": card.id}
        cards.aggregate.return_value = [_joined(card)]

        assert repo.get_by_occurrence("o1").id == card.id
        assert cards.aggregate.call_args.args[0][0]["$match"] == {"_id": card.id}


class TestDelete:
    def test_deletes_the_card_and_its_occurrences(self):
        repo, cards, occurrences = _repo()
        cards.delete_one.return_value.deleted_count = 1

        assert repo.delete("c1")

        cards.delete_one.assert_called_once_with({"_id": "c1"})
        occurrences.delete_many.assert_called_once_with({"card_id": "c1"})

    def test_a_card_not_found_leaves_the_occurrences(self):
        repo, cards, occurrences = _repo()
        cards.delete_one.return_value.deleted_count = 0

        assert repo.delete("c1") is False
        occurrences.delete_many.assert_not_called()
