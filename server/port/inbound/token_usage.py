"""TokenUsageServicePort (track_agent_usage)."""

from abc import ABC, abstractmethod

from domain.model.token_usage import LLMCallResult


class TokenUsageServicePort(ABC):
    """Saving the tokens each agent used."""

    @abstractmethod
    def track_agent_usage(
        self,
        agent_usage: tuple[tuple[str, LLMCallResult], ...],
        user_id: str,
        article_id: str | None,
        job_id: str,
    ) -> None:
        """Save one usage record per (agent_name, LLMCallResult). Failures are logged, not raised."""
