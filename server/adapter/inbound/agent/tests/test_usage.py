"""Usage of a pydantic-ai run as the domain's LLMCallResult."""

from types import SimpleNamespace

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage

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


def test_a_model_pydantic_ai_has_no_price_for_is_priced_by_litellm():
    run = SimpleNamespace(
        usage=RunUsage(input_tokens=1000, output_tokens=100),  # cost is None: no price known
        response=SimpleNamespace(model_name="gpt-4.1", provider_name="openai"),
    )

    assert to_llm_call_result(run).estimated_cost > 0
