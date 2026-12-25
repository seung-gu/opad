"""API request and response models for the dictionary search and saved vocabulary.

The search responds with the WordLookup itself, and saving takes it back as it came.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from domain.model.cefr import Level
from domain.model.vocabulary import Entry, Origin, SavedWord, VocabularyCard, WordLookup


class SearchRequest(BaseModel):
    """Request model for word search."""

    word: str = Field(..., min_length=1, max_length=100, description="Word to search")
    sentence: str = Field(..., min_length=1, max_length=2000, description="Sentence containing the word")
    language: str = Field(..., min_length=2, max_length=50, description="Language of the sentence")
    article_id: str | None = Field(
        None,
        pattern=r"^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$",
        description="Article ID for token usage tracking (UUID format)",
    )


class VocabularyRequest(BaseModel):
    """A looked-up word to save, with where it occurred."""

    lookup: WordLookup = Field(..., description="The search response, as it came")
    article_id: str = Field(..., description="Article ID")
    form: str = Field(..., description="The word as written in the sentence: the one clicked")
    sentence: str = Field(..., description="Sentence context")
    span_id: str = Field(..., min_length=1, description="Span ID of the clicked word: its place in the article")


class SavedWordResponse(BaseModel):
    """A saved word: its entry in the dictionary, the sense it has in its sentence, and where it was saved."""

    id: str
    language: str
    article_id: str | None = Field(None, description="None when the word was met outside OPAD")
    span_id: str | None = Field(
        None, description="None when the word was met outside OPAD, and on words saved before spans had IDs"
    )
    form: str
    sentence: str
    lemma: str
    entry: Entry
    sense: str = Field(..., description="Definition of the sense the word has in the sentence")
    subsense: str | None = Field(None, description="Definition of that sense's subsense, when it has one")
    related_words: list[str] | None = None
    level: Level | None = None
    origin: Origin
    created_at: datetime

    @classmethod
    def from_word(cls, word: SavedWord) -> SavedWordResponse:
        return cls.model_validate(word.model_dump(exclude={"user_id"}))


class CardWordResponse(BaseModel):
    """One saved word of a card, without what the card already has of it."""

    id: str
    article_id: str | None = Field(None, description="None when the word was met outside OPAD")
    sentence: str
    sense: str
    subsense: str | None = None
    created_at: datetime


class VocabularyCardResponse(BaseModel):
    """A vocabulary card: one entry of a word, with the words saved of it, newest first."""

    id: str = Field(..., description="ID of the word saved first: what DELETE /dictionary/vocabularies takes")
    language: str
    lemma: str
    entry: Entry = Field(..., description="The entry as it was when the word was last saved")
    level: Level | None = Field(None, description="CEFR level when the word was first saved")
    origin: Origin
    words: list[CardWordResponse]

    @classmethod
    def from_card(cls, card: VocabularyCard) -> VocabularyCardResponse:
        return cls(
            id=card.id,
            language=card.language,
            lemma=card.lemma,
            entry=card.entry,
            level=card.level,
            origin=card.origin,
            words=[CardWordResponse.model_validate(word.model_dump()) for word in card.words],
        )
