"""/mcp with login: a request needs an AuthKit token, and the tools serve the token's user.

Runs the server over HTTP on a local port. The AuthKit login is the real AuthKitProvider; only its
token check uses a test key instead of the AuthKit key set.
"""

import asyncio

import httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.server.auth.providers.jwt import JWTVerifier, RSAKeyPair
from fastmcp.server.auth.providers.workos import AuthKitProvider
from fastmcp.utilities.tests import run_server_async

from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.vocabulary import Entry, Origin, Sense, Word, WordLookup
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService

AUTHKIT = "https://test.authkit.app"
KEYS = RSAKeyPair.generate()


def _server(articles: FakeArticleRepository | None = None):
    vocabulary = VocabularyService(FakeVocabularyRepository())
    for user_id, lemma in (("user_01ANNA", "Haus"), ("user_01BEN", "Arbeit")):
        word = Word(
            language="German",
            lemma=lemma,
            entries=(Entry(senses=(Sense(definition=lemma),)),),
            origin=Origin(source="api"),
        )
        vocabulary.save(user_id, WordLookup(word=word, level="A1"), "a1", lemma, "", f"span-{lemma}")
    auth = AuthKitProvider(
        authkit_domain=AUTHKIT,
        base_url="http://127.0.0.1",
        token_verifier=JWTVerifier(public_key=KEYS.public_key, issuer=AUTHKIT),
    )
    return create_server(
        vocabulary,
        DictionaryService(None, None),
        PublishService(articles or FakeArticleRepository()),
        "https://opad.test",
        auth=auth,
    )


def test_a_request_without_a_token_is_401():
    async def run():
        async with run_server_async(_server()) as url, httpx.AsyncClient() as http:
            return await http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    assert asyncio.run(run()).status_code == 401


def test_the_tools_serve_the_tokens_user_and_ignore_meta():
    token = KEYS.create_token(subject="user_01ANNA", issuer=AUTHKIT)

    async def run():
        async with run_server_async(_server()) as url:
            async with Client(StreamableHttpTransport(url, auth=token)) as client:
                # An outside client may write _meta; over /mcp the token decides the user
                result = await client.call_tool(
                    "find_known_words", {"language": "German", "level": "A1"}, meta={"user_id": "user_01BEN"}
                )
                return result.data

    assert asyncio.run(run()) == ["Haus"]


def test_publish_article_saves_it_for_the_tokens_user():
    token = KEYS.create_token(subject="user_01ANNA", issuer=AUTHKIT)
    articles = FakeArticleRepository()

    async def run():
        async with run_server_async(_server(articles)) as url:
            async with Client(StreamableHttpTransport(url, auth=token)) as client:
                arguments = {"title": "Titel", "content": "Ein Text.", "language": "German", "level": "B1"}
                await client.call_tool("publish_article", arguments, meta={"user_id": "user_01BEN"})

    asyncio.run(run())
    (article,) = articles.store.values()
    assert article.user_id == "user_01ANNA"
