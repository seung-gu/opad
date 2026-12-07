"""Tests for the writing rules: the guide each stage gets, and the checks on what was written."""

from datetime import datetime, timezone

from domain.model.article import Article, ArticleInputs, ArticleStatus
from domain.model.guide import GUIDE

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
BEFORE = (
    'Studienleiter Felix Wagner sagt: "Das Wichtigste ist die Entfernung zu Stadtzentrum und Jobs." ' + "wort " * 200
)
CLEAN = "# Titel\n\nEin einfacher Text ohne Formatierung.\n\n* erster Punkt\n* zweiter Punkt"


def _article(content: str = BEFORE, length: str | None = None, language: str = "German") -> Article:
    return Article(
        id="a1",
        inputs=ArticleInputs(language=language, level="B1", length=length),
        status=ArticleStatus.RUNNING,
        created_at=NOW,
        updated_at=NOW,
        content=content,
    )


def _check(text: str, stage: str = "rewrite", **kwargs):
    return GUIDE.check(stage, text, _article(**kwargs))


# ── text: the guide for a stage ──


def test_rewrite_guide_names_language_level_and_length():
    guide = GUIDE.text("rewrite", "German", "B1", "300")
    assert "Write the article in German." in guide
    assert "CEFR level B1" in guide
    assert "about 300 words" in guide
    assert "Never invent information" in guide and "find_known_words" in guide


def test_review_guide_has_the_review_rules_and_not_the_rewrite_ones():
    guide = GUIDE.text("review", "German", "B1", "300")
    assert "Fix grammar errors" in guide
    assert "too difficult for CEFR level B1" in guide
    assert "Never invent information" not in guide
    assert "about 300 words" in guide


def test_both_guides_share_the_rules_for_any_text():
    for stage in ("rewrite", "review"):
        guide = GUIDE.text(stage, "German")
        for rule in ("Keep direct quotes", "any other formatting", "vocabulary list", "Do not write a source section"):
            assert rule in guide, (stage, rule)


def test_find_guide_has_the_search_rules_and_none_for_writing():
    guide = GUIDE.text("find", "German", "B1", "300")
    assert "Write search queries in German." in guide
    assert "close to CEFR level B1" in guide and "about 300 words" in guide
    assert "Avoid roundups" in guide
    assert "Write the article in" not in guide and "formatting" not in guide


def test_find_guide_keeps_the_topic_rule_without_level_or_length():
    guide = GUIDE.text("find", "German")
    assert "fits the topic best" in guide
    assert "CEFR" not in guide and "words." not in guide


def test_find_has_no_code_checks():
    assert _check("", stage="find").ok


def test_rules_that_need_a_missing_level_or_length_are_left_out():
    guide = GUIDE.text("rewrite", "German")
    assert "CEFR" not in guide
    assert "Aim for about" not in guide
    for level in ("b1", "Intermediate", "B1+"):
        assert "CEFR" not in GUIDE.text("rewrite", "German", level, "300")


# ── check: formatting and vocabulary lists ──


def test_an_empty_article_is_sent_back():
    for text in ("", "   \n ", "## \n\n*"):
        assert _check(text, stage="review").issues == ["The article is empty. Hand in the whole article."], repr(text)


def test_clean_text_passes():
    result = _check(CLEAN)
    assert result.ok and result.warnings == []


def test_bold_italics_and_backticks_are_blocked():
    for text, mark in (
        ("Ein **wichtiges** Wort.", "bold"),
        ("Ein **wich\ntiges** Wort.", "bold"),
        ("Ein *wichtiges* Wort.", "italics"),
        ("Ein _wichtiges_ Wort.", "italics"),
        ("Ein `wichtiges` Wort.", "backticks"),
    ):
        result = _check(text)
        assert len(result.issues) == 1 and mark in result.issues[0], text


def test_blanks_spaced_marks_bullets_and_urls_are_not_formatting():
    for text in (
        "Fill in: ___ and ___.",
        "2 ** 3 ** 4",
        "a * b * c",
        "Lehrer*innen und Schüler*innen",
        "* erster Punkt\n* zweiter Punkt\n\nSiehe https://example.com/a_b_c und snake_case_name.",
    ):
        assert _check(text).ok, text


def test_vocabulary_section_is_blocked():
    for language, text in (
        ("English", "Text.\n\n## Vocabulary\n\n- Hund: dog"),
        ("English", "Text.\n\n### Key Vocabulary"),
        ("English", "Text.\n\nKey vocabulary:\n- Hund"),
        ("English", "Text.\n\n## New words"),
        ("German", "Text.\n\nWortschatz:\n- Hund"),
        ("German", "Text.\n\n## Wichtige Wörter"),
        ("French", "Text.\n\n## Lexique"),
        ("Korean", "본문.\n\n## 단어"),
        ("Korean", "본문.\n\n## 주요 어휘"),
    ):
        result = _check(text, language=language)
        assert len(result.issues) == 1 and "vocabulary list" in result.issues[0], (language, text)


def test_an_english_title_is_caught_in_any_language():
    assert not _check("Text.\n\n## Key Vocabulary", language="German").ok


def test_titles_of_other_languages_are_not_looked_for():
    assert _check("Text.\n\n## Lexique", language="German").ok


def test_a_title_or_sentence_that_only_contains_a_vocabulary_word_is_fine():
    for language, text in (
        ("English", "# The Vocabulary of Climate Change\n\nText."),
        ("German", "# Wie Kinder ihren Wortschatz erweitern\n\nText."),
        ("Korean", "# 어휘력이 성적을 좌우한다\n\nText."),
        ("English", "## New Words for a New Era\n\nText."),
        ("German", "Kinder lernen neuen Wortschatz in der Schule."),
    ):
        assert _check(text, language=language).ok, text


# ── check: length ──


def test_length_within_a_quarter_of_the_request_passes():
    for count in (80, 125):
        result = _check("wort " * count, length="100")
        assert result.ok and result.warnings == [], count


def test_too_long_is_sent_back():
    result = _check("wort " * 140, length="100")
    assert result.issues == ["The text has 140 words, more than the target of about 100. Shorten it."]


def test_too_short_only_warns():
    result = _check("wort " * 60, length="100")
    assert result.ok
    assert result.warnings == ["The text has 60 words; the target is about 100."]


def test_a_short_text_before_lowers_the_target_so_it_is_not_padded():
    short_before = "wort " * 150
    assert _check("wort " * 140, length="300", content=short_before).ok
    assert _check("wort " * 100, length="300", content=short_before).warnings == [
        "The text has 100 words; the target is about 150."
    ]
    assert _check("wort " * 278, length="300", content=short_before).issues == [
        "The text has 278 words, more than the target of about 150. Shorten it."
    ]


def test_review_is_not_held_to_the_length_limit():
    rewrite_at_the_edge = "wort " * 375
    assert _check("wort " * 377, stage="review", length="300", content=rewrite_at_the_edge).ok


def test_a_length_that_is_not_a_plain_number_is_no_length():
    assert _check("wort " * 5, length="²").ok


def test_markdown_marks_are_not_counted_as_words():
    # 125 words is the limit for 100. The ## and * would make it 129 if they counted.
    text = "## Eins\n\n## Zwei\n\n## Drei\n\n" + "* wort\n" * 4 + "wort " * 118
    assert _check(text, length="100").ok


def test_no_length_means_no_length_check():
    result = _check("wort " * 5)
    assert result.ok and result.warnings == []
