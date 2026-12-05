"""Reviewer agent: review a rewritten article and return the final version."""

import logging

from fastmcp import FastMCP
from pydantic_ai import Agent, ModelRetry, RunContext, ToolOutput
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, ToolReturnPart

from domain.model.article import Article
from port.inbound.guide import GuideServicePort

logger = logging.getLogger(__name__)

INSTRUCTIONS = """
You review an article written for a language learner and return the final version.
The user message is JSON: `content` is the article, and `inputs` says who it is for.
"""


def _read_guide(messages: list[ModelMessage]) -> bool:
    """True if get_guide("review") came back to the model before the answer being checked.

    A call that failed, or that was sent in the same response as the answer, does not count:
    the model has not read the guide then.
    """
    answer = max(i for i, message in enumerate(messages) if isinstance(message, ModelResponse))
    calls = {
        part.tool_call_id
        for message in messages[:answer]
        for part in message.parts
        if isinstance(part, ToolCallPart)
        and part.tool_name == "get_guide"
        and part.args_as_dict().get("stage") == "review"
    }
    return any(
        isinstance(part, ToolReturnPart) and part.tool_call_id in calls
        for message in messages[:answer]
        for part in message.parts
    )


def create_reviewer_agent(model: str, mcp_server: FastMCP, guide: GuideServicePort) -> Agent[Article, str]:
    """Create the agent. Run it on an article whose content is the rewritten text:

    agent.run(article.model_dump_json(include={"inputs", "content"}), deps=article)
    """
    agent = Agent(
        model,
        deps_type=Article,
        output_type=ToolOutput(str, name="article", description="The final article"),
        toolsets=[MCPToolset(mcp_server).filtered(lambda ctx, tool: tool.name == "get_guide")],
        instructions=INSTRUCTIONS,
        retries={"output": 5},
    )

    @agent.output_validator
    def follows_the_guide(ctx: RunContext[Article], output: str) -> str:
        """Accept the article only if the agent read the review guide and the text passes its checks."""
        if not _read_guide(ctx.messages):
            raise ModelRetry('Call get_guide with stage "review" first, follow it, and hand in the article again.')
        check = guide.check("review", output, ctx.deps)
        if not check.ok:
            issues = "\n".join(f"- {issue}" for issue in check.issues)
            raise ModelRetry(f"The article breaks these rules. Fix them and hand it in again:\n{issues}")
        if check.warnings:
            logger.warning(
                "%s: article accepted with warnings",
                "review",
                extra={"articleId": ctx.deps.id, "warnings": check.warnings},
            )
        return output

    return agent
