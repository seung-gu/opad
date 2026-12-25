"""MCP server: the writing guide, known words, publishing, and looking words up and saving them, for
the agents and for outside writers.

look_up_words and save_words do what the web's lookup and save do, but the caller, such as Claude on
claude.ai, finds the lemma and picks the meaning itself. It sends the whole lookup back to save it,
as the web does, so a word is on the same card wherever it was saved.

Agents in the worker reach the server in-process. MCP clients such as claude.ai reach it at /mcp on
the API, after signing in through AuthKit.

The tools call services through their inbound ports, except get_guide: the guide is pure domain
code with no I/O, so it calls GUIDE directly.
"""

import asyncio
from typing import Annotated, Any, Literal, TypeAlias

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AuthProvider
from fastmcp.server.dependencies import get_access_token
from pydantic import Field

from adapter.inbound.mcp.models import LookUpWordResponse, SaveWordRequest
from domain.model.article import SourceInfo
from domain.model.cefr import Level
from domain.model.errors import ArticleRejectedError, DomainError
from domain.model.guide import GUIDE, Stage
from domain.model.language import LANGUAGES
from port.inbound.dictionary import DictionaryServicePort
from port.inbound.publish import PublishServicePort
from port.inbound.vocabulary import VocabularyServicePort

READ_ONLY = {"readOnlyHint": True}
# Adds to what the learner has saved; deletes nothing
WRITES = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}
# Only the supported names: "Deutsch" or "de" would save an article and words no lookup finds.
# Type checkers cannot read a Literal built from LANGUAGES; pydantic can, and lists the names.
Language: TypeAlias = Annotated[Literal[tuple(LANGUAGES)], Field(description="Language of the article")]  # pyright: ignore[reportInvalidTypeForm]
TargetLevel = Annotated[
    Level,
    Field(
        description="CEFR level the article is written for. If the learner has not said, ask them. "
        "For an article published as it is, you may judge it from the text."
    ),
]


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


def create_server(
    vocabulary: VocabularyServicePort,
    dictionary: DictionaryServicePort,
    publish: PublishServicePort,
    web_url: str,
    auth: AuthProvider | None = None,
) -> FastMCP:
    """web_url is the OPAD web's address, for the link publish_article returns."""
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
        level: TargetLevel,
        length: Annotated[int | str | None, Field(description="Target length in words, e.g. 300")] = None,
    ) -> str:
        """Return the rules for one stage of writing an article, as a list of instructions.

        Call it before you work on the article, with the stage you are doing, and follow every
        rule it returns.
        """
        return GUIDE.text(stage, language, level, None if length is None else str(length))

    @mcp.tool(annotations=READ_ONLY)
    def find_known_words(language: Language, ctx: Context, level: TargetLevel) -> list[str]:
        """Return words the learner has already saved, up to one level above the target level.

        Prefer these words in the article where they fit naturally. The list is empty when the
        learner has saved none.
        """
        return vocabulary.find_known_words(_user_id(ctx), language, level)

    @mcp.tool(annotations=WRITES)
    def publish_article(
        title: Annotated[str, Field(min_length=1, max_length=300, description="The article's title, as plain text")],
        content: Annotated[str, Field(description="The article in Markdown, without its title")],
        language: Language,
        ctx: Context,
        level: TargetLevel,
        source: Annotated[
            SourceInfo | None, Field(description="Where the article came from; it is put above the article")
        ] = None,
    ) -> str:
        """Save an article to the learner's OPAD and return its link.

        Call get_guide with stage publish first and keep to it. If the article breaks a rule, it is
        not saved and the error says what to fix: fix it and call this again.
        """
        try:
            article = publish.publish_new(_user_id(ctx), title, content, language, source, level)
        except ArticleRejectedError as e:
            raise ToolError("Not saved. Fix this and publish again: " + " ".join(e.issues))
        return f"{web_url}/articles/{article.id}"

    @mcp.tool(annotations=READ_ONLY)
    async def look_up_words(
        # The pronoun is kept because the web's lookup keeps it: without it the word would be on another card
        lemmas: Annotated[
            list[str],
            Field(
                min_length=1,
                max_length=30,
                description="The whole word, verb or idiom each marked word belongs to, in its dictionary form: "
                "zur Verfügung stehen, not Verfügung. Write a verb used with a reflexive pronoun in the sentence "
                "with that pronoun: sich beeilen, not beeilen",
            ),
        ],
        language: Annotated[Language, Field(description="Language of the words")],
    ) -> list[LookUpWordResponse]:
        """Return the words as the dictionary has them, with all their meanings. One it does not have is left out."""
        words = await asyncio.gather(*(dictionary.find(lemma, language) for lemma in lemmas))
        return [LookUpWordResponse(word=word, meanings=word.numbered_meanings()) for word in words if word]

    @mcp.tool(annotations=WRITES)
    def save_words(
        words: Annotated[list[SaveWordRequest], Field(min_length=1, max_length=30)], ctx: Context
    ) -> list[str]:
        """Save words to the learner's OPAD vocabulary, each with the sentence they met it in.

        From a photo, take the underlined words that are in a complete sentence. Skip grammar marks
        and crossed-out words. Pick each meaning from look_up_words. First show the learner the words
        with their sentences and meanings, and what you left out. Save once they confirm.

        Returns the meaning each word was saved with. If one is not the meaning you picked, save that
        word again: it replaces the first.
        """
        user_id = _user_id(ctx)

        def save(met: SaveWordRequest) -> str:
            if met.word not in met.sentence:
                return f"{met.word}: not saved. The sentence does not have it"
            if met.lookup.word.language not in LANGUAGES:
                return f"{met.word}: not saved. Its language is one of {', '.join(LANGUAGES)}"
            # find_known_words goes by level, so a word without one would never reach an article
            if met.lookup.level is None:
                return f"{met.word}: not saved. Add its CEFR level to the lookup"
            try:
                saved = vocabulary.save(
                    user_id, met.lookup, article_id=None, form=met.word, sentence=met.sentence, span_id=None
                )
            except DomainError as e:
                return f"{met.word}: not saved. {e}"
            return f"{saved.lemma}: {saved.meaning}"

        return [save(met) for met in words]

    return mcp
