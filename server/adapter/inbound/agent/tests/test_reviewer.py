"""Reviewer agent: the one MCP tool it gets, and the checks its answer has to pass.

The model is scripted (no LLM). The MCP server and the guide are the real ones.
"""

import asyncio
from datetime import datetime, timezone

import pytest
from pydantic_ai.exceptions import UnexpectedModelBehavior

from adapter.inbound.agent.reviewer import create_reviewer_agent
from adapter.inbound.agent.tests.scripted import OUTPUT, Script, retry_prompts
from adapter.inbound.mcp.server import create_server
from domain.model.article import Article, ArticleInputs, ArticleStatus
from services.guide_service import GuideService
from services.vocabulary_service import VocabularyService

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
REWRITTEN = "# Titel\n\nDer Text ist gutt. Er sagt: „Das ist die wichtigste Sache hier.“"
CLEAN = "# Titel\n\nDer Text ist gut. Er sagt: „Das ist die wichtigste Sache hier.“"
BOLD = "# Titel\n\nDer Text ist **gut**."
MISQUOTED = "# Titel\n\nDer Text ist gut. Er sagt: „Das ist hier die allerwichtigste Sache.“"
GUIDE_CALL = ("get_guide", {"stage": "review", "language": "German", "level": "B1"})


def _run(*steps):
    script = Script(*steps)
    article = Article(
        id="a1",
        inputs=ArticleInputs(language="German", level="B1"),
        status=ArticleStatus.RUNNING,
        created_at=NOW,
        updated_at=NOW,
        content=REWRITTEN,
    )
    agent = create_reviewer_agent("test", create_server(VocabularyService(None), GuideService()), GuideService())
    result = asyncio.run(
        agent.run(article.model_dump_json(include={"inputs", "content"}), model=script.model, deps=article)
    )
    return script, result


def test_reads_the_review_guide_and_returns_the_final_article():
    script, result = _run(GUIDE_CALL, (OUTPUT, {"response": CLEAN}))

    assert script.tools == {"get_guide"}  # no find_known_words
    assert result.output == CLEAN


def test_an_article_that_breaks_a_rule_is_sent_back():
    _, result = _run(GUIDE_CALL, (OUTPUT, {"response": BOLD}), (OUTPUT, {"response": CLEAN}))

    assert "bold" in retry_prompts(result)[0]
    assert result.output == CLEAN


def test_a_quote_changed_in_review_is_sent_back():
    _, result = _run(GUIDE_CALL, (OUTPUT, {"response": MISQUOTED}), (OUTPUT, {"response": CLEAN}))

    assert "not word for word" in retry_prompts(result)[0]


def test_fails_when_it_still_breaks_the_rules_after_five_retries():
    with pytest.raises(UnexpectedModelBehavior):
        _run(GUIDE_CALL, *[(OUTPUT, {"response": BOLD})] * 7)
