"""Tests for what ArticleInputs accepts."""

import pytest
from pydantic import ValidationError

from domain.model.article import ArticleInputs
from domain.model.job import JobContext


def test_level_outside_cefr_is_rejected():
    with pytest.raises(ValidationError):
        ArticleInputs(language="German", level="beginner")


def test_job_from_the_queue_without_a_level_has_no_level():
    ctx = JobContext.from_dict({"job_id": "j1", "inputs": {"language": "German", "topic": "AI"}})

    assert ctx.inputs.level is None
    assert ctx.inputs.language == "German"


def test_job_from_the_queue_keeps_where_the_article_starts():
    ctx = JobContext.from_dict({"job_id": "j1", "inputs": {"language": "German", "level": "B1", "start": "rewrite"}})

    assert ctx.inputs.start == "rewrite"
    assert ctx.inputs.level == "B1"
