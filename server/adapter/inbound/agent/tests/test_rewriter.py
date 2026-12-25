"""Rewriter agent: the tools it gets, whose words find_known_words returns, and what it must do first.

The model is scripted (no LLM). The MCP server and the guide are the real ones over a fake vocabulary repository.
"""

import asyncio
from datetime import datetime, timezone

import pytest
from pydantic_ai.messages import RetryPromptPart

from adapter.inbound.agent.rewriter import RewriterAgent
from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.agent_model import OUTPUT, Script
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.article import Article, ArticleInputs, ArticleStatus
from domain.model.guide import GUIDE
from domain.model.vocabulary import Entry, Origin, Sense, Word, WordLookup
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
GUIDE_CALL = ("get_guide", {"stage": "rewrite", "language": "German", "level": "B1"})
REWRITTEN = "# Titel\n\nDer neue Text."


def retry_prompts(result) -> list[str]:
    """What the agent told the model to fix, in order."""
    return [
        str(part.content)
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, RetryPromptPart)
    ]


def tool_returns(result) -> dict:
    """The value each tool returned, by tool name."""
    return {
        part.tool_name: part.content
        for message in result.all_messages()
        for part in message.parts
        if part.part_kind == "tool-return"
    }


def _article(user_id: str | None) -> Article:
    return Article(
        id="a1",
        inputs=ArticleInputs(language="German", level="B1", topic="Klimaschutz"),
        status=ArticleStatus.RUNNING,
        created_at=NOW,
        updated_at=NOW,
        user_id=user_id,
        content="Der Originaltext.",
    )


@pytest.fixture
def server():
    service = VocabularyService(FakeVocabularyRepository())
    entry = Entry(pos="noun", senses=(Sense(definition="house"),))
    word = Word(language="German", lemma="Haus", entries=(entry,), origin=Origin(source="api"))
    lookup = WordLookup(word=word, level="A1")
    service.save("u1", lookup, "a1", "Haus", "", "span-1")
    return create_server(service, DictionaryService(None, None), PublishService(FakeArticleRepository()), "")


def _run(server, *steps, user_id: str | None = "u1"):
    script = Script(*steps)
    article = _article(user_id)
    rewriter = RewriterAgent("test", server)
    with rewriter.agent.override(model=script.model):
        result = asyncio.run(rewriter.run(article))
    return script, result


def test_reads_the_guide_and_the_learners_words_then_hands_in_the_article(server):
    script, result = _run(
        server,
        GUIDE_CALL,
        ("find_known_words", {"language": "German", "level": "B1"}),
        (OUTPUT, {"response": REWRITTEN}),
    )

    assert script.tools == {"get_guide", "find_known_words"}
    returned = tool_returns(result)
    assert returned["get_guide"] == GUIDE.text("rewrite", "German", "B1")
    assert returned["find_known_words"] == ["Haus"]
    assert result.output == REWRITTEN


def test_without_a_user_there_are_no_known_words(server):
    _, result = _run(
        server,
        GUIDE_CALL,
        ("find_known_words", {"language": "German", "level": "B1"}),
        (OUTPUT, {"response": REWRITTEN}),
        user_id=None,
    )

    assert tool_returns(result)["find_known_words"] == []


def test_an_article_handed_in_without_reading_the_guide_is_sent_back(server):
    _, result = _run(server, (OUTPUT, {"response": REWRITTEN}), GUIDE_CALL, (OUTPUT, {"response": REWRITTEN}))

    assert 'Call get_guide with stage "rewrite"' in retry_prompts(result)[0]
    assert result.output == REWRITTEN


def test_the_guide_for_another_stage_does_not_count(server):
    review_guide = ("get_guide", {"stage": "review", "language": "German", "level": "B1"})
    _, result = _run(
        server, review_guide, (OUTPUT, {"response": REWRITTEN}), GUIDE_CALL, (OUTPUT, {"response": REWRITTEN})
    )

    assert 'stage "rewrite"' in retry_prompts(result)[0]


def test_a_guide_call_sent_together_with_the_article_does_not_count(server):
    # The model never saw the guide: it asked for it and handed in the article in the same response.
    _, result = _run(
        server, [GUIDE_CALL, (OUTPUT, {"response": REWRITTEN})], GUIDE_CALL, (OUTPUT, {"response": REWRITTEN})
    )

    assert 'Call get_guide with stage "rewrite"' in retry_prompts(result)[0]


def test_a_guide_call_that_failed_does_not_count(server):
    bad_call = ("get_guide", {"stage": "rewrite", "language": "German", "level": "b1"})  # not a CEFR level
    _, result = _run(server, bad_call, (OUTPUT, {"response": REWRITTEN}), GUIDE_CALL, (OUTPUT, {"response": REWRITTEN}))

    assert any('Call get_guide with stage "rewrite"' in prompt for prompt in retry_prompts(result))
    assert result.output == REWRITTEN


def test_a_guide_for_another_level_does_not_count(server):
    other_level = ("get_guide", {"stage": "rewrite", "language": "German", "level": "A2"})  # the article is B1
    _, result = _run(
        server, other_level, (OUTPUT, {"response": REWRITTEN}), GUIDE_CALL, (OUTPUT, {"response": REWRITTEN})
    )

    assert 'Call get_guide with stage "rewrite"' in retry_prompts(result)[0]
    assert result.output == REWRITTEN


def test_get_guide_may_fail_more_than_once_before_it_works(server):
    bad_call = (
        "get_guide",
        {"stage": "rewrite", "language": "German", "level": "B1", "topic": "AI"},
    )  # unknown argument
    _, result = _run(server, bad_call, bad_call, GUIDE_CALL, (OUTPUT, {"response": REWRITTEN}))

    assert result.output == REWRITTEN
