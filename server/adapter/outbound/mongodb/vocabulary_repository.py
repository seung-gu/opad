"""MongoDB implementation of VocabularyRepository.

Two collections: `vocabulary_cards` (one document per card) and `vocabulary_occurrences` (one per
place a card's word occurred, pointing at its card by card_id).
"""

from logging import getLogger

from pymongo import ReplaceOne
from pymongo.database import Database
from pymongo.errors import PyMongoError

from adapter.outbound.mongodb.connection import OCCURRENCES_COLLECTION_NAME, VOCABULARY_CARDS_COLLECTION_NAME
from domain.model.cefr import Level
from domain.model.vocabulary import Occurrence, VocabularyCard, first_definition

logger = getLogger(__name__)


def _card_doc(card: VocabularyCard) -> dict:
    doc = card.model_dump(exclude={"id", "occurrences"})
    doc["_id"] = card.id
    # Tells the card from the word's other entries, for the unique index
    doc["definition"] = first_definition(card.entry)
    return doc


def _occurrence_doc(card: VocabularyCard, occurrence: Occurrence) -> dict:
    doc = occurrence.model_dump(exclude={"id"})
    doc["_id"] = occurrence.id
    doc["card_id"] = card.id
    doc["user_id"] = card.user_id
    return doc


def _to_card(doc: dict) -> VocabularyCard:
    """A card from its document with its occurrence documents joined in, newest first."""
    occurrences = [Occurrence.model_validate({**o, "id": o["_id"]}) for o in doc["occurrences"]]
    occurrences.sort(key=lambda o: o.created_at, reverse=True)
    return VocabularyCard.model_validate({**doc, "id": doc["_id"], "occurrences": occurrences})


class MongoVocabularyRepository:
    def __init__(self, db: Database):
        self.cards = db[VOCABULARY_CARDS_COLLECTION_NAME]
        self.occurrences = db[OCCURRENCES_COLLECTION_NAME]

    # ── indexes ────────────────────────────────────────────────

    def ensure_indexes(self) -> bool:
        """Create indexes for the cards and occurrences collections."""
        from adapter.outbound.mongodb.indexes import create_index_safe

        try:
            create_index_safe(
                self.cards,
                [("user_id", 1), ("language", 1), ("lemma", 1), ("entry.pos", 1), ("definition", 1)],
                "idx_card_identity",
                unique=True,
            )
            create_index_safe(self.occurrences, [("card_id", 1)], "idx_occurrence_card")
            create_index_safe(self.occurrences, [("user_id", 1), ("article_id", 1)], "idx_occurrence_user_article")
            return True
        except Exception as e:
            logger.exception("Failed to create vocabulary indexes", extra={"error": str(e)})
            return False

    # ── cards ─────────────────────────────────────────────────

    def save(self, card: VocabularyCard) -> bool:
        try:
            self.cards.replace_one({"_id": card.id}, _card_doc(card), upsert=True)
            writes = [ReplaceOne({"_id": o.id}, _occurrence_doc(card, o), upsert=True) for o in card.occurrences]
            if writes:
                self.occurrences.bulk_write(writes)
            kept = [o.id for o in card.occurrences]
            self.occurrences.delete_many({"card_id": card.id, "_id": {"$nin": kept}})
            return True
        except PyMongoError as e:
            logger.exception("Failed to save vocabulary card", extra={"cardId": card.id, "error": str(e)})
            return False

    def get(self, card_id: str) -> VocabularyCard | None:
        try:
            cards = self._find({"_id": card_id})
        except PyMongoError as e:
            logger.exception("Failed to get vocabulary card", extra={"cardId": card_id, "error": str(e)})
            return None
        return cards[0] if cards else None

    def get_by_occurrence(self, occurrence_id: str) -> VocabularyCard | None:
        try:
            doc = self.occurrences.find_one({"_id": occurrence_id}, {"card_id": 1})
        except PyMongoError as e:
            logger.exception("Failed to get occurrence", extra={"occurrenceId": occurrence_id, "error": str(e)})
            return None
        return self.get(doc["card_id"]) if doc else None

    def find_by_lemma(self, user_id: str, language: str, lemma: str) -> list[VocabularyCard]:
        try:
            return self._find({"user_id": user_id, "language": language, "lemma": lemma})
        except PyMongoError as e:
            logger.exception("Failed to find vocabulary cards", extra={"lemma": lemma, "error": str(e)})
            return []

    def delete(self, card_id: str) -> bool:
        try:
            result = self.cards.delete_one({"_id": card_id})
            if result.deleted_count == 0:
                logger.warning("Vocabulary card not found for deletion", extra={"cardId": card_id})
                return False
            self.occurrences.delete_many({"card_id": card_id})
            logger.info("Vocabulary card deleted", extra={"cardId": card_id})
            return True
        except PyMongoError as e:
            logger.exception("Failed to delete vocabulary card", extra={"cardId": card_id, "error": str(e)})
            return False

    # ── queries ───────────────────────────────────────────────

    def find_cards(
        self,
        user_id: str,
        language: str | None = None,
        article_id: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[VocabularyCard]:
        match: dict = {"user_id": user_id}
        if language:
            match["language"] = language
        try:
            if article_id:
                card_ids = self.occurrences.distinct("card_id", {"user_id": user_id, "article_id": article_id})
                match["_id"] = {"$in": card_ids}
            return self._find(match, skip=skip, limit=limit)
        except PyMongoError as e:
            logger.exception("Failed to find vocabulary cards", extra={"userId": user_id, "error": str(e)})
            return []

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
            {
                "$lookup": {
                    "from": OCCURRENCES_COLLECTION_NAME,
                    "localField": "_id",
                    "foreignField": "card_id",
                    "as": "occurrences",
                }
            },
            {
                "$group": {
                    "_id": "$lemma",
                    "count": {"$sum": {"$size": "$occurrences"}},
                    "max_created_at": {"$max": {"$max": "$occurrences.created_at"}},
                }
            },
            {"$sort": {"count": -1, "max_created_at": -1}},
            {"$limit": limit},
        ]

        try:
            return [doc["_id"] for doc in self.cards.aggregate(pipeline)]
        except PyMongoError as e:
            logger.exception("Failed to find lemmas", extra={"userId": user_id, "error": str(e)})
            return []

    def _find(self, match: dict, skip: int = 0, limit: int = 0) -> list[VocabularyCard]:
        """Cards matching, each with its occurrences, most occurrences first, then by lemma."""
        pipeline: list[dict] = [
            {"$match": match},
            {
                "$lookup": {
                    "from": OCCURRENCES_COLLECTION_NAME,
                    "localField": "_id",
                    "foreignField": "card_id",
                    "as": "occurrences",
                }
            },
            {"$addFields": {"count": {"$size": "$occurrences"}}},
            {"$sort": {"count": -1, "lemma": 1}},
        ]
        if skip > 0:
            pipeline.append({"$skip": skip})
        if limit > 0:
            pipeline.append({"$limit": limit})
        return [_to_card(doc) for doc in self.cards.aggregate(pipeline)]
