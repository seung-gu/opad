"""ArticleSubmissionServicePort (submit_generation)."""

from abc import ABC, abstractmethod

from domain.model.article import Article, ArticleInputs


class ArticleSubmissionServicePort(ABC):
    """Creating an article and queueing its generation."""

    @abstractmethod
    def submit_generation(self, inputs: ArticleInputs, user_id: str, force: bool = False) -> Article:
        """Create the article and enqueue the job.

        Raises DuplicateArticleError (same request in the last 24 hours), DomainError (the article
        could not be saved) or EnqueueError (the job could not be queued).
        """
