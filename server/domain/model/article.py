# domain/model/article.py

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from domain.model.base import Entity, ValueObject
from domain.model.cefr import Level
from domain.model.token_usage import LLMCallResult


def count_words(text: str) -> int:
    """Words in the text. Markdown marks (#, *, -) are not words."""
    return sum(1 for token in text.split() if any(char.isalnum() for char in token))


class ArticleStatus(str, Enum):
    """Enumeration of possible article processing statuses."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DELETED = "deleted"


class ArticleInputs(ValueObject):
    """Input parameters for article generation."""

    language: str
    level: Level | None = None
    length: str | None = None
    topic: str | None = None
    # The step the article starts at. The steps after it always run: find → rewrite → review → publish.
    start: Literal["find", "rewrite", "publish"] = "find"


# ── Value Objects ────────────────────────────────────────


class SourceInfo(ValueObject):
    """Source metadata from the original news article."""

    title: str
    source_name: str
    source_url: str | None = None
    author: str | None = None
    publication_date: str | None = None

    def credit(self) -> str:
        """The line put above a published article to say where it came from."""
        line = self.source_name
        if self.source_url:
            line = f"[{self.source_name}]({self.source_url})"
        if self.publication_date:
            line += f" · {self.publication_date}"
        if self.author:
            line += f" · {self.author}"
        return line


class GenerationResult(ValueObject):
    """What the article generator returns: the text, its news source, and each agent's LLM usage."""

    content: str
    source: SourceInfo
    agent_usage: tuple[tuple[str, LLMCallResult], ...]


# ── Article Domain Model ─────────────────────────────────


class Article(Entity):
    """The reading material a user asked for, from the request to the finished text.

    content holds the text of the moment: the text the user gave (or nothing), then the news
    article found, the rewrite, and finally the reviewed text the user reads.

    title is empty on an article the crew generated: its title is only written inside content.
    """

    inputs: ArticleInputs
    status: ArticleStatus
    created_at: datetime
    updated_at: datetime

    user_id: str | None = None
    job_id: str | None = None
    title: str | None = None
    content: str | None = None
    source: SourceInfo | None = None

    # ── factory ───────────────────────────────────────────

    @staticmethod
    def create(inputs: ArticleInputs, user_id: str) -> Article:
        """Create a new Article in RUNNING status with generated IDs."""
        now = datetime.now(timezone.utc)
        return Article(
            inputs=inputs,
            status=ArticleStatus.RUNNING,
            created_at=now,
            updated_at=now,
            user_id=user_id,
            job_id=str(uuid.uuid4()),
        )

    # ── queries ───────────────────────────────────────────

    @property
    def is_deleted(self) -> bool:
        return self.status == ArticleStatus.DELETED

    @property
    def has_content(self) -> bool:
        return self.content is not None and len(self.content) > 0

    @property
    def word_count(self) -> int | None:
        """Words in content, with the source lines at its top. None until there is content."""
        return count_words(self.content) if self.has_content else None

    def is_owned_by(self, user_id: str) -> bool:
        return self.user_id == user_id

    # ── state transitions ─────────────────────────────────

    def set_content(self, content: str, source: SourceInfo | None = None, title: str | None = None) -> None:
        """Put in the text, where it came from and its title. The article stays unfinished until complete()."""
        self.content = content
        self.source = source
        self.title = title

    def complete(self) -> None:
        """Mark article as completed: its content is the finished text."""
        self.status = ArticleStatus.COMPLETED
        self.updated_at = datetime.now(timezone.utc)

    def fail(self) -> None:
        """Mark article as failed."""
        self.status = ArticleStatus.FAILED
        self.updated_at = datetime.now(timezone.utc)

    def delete(self) -> None:
        """Soft-delete article."""
        self.status = ArticleStatus.DELETED
        self.updated_at = datetime.now(timezone.utc)


# ── Articles Collection ──────────────────────────────────


class Articles(ValueObject):
    """A page of articles (`items`) and how many match in all (`total`)."""

    items: tuple[Article, ...]
    total: int
