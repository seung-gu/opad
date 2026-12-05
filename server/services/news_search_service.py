"""News search — find candidate articles and read one. No LLM."""

from domain.model.article import SourceInfo
from domain.model.language import get_language
from port.inbound.news_search import NewsSearchServicePort
from port.outbound.news_source import NewsSource

MIN_WORDS = 200


class NewsSearchService(NewsSearchServicePort):
    def __init__(self, source: NewsSource):
        self.source = source

    async def search_news(self, query: str, language: str) -> list[SourceInfo]:
        """Recent news articles for the query in the article language."""
        lang = get_language(language)
        if not lang:
            raise ValueError(f"Unsupported language: {language}")

        found = await self.source.search(query, lang.code)
        if not found:
            raise ValueError(f"No news articles found for '{query}'. Try a different or broader query.")
        return found

    async def fetch_article(self, url: str) -> tuple[SourceInfo, str]:
        """The article at the URL and its full text.

        Every failure is a ValueError telling the caller to pick another article: pages the source
        cannot read, and pages under MIN_WORDS words, which also drops video, gallery and podcast pages.
        """
        source, text = await self.source.fetch(url)
        words = len(text.split())
        if words < MIN_WORDS:
            raise ValueError(
                f"The article at {url} has only {words} words (minimum {MIN_WORDS}). Pick another article."
            )
        return source, text
