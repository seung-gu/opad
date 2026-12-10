"""Which port error LiteLLMAdapter raises when the provider fails."""

import asyncio
from unittest.mock import patch

import litellm
import pytest

from adapter.outbound.litellm import LiteLLMAdapter
from port.outbound.llm import LLMRateLimitError

MESSAGES = [{"role": "user", "content": "Hallo"}]


@pytest.mark.parametrize("error_type", [litellm.RateLimitError, litellm.ServiceUnavailableError])
def test_a_rate_limited_or_overloaded_provider_is_a_rate_limit_error(error_type):
    error = error_type("busy", llm_provider="openai", model="gpt-4.1-mini")

    with patch("adapter.outbound.litellm.acompletion", side_effect=error):
        with pytest.raises(LLMRateLimitError):
            asyncio.run(LiteLLMAdapter().call(MESSAGES))
