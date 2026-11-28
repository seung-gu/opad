"""ArticleGenerationServicePort (generate_article)."""

from abc import ABC, abstractmethod

from domain.model.article import Article, ArticleInputs


class ArticleGenerationServicePort(ABC):
    """Generating an article's content in the worker."""

    @abstractmethod
    def generate_article(
        self,
        article: Article,
        user_id: str | None,
        inputs: ArticleInputs,
        job_id: str | None = None,
    ) -> bool:
        """Generate the content and save it. False if generation or save failed."""
