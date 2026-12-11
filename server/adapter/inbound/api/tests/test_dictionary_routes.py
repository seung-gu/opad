"""Unit tests for dictionary routes."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add src to path
sys.path.insert(0, str(Path(__file__).parents[4]))  # server/

from fastapi.testclient import TestClient

from adapter.inbound.api.dependencies import get_dictionary_service
from adapter.inbound.api.main import app
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.security import get_current_user_required
from adapter.outbound.fake.dictionary import FakeDictionaryAdapter
from adapter.outbound.fake.llm import FakeLLMAdapter
from adapter.outbound.fake.nlp import FakeNLPAdapter
from domain.model.language import GERMAN
from domain.model.token_usage import LLMCallResult
from domain.model.vocabulary import Entry, Form, MeaningIndex, Origin, Sense, Subsense, Word, WordLookup
from services.dictionary_service import DictionaryService


def mock_token_stats() -> LLMCallResult:
    """Create a mock LLMCallResult for testing."""
    return LLMCallResult(
        model="gpt-4.1-mini",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        estimated_cost=0.0001,
        provider="openai",
    )


def _make_result(lemma="test", definition="a procedure", language="English", **kwargs) -> WordLookup:
    """A WordLookup of a word with one entry and one sense, as DictionaryService.lookup() returns it."""
    entry = Entry(pos=kwargs.pop("pos", None), senses=(Sense(definition=definition),))
    word = Word(language=language, lemma=lemma, entries=(entry,), origin=Origin(source="llm"))
    return WordLookup(word=word, **kwargs)


class TestSearchWordRoute(unittest.TestCase):
    """Test cases for POST /dictionary/search endpoint."""

    def setUp(self):
        """Set up test client."""
        self.client = TestClient(app)
        self.mock_user = UserResponse(
            id="test-user-123",
            email="test@example.com",
            name="Test User",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            provider="email",
        )
        self.mock_token_repo = MagicMock()
        self.mock_token_repo.save.return_value = "usage-id-stub"

    def tearDown(self):
        """Clean up dependency overrides."""
        app.dependency_overrides.clear()

    def _setup_overrides(self):
        """Set up common dependency overrides for authenticated requests."""
        app.dependency_overrides[get_current_user_required] = lambda: self.mock_user
        app.dependency_overrides[get_dictionary_service] = lambda: DictionaryService(
            FakeDictionaryAdapter(), FakeLLMAdapter(), FakeNLPAdapter(), self.mock_token_repo
        )

    @patch.object(DictionaryService, "lookup")
    def test_search_word_responds_with_the_lookup(self, mock_lookup):
        """The response is the lookup as it is: the whole word, the index and the words around it."""
        self._setup_overrides()

        mock_lookup.return_value = _make_result(
            lemma="test", definition="a procedure", related_words=["test", "testing"], pos="noun", level="B1"
        )

        response = self.client.post(
            "/dictionary/search",
            json={"word": "testing", "sentence": "I am testing the system.", "language": "English"},
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["word"]["lemma"], "test")
        self.assertEqual(data["word"]["language"], "English")
        self.assertEqual(data["word"]["origin"]["source"], "llm")
        self.assertEqual(data["word"]["entries"][0]["pos"], "noun")
        self.assertEqual(data["word"]["entries"][0]["senses"][0]["definition"], "a procedure")
        self.assertEqual(data["index"], {"entry": 0, "sense": 0, "subsense": None})
        self.assertEqual(data["related_words"], ["test", "testing"])
        self.assertEqual(data["level"], "B1")
        self.assertEqual(WordLookup.model_validate(data), mock_lookup.return_value)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_without_related_words_or_level(self, mock_lookup):
        """Test a lookup the LLM gave no related words or level for."""
        self._setup_overrides()

        mock_lookup.return_value = _make_result(lemma="run", definition="to move quickly")

        response = self.client.post(
            "/dictionary/search", json={"word": "running", "sentence": "I am running fast.", "language": "English"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNone(data["related_words"])
        self.assertIsNone(data["level"])
        self.assertIsNone(data["word"]["entries"][0]["pos"])

    def test_search_word_requires_authentication(self):
        """Test that search_word requires authentication."""
        from fastapi import HTTPException

        def mock_auth_fail():
            raise HTTPException(status_code=401, detail="Not authenticated")

        app.dependency_overrides[get_current_user_required] = mock_auth_fail

        response = self.client.post(
            "/dictionary/search", json={"word": "test", "sentence": "This is a test.", "language": "English"}
        )

        self.assertEqual(response.status_code, 401)

    def test_search_word_invalid_input_validation(self):
        """Test input validation for search_word."""
        self._setup_overrides()

        # Test empty word
        response = self.client.post(
            "/dictionary/search", json={"word": "", "sentence": "This is a test.", "language": "English"}
        )
        self.assertEqual(response.status_code, 422)

        # Test empty sentence
        response = self.client.post("/dictionary/search", json={"word": "test", "sentence": "", "language": "English"})
        self.assertEqual(response.status_code, 422)

        # Test word too long
        response = self.client.post(
            "/dictionary/search", json={"word": "x" * 101, "sentence": "This is a test.", "language": "English"}
        )
        self.assertEqual(response.status_code, 422)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_handles_llm_timeout_error(self, mock_lookup):
        """Test handling of LLM timeout errors."""
        from port.outbound.llm import LLMTimeoutError

        self._setup_overrides()

        mock_lookup.side_effect = LLMTimeoutError("Request timeout")

        response = self.client.post(
            "/dictionary/search", json={"word": "test", "sentence": "This is a test.", "language": "English"}
        )

        self.assertEqual(response.status_code, 504)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_handles_llm_api_error(self, mock_lookup):
        """Test handling of LLM API errors."""
        from port.outbound.llm import LLMError

        self._setup_overrides()

        mock_lookup.side_effect = LLMError("Internal server error")

        response = self.client.post(
            "/dictionary/search", json={"word": "test", "sentence": "This is a test.", "language": "English"}
        )

        self.assertEqual(response.status_code, 502)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_with_a_wrong_llm_key_is_502_not_401(self, mock_lookup):
        """A wrong LLM key is the server's fault; a 401 would log the user out."""
        from port.outbound.llm import LLMAuthError

        self._setup_overrides()

        mock_lookup.side_effect = LLMAuthError("Invalid API key")

        response = self.client.post(
            "/dictionary/search", json={"word": "test", "sentence": "This is a test.", "language": "English"}
        )

        self.assertEqual(response.status_code, 502)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_with_llm_rate_limit_is_503(self, mock_lookup):
        """A rate limited LLM may pass if tried again later."""
        from port.outbound.llm import LLMRateLimitError

        self._setup_overrides()

        mock_lookup.side_effect = LLMRateLimitError("Rate limit exceeded")

        response = self.client.post(
            "/dictionary/search", json={"word": "test", "sentence": "This is a test.", "language": "English"}
        )

        self.assertEqual(response.status_code, 503)

    @patch.object(DictionaryService, "lookup")
    def test_search_word_with_grammar_and_a_subsense(self, mock_lookup):
        """Gender, forms, origin and a subsense index come back as they are."""
        self._setup_overrides()

        entry = Entry(
            pos="noun",
            genders=(GERMAN.gender("der"),),
            forms=(Form(name="genitive", text="Zuges"), Form(name="plural", text="Züge")),
            senses=(Sense(definition="procession", subsenses=(Subsense(definition="train"),)),),
        )
        word = Word(
            language="German",
            lemma="Zug",
            entries=(entry,),
            origin=Origin(source="api", url="https://en.wiktionary.org/wiki/Zug", license="CC BY-SA 4.0"),
        )
        mock_lookup.return_value = WordLookup(word=word, index=MeaningIndex(subsense=0), level="A1")

        response = self.client.post(
            "/dictionary/search", json={"word": "Zug", "sentence": "Der Zug fährt ab.", "language": "German"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        entry_data = data["word"]["entries"][0]
        self.assertEqual(entry_data["genders"], [{"name": "masculine", "article": "der"}])
        self.assertEqual(
            entry_data["forms"], [{"name": "genitive", "text": "Zuges"}, {"name": "plural", "text": "Züge"}]
        )
        self.assertEqual(entry_data["senses"][0]["subsenses"][0]["definition"], "train")
        self.assertEqual(data["index"]["subsense"], 0)
        self.assertEqual(data["word"]["origin"]["url"], "https://en.wiktionary.org/wiki/Zug")
        self.assertEqual(data["word"]["origin"]["license"], "CC BY-SA 4.0")


if __name__ == "__main__":
    unittest.main()
