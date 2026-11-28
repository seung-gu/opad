"""NewsSearchServicePort (search_news · fetch_article)."""

from abc import ABC, abstractmethod

from domain.model.news import NewsArticle


class NewsSearchServicePort(ABC):
    """Finding candidate news articles and reading one."""

    @abstractmethod
    async def search_news(self, query: str, language: str) -> list[NewsArticle]:
        """Recent news articles for the query in the article language."""

    @abstractmethod
    async def fetch_article(self, url: str) -> NewsArticle:
        """The article at the URL with its full text. Raises ValueError when it cannot be used."""
