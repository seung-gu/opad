"""MongoDB implementation of VocabularyRepository.

One collection, `saved_words`: one document per place a user saved a word.
"""

from logging import getLogger

from pymongo.database import Database
from pymongo.errors import PyMongoError

from adapter.outbound.mongodb.connection import SAVED_WORDS_COLLECTION_NAME
from domain.model.cefr import Level
from domain.model.vocabulary import SavedWord

logger = getLogger(__name__)


def _doc(word: SavedWord) -> dict:
    doc = word.model_dump(exclude={"id"})
    doc["_id"] = word.id
    return doc


def _to_word(doc: dict) -> SavedWord:
    return SavedWord.model_validate({**doc, "id": doc["_id"]})


class MongoVocabularyRepository:
    def __init__(self, db: Database):
        self.words = db[SAVED_WORDS_COLLECTION_NAME]

    def ensure_indexes(self) -> bool:
        """Create indexes for the saved words collection."""
        from adapter.outbound.mongodb.indexes import create_index_safe

        try:
            # One word per place. Words met outside OPAD have no span id, nor do words saved before the
            # words of an article had them, so only the words with one are held to it
            create_index_safe(
                self.words,
                [("user_id", 1), ("article_id", 1), ("span_id", 1)],
                "idx_word_place",
                unique=True,
                partialFilterExpression={"span_id": {"$type": "string"}},
            )
            create_index_safe(self.words, [("user_id", 1), ("language", 1), ("lemma", 1)], "idx_word_lemma")
            return True
        except Exception as e:
            logger.exception("Failed to create vocabulary indexes", extra={"error": str(e)})
            return False

    def save(self, word: SavedWord) -> bool:
        try:
            self.words.replace_one({"_id": word.id}, _doc(word), upsert=True)
            return True
        except PyMongoError as e:
            logger.exception("Failed to save word", extra={"wordId": word.id, "error": str(e)})
            return False

    def get(self, word_id: str) -> SavedWord | None:
        try:
            doc = self.words.find_one({"_id": word_id})
        except PyMongoError as e:
            logger.exception("Failed to get saved word", extra={"wordId": word_id, "error": str(e)})
            return None
        return _to_word(doc) if doc else None

    def find_duplicate(self, word: SavedWord) -> SavedWord | None:
        # A word met outside OPAD has no place in an article
        same = {"article_id", "span_id"} if word.span_id else {"article_id", "language", "lemma", "sentence"}
        query = word.model_dump(include={"user_id"} | same)
        try:
            doc = self.words.find_one(query)
        except PyMongoError as e:
            logger.exception("Failed to find a duplicate word", extra={"lemma": word.lemma, "error": str(e)})
            return None
        return _to_word(doc) if doc else None

    def find(
        self,
        user_id: str,
        language: str | None = None,
        lemma: str | None = None,
        article_id: str | None = None,
    ) -> list[SavedWord]:
        query = {"user_id": user_id}
        if language:
            query["language"] = language
        if lemma:
            query["lemma"] = lemma
        if article_id:
            query["article_id"] = article_id
        try:
            return [_to_word(doc) for doc in self.words.find(query).sort("created_at", -1)]
        except PyMongoError as e:
            logger.exception("Failed to find saved words", extra={"userId": user_id, "error": str(e)})
            return []

    def delete(self, word_ids: list[str]) -> bool:
        try:
            self.words.delete_many({"_id": {"$in": word_ids}})
            return True
        except PyMongoError as e:
            logger.exception("Failed to delete saved words", extra={"wordIds": word_ids, "error": str(e)})
            return False

    def find_lemmas(
        self,
        user_id: str,
        language: str,
        levels: list[Level] | None = None,
        limit: int = 50,
    ) -> list[str]:
        match: dict = {"user_id": user_id, "language": language}
        if levels:
            match["level"] = {"$in": levels}
        pipeline: list[dict] = [
            {"$match": match},
            {"$group": {"_id": "$lemma", "count": {"$sum": 1}, "max_created_at": {"$max": "$created_at"}}},
            {"$sort": {"count": -1, "max_created_at": -1}},
            {"$limit": limit},
        ]

        try:
            return [doc["_id"] for doc in self.words.aggregate(pipeline)]
        except PyMongoError as e:
            logger.exception("Failed to find lemmas", extra={"userId": user_id, "error": str(e)})
            return []
