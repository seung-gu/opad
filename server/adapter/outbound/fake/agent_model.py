"""Scripted model for testing pydantic-ai agents: it answers with the steps a test gives it."""

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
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
        self.tools: set[str] = set()
        self.model = FunctionModel(self._respond)

    def _respond(self, messages, info: AgentInfo) -> ModelResponse:
        self.tools = {tool.name for tool in info.function_tools}
        step = next(self._steps)
        if isinstance(step, str):
            return ModelResponse(parts=[TextPart(step)])
        calls = step if isinstance(step, list) else [step]
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name if name == OUTPUT else name, args) for name, args in calls]
        )
