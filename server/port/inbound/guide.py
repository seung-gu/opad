"""GuideServicePort (get_guide · check)."""

from abc import ABC, abstractmethod

from domain.model.article import Article
from domain.model.cefr import Level
from domain.model.guide import CheckResult, Stage


class GuideServicePort(ABC):
    """The writing rules: as a guide for whoever writes, and as checks on what was written."""

    @abstractmethod
    def get_guide(self, stage: Stage, language: str, level: Level | None = None, length: str | None = None) -> str:
        """The rules for one stage, as a list of instructions."""

    @abstractmethod
    def check(self, stage: Stage, text: str, article: Article) -> CheckResult:
        """Check text that is about to replace article.content at this stage."""
