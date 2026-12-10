"""Pydantic models for API request/response."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from domain.model.article import ArticleStatus, SourceInfo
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


class ArticleResponse(BaseModel):
    """Response model for article."""

    id: str = Field(..., description="Article ID")
    language: str
    level: str | None = None
    # Empty when the article was published as it is (start "publish"), not generated.
    length: str | None = None
    topic: str | None = None
    start: str = Field(..., description="The step the article started at: find, rewrite or publish")
    status: ArticleStatus = Field(..., description="Article status")
    created_at: datetime
    user_id: str | None = Field(None, description="User ID for multi-user support")
    job_id: str | None = Field(None, description="Job ID for progress tracking")
    inputs: dict | None = Field(None, description="Structured input parameters")


class GenerateRequest(BaseModel):
    """Request model for generating article."""

    language: str
    level: Level
    length: str
    topic: str


class PublishRequest(BaseModel):
    """Request model for publishing an article as it is, without generating it."""

    content: str = Field(..., min_length=1, max_length=50_000, description="The article in markdown, title first")
    language: str
    level: Level | None = None
    source: SourceInfo | None = Field(None, description="Where the article came from; shown above it")

    @field_validator("source")
    @classmethod
    def source_has_a_name(cls, source: SourceInfo | None) -> SourceInfo | None:
        if source and not source.source_name.strip():
            raise ValueError("source.source_name must not be empty")
        return source


class ErrorResponse(BaseModel):
    """Body of an error response whose detail is a sentence."""

    detail: str = Field(..., description="What failed")


class PublishRejection(BaseModel):
    """What the publish checks found in a rejected article; nothing was saved."""

    error: Literal["rejected"] = "rejected"
    issues: list[str] = Field(..., description="What to fix, one sentence each")


class PublishRejectedResponse(BaseModel):
    """Body of the 400 a rejected article gets."""

    detail: PublishRejection


class JobResponse(BaseModel):
    """Response model for job status."""

    id: str = Field(..., description="Job ID")
    article_id: str | None = Field(None, description="Associated article ID")
    status: str = Field(..., description="Job status: queued, running, completed, failed")
    progress: int = Field(0, ge=0, le=100, description="Progress percentage")
    message: str | None = Field(None, description="Status message")
    created_at: datetime | None = Field(None, description="Job creation timestamp")
    updated_at: datetime | None = Field(None, description="Last update timestamp")
    error: str | None = Field(None, description="Error message if failed")
    # Note: started_at is not currently tracked in Redis


class GenerateResponse(BaseModel):
    """Response model for generate endpoint (only returned when generation actually starts)."""

    job_id: str = Field(..., description="Job ID for tracking")
    article_id: str = Field(..., description="Article ID")
    message: str = Field(..., description="Status message")


class DuplicateArticle(BaseModel):
    """An article with the same inputs was made in the last 24 hours."""

    error: str
    message: str
    existing_job: JobResponse | None = Field(None, description="The job that made it, if still known")
    article_id: str


class DuplicateArticleResponse(BaseModel):
    """Body of the 409 a duplicate article generation gets."""

    detail: DuplicateArticle


class ArticleListResponse(BaseModel):
    """Response model for article list with pagination."""

    articles: list[ArticleResponse]
    total: int = Field(..., description="Total number of articles matching filters")
    skip: int = Field(..., description="Number of articles skipped")
    limit: int = Field(..., description="Maximum number of articles returned")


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


class UserResponse(BaseModel):
    """User model for API responses and authentication."""

    id: str = Field(..., description="User ID (MongoDB _id)")
    email: str = Field(..., description="User email")
    name: str = Field(..., description="Display name")
    created_at: datetime = Field(..., description="Account creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    last_login: datetime | None = Field(None, description="Last login timestamp")
    provider: str = Field("email", description="Authentication provider")


# Token Usage Models
class OperationUsage(BaseModel):
    """Token usage breakdown by operation type."""

    tokens: int = Field(..., description="Total tokens used for this operation")
    cost: float = Field(..., description="Total cost in USD for this operation")
    count: int = Field(..., description="Number of API calls for this operation")


class DailyUsage(BaseModel):
    """Token usage for a single day."""

    date: str = Field(..., description="Date in YYYY-MM-DD format")
    tokens: int = Field(..., description="Total tokens used on this day")
    cost: float = Field(..., description="Total cost in USD on this day")


class TokenUsageSummary(BaseModel):
    """Summary of user's token usage over a time period."""

    total_tokens: int = Field(..., description="Total tokens used")
    total_cost: float = Field(..., description="Total estimated cost in USD")
    by_operation: dict[str, OperationUsage] = Field(
        default_factory=dict, description="Usage breakdown by operation type (dictionary_search, article_generation)"
    )
    daily_usage: list[DailyUsage] = Field(
        default_factory=list, description="Daily usage breakdown sorted by date ascending"
    )


class TokenUsageResponse(BaseModel):
    """Single token usage response."""

    id: str = Field(..., description="Usage record ID")
    user_id: str = Field(..., description="User ID who incurred the usage")
    operation: str = Field(..., description="Operation type: dictionary_search or article_generation")
    model: str = Field(..., description="Model name used")
    prompt_tokens: int = Field(..., description="Number of input tokens")
    completion_tokens: int = Field(..., description="Number of output tokens")
    total_tokens: int = Field(..., description="Total tokens (prompt + completion)")
    estimated_cost: float = Field(..., description="Estimated cost in USD")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")
    created_at: datetime = Field(..., description="Timestamp of the API call")
