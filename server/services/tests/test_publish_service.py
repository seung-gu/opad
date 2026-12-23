"""Tests for PublishService: check the text, put its source above it, save it."""

import pytest

from adapter.outbound.fake.article_repository import FakeArticleRepository
from domain.model.article import Article, ArticleInputs, ArticleStatus, SourceInfo
from domain.model.errors import ArticleRejectedError, DomainError
from services.publish_service import PublishService

TITLE = "Titel"
TEXT = "Ein einfacher Text."
SOURCE = SourceInfo(title="Titel", source_name="SWR", source_url="https://www.swr.de/a")


class FailingRepository(FakeArticleRepository):
    def save(self, article: Article) -> bool:
        return False


def test_publish_new_saves_a_finished_article_with_its_source_on_top():
    repo = FakeArticleRepository()

    article = PublishService(repo).publish_new("u1", TITLE, TEXT, "German", SOURCE, "B1")

    assert repo.get_by_id(article.id) is article
    assert article.status is ArticleStatus.COMPLETED
    assert article.user_id == "u1"
    assert article.inputs == ArticleInputs(language="German", level="B1", start="publish")
    assert article.source == SOURCE
    assert article.title == TITLE
    assert article.content == "[SWR](https://www.swr.de/a)\n\n" + TEXT


def test_publish_new_without_a_source_saves_the_text_as_it_is():
    article = PublishService(FakeArticleRepository()).publish_new("u1", TITLE, TEXT, "German")

    assert article.content == TEXT
    assert article.source is None


def test_a_rejected_article_is_not_saved_and_says_what_to_fix():
    repo = FakeArticleRepository()

    with pytest.raises(ArticleRejectedError) as error:
        PublishService(repo).publish_new("u1", TITLE, "Ein **fetter** Text.", "German", SOURCE)

    assert error.value.issues == ("The text uses bold (**word**). Write the body as plain text.",)
    assert repo.store == {}


def test_a_text_that_repeats_the_title_is_rejected():
    repo = FakeArticleRepository()

    with pytest.raises(ArticleRejectedError) as error:
        PublishService(repo).publish_new("u1", TITLE, "# Titel\n\nEin einfacher Text.", "German")

    assert "Pass the title as title" in error.value.issues[0]
    assert repo.store == {}


def test_publish_finishes_the_article_the_worker_made():
    repo = FakeArticleRepository()
    article = Article.create(ArticleInputs(language="German", level="B1", length="300", topic="AI"), "u1")

    article.set_content(TEXT, SOURCE, TITLE)

    PublishService(repo).publish(article)

    assert repo.get_by_id(article.id) is article
    assert article.status is ArticleStatus.COMPLETED
    assert article.inputs.start == "find"
    assert article.title == TITLE
    assert article.content == "[SWR](https://www.swr.de/a)\n\n" + TEXT


def test_a_failed_save_is_a_domain_error():
    with pytest.raises(DomainError, match="Failed to save"):
        PublishService(FailingRepository()).publish_new("u1", TITLE, TEXT, "German")
