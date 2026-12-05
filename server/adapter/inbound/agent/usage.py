"""Turn a pydantic-ai run's usage into the domain's LLMCallResult."""

import logging

import litellm
from pydantic_ai.agent import AgentRunResult

from domain.model.token_usage import LLMCallResult

logger = logging.getLogger(__name__)


def to_llm_call_result(result: AgentRunResult) -> LLMCallResult:
    """Tokens and cost of the whole run (every request the agent made), under the model that answered last."""
    usage = result.usage
    model = result.response.model_name or "unknown"
    cost = usage.cost
    if cost is None:  # pydantic-ai has no price for this model: try LiteLLM's, as the other LLM calls do
        try:
            prompt_cost, completion_cost = litellm.cost_per_token(
                model=model, prompt_tokens=usage.input_tokens, completion_tokens=usage.output_tokens
            )
            cost = prompt_cost + completion_cost
        except Exception:
            logger.warning("No price for this model; cost recorded as 0", extra={"model": model})
            cost = 0
    return LLMCallResult(
        model=model,
        prompt_tokens=usage.input_tokens,
        completion_tokens=usage.output_tokens,
        total_tokens=usage.total_tokens,
        estimated_cost=float(cost),
        provider=result.response.provider_name,
    )
