"""Publish service: check an article against the publish rules, put its source above it, save it.

Three callers share it: POST /articles, the worker's publish step and the MCP tool publish_article.
No LLM is called.
"""

import logging

from domain.model.article import Article, ArticleInputs, SourceInfo
from domain.model.cefr import Level
from domain.model.errors import ArticleRejectedError, DomainError
from domain.model.guide import GUIDE
from port.inbound.publish import PublishServicePort
from port.outbound.repository.article import ArticleRepository

logger = logging.getLogger(__name__)


class PublishService(PublishServicePort):
    def __init__(self, repo: ArticleRepository):
        self.repo = repo

    def publish_new(
        self,
        user_id: str,
        content: str,
        language: str,
        source: SourceInfo | None = None,
        level: Level | None = None,
    ) -> Article:
        article = Article.create(ArticleInputs(language=language, level=level, start="publish"), user_id)
        return self.publish(article, content, source)

    def publish(self, article: Article, content: str, source: SourceInfo | None) -> Article:
        check = GUIDE.check("publish", content, article)
        if not check.ok:
            raise ArticleRejectedError(check.issues)
        if source:
            content = f"{source.credit()}\n\n{content}"
        article.complete(content, source)
        if not self.repo.save(article):
            raise DomainError("Failed to save article to repository")
        logger.info("Article published", extra={"articleId": article.id, "start": article.inputs.start})
        return article
