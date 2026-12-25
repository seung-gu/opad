"""Finder agent: what its tools let the model do, and which picks it accepts.

The model is scripted (no LLM). The MCP server, the guide and the news service are the real ones,
over a fake news source.
"""

import asyncio
from datetime import datetime, timezone

import pytest
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import RetryPromptPart, ToolReturnPart

from adapter.inbound.agent.finder import FinderAgent
from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.agent_model import OUTPUT, Script
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.news_source import FakeNewsSource
from domain.model.article import Article, ArticleInputs, ArticleStatus, SourceInfo
from services.dictionary_service import DictionaryService
from services.news_search_service import NewsSearchService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
A, B = "https://news.test/a", "https://news.test/b"
BLOCKED = [f"https://blocked.test/{n}" for n in range(1, 10)]
TEXT = " ".join(["Wort"] * 250)
GUIDE_CALL = ("get_guide", {"stage": "find", "language": "German", "level": "B1", "length": "300"})
SEARCH = ("search_news", {"query": "Klimaschutz Stadt"})


def _source_info(url: str) -> SourceInfo:
    return SourceInfo(title="Titel", source_name="Zeitung", source_url=url)


class BlockingSource(FakeNewsSource):
    """A source whose blocked.test pages cannot be opened."""

    async def fetch(self, url: str) -> tuple[SourceInfo, str]:
        if url.startswith("https://blocked.test/"):
            raise ValueError(f"Could not open {url} (HTTP 403). Pick another article.")
        return await super().fetch(url)


def _source(*urls: str) -> BlockingSource:
    # Only A and B have pages: fetching any other URL would fail the test with a KeyError.
    return BlockingSource(
        results=[_source_info(url) for url in urls], pages={url: (_source_info(url), TEXT) for url in (A, B)}
    )


def _run(source: FakeNewsSource, *steps):
    script = Script(*steps)
    article = Article(
        id="a1",
        inputs=ArticleInputs(language="German", level="B1", length="300", topic="Klimaschutz"),
        status=ArticleStatus.RUNNING,
        created_at=NOW,
        updated_at=NOW,
    )
    finder = FinderAgent(
        "test",
        create_server(
            VocabularyService(None), DictionaryService(None, None), PublishService(FakeArticleRepository()), ""
        ),
        NewsSearchService(source),
    )
    with finder.agent.override(model=script.model):
        result = asyncio.run(finder.run(article))
    return script, result


def retry_prompts(result) -> list[str]:
    return [
        str(part.content)
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, RetryPromptPart)
    ]


def fetch_returns(result) -> list:
    return [
        part.content
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == "fetch_article"
    ]


def _fetch(url: str):
    return ("fetch_article", {"url": url})


def test_reads_the_guide_searches_reads_two_and_hands_back_the_picked_article():
    source = _source(A, B)
    script, result = _run(source, GUIDE_CALL, SEARCH, _fetch(A), _fetch(B), (OUTPUT, {"url": B}))

    assert script.tools == {"get_guide", "search_news", "fetch_article"}
    assert source.last_search == ("Klimaschutz Stadt", "de")  # in the article's language
    assert result.output == (_source_info(B), TEXT)
    assert retry_prompts(result) == []


def test_does_not_fetch_a_url_the_search_did_not_return():
    _, result = _run(
        _source(A), GUIDE_CALL, SEARCH, _fetch("http://localhost:8001/admin"), _fetch(A), (OUTPUT, {"url": A})
    )

    assert "only takes a URL that search_news returned" in retry_prompts(result)[0]
    assert result.output == (_source_info(A), TEXT)


def test_articles_that_cannot_be_opened_do_not_end_the_run():
    # Five blocked pages in a row: counted as failed calls, the run would end at the fourth.
    blocked = BLOCKED[:5]
    _, result = _run(
        _source(*blocked, A), GUIDE_CALL, SEARCH, *[_fetch(url) for url in blocked], _fetch(A), (OUTPUT, {"url": A})
    )

    assert all("HTTP 403" in returned for returned in fetch_returns(result)[:5])
    assert retry_prompts(result) == []
    assert result.output == (_source_info(A), TEXT)


