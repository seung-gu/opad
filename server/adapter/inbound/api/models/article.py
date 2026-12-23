"""API request and response models for articles and their generation jobs."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from domain.model.article import ArticleStatus, SourceInfo
from domain.model.cefr import Level


class ArticleResponse(BaseModel):
    """Response model for article."""

    id: str = Field(..., description="Article ID")
    # Empty when the article was generated: its title is only written inside the content.
    title: str | None = None
    language: str
    level: str | None = None
    word_count: int | None = Field(None, description="Words in the content; empty until there is content")
    # What was asked for. Empty when the article was published as it is (start "publish"), not generated.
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

    title: str = Field(..., min_length=1, max_length=300, description="The article's title, as plain text")
    content: str = Field(..., min_length=1, max_length=50_000, description="The article in markdown, without its title")
    language: str
    level: Level | None = None
    source: SourceInfo | None = Field(None, description="Where the article came from; shown above it")

    @field_validator("source")
    @classmethod
    def source_has_a_name(cls, source: SourceInfo | None) -> SourceInfo | None:
        if source and not source.source_name.strip():
            raise ValueError("source.source_name must not be empty")
        return source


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


class ArticleListResponse(BaseModel):
    """Response model for article list with pagination."""

    articles: list[ArticleResponse]
    total: int = Field(..., description="Total number of articles matching filters")
    skip: int = Field(..., description="Number of articles skipped")
    limit: int = Field(..., description="Maximum number of articles returned")
