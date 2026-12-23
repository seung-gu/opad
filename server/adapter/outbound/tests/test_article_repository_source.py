"""Tests for the source in the Mongo article repository."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from domain.model.article import Article, ArticleInputs, SourceInfo

NOW = datetime(2026, 11, 1, tzinfo=timezone.utc)
SOURCE = {
    "title": "Titel",
    "source_name": "Zeitung",
    "source_url": "https://news.test/a",
    "author": None,
    "publication_date": "2026-11-01",
}


def _mongo_repo() -> tuple[MongoArticleRepository, MagicMock]:
    collection = MagicMock()
    db = MagicMock()
    db.__getitem__.return_value = collection
    return MongoArticleRepository(db), collection


def _doc(**overrides) -> dict:
    doc = {
        "_id": "a1",
        "inputs": {"language": "German", "level": "B1", "length": "300", "topic": "AI"},
        "status": "completed",
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(overrides)
    return doc


def test_saves_source_as_a_plain_dict():
    repo, collection = _mongo_repo()
    article = Article.create(ArticleInputs(language="German", level="B1"), "u1")
    article.set_content("Der Text.", SourceInfo(**SOURCE))

    assert repo.save(article)

    saved = collection.update_one.call_args.args[1]["$set"]
    assert saved["source"] == SOURCE


def test_reads_source_back():
    repo, collection = _mongo_repo()
    collection.find_one.return_value = _doc(source=SOURCE)

    article = repo.get_by_id("a1")

    assert article.source == SourceInfo(**SOURCE)
