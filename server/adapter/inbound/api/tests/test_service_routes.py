"""Routes that go through ApiServices: register, login, article generation.

get_services is overridden with real services on fake adapters, so these tests catch a route
that calls its service with the wrong arguments.
"""

import unittest
from datetime import datetime, timezone
from unittest.mock import create_autospec

from fastapi.testclient import TestClient

from adapter.inbound.api.api_services import ApiServices
from adapter.inbound.api.dependencies import get_services
from adapter.inbound.api.main import app
from adapter.inbound.api.models import UserResponse
from adapter.inbound.api.security import get_current_user_required
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.job_queue import FakeJobQueueAdapter
from adapter.outbound.fake.user_repository import FakeUserRepository
from port.inbound.dictionary import DictionaryServicePort
from services.article_submission_service import ArticleSubmissionService
from services.auth_service import AuthService

PASSWORD = "Passw0rdX"
GENERATE = {"language": "German", "level": "A2", "length": "150", "topic": "Fahrrad"}


class ServiceRouteTestCase(unittest.TestCase):
    def setUp(self):
        self.users = FakeUserRepository()
        self.articles = FakeArticleRepository()
        self.job_queue = FakeJobQueueAdapter()
        services = ApiServices(
            auth=AuthService(self.users),
            dictionary=create_autospec(DictionaryServicePort, instance=True),
            article_submission=ArticleSubmissionService(self.articles, self.job_queue),
        )
        app.dependency_overrides[get_services] = lambda: services
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()


class TestAuthRoutes(ServiceRouteTestCase):
    def _register(self, email="a@example.com", password=PASSWORD):
        return self.client.post("/auth/register", json={"email": email, "password": password, "name": "A"})

    def test_register_creates_user_and_hides_password_hash(self):
        response = self._register()

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertTrue(body["token"])
        self.assertEqual(body["user"]["email"], "a@example.com")
        self.assertNotIn("password_hash", body["user"])
        self.assertIsNotNone(self.users.get_by_email("a@example.com"))

    def test_register_duplicate_email_is_409(self):
        self._register()
        self.assertEqual(self._register().status_code, 409)

    def test_register_weak_password_is_400(self):
        self.assertEqual(self._register(password="short").status_code, 400)

    def test_login_with_right_and_wrong_password(self):
        self._register()

        ok = self.client.post("/auth/login", json={"email": "a@example.com", "password": PASSWORD})
        wrong = self.client.post("/auth/login", json={"email": "a@example.com", "password": "Wrong0pass"})

        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["token"])
        self.assertEqual(wrong.status_code, 401)


class TestGenerateRoute(ServiceRouteTestCase):
    def setUp(self):
        super().setUp()
        now = datetime.now(timezone.utc)
        user = UserResponse(
            id="user-1", email="u@example.com", name="U", created_at=now, updated_at=now, provider="email"
        )
        app.dependency_overrides[get_current_user_required] = lambda: user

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

    def test_generate_same_request_twice_is_409(self):
        self.client.post("/articles/generate", json=GENERATE)
        response = self.client.post("/articles/generate", json=GENERATE)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(self.job_queue.queue), 1)

    def test_generate_force_skips_duplicate_check(self):
        self.client.post("/articles/generate", json=GENERATE)
        response = self.client.post("/articles/generate?force=true", json=GENERATE)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.job_queue.queue), 2)


if __name__ == "__main__":
    unittest.main()
