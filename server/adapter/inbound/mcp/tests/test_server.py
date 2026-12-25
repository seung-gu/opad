"""MCP server: the tools it lists and what calling them returns.

Connects with the in-memory client (fastmcp.Client), so no server is started. The services are
the real ones; only the repositories are fakes. Login over /mcp is in test_login.py.
"""

import asyncio

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.guide import GUIDE
from domain.model.language import LANGUAGES
from domain.model.vocabulary import Entry, Origin, Sense, Word, WordLookup
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService


def _save(service: VocabularyService, user_id: str, lemma: str, level: str, language: str = "German") -> None:
    entry = Entry(senses=(Sense(definition=lemma),))
    word = Word(language=language, lemma=lemma, entries=(entry,), origin=Origin(source="api"))
    service.save(user_id, WordLookup(word=word, level=level), "a1", lemma, "", f"span-{lemma}")


@pytest.fixture
def articles():
    return FakeArticleRepository()


@pytest.fixture
def server(articles):
    service = VocabularyService(FakeVocabularyRepository())
    _save(service, "u1", "Haus", "A1")
    _save(service, "u1", "Wirtschaft", "B2")
    _save(service, "u1", "house", "A1", language="English")
    _save(service, "u2", "Arbeit", "A1")
    return create_server(service, DictionaryService(None, None), PublishService(articles), "https://opad.test")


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


def test_lists_the_tools_and_only_publish_article_and_save_words_write(server):
    tools = _tools(server)

    assert set(tools) == {"get_guide", "find_known_words", "publish_article", "look_up_words", "save_words"}
    assert tools["get_guide"].annotations.readOnlyHint
    assert tools["find_known_words"].annotations.readOnlyHint
    assert tools["look_up_words"].annotations.readOnlyHint
    for name in ("publish_article", "save_words"):
        assert not tools[name].annotations.readOnlyHint
        assert not tools[name].annotations.destructiveHint


def test_no_tool_takes_a_user_id_argument(server):
    tools = _tools(server)

    assert set(tools["find_known_words"].inputSchema["properties"]) == {"language", "level"}
    assert set(tools["publish_article"].inputSchema["properties"]) == {
        "title",
        "content",
        "language",
        "level",
        "source",
    }


def test_every_tool_takes_only_the_supported_languages(server, articles):
    tools = _tools(server)

    for name in ("get_guide", "find_known_words", "publish_article"):
        assert tools[name].inputSchema["properties"]["language"]["enum"] == list(LANGUAGES)
    with pytest.raises(ToolError):
        _call(
            server,
            "publish_article",
            {"title": "Titel", "content": "Ein Text.", "language": "Deutsch", "level": "B1"},
            {"user_id": "u1"},
        )
    assert articles.store == {}


def test_get_guide_for_each_stage(server):
    rewrite = _call(server, "get_guide", {"stage": "rewrite", "language": "German", "level": "B1", "length": "300"})
    review = _call(server, "get_guide", {"stage": "review", "language": "German", "level": "B1"})

    assert rewrite == GUIDE.text("rewrite", "German", "B1", "300")
    assert "CEFR level B1" in rewrite
    assert "about 300 words" in rewrite
    assert review == GUIDE.text("review", "German", "B1")
    assert "Fix grammar errors" in review
    assert "about" not in review
    find = _call(server, "get_guide", {"stage": "find", "language": "German", "level": "B1"})
    assert find == GUIDE.text("find", "German", "B1")
    assert "Write search queries in German." in find


def test_get_guide_takes_the_length_as_a_number(server):
    guide = _call(server, "get_guide", {"stage": "rewrite", "language": "German", "level": "B1", "length": 300})

    assert "about 300 words" in guide


def test_get_guide_rejects_an_unknown_stage(server):
    with pytest.raises(ToolError):
        _call(server, "get_guide", {"stage": "translate", "language": "German", "level": "B1"})


def test_find_known_words_reads_the_user_from_meta(server):
    words = _call(server, "find_known_words", {"language": "German", "level": "A1"}, meta={"user_id": "u1"})

    # u1's German words up to A2 (one level above A1): not B2, not English, not u2's
    assert words == ["Haus"]


def test_every_tool_needs_a_level_and_says_what_to_do_without_one(server, articles):
    # Without a level the guide drops its level rules and find_known_words returns every level,
    # so a caller that does not know it has to ask the learner or judge the text.
    tools = _tools(server)
    calls = {
        "get_guide": {"stage": "rewrite", "language": "German"},
        "find_known_words": {"language": "German"},
        "publish_article": {"title": "Titel", "content": "Ein Text.", "language": "German"},
    }

    for name, arguments in calls.items():
        schema = tools[name].inputSchema
        assert "level" in schema["required"]
        assert "ask them" in schema["properties"]["level"]["description"]
        with pytest.raises(ToolError):
            _call(server, name, arguments, meta={"user_id": "u1"})
    assert articles.store == {}


def test_find_known_words_without_meta_is_empty(server):
    assert _call(server, "find_known_words", {"language": "German", "level": "A1"}) == []


def test_level_outside_cefr_is_rejected(server):
    with pytest.raises(ToolError):
        _call(server, "get_guide", {"stage": "rewrite", "language": "German", "level": "Z9"})


def test_the_publish_guide_asks_for_the_title_and_the_source_as_arguments(server):
    guide = _call(server, "get_guide", {"stage": "publish", "language": "German", "level": "B1"})

    assert "Pass it as title" in guide
    assert "pass it as source" in guide


def test_publish_article_saves_it_for_the_caller_and_returns_its_link(server, articles):
    source = {"title": "Neue Wohnungen", "source_name": "Tagesschau", "source_url": "https://www.tagesschau.de/a"}

    link = _call(
        server,
        "publish_article",
        {"title": "Titel", "content": "Ein Text.", "language": "German", "level": "B1", "source": source},
        meta={"user_id": "u1"},
    )

    (article,) = articles.store.values()
    assert link == f"https://opad.test/articles/{article.id}"
    assert article.user_id == "u1"
    assert article.inputs.level == "B1"
    assert article.inputs.start == "publish"
    assert article.title == "Titel"
    # the source goes above the article, as a line of its own
    assert article.content == "[Tagesschau](https://www.tagesschau.de/a)\n\nEin Text."


def test_publish_article_needs_a_title_and_a_text_without_it(server, articles):
    text = {"content": "Ein Text.", "language": "German", "level": "B1"}

    for arguments in (text, {**text, "title": ""}):
        with pytest.raises(ToolError):
            _call(server, "publish_article", arguments, meta={"user_id": "u1"})
    with pytest.raises(ToolError, match="Pass the title as title"):
        _call(
            server,
            "publish_article",
            {**text, "title": "Titel", "content": "# Titel\n\nEin Text."},
            meta={"user_id": "u1"},
        )
    assert articles.store == {}


def test_publish_article_breaking_a_rule_is_not_saved_and_says_what_to_fix(server, articles):
    with pytest.raises(ToolError, match="Not saved. Fix this and publish again: The text uses bold"):
        _call(
            server,
            "publish_article",
            {"title": "Titel", "content": "Ein **fetter** Text.", "language": "German", "level": "B1"},
            meta={"user_id": "u1"},
        )

    assert articles.store == {}
