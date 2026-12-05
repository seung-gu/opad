"""Helpers the agent tests share: a scripted model and a look at what the agent sent back to it."""

from pydantic_ai.messages import ModelResponse, RetryPromptPart, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

OUTPUT = "<output>"  # stands for the agent's output tool, whose name the model learns at run time


class Script:
    """A model that answers with the next step each time the agent calls it.

    A step is a tool call ("get_guide", {...}), an output (OUTPUT, {...}), plain text, or a list
    of tool calls and outputs sent in one response.
    `tools` holds the tool names the model was offered.
    """

    def __init__(self, *steps):
        self._steps = iter(steps)
        self.calls = 0
        self.tools: set[str] = set()
        self.model = FunctionModel(self._respond)

    def _respond(self, messages, info: AgentInfo) -> ModelResponse:
        self.calls += 1
        self.tools = {tool.name for tool in info.function_tools}
        step = next(self._steps)
        if isinstance(step, str):
            return ModelResponse(parts=[TextPart(step)])
        calls = step if isinstance(step, list) else [step]
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name if name == OUTPUT else name, args) for name, args in calls]
        )


def retry_prompts(result) -> list[str]:
    """What the agent told the model to fix, in order."""
    return [
        str(part.content)
        for message in result.all_messages()
        for part in message.parts
        if isinstance(part, RetryPromptPart)
    ]


def tool_returns(result) -> dict:
    """The value each tool returned, by tool name."""
    return {
        part.tool_name: part.content
        for message in result.all_messages()
        for part in message.parts
        if part.part_kind == "tool-return"
    }
