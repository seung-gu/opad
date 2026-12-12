"""Job domain model — typed container for queue job data."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Literal

from pydantic import Field

from domain.model.article import ArticleInputs
from domain.model.base import ValueObject

logger = logging.getLogger(__name__)

JobStatus = Literal["queued", "running", "completed", "failed"]


class JobContext(ValueObject):
    """Typed container for job queue data. Parses and validates raw dict once."""

    job_id: str
    article_id: str | None
    user_id: str | None
    inputs: ArticleInputs
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_dict(cls, job_data: dict) -> JobContext | None:
        """Create JobContext from queue data. Returns None if invalid."""
        job_id = job_data.get("job_id")
        raw_inputs = job_data.get("inputs", {})

        if not job_id or not raw_inputs:
            logger.error(f"Invalid job data: {job_data}")
            return None

        return cls(
            job_id=job_id,
            article_id=job_data.get("article_id"),
            user_id=job_data.get("user_id"),
            # Every input, start included. An empty level means none.
            inputs=ArticleInputs.model_validate(
                {"language": "", **raw_inputs, "level": raw_inputs.get("level") or None}
            ),
        )

    @property
    def log_extra(self) -> dict:
        """Common extra fields for structured logging."""
        return {"jobId": self.job_id, "articleId": self.article_id}
