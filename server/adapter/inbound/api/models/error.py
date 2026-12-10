"""Bodies of the error responses the API routes return."""

from typing import Literal

from pydantic import BaseModel, Field

from adapter.inbound.api.models.article import JobResponse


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


class DuplicateArticle(BaseModel):
    """An article with the same inputs was made in the last 24 hours."""

    error: str
    message: str
    existing_job: JobResponse | None = Field(None, description="The job that made it, if still known")
    article_id: str


class DuplicateArticleResponse(BaseModel):
    """Body of the 409 a duplicate article generation gets."""

    detail: DuplicateArticle
