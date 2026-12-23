"""Routes that go through a service: register, login, article generation and publishing.

Each service getter is overridden with the real service on fake adapters, so these tests catch a
route that calls its service with the wrong arguments.
"""

import unittest

from fastapi.testclient import TestClient

from adapter.inbound.api.dependencies import (
    get_article_repo,
    get_article_submission_service,
    get_publish_service,
)
from adapter.inbound.api.main import app
from adapter.inbound.api.security import get_current_user_id
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.job_queue import FakeJobQueueAdapter
from domain.model.article import Article, ArticleInputs
from services.article_submission_service import ArticleSubmissionService
from services.publish_service import PublishService

GENERATE = {"language": "German", "level": "A2", "length": "150", "topic": "Fahrrad"}
PUBLISH = {"title": "Titel", "content": "Ein einfacher Text.", "language": "German"}


class ServiceRouteTestCase(unittest.TestCase):
    def setUp(self):
        self.articles = FakeArticleRepository()
        self.job_queue = FakeJobQueueAdapter()
        app.dependency_overrides[get_article_submission_service] = lambda: ArticleSubmissionService(
            self.articles, self.job_queue
        )
        app.dependency_overrides[get_publish_service] = lambda: PublishService(self.articles)
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()


class TestGenerateRoute(ServiceRouteTestCase):
    def setUp(self):
        super().setUp()
        app.dependency_overrides[get_current_user_id] = lambda: "user-1"

    def test_generate_saves_article_and_enqueues_job(self):
        response = self.client.post("/articles/generate", json=GENERATE)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        article = self.articles.get_by_id(body["article_id"])
        self.assertEqual(article.user_id, "user-1")
        self.assertEqual(article.inputs.topic, "Fahrrad")
        self.assertEqual([job.job_id for job in self.job_queue.queue], [body["job_id"]])

    def test_generate_with_a_level_outside_cefr_is_422(self):
        response = self.client.post("/articles/generate", json={**GENERATE, "level": "beginner"})

        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(self.job_queue.queue), 0)

    def test_generate_same_request_twice_is_409_with_the_existing_article(self):
        first = self.client.post("/articles/generate", json=GENERATE).json()
        response = self.client.post("/articles/generate", json=GENERATE)

        self.assertEqual(response.status_code, 409)
        detail = response.json()["detail"]
        self.assertEqual(detail["article_id"], first["article_id"])
        self.assertEqual(detail["existing_job"]["id"], first["job_id"])
        self.assertEqual(len(self.job_queue.queue), 1)

    def test_generate_force_skips_duplicate_check(self):
        self.client.post("/articles/generate", json=GENERATE)
        response = self.client.post("/articles/generate?force=true", json=GENERATE)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.job_queue.queue), 2)


class TestPublishRoute(ServiceRouteTestCase):
    def setUp(self):
        super().setUp()
        app.dependency_overrides[get_current_user_id] = lambda: "user-1"
        app.dependency_overrides[get_article_repo] = lambda: self.articles

    def test_publish_saves_the_article_and_returns_it(self):
        source = {"title": "Titel", "source_name": "SWR"}
        response = self.client.post("/articles", json={**PUBLISH, "level": "B1", "source": source})

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["start"], "publish")
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["level"], "B1")
        self.assertEqual(body["title"], "Titel")
        # counted in what is saved: the source line and the text
        self.assertEqual(body["word_count"], 4)
        article = self.articles.get_by_id(body["id"])
        self.assertEqual(article.user_id, "user-1")
        self.assertEqual(article.content, "SWR\n\n" + PUBLISH["content"])

    def test_a_rejected_article_is_400_with_what_to_fix(self):
        response = self.client.post("/articles", json={**PUBLISH, "content": "Ein **fetter** Text."})

        self.assertEqual(response.status_code, 400)
        detail = response.json()["detail"]
        self.assertEqual(detail["error"], "rejected")
        self.assertEqual(len(detail["issues"]), 1)
        self.assertEqual(self.articles.store, {})

    def test_a_level_outside_cefr_and_an_empty_title_or_text_are_422(self):
        no_title = {key: value for key, value in PUBLISH.items() if key != "title"}
        for body in (
            {**PUBLISH, "level": "beginner"},
            {**PUBLISH, "content": ""},
            {**PUBLISH, "title": ""},
            no_title,
        ):
            self.assertEqual(self.client.post("/articles", json=body).status_code, 422, body)
        self.assertEqual(self.articles.store, {})

    def test_a_source_without_a_name_is_422(self):
        body = {**PUBLISH, "source": {"title": "t", "source_name": " ", "source_url": "https://x.de/a"}}

        self.assertEqual(self.client.post("/articles", json=body).status_code, 422)
        self.assertEqual(self.articles.store, {})

    def test_a_text_over_50000_characters_is_422(self):
        body = {**PUBLISH, "content": "a" * 50_001}

        self.assertEqual(self.client.post("/articles", json=body).status_code, 422)
        self.assertEqual(self.articles.store, {})

    def test_an_article_without_level_length_or_topic_can_be_read(self):
        article_id = self.client.post("/articles", json=PUBLISH).json()["id"]

        response = self.client.get(f"/articles/{article_id}")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIsNone(body["level"])
        self.assertIsNone(body["length"])
        self.assertIsNone(body["topic"])
        self.assertEqual(body["title"], "Titel")
        self.assertEqual(body["word_count"], 3)
        self.assertEqual(body["start"], "publish")

    def test_an_article_still_being_generated_has_no_title_and_no_word_count(self):
        inputs = ArticleInputs(language="German", level="B1", length="300", topic="AI")
        article = Article.create(inputs, "user-1")
        self.articles.save(article)

        body = self.client.get(f"/articles/{article.id}").json()

        self.assertIsNone(body["title"])
        self.assertIsNone(body["word_count"])
        self.assertEqual(body["length"], "300")

    def test_listing_with_an_unknown_status_is_422_in_fastapi_shape(self):
        response = self.client.get("/articles?status=bogus")

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"][0]["loc"], ["query", "status"])


if __name__ == "__main__":
    unittest.main()
