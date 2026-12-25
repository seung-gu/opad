"""look_up_words and save_words: the words Claude read from a photo, looked up and saved with their sentences.

The services are the real ones; only the repository, the dictionary and the LLM are fakes. The LLM is
there to show it is not called: Claude finds the lemma and picks the meaning.
"""

import asyncio

import pytest
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError
from fastmcp.server.auth.providers.jwt import JWTVerifier, RSAKeyPair
from fastmcp.server.auth.providers.workos import AuthKitProvider
from fastmcp.utilities.tests import run_server_async

from adapter.inbound.mcp.server import create_server
from adapter.outbound.fake.article_repository import FakeArticleRepository
from adapter.outbound.fake.llm import FakeLLMAdapter
from adapter.outbound.fake.vocabulary_repository import FakeVocabularyRepository
from domain.model.vocabulary import Entry, MeaningIndex, Origin, Sense, Word, WordLookup
from services.dictionary_service import DictionaryService
from services.publish_service import PublishService
from services.vocabulary_service import VocabularyService


def _word(lemma: str, *meanings: str) -> Word:
    entry = Entry(pos="verb", senses=tuple(Sense(definition=meaning) for meaning in meanings))
    return Word(language="German", lemma=lemma, entries=(entry,), origin=Origin(source="api"))


PREPARE = _word("sich vorbereiten", "to make ready", "to prepare oneself")
HAND_OUT = _word("verteilen", "to distribute", "to spread")

EXAM = "Ich bereite mich auf die Prüfung vor."
TASKS = "Ihre Vorgesetzten werden Ihre Aufträge verteilen."
TRIAL = "Meine Probezeit dauert sechs Monate."


def _met(word: str, sentence: str, found: Word, sense: int = 0, level: str | None = "B1") -> dict:
    """A word as Claude sends it back: what look_up_words returned, with the meaning it picked."""
    lookup = WordLookup(word=found, index=MeaningIndex(sense=sense), level=level)
    return {"word": word, "sentence": sentence, "lookup": lookup.model_dump(mode="json")}


class Dictionary:
    async def fetch(self, lemma: str, language: str) -> Word | None:
        return {word.lemma: word for word in (PREPARE, HAND_OUT)}.get(lemma)


@pytest.fixture
def repo():
    return FakeVocabularyRepository()


@pytest.fixture
def llm():
    return FakeLLMAdapter()


@pytest.fixture
def server(repo, llm):
    return _server(repo, llm)


def _server(repo, llm, auth=None):
    return create_server(
        VocabularyService(repo),
        DictionaryService(Dictionary(), llm),
        PublishService(FakeArticleRepository()),
        "https://opad.test",
        auth=auth,
    )


def _call(server, tool: str, **arguments):
    async def run():
        async with Client(server) as client:
            return (await client.call_tool(tool, arguments, meta={"user_id": "u1"})).structured_content

    return asyncio.run(run())


def _save(server, *words: dict) -> list[str]:
    return _call(server, "save_words", words=list(words))["result"]


def test_look_up_words_returns_the_words_the_dictionary_has(server, llm):
    found = _call(server, "look_up_words", lemmas=["sich vorbereiten", "Probezeit"], language="German")["result"]

    # The dictionary has no Probezeit
    [prepare] = found
    assert Word.model_validate(prepare["word"]) == PREPARE
    assert prepare["meanings"] == "entries[0] (verb):\n  0.0 to make ready\n  0.1 to prepare oneself"
    assert llm.calls == []


def test_save_words_saves_the_meaning_picked_with_the_sentence(server, repo, llm):
    result = _save(server, _met("vor", EXAM, PREPARE, sense=1), _met("verteilen", TASKS, HAND_OUT))

    assert result == ["sich vorbereiten: to prepare oneself", "verteilen: to distribute"]
    saved = {word.lemma: word for word in repo.store.values()}
    assert set(saved) == {"sich vorbereiten", "verteilen"}
    word = saved["sich vorbereiten"]
    assert (word.user_id, word.language, word.form, word.sentence) == ("u1", "German", "vor", EXAM)
    assert (word.sense, word.level, word.entry) == ("to prepare oneself", "B1", PREPARE.entries[0])
    assert (word.article_id, word.span_id) == (None, None)
    assert llm.calls == []


