"""API request and response models for the dictionary search and saved vocabulary.

The search responds with the WordLookup itself, and saving takes it back as it came.
"""

from pydantic import BaseModel, Field

from domain.model.cefr import Level
from domain.model.vocabulary import Entry, Occurrence, Origin, VocabularyCard, WordLookup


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
    span_id: str | None = Field(None, description="Span ID of the clicked word")


class VocabularyCardResponse(BaseModel):
    """A vocabulary card: one entry of a word, with the places it occurred, newest first."""

    id: str
    language: str
    lemma: str
    entry: Entry
    level: Level | None = Field(None, description="CEFR level when the word was first saved")
    origin: Origin
    occurrences: list[Occurrence]

    @classmethod
    def from_card(cls, card: VocabularyCard) -> "VocabularyCardResponse":
        return cls.model_validate(card.model_dump(exclude={"user_id"}))
