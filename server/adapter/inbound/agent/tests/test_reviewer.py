"""Reviewer agent: the one MCP tool it gets, and the checks its answer has to pass.

The model is scripted (no LLM). The MCP server and the guide are the real ones.
"""

import asyncio
from datetime import datetime, timezone

import pytest
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import RetryPromptPart

from adapter.inbound.agent.reviewer import ReviewerAgent
from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.agent_model import OUTPUT, Script
from adapter.outbound.fake.article_repository import FakeArticleRepository
from domain.model.article import Article, ArticleInputs, ArticleStatus
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
REWRITTEN = "# Titel\n\nDer Text ist gutt. Er sagt: „Das ist die wichtigste Sache hier.“"
CLEAN = "# Titel\n\nDer Text ist gut. Er sagt: „Das ist die wichtigste Sache hier.“"
BOLD = "# Titel\n\nDer Text ist **gut**."
GUIDE_CALL = ("get_guide", {"stage": "review", "language": "German", "level": "B1"})


def retry_prompts(result) -> list[str]:
    """What the agent told the model to fix, in order."""
    return [
        str(part.content)
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, RetryPromptPart)
    ]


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
    reviewer = ReviewerAgent(
        "test",
        create_server(
            VocabularyService(None), DictionaryService(None, None), PublishService(FakeArticleRepository()), ""
        ),
    )
    with reviewer.agent.override(model=script.model):
        result = asyncio.run(reviewer.run(article))
    return script, result


def test_reads_the_review_guide_and_returns_the_final_article():
    script, result = _run(GUIDE_CALL, (OUTPUT, {"response": CLEAN}))

    assert script.tools == {"get_guide"}  # no find_known_words
    assert result.output == CLEAN


def test_an_article_that_breaks_a_rule_is_sent_back():
    _, result = _run(GUIDE_CALL, (OUTPUT, {"response": BOLD}), (OUTPUT, {"response": CLEAN}))

    assert "bold" in retry_prompts(result)[0]
    assert result.output == CLEAN


def test_an_answer_is_sent_back_up_to_five_times():
    _, result = _run(GUIDE_CALL, *[(OUTPUT, {"response": BOLD})] * 5, (OUTPUT, {"response": CLEAN}))

    assert len(retry_prompts(result)) == 5
    assert result.output == CLEAN


def test_fails_after_the_fifth_time():
    with pytest.raises(UnexpectedModelBehavior):
        _run(GUIDE_CALL, *[(OUTPUT, {"response": BOLD})] * 6)