def test_a_word_saved_on_the_web_and_here_is_one_card(server, repo):
    vocabulary = VocabularyService(repo)
    lookup = WordLookup(word=PREPARE, index=MeaningIndex(sense=1))
    vocabulary.save("u1", lookup, "a1", "vorbereitet", "Er hat sich gut vorbereitet.", "vocab-3")

    _save(server, _met("vor", EXAM, PREPARE, sense=1))

    [card] = vocabulary.find_cards("u1")
    assert [word.article_id for word in card.words] == [None, "a1"]


def test_saving_a_word_again_corrects_its_meaning(server, repo):
    _save(server, _met("vor", EXAM, PREPARE, sense=0))
    _save(server, _met("vor", EXAM, PREPARE, sense=1))

    [word] = repo.store.values()
    assert word.sense == "to prepare oneself"


def test_a_word_the_dictionary_does_not_have_is_saved_as_written(server, repo):
    trial = Word(
        language="German",
        lemma="Probezeit",
        entries=(Entry(pos="noun", senses=(Sense(definition="trial period"),)),),
        origin=Origin(source="llm"),
    )

    assert _save(server, _met("Probezeit", TRIAL, trial)) == ["Probezeit: trial period"]

    [word] = repo.store.values()
    assert (word.entry, word.origin.source) == (trial.entries[0], "llm")


@pytest.mark.parametrize(
    ("met", "reason"),
    [
        (_met("verteilen", EXAM, HAND_OUT), "The sentence does not have it"),
        (_met("verteilen", TASKS, HAND_OUT.model_copy(update={"language": "Deutsch"})), "Its language is one of"),
        (_met("verteilen", TASKS, HAND_OUT, level=None), "Add its CEFR level"),
    ],
    ids=["not in its sentence", "unsupported language", "no level"],
)
def test_a_word_that_cannot_be_saved_says_why_and_does_not_stop_the_others(server, repo, met, reason):
    result = _save(server, met, _met("vor", EXAM, PREPARE))

    assert result[0].startswith(f"verteilen: not saved. {reason}")
    assert result[1] == "sich vorbereiten: to make ready"
    assert [word.lemma for word in repo.store.values()] == ["sich vorbereiten"]


def test_an_index_with_no_meaning_is_refused(server, repo):
    met = _met("verteilen", TASKS, HAND_OUT)
    met["lookup"]["index"]["sense"] = 2

    with pytest.raises(ToolError, match="index.sense is not a sense of the entry"):
        _save(server, met)
    assert repo.store == {}


def test_a_store_failure_is_told_for_its_word(server, repo, monkeypatch):
    save = repo.save
    monkeypatch.setattr(repo, "save", lambda word: word.lemma != "verteilen" and save(word))

    result = _save(server, _met("verteilen", TASKS, HAND_OUT), _met("vor", EXAM, PREPARE))

    assert result[0].startswith("verteilen: not saved.")
    assert result[1] == "sich vorbereiten: to make ready"


def test_look_up_words_takes_only_the_supported_languages(server):
    with pytest.raises(ToolError):
        _call(server, "look_up_words", lemmas=["verteilen"], language="Deutsch")


def test_only_save_words_writes_and_neither_takes_a_user_id(server):
    async def run():
        async with Client(server) as client:
            return {tool.name: tool for tool in await client.list_tools()}

    tools = asyncio.run(run())

    assert tools["look_up_words"].annotations.readOnlyHint
    assert not tools["save_words"].annotations.readOnlyHint
    assert not tools["save_words"].annotations.destructiveHint
    assert set(tools["look_up_words"].inputSchema["properties"]) == {"lemmas", "language"}
    assert set(tools["save_words"].inputSchema["properties"]) == {"words"}


def test_over_mcp_the_words_are_the_tokens_users(repo, llm):
    keys = RSAKeyPair.generate()
    issuer = "https://test.authkit.app"
    auth = AuthKitProvider(
        authkit_domain=issuer,
        base_url="http://127.0.0.1",
        token_verifier=JWTVerifier(public_key=keys.public_key, issuer=issuer),
    )
    token = keys.create_token(subject="user_01ANNA", issuer=issuer)

    async def run():
        async with run_server_async(_server(repo, llm, auth)) as url:
            async with Client(StreamableHttpTransport(url, auth=token)) as client:
                arguments = {"words": [_met("verteilen", TASKS, HAND_OUT)]}
                await client.call_tool("save_words", arguments, meta={"user_id": "user_01BEN"})

    asyncio.run(run())
    [word] = repo.store.values()
    assert word.user_id == "user_01ANNA"
