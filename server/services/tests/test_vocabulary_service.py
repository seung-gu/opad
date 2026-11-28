"""Tests for find_known_words."""

from unittest.mock import MagicMock

from services.vocabulary_service import VocabularyService


def test_asks_for_a1_to_one_level_above_and_at_most_50():
    vocab = MagicMock()
    vocab.find_lemmas.return_value = ["Haus", "Arbeit"]

    assert VocabularyService(vocab).find_known_words("u1", "German", "B1") == ["Haus", "Arbeit"]
    vocab.find_lemmas.assert_called_once_with(
        user_id="u1", language="German", levels=["A1", "A2", "B1", "B2"], limit=50
    )


def test_no_level_asks_for_all_levels():
    vocab = MagicMock()
    VocabularyService(vocab).find_known_words("u1", "German", None)
    assert vocab.find_lemmas.call_args.kwargs["levels"] == ["A1", "A2", "B1", "B2", "C1", "C2"]


def test_no_user_language_or_repository_gives_nothing():
    vocab = MagicMock()
    assert VocabularyService(vocab).find_known_words(None, "German", "B1") == []
    assert VocabularyService(vocab).find_known_words("u1", "", "B1") == []
    assert VocabularyService(None).find_known_words("u1", "German", "B1") == []
    vocab.find_lemmas.assert_not_called()


def test_repository_returning_none_gives_nothing():
    vocab = MagicMock()
    vocab.find_lemmas.return_value = None
    assert VocabularyService(vocab).find_known_words("u1", "German", "B1") == []
