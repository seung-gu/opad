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
from services.vocabulary_service import VocabularyService
from services.writing_service import WritingService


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
    return create_server(VocabularyService(repo), WritingService())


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

    assert set(tools) == {"get_writing_guide", "find_known_words"}
    assert all(tool.annotations.readOnlyHint for tool in tools.values())


def test_find_known_words_takes_no_user_id_argument(server):
    properties = _tools(server)["find_known_words"].inputSchema["properties"]

    assert set(properties) == {"language", "level"}


def test_get_writing_guide_with_and_without_level_and_length(server):
    full = _call(server, "get_writing_guide", {"language": "German", "level": "B1", "length": "300"})
    bare = _call(server, "get_writing_guide", {"language": "German"})

    assert full == WritingService().get_writing_guide("German", "B1", "300")
    assert "CEFR level B1" in full and "about 300 words" in full
    assert bare == WritingService().get_writing_guide("German")
    assert "CEFR" not in bare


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
        _call(server, "get_writing_guide", {"language": "German", "level": "Z9"})
