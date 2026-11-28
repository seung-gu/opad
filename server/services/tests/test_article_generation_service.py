"""Unit tests for article_generation_service module."""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, create_autospec

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from adapter.outbound.fake.article_repository import FakeArticleRepository
from domain.model.article import (
    Article,
    ArticleInputs,
    ArticleStatus,
    EditRecord,
    GenerationResult,
    SourceInfo,
)
from domain.model.token_usage import LLMCallResult
from port.inbound.token_usage import TokenUsageServicePort
from services.article_generation_service import ArticleGenerationService
from services.vocabulary_service import VocabularyService

TEST_INPUTS = ArticleInputs(language="German", level="B2", length="500", topic="AI")


class TestGenerateArticle(unittest.TestCase):
    """Test ArticleGenerationService.generate_article."""

    def setUp(self):
        """Set up test fixtures."""
        self.repo = FakeArticleRepository()
        self.article = Article.create(TEST_INPUTS, "user-123")
        self.repo.save(self.article)

    def test_generate_article_success(self):
        """Test successful article generation."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
                source_url="https://example.com",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        success = ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
            job_id="job-123",
        )

        self.assertTrue(success)

    def test_generate_article_updates_article_status(self):
        """Test that article status is updated to COMPLETED."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
        )

        saved_article = self.repo.get_by_id(self.article.id)
        self.assertEqual(saved_article.status, ArticleStatus.COMPLETED)
        self.assertEqual(saved_article.content, "Test article content")

    def test_generate_article_saves_source_and_edit_history(self):
        """Test that source and edit_history are saved."""
        mock_generator = MagicMock()
        edit_records = [
            EditRecord(
                original="Old sentence",
                replaced="New sentence",
                rationale="Clarity",
            ),
        ]
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
                source_url="https://example.com",
                author="John Doe",
            ),
            edit_history=edit_records,
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
        )

        saved_article = self.repo.get_by_id(self.article.id)
        self.assertIsNotNone(saved_article.source)
        self.assertEqual(saved_article.source.title, "Test Title")
        self.assertEqual(saved_article.source.author, "John Doe")
        self.assertEqual(len(saved_article.edit_history), 1)
        self.assertEqual(saved_article.edit_history[0].original, "Old sentence")

    def test_generate_article_returns_false_if_save_fails(self):
        """Test that False is returned if repo.save fails."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        mock_repo = MagicMock()
        mock_repo.save.return_value = False

        success = ArticleGenerationService(
            generator=mock_generator,
            repo=mock_repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
        )

        self.assertFalse(success)

    def test_generate_article_passes_job_context_to_generator(self):
        """Test that job_id and article_id are passed to generate()."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
            job_id="job-123",
        )

        mock_generator.generate.assert_called_once()
        call_kwargs = mock_generator.generate.call_args[1]
        self.assertEqual(call_kwargs["job_id"], "job-123")
        self.assertEqual(call_kwargs["article_id"], self.article.id)

    def test_generate_article_uses_empty_job_id_when_none(self):
        """Test that empty string is passed when job_id is None."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
            job_id=None,
        )

        call_kwargs = mock_generator.generate.call_args[1]
        self.assertEqual(call_kwargs["job_id"], "")

    def test_generate_article_tracks_token_usage(self):
        """Test that token usage is tracked when available."""
        mock_generator = MagicMock()
        agent_usage = [
            (
                "ArticleResearcher",
                LLMCallResult(
                    model="gpt-4",
                    prompt_tokens=100,
                    completion_tokens=50,
                    total_tokens=150,
                    estimated_cost=0.001,
                ),
            ),
        ]
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=agent_usage,
        )
        mock_generator.generate.return_value = result

        mock_token_usage = create_autospec(TokenUsageServicePort, instance=True)

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
            token_usage=mock_token_usage,
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
            job_id="job-123",
        )

        # Verify track_agent_usage was called with what the port takes
        mock_token_usage.track_agent_usage.assert_called_once_with(agent_usage, "user-123", self.article.id, "job-123")

    def test_generate_article_skips_token_tracking_if_no_user_id(self):
        """Test that token tracking is skipped if user_id is None."""
        mock_generator = MagicMock()
        agent_usage = [
            (
                "ArticleResearcher",
                LLMCallResult(
                    model="gpt-4",
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=150,
                    estimated_cost=0.0,
                ),
            ),
        ]
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=agent_usage,
        )
        mock_generator.generate.return_value = result

        mock_token_usage = create_autospec(TokenUsageServicePort, instance=True)

        success = ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
            token_usage=mock_token_usage,
        ).generate_article(
            article=self.article,
            user_id=None,  # No user
            inputs=TEST_INPUTS,
        )

        self.assertTrue(success)
        mock_token_usage.track_agent_usage.assert_not_called()

    def test_generate_article_skips_token_tracking_if_no_usage_data(self):
        """Test that token tracking is skipped if agent_usage is empty."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],  # No usage data
        )
        mock_generator.generate.return_value = result

        mock_token_usage = create_autospec(TokenUsageServicePort, instance=True)

        success = ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(None),
            token_usage=mock_token_usage,
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
        )

        self.assertTrue(success)
        mock_token_usage.track_agent_usage.assert_not_called()

    def test_generate_article_gets_vocabulary(self):
        """Test that vocabulary is retrieved and passed to generator."""
        mock_generator = MagicMock()
        result = GenerationResult(
            content="Test article content",
            source=SourceInfo(
                title="Test Title",
                source_name="Test Source",
            ),
            edit_history=[],
            agent_usage=[],
        )
        mock_generator.generate.return_value = result

        mock_vocab = MagicMock()
        mock_vocab.find_lemmas.return_value = ["word1", "word2"]

        ArticleGenerationService(
            generator=mock_generator,
            repo=self.repo,
            vocabulary=VocabularyService(mock_vocab),
        ).generate_article(
            article=self.article,
            user_id="user-123",
            inputs=TEST_INPUTS,
        )

        # Verify generator.generate was called with vocabulary
        mock_generator.generate.assert_called_once()
        call_args = mock_generator.generate.call_args
        vocab_arg = call_args[0][1]  # Second positional argument
        self.assertEqual(vocab_arg, ["word1", "word2"])


if __name__ == "__main__":
    unittest.main()
