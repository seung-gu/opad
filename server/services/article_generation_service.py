"""Article generation service — orchestrates article content generation.

Worker-side flow: vocabulary filtering → generation → save → token tracking
"""

import logging

from domain.model.article import Article, ArticleInputs
from port.inbound.article_generation import ArticleGenerationServicePort
from port.inbound.token_usage import TokenUsageServicePort
from port.inbound.vocabulary import VocabularyServicePort
from port.outbound.article_generator import ArticleGeneratorPort
from port.outbound.repository.article import ArticleRepository

logger = logging.getLogger(__name__)


class ArticleGenerationService(ArticleGenerationServicePort):
    def __init__(
        self,
        generator: ArticleGeneratorPort,
        repo: ArticleRepository,
        vocabulary: VocabularyServicePort,
        token_usage: TokenUsageServicePort | None = None,
    ):
        self.generator = generator
        self.repo = repo
        self.vocabulary = vocabulary
        self.token_usage = token_usage

    def generate_article(
        self,
        article: Article,
        user_id: str | None,
        inputs: ArticleInputs,
        job_id: str | None = None,
    ) -> bool:
        """Generate article content and save to repository.

        Returns:
            True if successful, False if generation or save failed.
        """
        # 1. Vocabulary filtering
        vocab_list = self.vocabulary.find_known_words(user_id, inputs.language, inputs.level)

        # 2. Generate via port
        result = self.generator.generate(inputs, vocab_list, job_id=job_id or "", article_id=article.id)

        # 3. Update article domain object
        article.complete(
            content=result.content,
            source=result.source,
            edit_history=result.edit_history,
        )

        # 4. Save to repository
        if not self.repo.save(article):
            logger.error("Failed to save article", extra={"articleId": article.id})
            return False

        # 5. Track token usage
        if user_id and self.token_usage and result.agent_usage:
            self.token_usage.track_agent_usage(
                result.agent_usage,
                user_id,
                article.id,
                job_id or "",
            )

        return True
