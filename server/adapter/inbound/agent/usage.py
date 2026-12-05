"""Turn a pydantic-ai run's usage into the domain's LLMCallResult."""

from pydantic_ai.agent import AgentRunResult

from domain.model.token_usage import LLMCallResult


def to_llm_call_result(result: AgentRunResult) -> LLMCallResult:
    """Tokens and cost of the whole run (every request the agent made), under the model that answered last."""
    usage = result.usage
    return LLMCallResult(
        model=result.response.model_name or "unknown",
        prompt_tokens=usage.input_tokens,
        completion_tokens=usage.output_tokens,
        total_tokens=usage.total_tokens,
        estimated_cost=float(usage.cost or 0),
        provider=result.response.provider_name,
    )
