"""MCP server: the writing guide and known words, for the agents and for outside writers.

The tools call services through their inbound ports, except get_guide: the guide is pure domain
code with no I/O, so it calls GUIDE directly. Agents in the worker reach the server
in-process; mounting it on the API (/mcp) with login comes later.
"""

from typing import Annotated, Any

from fastmcp import Context, FastMCP
from pydantic import Field

from domain.model.cefr import Level
from domain.model.guide import GUIDE, Stage
from port.inbound.vocabulary import VocabularyServicePort

READ_ONLY = {"readOnlyHint": True}
Language = Annotated[str, Field(description="Language of the article, e.g. German")]
TargetLevel = Annotated[Level | None, Field(description="CEFR level the article is written for")]


def _meta_value(meta: Any, key: str) -> Any:
    """Read a key from a request's _meta. fastmcp 3 gives an object, fastmcp 4 a dict."""
    if meta is None:
        return None
    return meta.get(key) if isinstance(meta, dict) else getattr(meta, key, None)


def create_server(vocabulary: VocabularyServicePort) -> FastMCP:
    mcp = FastMCP("opad")

    @mcp.tool(annotations=READ_ONLY)
    def get_guide(
        stage: Annotated[
            Stage,
            Field(
                description="find: find a news article for a learner. rewrite: rewrite an article for a learner. "
                "review: review a rewritten one. publish: what every article must keep to be saved"
            ),
        ],
        language: Language,
        level: TargetLevel = None,
        length: Annotated[int | str | None, Field(description="Target length in words, e.g. 300")] = None,
    ) -> str:
        """Return the rules for one stage of writing an article, as a list of instructions.

        Call it before you work on the article, with the stage you are doing, and follow every
        rule it returns.
        """
        return GUIDE.text(stage, language, level, None if length is None else str(length))

    @mcp.tool(annotations=READ_ONLY)
    def find_known_words(language: Language, ctx: Context, level: TargetLevel = None) -> list[str]:
        """Return words the learner has already saved, up to one level above the target level.

        Prefer these words in the article where they fit naturally. The list is empty when the
        learner has saved none.
        """
        # The user is not a tool argument, so the model cannot pass someone else's id.
        # The caller sets it in _meta: the agent from its article, the API from the login.
        user_id = _meta_value(ctx.request_context.meta, "user_id")
        return vocabulary.find_known_words(user_id, language, level)

    return mcp
