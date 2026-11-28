"""MCP server: writing rules and known words, for the agents and for outside writers.

The tools call services through their inbound ports only. Agents in the worker reach the server
in-process; mounting it on the API (/mcp) with login comes in #181.
"""

from typing import Annotated, Any

from fastmcp import Context, FastMCP
from pydantic import Field

from domain.model.cefr import Level
from port.inbound.vocabulary import VocabularyServicePort
from port.inbound.writing import WritingServicePort

READ_ONLY = {"readOnlyHint": True}
Language = Annotated[str, Field(description="Language of the article, e.g. German")]
TargetLevel = Annotated[Level | None, Field(description="CEFR level the article is written for")]


def _meta_value(meta: Any, key: str) -> Any:
    """Read a key from a request's _meta. fastmcp 3 gives an object, fastmcp 4 a dict."""
    if meta is None:
        return None
    return meta.get(key) if isinstance(meta, dict) else getattr(meta, key, None)


def create_server(vocabulary: VocabularyServicePort, writing: WritingServicePort) -> FastMCP:
    mcp = FastMCP("opad")

    @mcp.tool(annotations=READ_ONLY)
    def get_writing_guide(
        language: Language,
        level: TargetLevel = None,
        length: Annotated[str | None, Field(description="Target length in words, e.g. 300")] = None,
    ) -> str:
        """Return the rules an article must follow, as a list of instructions.

        Call this before writing or reviewing an article.
        """
        return writing.get_writing_guide(language, level, length)

    @mcp.tool(annotations=READ_ONLY)
    def find_known_words(language: Language, ctx: Context, level: TargetLevel = None) -> list[str]:
        """Return words the learner has already saved, up to one level above the target level.

        Prefer these words in the article where they fit naturally. The list is empty when the
        learner has saved none.
        """
        # The user is not a tool argument, so the model cannot pass someone else's id.
        # The caller sets it in _meta: the agent from its job (#218), the API from the login (#181).
        user_id = _meta_value(ctx.request_context.meta, "user_id")
        return vocabulary.find_known_words(user_id, language, level)

    return mcp
