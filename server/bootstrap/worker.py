"""Builds what the worker loop needs, with the real adapters.

worker/main.py checks the connections and starts the loop; this file decides which adapters it gets.
See bootstrap/api.py for why api and worker are built in separate files.
"""

from dataclasses import dataclass

from pymongo.database import Database

from adapter.outbound.crew.article_generator import CrewAIArticleGenerator
from adapter.outbound.mongodb.article_repository import MongoArticleRepository
from adapter.outbound.mongodb.token_usage_repository import MongoTokenUsageRepository
from adapter.outbound.mongodb.vocabulary_repository import MongoVocabularyRepository
from adapter.outbound.redis_job_queue import RedisJobQueueAdapter
from port.inbound.article_generation import ArticleGenerationServicePort
from port.outbound.job_queue import JobQueuePort
from port.outbound.repository.article import ArticleRepository
from services.article_generation_service import ArticleGenerationService
from services.token_usage_service import TokenUsageService
from services.vocabulary_service import VocabularyService


@dataclass
class WorkerContainer:
    repo: ArticleRepository
    job_queue: JobQueuePort
    generation: ArticleGenerationServicePort


def bootstrap_worker(db: Database) -> WorkerContainer:
    repo = MongoArticleRepository(db)
    job_queue = RedisJobQueueAdapter()
    generation = ArticleGenerationService(
        generator=CrewAIArticleGenerator(job_queue),
        repo=repo,
        vocabulary=VocabularyService(MongoVocabularyRepository(db)),
        token_usage=TokenUsageService(MongoTokenUsageRepository(db)),
    )
    return WorkerContainer(repo=repo, job_queue=job_queue, generation=generation)
