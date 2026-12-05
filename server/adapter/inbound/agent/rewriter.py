"""Rewriter agent: rewrite an article for a language learner."""

from typing import Any

from fastmcp import FastMCP
from pydantic_ai import Agent, ModelRetry, RunContext, ToolOutput
from pydantic_ai.mcp import CallToolFunc, MCPToolset
from pydantic_ai.messages import ToolCallPart

from domain.model.article import Article
from port.inbound.guide import GuideServicePort

INSTRUCTIONS = """
You rewrite an article as reading material for a language learner.
The user message is JSON: `content` is the article, and `inputs` says who it is for.
"""


async def _with_user_id(ctx: RunContext[Article], call_tool: CallToolFunc, name: str, args: dict[str, Any]) -> Any:
    """Send the article's user in _meta. The user is not a tool argument, so the model cannot choose it."""
    user_id = ctx.deps.user_id
    return await call_tool(name, args, metadata={"user_id": user_id} if user_id else None)


def create_rewriter_agent(model: str, mcp_server: FastMCP, guide: GuideServicePort) -> Agent[Article, str]:
    """Create the agent. Run it on an article whose content is the text to rewrite:

    agent.run(article.model_dump_json(include={"inputs", "content"}), deps=article)
    """
    agent = Agent(
        model,
        deps_type=Article,
        # A tool output, not free text: the model has to hand in the article itself, with nothing around it.
        output_type=ToolOutput(str, name="article", description="The rewritten article"),
        toolsets=[
            MCPToolset(mcp_server, process_tool_call=_with_user_id).filtered(
                lambda ctx, tool: tool.name in {"get_guide", "find_known_words"}
            )
        ],
        instructions=INSTRUCTIONS,
        retries={"output": 5},
    )

    @agent.output_validator
    def follows_the_guide(ctx: RunContext[Article], output: str) -> str:
        """Accept the article only if the agent read the rewrite guide and the text passes its checks."""
        read_guide = any(
            isinstance(part, ToolCallPart)
            and part.tool_name == "get_guide"
            and part.args_as_dict().get("stage") == "rewrite"
            for message in ctx.messages
            for part in message.parts
        )
        if not read_guide:
            raise ModelRetry('Call get_guide with stage "rewrite" first, follow it, and hand in the article again.')
        check = guide.check("rewrite", output, ctx.deps)
        if not check.ok:
            issues = "\n".join(f"- {issue}" for issue in check.issues)
            raise ModelRetry(f"The article breaks these rules. Fix them and hand it in again:\n{issues}")
        return output

    return agent
