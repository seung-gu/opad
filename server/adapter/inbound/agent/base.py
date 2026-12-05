"""BaseAgent: what every agent that works on an article does the same way.

It builds the pydantic-ai agent, runs it on an Article, and accepts an answer only after the guide
for its stage came back to the model and the answer passes the checks. What differs per agent (its
tools, the shape of its answer, and what to check) each subclass defines.
"""

import logging
from abc import ABC, abstractmethod

from fastmcp import FastMCP
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.agent import AgentRunResult
from pydantic_ai.messages import ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.output import OutputSpec
from pydantic_ai.toolsets import AbstractToolset

from domain.model.article import Article
from domain.model.guide import CheckResult, Stage
from port.inbound.guide import GuideServicePort

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    stage: Stage
    instructions: str  # the role only; the rules come from the MCP tool get_guide

    def __init__(self, model: str, mcp_server: FastMCP, guide: GuideServicePort):
        self.guide = guide
        self.agent = Agent(
            model,
            deps_type=Article,
            output_type=self.output_type(),
            toolsets=self.toolsets(mcp_server),
            instructions=self.instructions,
            # tools: how often one tool may fail in a row (a success starts the count again)
            retries={"output": 5, "tools": 3},
        )
        self.agent.output_validator(self._accept)

    @abstractmethod
    def toolsets(self, mcp_server: FastMCP) -> list[AbstractToolset[Article]]:
        """The tools the model may call. get_guide must be one of them."""

    @abstractmethod
    def output_type(self) -> OutputSpec:
        """The shape of the answer."""

    @abstractmethod
    def check(self, ctx: RunContext[Article], output) -> CheckResult:
        """Check the answer against the rules of this stage."""

    async def run(self, article: Article) -> AgentRunResult:
        """Run on the article. The caller takes result.output (and result.usage) from here."""
        return await self.agent.run(article.model_dump_json(include={"inputs", "content"}), deps=article)

    def _accept(self, ctx: RunContext[Article], output):
        """Accept the answer only if the guide came back to the model first and the checks pass.

        Otherwise send it back, up to five times.
        """
        if not self._read_guide(ctx):
            raise ModelRetry(
                f'Call get_guide with stage "{self.stage}" and the language, level and length from `inputs` first, '
                "follow it, and hand in your answer again."
            )
        check = self.check(ctx, output)
        if not check.ok:
            issues = "\n".join(f"- {issue}" for issue in check.issues)
            raise ModelRetry(f"Your answer breaks these rules. Fix them and hand it in again:\n{issues}")
        if check.warnings:
            logger.warning(
                "%s: answer accepted with warnings",
                self.stage,
                extra={"articleId": ctx.deps.id, "warnings": check.warnings},
            )
        return output

    def _read_guide(self, ctx: RunContext[Article]) -> bool:
        """True if get_guide for this stage and this article's inputs came back to the model before the answer.

        A call that failed, or that was sent in the same response as the answer, does not count:
        the model has not read the guide then. Nor does a guide for another language, level or
        length: it holds other rules.
        """
        messages = ctx.messages
        answer = max(i for i, message in enumerate(messages) if isinstance(message, ModelResponse))
        calls = {
            part.tool_call_id
            for message in messages[:answer]
            for part in message.parts
            if isinstance(part, ToolCallPart) and part.tool_name == "get_guide" and self._asks_for(part, ctx.deps)
        }
        return any(
            isinstance(part, ToolReturnPart) and part.tool_call_id in calls
            for message in messages[:answer]
            for part in message.parts
        )

    def _asks_for(self, call: ToolCallPart, article: Article) -> bool:
        """The get_guide call asks for this stage and the article's language, level and length."""
        args = call.args_as_dict()
        if args.get("stage") != self.stage:
            return False
        return all(
            str(args.get(key) or "").lower() == str(getattr(article.inputs, key) or "").lower()
            for key in ("language", "level", "length")
        )
