"""NewsSearchServicePort (search_news · fetch_article)."""

from abc import ABC, abstractmethod

from domain.model.article import SourceInfo


class NewsSearchServicePort(ABC):
    """Finding candidate news articles and reading one."""

    @abstractmethod
    async def search_news(self, query: str, language: str) -> list[SourceInfo]:
        """Recent news articles for the query in the article language."""

    @abstractmethod
    async def fetch_article(self, url: str) -> tuple[SourceInfo, str]:
        """The article at the URL and its full text. Raises ValueError when it cannot be used."""
