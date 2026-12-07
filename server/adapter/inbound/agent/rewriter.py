"""Rewriter agent: rewrite an article for a language learner."""

from typing import Any

from fastmcp import FastMCP
from pydantic_ai import RunContext, ToolOutput
from pydantic_ai.mcp import CallToolFunc, MCPToolset

from adapter.inbound.agent.base import BaseAgent
from domain.model.article import Article
from domain.model.guide import GUIDE, CheckResult


async def _with_user_id(ctx: RunContext[Article], call_tool: CallToolFunc, name: str, args: dict[str, Any]) -> Any:
    """Send the article's user in _meta. The user is not a tool argument, so the model cannot choose it."""
    user_id = ctx.deps.user_id
    return await call_tool(name, args, metadata={"user_id": user_id} if user_id else None)


class RewriterAgent(BaseAgent):
    stage = "rewrite"
    instructions = """
You rewrite an article as reading material for a language learner.
The user message is JSON: `content` is the article, and `inputs` says who it is for.
"""

    def toolsets(self, mcp_server: FastMCP):
        tools = {"get_guide", "find_known_words"}
        return [MCPToolset(mcp_server, process_tool_call=_with_user_id).filtered(lambda ctx, tool: tool.name in tools)]

    def output_type(self):
        # A tool output, not free text: the model has to hand in the article itself, with nothing around it.
        return ToolOutput(str, name="article", description="The rewritten article")

    def check(self, ctx: RunContext[Article], output: str) -> CheckResult:
        return GUIDE.check("rewrite", output, ctx.deps)
