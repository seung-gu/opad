"""Builds the services the API routes use, with the real adapters.

This file and bootstrap/worker.py are where services get their adapters.
They are split because the api image has stanza but not crewai, and the worker image the opposite.

The build_*_service() functions run on every request (see adapter/inbound/api/dependencies.py),
so a database that is down gives that request a 503 instead of stopping the API. The services only
hold references, so building them is cheap. The Mongo client, the Redis queue and the Stanza pipeline
stay one per process.
"""

from functools import lru_cache

from pymongo.database import Database

from adapter.outbound.free_dictionary.client import FreeDictionaryAdapter
from adapter.outbound.litellm import LiteLLMAdapter
from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.user_repository import MongoUserRepository
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from adapter.outbound.redis_job_queue import RedisJobQueueAdapter
from adapter.outbound.stanza import StanzaAdapter
from port.outbound.job_queue import JobQueuePort
from port.outbound.nlp import NLPPort
from services.article_submission_service import ArticleSubmissionService
from services.auth_service import AuthService
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService


@lru_cache(maxsize=1)
def get_nlp() -> NLPPort:
    """Stanza adapter, one per process (the German pipeline is ~349MB)."""
    return StanzaAdapter()


@lru_cache(maxsize=1)
def shared_job_queue() -> JobQueuePort:
    """Redis queue adapter, one per process. It keeps its Redis client and reconnects on its own."""
    return RedisJobQueueAdapter()


def build_auth_service(db: Database) -> AuthService:
    return AuthService(MongoUserRepository(db))


def build_dictionary_service(db: Database) -> DictionaryService:
    return DictionaryService(
        FreeDictionaryAdapter(),
        LiteLLMAdapter(),
        nlp=get_nlp(),
        token_usage_repo=MongoTokenUsageRepository(db),
    )


def build_article_submission_service(db: Database) -> ArticleSubmissionService:
    return ArticleSubmissionService(MongoArticleRepository(db), shared_job_queue())


def build_publish_service(db: Database) -> PublishService:
    return PublishService(MongoArticleRepository(db))


def build_vocabulary_service(db: Database) -> VocabularyService:
    return VocabularyService(MongoVocabularyRepository(db))
