"""Tests for title in the Mongo article repository."""

from unittest.mock import MagicMock

from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from domain.model.article import Article, ArticleInputs


def _saved(collection: MagicMock) -> dict:
    """The document the last save wrote."""
    update = collection.update_one.call_args.args[1]
    return {**update["$set"], **update["$setOnInsert"]}


def _mongo_repo() -> tuple[MongoArticleRepository, MagicMock]:
    collection = MagicMock()
    db = MagicMock()
    db.__getitem__.return_value = collection
    return MongoArticleRepository(db), collection


def _article() -> Article:
    article = Article.create(ArticleInputs(language="German", level="B1", start="publish"), "u1")
    article.set_content("Ein Text.", title="Titel")
    article.complete()
    return article


def test_mongo_reads_an_article_back_as_it_was_saved():
    repo, collection = _mongo_repo()
    article = _article()

    assert repo.save(article)
    document = _saved(collection)
    collection.find_one.return_value = document

    assert document["title"] == "Titel"
    # counted from the content each time, so it is not kept
    assert "word_count" not in document
    assert repo.get_by_id(article.id) == article


def test_mongo_reads_a_document_saved_before_title_existed():
    repo, collection = _mongo_repo()
    repo.save(_article())
    document = _saved(collection)
    del document["title"]
    collection.find_one.return_value = document

    assert repo.get_by_id("a1").title is None
