"""WritingServicePort (get_writing_guide · check_article)."""

from abc import ABC, abstractmethod

from domain.model.article import SourceInfo
from domain.model.cefr import Level
from domain.model.writing import CheckResult


class WritingServicePort(ABC):
    """How an article should be written, and the check that it was."""

    @abstractmethod
    def get_writing_guide(self, language: str, level: Level | None = None, length: str | None = None) -> str:
        """The writing rules as text."""

    @abstractmethod
    def check_article(self, text: str, length: str | None = None, source: SourceInfo | None = None) -> CheckResult:
        """Check an article against the rules."""
