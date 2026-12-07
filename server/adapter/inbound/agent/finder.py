"""Finder agent: find one news article for a language learner (the find stage).

It searches the news, reads two or three candidates and picks one. What it has searched and read
is not kept in deps: the tools read it back from the run's messages.
"""

from fastmcp import FastMCP
from pydantic_ai import ModelRetry, RunContext, Tool, ToolOutput
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.messages import ToolCallPart, ToolReturnPart
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.toolsets import FunctionToolset

from adapter.inbound.agent.base import BaseAgent
from domain.model.article import Article, SourceInfo
from domain.model.guide import GUIDE, CheckResult
from port.inbound.news_search import NewsSearchServicePort

# How many articles one run may try to open. Each one read goes to the model in full, so this
# also caps the tokens a run spends on reading.
FETCH_LIMIT = 8


class FinderAgent(BaseAgent):
    stage = "find"
    instructions = """
You find one news article that will become reading material for a language learner.
The user message is JSON: `inputs` gives the topic and who the article is for.
"""

    def __init__(self, model: str, mcp_server: FastMCP, news: NewsSearchServicePort):
        self.news = news
        super().__init__(model, mcp_server)

    def toolsets(self, mcp_server: FastMCP):
        # The news tools are not on the MCP server: every search costs Serper credits.
        guide = MCPToolset(mcp_server).filtered(lambda ctx, tool: tool.name == "get_guide")
        news = FunctionToolset([self.search_news, Tool(self.fetch_article, prepare=self._limit)])
        return [guide, news]

    def output_type(self):
        # An output function: the model names the URL, the code hands back the article it read there.
        return ToolOutput(self.pick, name="pick")

    def check(self, ctx: RunContext[Article], output: tuple[SourceInfo, str]) -> CheckResult:
        _, text = output
        return GUIDE.check("find", text, ctx.deps)

    async def search_news(self, ctx: RunContext[Article], query: str) -> list[SourceInfo]:
        """Search recent news articles. Returns their title, URL, source and date, without the text."""
        try:
            return await self.news.search_news(query, ctx.deps.inputs.language)
        except ValueError as e:  # no results: another query may find some
            raise ModelRetry(str(e)) from e

    async def fetch_article(self, ctx: RunContext[Article], url: str) -> tuple[SourceInfo, str] | str:
        """Read the full text of one article from the search results."""
        # The topic is the user's own text and ends up in the prompt. Without this check it could
        # tell the model to fetch any address, including ones only the server can reach.
        if url not in _searched(ctx):
            raise ModelRetry("fetch_article only takes a URL that search_news returned. Pick one from the results.")
        try:
            return await self.news.fetch_article(url)
        except ValueError as e:
            # A blocked or too short page is not the model's mistake, so it does not count as a failed
            # call: a run ends after a few of those in a row, even with a good article already read.
            return str(e)

    async def _limit(self, ctx: RunContext[Article], tool: ToolDefinition) -> ToolDefinition | None:
        """Stop opening articles after FETCH_LIMIT tries: end the run if none was read, else hide fetch_article.

        It runs before each model request, when every call of the last response has returned. Inside
        fetch_article the calls sent in the same response are not back yet, so it cannot tell there.
        Known limit: the tries of one response all run, so that response can go past FETCH_LIMIT.
        Count the tries inside fetch_article too if runs start opening many articles in one response.
        """
        if _opened(ctx) < FETCH_LIMIT:
            return tool
        if not _read(ctx):
            raise RuntimeError(f"No article could be opened in {FETCH_LIMIT} tries")
        return None

    def pick(self, ctx: RunContext[Article], url: str) -> tuple[SourceInfo, str]:
        """Hand in the article you picked, by the URL you read it from."""
        read = _read(ctx)
        if url not in read:
            raise ModelRetry("Pick an article you read with fetch_article, and give its URL exactly as you passed it.")
        return read[url]


def _searched(ctx: RunContext[Article]) -> set[str]:
    """The URLs search_news returned in this run."""
    return {
        source.source_url
        for message in ctx.messages
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == "search_news"
        for source in part.content
    }


def _read(ctx: RunContext[Article]) -> dict[str, tuple[SourceInfo, str]]:
    """The articles fetch_article opened in this run, by the URL the model passed."""
    calls = {
        part.tool_call_id: part.args_as_dict().get("url")
        for message in ctx.messages
        for part in message.parts
        if isinstance(part, ToolCallPart) and part.tool_name == "fetch_article"
    }
    return {
        calls[part.tool_call_id]: part.content
        for message in ctx.messages
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == "fetch_article" and isinstance(part.content, tuple)
    }


def _opened(ctx: RunContext[Article]) -> int:
    """How many articles fetch_article tried to open in this run.

    A call refused because its URL was not in the search results never reached the page, so it is not counted.
    """
    return sum(
        1
        for message in ctx.messages
        for part in message.parts
        if isinstance(part, ToolReturnPart) and part.tool_name == "fetch_article"
    )
