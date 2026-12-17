"""MCP server: the writing guide and known words, for the agents and for outside writers.

Agents in the worker reach the server in-process. MCP clients such as claude.ai reach it at /mcp on
the API, after signing in through AuthKit.

The tools call services through their inbound ports, except get_guide: the guide is pure domain
code with no I/O, so it calls GUIDE directly.
"""

from typing import Annotated, Any

from fastmcp import Context, FastMCP
from fastmcp.server.auth import AuthProvider
from fastmcp.server.dependencies import get_access_token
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


def _user_id(ctx: Context) -> str | None:
    """The caller's user id. It is never a tool argument, so the model cannot pass someone else's id.

    Over /mcp it is the signed-in user, the token's sub; /mcp is only opened with login, so _meta from
    an outside client is never read. Agents in the worker call in-process without a token and set
    user_id in _meta from their article.
    """
    token = get_access_token()
    if token is not None:
        return token.claims["sub"]
    return _meta_value(ctx.request_context.meta, "user_id")


def create_server(vocabulary: VocabularyServicePort, auth: AuthProvider | None = None) -> FastMCP:
    # auth checks only requests over HTTP (/mcp); agents calling in-process are not checked
    mcp = FastMCP("opad", auth=auth)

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
        return vocabulary.find_known_words(_user_id(ctx), language, level)

    return mcp
