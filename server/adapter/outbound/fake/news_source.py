"""In-memory implementation of NewsSource for testing."""

from domain.model.article import SourceInfo


class FakeNewsSource:
    """Fake news source that returns preconfigured search results and pages (source and text)."""

    def __init__(self, results: list[SourceInfo] | None = None, pages: dict[str, tuple[SourceInfo, str]] | None = None):
        self.results = results or []
        self.pages = pages or {}
        self.last_search: tuple[str, str] | None = None
        self.last_fetch: str | None = None

    async def search(self, query: str, language_code: str) -> list[SourceInfo]:
        self.last_search = (query, language_code)
        return self.results

    async def fetch(self, url: str) -> tuple[SourceInfo, str]:
        self.last_fetch = url
        return self.pages[url]
