"""The real Free Dictionary API still gives what the dictionary lookup reads.

These tests call the API itself, so CI runs them on every PR and once a week (ci.yml). If the API
changes, the lookup does not stop: a missing response falls back to an LLM definition, and a
renamed field gives an empty definition that gets saved. These tests catch both.

They check the shape, not the wording: definitions may be edited, so only their presence is checked.
"""

import asyncio

from adapter.outbound.free_dictionary import FreeDictionaryAdapter

ADAPTER = FreeDictionaryAdapter()
NO_RESPONSE = "No entries: the API is down, or its address or response shape changed"


def fetch(word: str, language: str) -> list[dict]:
    entries = asyncio.run(ADAPTER.fetch(word, language))
    assert entries, NO_RESPONSE
    return entries


def test_german_noun_gives_definition_and_grammar():
    # Bank: entries[1] is the financial institution, tagged feminine
    entries = fetch("Bank", "German")

    assert ADAPTER.build_sense_listing(entries) is not None
    assert ADAPTER.get_sense(entries, "1.0").definition

    grammar = ADAPTER.extract_grammar(entries, "1.0", "German")
    assert grammar.pos == "noun"
    assert grammar.gender in {"der", "die", "das"}
    assert grammar.conjugations
    assert grammar.conjugations.get("plural")


def test_german_subsense_gives_its_own_definition():
    # Zug: train (0.0.0) is a subsense of procession (0.0)
    entries = fetch("Zug", "German")

    sense = ADAPTER.get_sense(entries, "0.0").definition
    subsense = ADAPTER.get_sense(entries, "0.0.0").definition
    assert sense
    assert subsense
    assert subsense != sense


def test_english_noun_gives_definition_and_phonetics():
    entries = fetch("bank", "English")

    assert ADAPTER.get_sense(entries, "0.0").definition

    grammar = ADAPTER.extract_grammar(entries, "0.0", "English")
    assert grammar.pos == "noun"
    assert grammar.phonetics
    assert grammar.phonetics.startswith("/")


def test_unknown_word_gives_none():
    assert asyncio.run(ADAPTER.fetch("Qwrtzxyplk", "German")) is None
