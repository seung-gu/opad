"""Tests for the title and the word count of an Article."""

from domain.model.article import Article, ArticleInputs, ArticleStatus, SourceInfo


def _article() -> Article:
    return Article.create(ArticleInputs(language="German", level="B1", length="300", topic="AI"), "u1")


def test_an_article_without_content_has_no_word_count():
    assert _article().word_count is None


def test_word_count_counts_the_content_and_not_the_length_asked_for():
    article = _article()

    article.set_content("SWR · 2026-12-18\n\n## Eins\n\n* Ein kurzer Text.", title="Titel")

    # SWR, the date, Eins, Ein, kurzer, Text: not ·, ## and *, and not the title
    assert article.word_count == 6
    assert article.inputs.length == "300"


def test_a_title_inside_the_text_is_not_taken_as_the_title():
    article = _article()

    article.set_content("# Titel\n\nEin Text.")

    assert article.title is None


def test_complete_keeps_the_text_source_and_title():
    article = _article()
    source = SourceInfo(title="Titel", source_name="SWR")
    article.set_content("Ein Text.", source, "Titel")

    article.complete()

    assert article.status is ArticleStatus.COMPLETED
    assert (article.content, article.source, article.title) == ("Ein Text.", source, "Titel")
