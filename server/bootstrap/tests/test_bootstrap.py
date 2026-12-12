"""The API service builders and bootstrap_worker build the services with the real adapters, without connecting."""

from unittest.mock import MagicMock

from adapter.outbound.crew.article_generator import CrewAIArticleGenerator
from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.user_repository import MongoUserRepository
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from adapter.outbound.redis_job_queue import RedisJobQueueAdapter
from adapter.outbound.stanza import StanzaAdapter
from bootstrap.api import (
    build_article_submission_service,
    build_auth_service,
    build_dictionary_service,
    build_publish_service,
    build_vocabulary_service,
    get_nlp,
)
from bootstrap.worker import bootstrap_worker
from services.article_generation_service import ArticleGenerationService
from services.article_submission_service import ArticleSubmissionService
from services.auth_service import AuthService
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.token_usage_service import TokenUsageService
from services.vocabulary_service import VocabularyService


def test_api_service_builders_use_real_adapters():
    auth = build_auth_service(MagicMock())
    assert isinstance(auth, AuthService)
    assert isinstance(auth.repo, MongoUserRepository)

    dictionary = build_dictionary_service(MagicMock())
    assert isinstance(dictionary, DictionaryService)
    assert isinstance(dictionary.nlp, StanzaAdapter)
    assert isinstance(dictionary.token_usage_repo, MongoTokenUsageRepository)

    article_submission = build_article_submission_service(MagicMock())
    assert isinstance(article_submission, ArticleSubmissionService)
    assert isinstance(article_submission.job_queue, RedisJobQueueAdapter)

    publish = build_publish_service(MagicMock())
    assert isinstance(publish, PublishService)
    assert isinstance(publish.repo, MongoArticleRepository)

    vocabulary = build_vocabulary_service(MagicMock())
    assert isinstance(vocabulary, VocabularyService)
    assert isinstance(vocabulary.vocab, MongoVocabularyRepository)


def test_dictionary_service_keeps_one_nlp_per_process():
    assert build_dictionary_service(MagicMock()).nlp is build_dictionary_service(MagicMock()).nlp is get_nlp()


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


def test_article_submission_service_keeps_one_job_queue_per_process():
    from adapter.inbound.api.dependencies import get_job_queue

    first = build_article_submission_service(MagicMock()).job_queue
    assert first is build_article_submission_service(MagicMock()).job_queue is get_job_queue()
