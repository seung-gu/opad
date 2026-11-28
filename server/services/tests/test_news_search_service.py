"""Tests for news_search_service."""

import asyncio

import httpx
import pytest

from adapter.outbound.fake.news_source import FakeNewsSource
from domain.model.news import NewsArticle
from services.news_search_service import MIN_WORDS, NewsSearchService


def _hit(url: str) -> NewsArticle:
    return NewsArticle(title="t", url=url, source_name="s")


def test_search_uses_language_code():
    source = FakeNewsSource(results=[_hit("https://a.de/news/1")])
    asyncio.run(NewsSearchService(source).search_news("Radwege", "German"))
    assert source.last_search == ("Radwege", "de")


def test_search_with_no_results_raises():
    with pytest.raises(ValueError, match="No news articles found"):
        asyncio.run(NewsSearchService(FakeNewsSource()).search_news("Radwege", "German"))


def test_search_unsupported_language_raises():
    with pytest.raises(ValueError, match="Unsupported language"):
        asyncio.run(NewsSearchService(FakeNewsSource()).search_news("x", "Klingon"))


def test_fetch_returns_article_with_enough_words():
    url = "https://a.de/news/1"
    page = NewsArticle(title="t", url=url, source_name="s", content="Wort " * MIN_WORDS)
    assert asyncio.run(NewsSearchService(FakeNewsSource(pages={url: page})).fetch_article(url)) == page


def test_fetch_short_article_raises():
    url = "https://a.de/news/1"
    page = NewsArticle(title="t", url=url, source_name="s", content="Wort " * (MIN_WORDS - 1))
    with pytest.raises(ValueError, match=f"only {MIN_WORDS - 1} words"):
        asyncio.run(NewsSearchService(FakeNewsSource(pages={url: page})).fetch_article(url))


def test_search_keeps_http_errors_as_they_are():
    class _DownSearch(FakeNewsSource):
        async def search(self, query: str, language_code: str) -> list[NewsArticle]:
            raise httpx.ConnectError("down")

    with pytest.raises(httpx.ConnectError):
        asyncio.run(NewsSearchService(_DownSearch()).search_news("x", "German"))
