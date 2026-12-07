"""MCP server: the tools it lists and what calling them returns.

Connects with the in-memory client (fastmcp.Client), so no server is started. The services are
the real ones; only the vocabulary repository is a fake.
"""

import asyncio
from datetime import datetime, timezone

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.vocabulary import Vocabulary
from services.guide_service import GuideService
from services.vocabulary_service import VocabularyService


def _saved(user_id: str, lemma: str, level: str, language: str = "German") -> Vocabulary:
    return Vocabulary(
        id=f"{user_id}-{lemma}",
        article_id="a1",
        word=lemma,
        lemma=lemma,
        definition="",
        sentence="",
        language=language,
        created_at=datetime.now(timezone.utc),
        level=level,
        user_id=user_id,
    )


@pytest.fixture
def server():
    repo = FakeVocabularyRepository()
    for vocab in (
        _saved("u1", "Haus", "A1"),
        _saved("u1", "Wirtschaft", "B2"),
        _saved("u1", "house", "A1", language="English"),
        _saved("u2", "Arbeit", "A1"),
    ):
        repo.save(vocab)
    return create_server(VocabularyService(repo), GuideService())


def _call(server, tool: str, arguments: dict, meta: dict | None = None):
    async def run():
        async with Client(server) as client:
            return (await client.call_tool(tool, arguments, meta=meta)).data

    return asyncio.run(run())


def _tools(server) -> dict:
    async def run():
        async with Client(server) as client:
            return {tool.name: tool for tool in await client.list_tools()}

    return asyncio.run(run())


def test_lists_two_read_only_tools(server):
    tools = _tools(server)

    assert set(tools) == {"get_guide", "find_known_words"}
    assert all(tool.annotations.readOnlyHint for tool in tools.values())


def test_find_known_words_takes_no_user_id_argument(server):
    properties = _tools(server)["find_known_words"].inputSchema["properties"]

    assert set(properties) == {"language", "level"}


def test_get_guide_for_each_stage(server):
    rewrite = _call(server, "get_guide", {"stage": "rewrite", "language": "German", "level": "B1", "length": "300"})
    review = _call(server, "get_guide", {"stage": "review", "language": "German", "level": "B1"})

    assert rewrite == GuideService().get_guide("rewrite", "German", "B1", "300")
    assert "CEFR level B1" in rewrite and "about 300 words" in rewrite
    assert review == GuideService().get_guide("review", "German", "B1")
    assert "Fix grammar errors" in review and "about" not in review
    find = _call(server, "get_guide", {"stage": "find", "language": "German"})
    assert find == GuideService().get_guide("find", "German")
    assert "Write search queries in German." in find


def test_get_guide_takes_the_length_as_a_number(server):
    guide = _call(server, "get_guide", {"stage": "rewrite", "language": "German", "length": 300})

    assert "about 300 words" in guide


def test_get_guide_rejects_an_unknown_stage(server):
    with pytest.raises(ToolError):
        _call(server, "get_guide", {"stage": "publish", "language": "German"})


def test_find_known_words_reads_the_user_from_meta(server):
    words = _call(server, "find_known_words", {"language": "German", "level": "A1"}, meta={"user_id": "u1"})

    # u1's German words up to A2 (one level above A1): not B2, not English, not u2's
    assert words == ["Haus"]


def test_find_known_words_without_level_returns_all_levels(server):
    words = _call(server, "find_known_words", {"language": "German"}, meta={"user_id": "u1"})

    assert sorted(words) == ["Haus", "Wirtschaft"]


def test_find_known_words_without_meta_is_empty(server):
    assert _call(server, "find_known_words", {"language": "German", "level": "A1"}) == []


def test_level_outside_cefr_is_rejected(server):
    with pytest.raises(ToolError):
        _call(server, "get_guide", {"stage": "rewrite", "language": "German", "level": "Z9"})
