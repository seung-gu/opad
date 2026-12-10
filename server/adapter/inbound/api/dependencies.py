from fastapi import HTTPException

from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.connection import DATABASE_NAME, get_mongodb_client
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.user_repository import MongoUserRepository
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from bootstrap.api import (
    build_article_submission_service,
    build_auth_service,
    build_dictionary_service,
    build_publish_service,
    shared_job_queue,
)
from port.inbound.article_submission import ArticleSubmissionServicePort
from port.inbound.auth import AuthServicePort
from port.inbound.dictionary import DictionaryServicePort
from port.inbound.publish import PublishServicePort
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


def get_auth_service() -> AuthServicePort:
    return build_auth_service(_get_db())


def get_dictionary_service() -> DictionaryServicePort:
    return build_dictionary_service(_get_db())


def get_article_submission_service() -> ArticleSubmissionServicePort:
    return build_article_submission_service(_get_db())


def get_publish_service() -> PublishServicePort:
    return build_publish_service(_get_db())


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
