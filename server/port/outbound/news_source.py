"""Port for searching news and fetching one article."""

from typing import Protocol

from domain.model.article import SourceInfo


class NewsSource(Protocol):
    """Outbound port for a news source."""

    async def search(self, query: str, language_code: str) -> list[SourceInfo]:
        """Return recent news articles for the query: where each is, without its text.

        Errors of the source itself (bad key, outage) are raised as they are.
        """
        ...

    async def fetch(self, url: str) -> tuple[SourceInfo, str]:
        """Return the article at the URL: where it is from, and its text.

        Raises ValueError when this page cannot be read (blocked, missing, timed out, no text),
        so the caller can pick another article.
        """
        ...
