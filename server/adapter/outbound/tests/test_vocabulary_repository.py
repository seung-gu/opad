"""Tests for the Mongo vocabulary repository: the stored format, and what save, read and delete do."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import bson
from bson.codec_options import CodecOptions
from pymongo.errors import PyMongoError

from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from domain.model.language import GERMAN
from domain.model.vocabulary import Entry, Form, Origin, SavedWord, Sense, Subsense

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _repo() -> tuple[MongoVocabularyRepository, MagicMock]:
    words = MagicMock()
    db = MagicMock()
    db.__getitem__.return_value = words
    return MongoVocabularyRepository(db), words


def _word() -> SavedWord:
    entry = Entry(
        pos="noun",
        genders=(GERMAN.gender("der"),),
        forms=(Form(name="plural", text="Züge"),),
        senses=(
            Sense(definition="procession", examples=("Ein langer Zug.",), subsenses=(Subsense(definition="train"),)),
            Sense(definition="pull"),
        ),
    )
    return SavedWord(
        id="w1",
        user_id="u1",
        language="German",
        article_id="a1",
        span_id="vocab-7",
        form="Zug",
        sentence="Der Zug fährt.",
        lemma="Zug",
        entry=entry,
        sense="procession",
        subsense="train",
        related_words=["Zug"],
        level="A2",
        origin=Origin(source="api", url="https://en.wiktionary.org/wiki/Zug", license="CC BY-SA 4.0"),
        created_at=NOW,
    )


# A saved word as it is stored. The document is the domain's dump, so a change to the domain changes
# this format: this test then fails, and the stored documents need moving to the new one.
WORD_DOC = {
    "_id": "w1",
    "user_id": "u1",
    "language": "German",
    "article_id": "a1",
    "span_id": "vocab-7",
    "form": "Zug",
    "sentence": "Der Zug fährt.",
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
            },
            {"definition": "pull", "examples": [], "subsenses": []},
        ],
    },
    "sense": "procession",
    "subsense": "train",
    "related_words": ["Zug"],
    "level": "A2",
    "origin": {
        "source": "api",
        "url": "https://en.wiktionary.org/wiki/Zug",
        "license": "CC BY-SA 4.0",
        "license_url": None,
    },
    "created_at": NOW,
}


def _as_stored(doc: dict) -> dict:
    """The document as Mongo keeps it: tuples become arrays."""
    return bson.decode(bson.encode(doc), codec_options=CodecOptions(tz_aware=True))


class TestStoredFormat:
    def test_a_saved_word_is_stored_as_its_document(self):
        repo, words = _repo()

        assert repo.save(_word())

        query, doc = words.replace_one.call_args.args
        assert query == {"_id": "w1"}
        assert _as_stored(doc) == WORD_DOC
        assert words.replace_one.call_args.kwargs == {"upsert": True}

    def test_a_stored_document_reads_back_as_the_saved_word(self):
        repo, words = _repo()
        words.find_one.return_value = WORD_DOC

        read = repo.get("w1")

        words.find_one.assert_called_once_with({"_id": "w1"})
        assert read.model_dump() == _word().model_dump()


class TestIndexes:
    def test_one_word_per_place_for_the_words_with_a_span(self):
        repo, words = _repo()

        assert repo.ensure_indexes()

        place, lemma = words.create_index.call_args_list
        assert place.args == ([("user_id", 1), ("article_id", 1), ("span_id", 1)],)
        assert place.kwargs == {
            "name": "idx_word_place",
            "unique": True,
            "partialFilterExpression": {"span_id": {"$type": "string"}},
        }
        assert lemma.args == ([("user_id", 1), ("language", 1), ("lemma", 1)],)


class TestRead:
    def test_the_duplicate_of_a_word_in_an_article_is_at_the_same_place(self):
        repo, words = _repo()
        words.find_one.return_value = WORD_DOC

        assert repo.find_duplicate(_word()).id == "w1"
        words.find_one.assert_called_once_with({"user_id": "u1", "article_id": "a1", "span_id": "vocab-7"})

    def test_the_duplicate_of_a_word_met_outside_opad_has_the_same_lemma_and_sentence(self):
        repo, words = _repo()
        words.find_one.return_value = {**WORD_DOC, "article_id": None, "span_id": None}

        outside = _word().model_copy(update={"article_id": None, "span_id": None})

        assert repo.find_duplicate(outside).id == "w1"
        words.find_one.assert_called_once_with(
            {"user_id": "u1", "article_id": None, "language": "German", "lemma": "Zug", "sentence": "Der Zug fährt."}
        )

    def test_nothing_saved_before(self):
        repo, words = _repo()
        words.find_one.return_value = None

        assert repo.find_duplicate(_word()) is None
        assert repo.get("w1") is None

    def test_find_asks_for_what_is_given_newest_first(self):
        repo, words = _repo()
        words.find.return_value.sort.return_value = [WORD_DOC]

        assert [word.id for word in repo.find("u1")] == ["w1"]
        words.find.assert_called_with({"user_id": "u1"})
        words.find.return_value.sort.assert_called_with("created_at", -1)

        repo.find("u1", language="German", lemma="Zug")
        words.find.assert_called_with({"user_id": "u1", "language": "German", "lemma": "Zug"})

        repo.find("u1", article_id="a1")
        words.find.assert_called_with({"user_id": "u1", "article_id": "a1"})

    def test_find_lemmas_counts_the_saved_words_of_each_lemma(self):
        repo, words = _repo()
        words.aggregate.return_value = [{"_id": "Zug"}, {"_id": "Bank"}]

        assert repo.find_lemmas("u1", "German", levels=["A1", "A2"], limit=10) == ["Zug", "Bank"]

        match, group, sort, limit = words.aggregate.call_args.args[0]
        assert match == {"$match": {"user_id": "u1", "language": "German", "level": {"$in": ["A1", "A2"]}}}
        assert group["$group"]["_id"] == "$lemma"
        assert sort == {"$sort": {"count": -1, "max_created_at": -1}}
        assert limit == {"$limit": 10}

    def test_store_failure_reads_nothing(self):
        repo, words = _repo()
        words.find_one.side_effect = PyMongoError("down")
        words.find.side_effect = PyMongoError("down")
        words.aggregate.side_effect = PyMongoError("down")

        assert repo.get("w1") is None
        assert repo.find_duplicate(_word()) is None
        assert repo.find("u1") == []
        assert repo.find_lemmas("u1", "German") == []


class TestSaveAndDelete:
    def test_save_failure_returns_false(self):
        repo, words = _repo()
        words.replace_one.side_effect = PyMongoError("down")

        assert repo.save(_word()) is False

    def test_deletes_the_words_with_the_ids(self):
        repo, words = _repo()

        assert repo.delete(["w1", "w2"])

        words.delete_many.assert_called_once_with({"_id": {"$in": ["w1", "w2"]}})

    def test_delete_failure_returns_false(self):
        repo, words = _repo()
        words.delete_many.side_effect = PyMongoError("down")

        assert repo.delete(["w1"]) is False
