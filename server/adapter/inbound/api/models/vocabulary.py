"""API request and response models for the dictionary search and saved vocabulary."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from domain.model.cefr import Level


class Conjugations(BaseModel):
    """Verb conjugation forms and noun declension forms."""

    # Verb forms
    present: str | None = None
    past: str | None = None
    participle: str | None = None
    auxiliary: str | None = None
    # Noun forms
    genitive: str | None = None
    plural: str | None = None

    def __bool__(self) -> bool:
        """Return False if all fields are None."""
        return any(
            v is not None
            for v in (self.present, self.past, self.participle, self.auxiliary, self.genitive, self.plural)
        )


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


class SearchResponse(BaseModel):
    """Response model for word search."""

    lemma: str
    definition: str
    related_words: list[str] | None = Field(
        None, description="All words in sentence belonging to this lemma (e.g., for separable verbs)"
    )
    pos: str | None = Field(None, description="Part of speech: noun, verb, adjective, etc.")
    gender: str | None = Field(None, description="Grammatical gender: der/die/das, le/la, el/la")
    phonetics: str | None = Field(None, description="IPA pronunciation (e.g., /hʊnt/)")
    conjugations: Conjugations | None = Field(None, description="Verb conjugations by tense")
    level: Level | None = Field(None, description="CEFR level (A1-C2)")
    examples: list[str] | None = Field(None, description="Example sentences from dictionary")


class VocabularyRequest(BaseModel):
    """Request model for adding vocabulary."""

    article_id: str = Field(..., description="Article ID")
    word: str = Field(..., description="Original word clicked")
    lemma: str = Field(..., description="Dictionary form (lemma)")
    definition: str = Field(..., description="Word definition")
    sentence: str = Field(..., description="Sentence context")
    language: str = Field(..., description="Language")
    related_words: list[str] | None = Field(None, description="All words in sentence belonging to this lemma")
    span_id: str | None = Field(None, description="Span ID of the clicked word")
    pos: str | None = Field(None, description="Part of speech: noun, verb, adjective, etc.")
    gender: str | None = Field(None, description="Grammatical gender: der/die/das, le/la, el/la")
    phonetics: str | None = Field(None, description="IPA pronunciation (e.g., /hʊnt/)")
    conjugations: dict | None = Field(None, description="Verb conjugations by tense")
    level: Level | None = Field(None, description="CEFR level (A1-C2)")
    examples: list[str] | None = Field(None, description="Example sentences from dictionary")

    @field_validator("conjugations", mode="before")
    @classmethod
    def convert_conjugations(cls, v):
        """Convert Conjugations to dict, return None if empty."""
        if v is None:
            return None
        if isinstance(v, Conjugations):
            return v.model_dump() if v else None
        if isinstance(v, dict):
            return v if any(v.values()) else None
        return v


class VocabularyResponse(BaseModel):
    """Response model for vocabulary."""

    id: str = Field(..., description="Vocabulary ID")
    article_id: str = Field(..., description="Article ID")
    word: str = Field(..., description="Original word clicked")
    lemma: str = Field(..., description="Dictionary form (lemma)")
    definition: str = Field(..., description="Word definition")
    sentence: str = Field(..., description="Sentence context")
    language: str = Field(..., description="Language")
    related_words: list[str] | None = Field(None, description="All words in sentence belonging to this lemma")
    span_id: str | None = Field(None, description="Span ID of the clicked word")
    created_at: datetime = Field(..., description="Creation timestamp")
    user_id: str | None = Field(None, description="User ID for multi-user support")
    pos: str | None = Field(None, description="Part of speech: noun, verb, adjective, etc.")
    gender: str | None = Field(None, description="Grammatical gender: der/die/das, le/la, el/la")
    phonetics: str | None = Field(None, description="IPA pronunciation (e.g., /hʊnt/)")
    conjugations: Conjugations | None = Field(None, description="Verb conjugations by tense")
    level: Level | None = Field(None, description="CEFR level (A1-C2)")
    examples: list[str] | None = Field(None, description="Example sentences from dictionary")


class VocabularyCountResponse(BaseModel):
    """Response model for vocabulary with count (grouped by lemma)."""

    id: str = Field(..., description="Most recent vocabulary ID")
    article_id: str = Field(..., description="Most recent article ID")
    word: str = Field(..., description="Most recent word form")
    lemma: str = Field(..., description="Dictionary form (lemma)")
    definition: str = Field(..., description="Most recent definition")
    sentence: str = Field(..., description="Most recent sentence context")
    language: str = Field(..., description="Language")
    related_words: list[str] | None = Field(None, description="Related words from most recent entry")
    span_id: str | None = Field(None, description="Span ID from most recent entry")
    created_at: datetime = Field(..., description="Most recent entry timestamp")
    user_id: str | None = Field(None, description="User ID")
    count: int = Field(..., description="Number of times this lemma was saved")
    article_ids: list[str] = Field(..., description="Article IDs where this lemma appears")
    pos: str | None = Field(None, description="Part of speech from most recent entry")
    gender: str | None = Field(None, description="Grammatical gender from most recent entry")
    phonetics: str | None = Field(None, description="IPA pronunciation from most recent entry")
    conjugations: Conjugations | None = Field(None, description="Verb conjugations from most recent entry")
    level: Level | None = Field(None, description="CEFR level from most recent entry")
    examples: list[str] | None = Field(None, description="Example sentences from most recent entry")