def test_after_eight_tries_fetch_article_is_taken_away_and_it_picks_from_what_it_read():
    blocked = BLOCKED[:7]
    script, result = _run(
        _source(A, *blocked),
        GUIDE_CALL,
        SEARCH,
        _fetch(A),
        *[_fetch(url) for url in blocked],  # tries two to eight
        (OUTPUT, {"url": A}),
    )

    assert "fetch_article" not in script.tools  # the tools offered for the last response
    assert result.output == (_source_info(A), TEXT)


def test_fails_right_after_eight_tries_when_no_article_opened():
    # No ninth step: the run has to end before the model is asked again.
    with pytest.raises(RuntimeError, match="No article could be opened in 8 tries"):
        _run(_source(*BLOCKED), GUIDE_CALL, SEARCH, *[_fetch(url) for url in BLOCKED[:8]])


def test_articles_opened_together_past_the_limit_count_as_read():
    # Six blocked, then A, B and a blocked one in one response: tries seven to nine. Inside fetch_article
    # the ninth could not see that A and B opened, since they run at the same time.
    blocked = BLOCKED[:7]
    script, result = _run(
        _source(*blocked, A, B),
        GUIDE_CALL,
        SEARCH,
        *[_fetch(url) for url in blocked[:6]],
        [_fetch(A), _fetch(B), _fetch(blocked[6])],
        (OUTPUT, {"url": A}),
    )

    assert [isinstance(returned, tuple) for returned in fetch_returns(result)[6:]] == [True, True, False]
    assert "fetch_article" not in script.tools  # nine tries: hidden before the model picks
    assert result.output == (_source_info(A), TEXT)


def test_a_url_refused_by_the_search_check_is_not_counted_as_a_try():
    # Two refused, then seven blocked: only seven tries reached a page, so the eighth may still open A.
    blocked = BLOCKED[:7]
    _, result = _run(
        _source(*blocked, A),
        GUIDE_CALL,
        SEARCH,
        _fetch("http://localhost/x"),
        _fetch("http://localhost/y"),
        *[_fetch(url) for url in blocked],
        _fetch(A),
        (OUTPUT, {"url": A}),
    )

    assert result.output == (_source_info(A), TEXT)


def test_an_article_it_did_not_read_is_sent_back():
    _, result = _run(_source(A, B), GUIDE_CALL, SEARCH, _fetch(A), (OUTPUT, {"url": B}), (OUTPUT, {"url": A}))

    assert "Pick an article you read" in retry_prompts(result)[0]
    assert result.output == (_source_info(A), TEXT)


def test_an_article_that_could_not_be_opened_cannot_be_picked():
    blocked = BLOCKED[0]
    _, result = _run(
        _source(blocked, A),
        GUIDE_CALL,
        SEARCH,
        _fetch(blocked),
        (OUTPUT, {"url": blocked}),
        _fetch(A),
        (OUTPUT, {"url": A}),
    )

    assert "Pick an article you read" in retry_prompts(result)[0]
    assert result.output == (_source_info(A), TEXT)


def test_fails_when_the_search_keeps_finding_nothing():
    with pytest.raises(UnexpectedModelBehavior):
        _run(_source(), GUIDE_CALL, *[SEARCH] * 4)


def test_a_pick_made_without_reading_the_find_guide_is_sent_back():
    _, result = _run(_source(A), SEARCH, _fetch(A), (OUTPUT, {"url": A}), GUIDE_CALL, (OUTPUT, {"url": A}))

    assert 'Call get_guide with stage "find"' in retry_prompts(result)[0]
    assert result.output == (_source_info(A), TEXT)
