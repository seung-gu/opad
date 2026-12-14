"""Unit tests for article vocabularies route."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parents[4]))  # server/

from fastapi.testclient import TestClient

from adapter.inbound.api.dependencies import get_article_repo, get_vocabulary_service
from adapter.inbound.api.main import app
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.security import get_current_user_required
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.article import Article, ArticleInputs, ArticleStatus
from domain.model.vocabulary import Entry, Origin, Sense, Word, WordLookup
from services.vocabulary_service import VocabularyService


class TestGetArticleVocabularies(unittest.TestCase):
    """Test cases for GET /articles/{article_id}/vocabularies endpoint."""

    def setUp(self):
        """Set up test client and fixtures."""
        self.client = TestClient(app)
        self.mock_user = UserResponse(
            id="test-user-123",
            email="test@example.com",
            name="Test User",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            provider="email",
        )
        self.article_id = "test-article-123"
        self.repo = FakeArticleRepository()
        self.vocab_repo = FakeVocabularyRepository()

    def tearDown(self):
        """Clean up dependency overrides."""
        app.dependency_overrides.clear()

    def _setup_auth_and_repo(self):
        """Common setup for authenticated requests with fake repo."""
        app.dependency_overrides[get_current_user_required] = lambda: self.mock_user
        app.dependency_overrides[get_article_repo] = lambda: self.repo
        app.dependency_overrides[get_vocabulary_service] = lambda: VocabularyService(self.vocab_repo)

    def _create_test_article(self, user_id="test-user-123", status=ArticleStatus.COMPLETED):
        """Create a test article in the fake repo."""
        article = Article(
            id=self.article_id,
            inputs=ArticleInputs(language="English", level="B2", length="500", topic="AI"),
            status=status,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            user_id=user_id,
            content="Test content" if status == ArticleStatus.COMPLETED else None,
        )
        self.repo.save(article)

    def test_get_article_vocabularies_success(self):
        """Test successful retrieval of article vocabularies."""
        self._setup_auth_and_repo()
        self._create_test_article()
        service = VocabularyService(self.vocab_repo)

        def save(lemma: str, article_id: str, span_id: str, user_id: str = "test-user-123") -> None:
            entry = Entry(pos="noun", senses=(Sense(definition=f"a {lemma}"),))
            word = Word(language="English", lemma=lemma, entries=(entry,), origin=Origin(source="api"))
            service.save(user_id, WordLookup(word=word), article_id, lemma, "This is a test.", span_id)

        save("test", self.article_id, "span-1")
        save("trial", self.article_id, "span-2")
        save("test", "other-article", "span-1")
        save("test", self.article_id, "span-3", user_id="someone-else")

        response = self.client.get(f"/articles/{self.article_id}/vocabularies")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Only the user's words saved from this article, newest first, each with its own entry
        self.assertEqual([(word["lemma"], word["span_id"]) for word in data], [("trial", "span-2"), ("test", "span-1")])
        self.assertEqual({word["article_id"] for word in data}, {self.article_id})
        self.assertEqual(data[0]["entry"]["senses"][0]["definition"], "a trial")
        self.assertEqual(data[0]["sense"], "a trial")
        self.assertNotIn("user_id", data[0])

    def test_get_article_vocabularies_article_not_found(self):
        """Test 404 response when article doesn't exist."""
        self._setup_auth_and_repo()
        # Don't create article → repo.get_by_id returns None

        response = self.client.get(f"/articles/{self.article_id}/vocabularies")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Article not found", response.json()["detail"])

    def test_get_article_vocabularies_unauthorized_access(self):
        """Test 403 response when user doesn't own the article."""
        self._setup_auth_and_repo()
        self._create_test_article(user_id="different-user-456")

        response = self.client.get(f"/articles/{self.article_id}/vocabularies")

        self.assertEqual(response.status_code, 403)
        self.assertIn("don't have permission", response.json()["detail"])

    def test_get_article_vocabularies_requires_authentication(self):
        """Test that endpoint requires authentication."""
        from fastapi import HTTPException

        def mock_auth_fail():
            raise HTTPException(status_code=401, detail="Not authenticated")

        app.dependency_overrides[get_current_user_required] = mock_auth_fail

        response = self.client.get(f"/articles/{self.article_id}/vocabularies")

        self.assertEqual(response.status_code, 401)

    def test_get_article_vocabularies_empty_result(self):
        """Test successful response with no vocabularies."""
        self._setup_auth_and_repo()
        self._create_test_article()

        response = self.client.get(f"/articles/{self.article_id}/vocabularies")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 0)


if __name__ == "__main__":
    unittest.main()
