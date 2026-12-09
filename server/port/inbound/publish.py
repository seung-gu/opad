"""PublishServicePort (publish_new · publish)."""

from abc import ABC, abstractmethod

from domain.model.article import Article, SourceInfo
from domain.model.cefr import Level


class PublishServicePort(ABC):
    """Checking an article against the rules every saved article keeps, then saving it as finished."""

    @abstractmethod
    def publish_new(
        self,
        user_id: str,
        content: str,
        language: str,
        source: SourceInfo | None = None,
        level: Level | None = None,
    ) -> Article:
        """Save an article written outside OPAD's generation (by the user, or by Claude over MCP).

        Raises ArticleRejectedError (nothing saved; its issues say what to fix) or DomainError (not saved).
        """

    @abstractmethod
    def publish(self, article: Article, content: str, source: SourceInfo | None) -> Article:
        """Check an article that already exists and save it as finished. The worker's publish step calls it.

        Raises ArticleRejectedError (the article is left as it was) or DomainError (not saved).
        """
