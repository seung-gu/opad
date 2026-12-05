"""Usage of a pydantic-ai run as the domain's LLMCallResult."""

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from adapter.inbound.agent.usage import to_llm_call_result
from domain.model.token_usage import LLMCallResult


def test_carries_tokens_model_and_provider():
    result = Agent(TestModel()).run_sync("hello")

    usage = to_llm_call_result(result)

    assert usage == LLMCallResult(
        model="test",
        prompt_tokens=result.usage.input_tokens,
        completion_tokens=result.usage.output_tokens,
        total_tokens=result.usage.input_tokens + result.usage.output_tokens,
        estimated_cost=0.0,  # the test model has no price
        provider="test",
    )
    assert usage.total_tokens > 0
