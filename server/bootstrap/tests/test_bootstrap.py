"""bootstrap_api and bootstrap_worker build the services with the real adapters, without connecting."""

from unittest.mock import MagicMock

from adapter.outbound.crew.article_generator import CrewAIArticleGenerator
from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.user_repository import MongoUserRepository
from adapter.outbound.redis_job_queue import RedisJobQueueAdapter
from adapter.outbound.stanza import StanzaAdapter
from bootstrap.api import bootstrap_api, get_nlp
from bootstrap.worker import bootstrap_worker
from services.article_generation_service import ArticleGenerationService
from services.article_submission_service import ArticleSubmissionService
from services.auth_service import AuthService
from services.dictionary_service import DictionaryService
from services.token_usage_service import TokenUsageService
from services.vocabulary_service import VocabularyService


def test_bootstrap_api_builds_services_with_real_adapters():
    services = bootstrap_api(MagicMock())

    assert isinstance(services.auth, AuthService)
    assert isinstance(services.auth.repo, MongoUserRepository)
    assert isinstance(services.dictionary, DictionaryService)
    assert isinstance(services.dictionary.nlp, StanzaAdapter)
    assert isinstance(services.dictionary.token_usage_repo, MongoTokenUsageRepository)
    assert isinstance(services.article_submission, ArticleSubmissionService)
    assert isinstance(services.article_submission.job_queue, RedisJobQueueAdapter)


def test_bootstrap_api_keeps_one_nlp_per_process():
    assert bootstrap_api(MagicMock()).dictionary.nlp is bootstrap_api(MagicMock()).dictionary.nlp is get_nlp()


def test_bootstrap_worker_builds_loop_dependencies_with_real_adapters():
    worker = bootstrap_worker(MagicMock())

    assert isinstance(worker.repo, MongoArticleRepository)
    assert isinstance(worker.job_queue, RedisJobQueueAdapter)
    service = worker.generation
    assert isinstance(service, ArticleGenerationService)
    assert service.repo is worker.repo
    assert isinstance(service.generator, CrewAIArticleGenerator)
    assert service.generator.job_queue is worker.job_queue
    assert isinstance(service.vocabulary, VocabularyService)
    assert isinstance(service.token_usage, TokenUsageService)


def test_bootstrap_api_keeps_one_job_queue_per_process():
    from adapter.inbound.api.dependencies import get_job_queue

    first = bootstrap_api(MagicMock()).article_submission.job_queue
    assert first is bootstrap_api(MagicMock()).article_submission.job_queue is get_job_queue()
