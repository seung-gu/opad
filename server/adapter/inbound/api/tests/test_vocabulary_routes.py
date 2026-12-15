"""Vocabulary routes: saving a looked-up word, deleting a saved word, the card list, and deleting a card."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[4]))  # server/

from fastapi import HTTPException
from fastapi.testclient import TestClient

from adapter.inbound.api.dependencies import get_vocabulary_service
from adapter.inbound.api.main import app
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.security import get_current_user_required
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.language import GERMAN
from domain.model.vocabulary import Entry, Form, MeaningIndex, Origin, Sense, Subsense, Word, WordLookup
from services.vocabulary_service import VocabularyService

USER_ID = "test-user-123"
ORIGIN = Origin(
    source="api",
    url="https://en.wiktionary.org/wiki/Bank",
    license="CC BY-SA 4.0",
    license_url="https://creativecommons.org/licenses/by-sa/4.0/",
)

# Bank: two noun entries with their own plural
BANK = Word(
    language="German",
    lemma="Bank",
    entries=(
        Entry(
            pos="noun",
            genders=(GERMAN.gender("die"),),
            forms=(Form(name="plural", text="Bänke"),),
            senses=(Sense(definition="bench", examples=("Er sitzt auf der Bank.",)),),
        ),
        Entry(
            pos="noun",
            genders=(GERMAN.gender("die"),),
            forms=(Form(name="plural", text="Banken"),),
            senses=(Sense(definition="financial institution"),),
        ),
    ),
    origin=ORIGIN,
)

# Zug: one entry; its first sense has a subsense
ZUG = Word(
    language="German",
    lemma="Zug",
    entries=(
        Entry(
            pos="noun",
            genders=(GERMAN.gender("der"),),
            senses=(
                Sense(definition="something pulled along", subsenses=(Subsense(definition="train"),)),
                Sense(definition="procession"),
            ),
        ),
    ),
    origin=ORIGIN,
)

BANK_EN = Word(
    language="English",
    lemma="bank",
    entries=(Entry(pos="noun", senses=(Sense(definition="financial institution"),)),),
    origin=ORIGIN,
)


def save_request(word: Word = BANK, index: dict | None = None, **overrides) -> dict:
    """A save request as the web sends it after a search."""
    lookup = WordLookup(word=word, index=MeaningIndex(**(index or {})), related_words=[word.lemma], level="A2")
    request = {
        "lookup": lookup.model_dump(mode="json"),
        "article_id": "article-1",
        "form": word.lemma,
        "sentence": f"Ein Satz mit {word.lemma}.",
        "span_id": "span-1",
    }
    request.update(overrides)
    return request


def mock_user(user_id: str = USER_ID) -> UserResponse:
    return UserResponse(
        id=user_id,
        email="test@example.com",
        name="Test User",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        provider="email",
    )


def deny():
    raise HTTPException(status_code=401, detail="Not authenticated")


class VocabularyRouteTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.repo = FakeVocabularyRepository()
        app.dependency_overrides[get_current_user_required] = lambda: mock_user()
        app.dependency_overrides[get_vocabulary_service] = lambda: VocabularyService(self.repo)

    def tearDown(self):
        app.dependency_overrides.clear()

    def save(self, word: Word = BANK, index: dict | None = None, **overrides) -> dict:
        response = self.client.post("/dictionary/vocabulary", json=save_request(word, index, **overrides))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def cards(self, query: str = "") -> list[dict]:
        response = self.client.get(f"/dictionary/vocabularies{query}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()


class TestAddVocabulary(VocabularyRouteTest):
    def test_returns_the_saved_word(self):
        data = self.save(index={"entry": 1})

        self.assertNotIn("user_id", data)
        self.assertEqual((data["lemma"], data["language"], data["level"]), ("Bank", "German", "A2"))
        self.assertEqual(data["entry"]["forms"], [{"name": "plural", "text": "Banken"}])
        self.assertEqual(data["entry"]["genders"], [{"name": "feminine", "article": "die"}])
        self.assertEqual(data["origin"], ORIGIN.model_dump(mode="json"))
        self.assertEqual((data["sense"], data["subsense"]), ("financial institution", None))
        self.assertEqual(
            (data["article_id"], data["span_id"], data["form"], data["sentence"]),
            ("article-1", "span-1", "Bank", "Ein Satz mit Bank."),
        )
        self.assertEqual(data["related_words"], ["Bank"])
        self.assertIn(data["id"], self.repo.store)

    def test_a_subsense_is_saved_with_its_sense(self):
        data = self.save(ZUG, index={"sense": 0, "subsense": 0})

        self.assertEqual((data["sense"], data["subsense"]), ("something pulled along", "train"))
        self.assertEqual(data["entry"]["senses"][0]["subsenses"], [{"definition": "train", "examples": []}])

    def test_the_same_place_again_replaces_the_saved_word(self):
        first = self.save(index={"entry": 0}, span_id="span-1")
        second = self.save(index={"entry": 1}, span_id="span-1")

        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["sense"], "financial institution")
        self.assertEqual(len(self.repo.store), 1)

    def test_another_place_of_the_article_is_another_saved_word(self):
        first = self.save(span_id="span-1")
        second = self.save(span_id="span-9")

        self.assertNotEqual(second["id"], first["id"])
        self.assertEqual(len(self.repo.store), 2)

    def test_needs_the_lookup_from_the_search(self):
        request = save_request()
        del request["lookup"]

        response = self.client.post("/dictionary/vocabulary", json=request)

        self.assertEqual(response.status_code, 422)

    def test_needs_the_place_in_the_article(self):
        for span_id in (None, ""):
            response = self.client.post("/dictionary/vocabulary", json=save_request(span_id=span_id))

            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.repo.store, {})

    def test_an_index_outside_the_word_is_422(self):
        request = save_request()
        request["lookup"]["index"] = {"entry": 5, "sense": 0, "subsense": None}

        response = self.client.post("/dictionary/vocabulary", json=request)

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.repo.store, {})

    def test_requires_authentication(self):
        app.dependency_overrides[get_current_user_required] = deny

        response = self.client.post("/dictionary/vocabulary", json=save_request())

        self.assertEqual(response.status_code, 401)

    def test_store_failure_returns_500(self):
        class FailingRepository(FakeVocabularyRepository):
            def save(self, word):
                return False

        app.dependency_overrides[get_vocabulary_service] = lambda: VocabularyService(FailingRepository())

        response = self.client.post("/dictionary/vocabulary", json=save_request())

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"], "Failed to save vocabulary")


class TestGetVocabulariesList(VocabularyRouteTest):
    def test_two_entries_of_one_word_are_two_cards(self):
        first = self.save(article_id="article-1")
        self.save(article_id="article-2")
        self.save(index={"entry": 1}, article_id="article-3")

        cards = self.cards()

        self.assertEqual(
            [(c["entry"]["forms"][0]["text"], len(c["words"])) for c in cards],
            [("Bänke", 2), ("Banken", 1)],
        )
        self.assertEqual([w["article_id"] for w in cards[0]["words"]], ["article-2", "article-1"])
        self.assertEqual(cards[0]["id"], first["id"])  # the word saved first

    def test_a_card_has_the_word_once_and_its_saved_words_without_it(self):
        self.save()

        [card] = self.cards()

        self.assertNotIn("user_id", card)
        self.assertEqual((card["lemma"], card["language"], card["level"]), ("Bank", "German", "A2"))
        self.assertEqual(card["origin"], ORIGIN.model_dump(mode="json"))
        [word] = card["words"]
        self.assertEqual(set(word), {"id", "article_id", "sentence", "sense", "subsense", "created_at"})
        self.assertEqual((word["sentence"], word["sense"]), ("Ein Satz mit Bank.", "bench"))

    def test_a_sense_and_a_subsense_of_one_entry_are_one_card(self):
        self.save(ZUG, index={"sense": 0, "subsense": 0}, article_id="article-1")
        self.save(ZUG, index={"sense": 1}, article_id="article-2")

        [card] = self.cards()

        self.assertEqual(
            [(w["sense"], w["subsense"]) for w in card["words"]],
            [("procession", None), ("something pulled along", "train")],
        )

    def test_language_filter(self):
        self.save(span_id="span-1")
        self.save(BANK_EN, span_id="span-2")

        cards = self.cards("?language=English")

        self.assertEqual([c["lemma"] for c in cards], ["bank"])

    def test_pagination(self):
        self.save(span_id="span-1")
        self.save(ZUG, span_id="span-2")

        self.assertEqual(len(self.cards("?skip=1&limit=50")), 1)
        self.assertEqual(self.cards("?skip=10&limit=50"), [])

    def test_only_the_users_own_cards(self):
        self.save()
        app.dependency_overrides[get_current_user_required] = lambda: mock_user("someone-else")

        self.assertEqual(self.cards(), [])

    def test_enforces_max_limit(self):
        self.assertEqual(self.cards("?limit=5000"), [])

    def test_requires_authentication(self):
        app.dependency_overrides[get_current_user_required] = deny

        response = self.client.get("/dictionary/vocabularies")

        self.assertEqual(response.status_code, 401)


class TestDeleteVocabularyCard(VocabularyRouteTest):
    def test_deletes_every_saved_word_of_the_card(self):
        self.save(article_id="article-1")
        self.save(article_id="article-2")
        self.save(index={"entry": 1}, article_id="article-3")
        [bench, _] = self.cards()

        response = self.client.delete(f"/dictionary/vocabularies/{bench['id']}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], "Vocabulary deleted successfully")
        self.assertEqual([c["entry"]["forms"][0]["text"] for c in self.cards()], ["Banken"])

    def test_not_found(self):
        response = self.client.delete("/dictionary/vocabularies/nonexistent-id")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "Vocabulary not found")

    def test_permission_denied(self):
        word = self.save()
        app.dependency_overrides[get_current_user_required] = lambda: mock_user("someone-else")

        response = self.client.delete(f"/dictionary/vocabularies/{word['id']}")

        self.assertEqual(response.status_code, 403)
        self.assertIn(word["id"], self.repo.store)

    def test_store_failure_returns_500(self):
        word = self.save()

        class FailingRepository(FakeVocabularyRepository):
            def delete(self, word_ids):
                return False

        failing = FailingRepository()
        failing.store = self.repo.store
        app.dependency_overrides[get_vocabulary_service] = lambda: VocabularyService(failing)

        response = self.client.delete(f"/dictionary/vocabularies/{word['id']}")

        self.assertEqual(response.status_code, 500)

    def test_requires_authentication(self):
        app.dependency_overrides[get_current_user_required] = deny

        response = self.client.delete("/dictionary/vocabularies/some-id")

        self.assertEqual(response.status_code, 401)


class TestDeleteVocabularyWord(VocabularyRouteTest):
    def test_deletes_the_one_saved_word(self):
        self.save(article_id="article-1")
        word = self.save(article_id="article-2")

        response = self.client.delete(f"/dictionary/vocabulary/{word['id']}")

        self.assertEqual(response.status_code, 200)
        [card] = self.cards()
        self.assertEqual([w["article_id"] for w in card["words"]], ["article-1"])

    def test_deleting_the_last_saved_word_leaves_no_card(self):
        word = self.save()

        response = self.client.delete(f"/dictionary/vocabulary/{word['id']}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.cards(), [])

    def test_not_found(self):
        response = self.client.delete("/dictionary/vocabulary/nonexistent-id")

        self.assertEqual(response.status_code, 404)

    def test_permission_denied(self):
        word = self.save()
        app.dependency_overrides[get_current_user_required] = lambda: mock_user("someone-else")

        response = self.client.delete(f"/dictionary/vocabulary/{word['id']}")

        self.assertEqual(response.status_code, 403)
        self.assertIn(word["id"], self.repo.store)

    def test_requires_authentication(self):
        app.dependency_overrides[get_current_user_required] = deny

        response = self.client.delete("/dictionary/vocabulary/some-id")

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
