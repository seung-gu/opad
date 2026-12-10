"""Reviewer agent: review a rewritten article and return the final version."""

from fastmcp import FastMCP
from pydantic_ai import RunContext, ToolOutput
from pydantic_ai.mcp import MCPToolset

from adapter.inbound.agent.base import BaseAgent
from domain.model.article import Article
from domain.model.guide import GUIDE, CheckResult


class ReviewerAgent(BaseAgent):
    stage = "review"
    instructions = """
You review an article written for a language learner and return the final version.
The user message is JSON: `content` is the article, and `inputs` says who it is for.
"""

    def toolsets(self, mcp_server: FastMCP):
        return [MCPToolset(mcp_server).filtered(lambda ctx, tool: tool.name == "get_guide")]

    def output_type(self):
        return ToolOutput(str, name="article", description="The final article")

    def check(self, ctx: RunContext[Article], output: str) -> CheckResult:
        return GUIDE.check("review", output, ctx.deps)
