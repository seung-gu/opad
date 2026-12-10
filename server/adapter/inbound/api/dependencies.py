from fastapi import HTTPException

from adapter.inbound.api.api_services import ApiServices
from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.connection import DATABASE_NAME, get_mongodb_client
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.user_repository import MongoUserRepository
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from bootstrap.api import bootstrap_api, shared_job_queue
from port.outbound.job_queue import JobQueuePort
from port.outbound.repository.article import ArticleRepository
from port.outbound.repository.token_usage import TokenUsageRepository
from port.outbound.repository.user import UserRepository
from port.outbound.repository.vocabulary import VocabularyRepository


def _get_db():
    """Get MongoDB database, raising 503 if unavailable."""
    client = get_mongodb_client()
    if client is None:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return client[DATABASE_NAME]


def get_services() -> ApiServices:
    """Services for routes that go through a service (auth, dictionary, article generation and publishing)."""
    return bootstrap_api(_get_db())


def get_article_repo() -> ArticleRepository:
    return MongoArticleRepository(_get_db())


def get_user_repo() -> UserRepository:
    return MongoUserRepository(_get_db())


def get_token_usage_repo() -> TokenUsageRepository:
    return MongoTokenUsageRepository(_get_db())


def get_vocab_repo() -> VocabularyRepository:
    return MongoVocabularyRepository(_get_db())


def get_job_queue() -> JobQueuePort:
    return shared_job_queue()
