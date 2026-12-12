"""The real Free Dictionary API still gives what the dictionary lookup reads.

These tests call the API itself, so CI runs them on every PR and once a week (ci.yml). If the API
changes, the lookup does not stop: a missing response falls back to an LLM definition, and a
renamed field gives an empty definition that gets saved. These tests catch both.

They check the shape, not the wording: definitions may be edited, so only their presence is checked.
"""

import asyncio

from adapter.outbound.free_dictionary.client import FreeDictionaryAdapter
from domain.model.vocabulary import Word

ADAPTER = FreeDictionaryAdapter()
NO_RESPONSE = "No entries: the API is down, or its address or response shape changed"


def fetch(word: str, language: str) -> Word:
    found = asyncio.run(ADAPTER.fetch(word, language))
    assert found, NO_RESPONSE
    return found


def test_german_noun_gives_definitions_and_grammar():
    # Bank: two noun entries, each with its own plural (Bänke, Banken)
    found = fetch("Bank", "German")

    nouns = [entry for entry in found.entries if entry.pos == "noun"]
    assert len(nouns) >= 2
    for entry in nouns[:2]:
        assert entry.senses[0].definition
        assert entry.genders
        assert "plural" in [form.name for form in entry.forms]
    assert nouns[0].forms != nouns[1].forms


def test_german_subsense_gives_its_own_definition():
    # Zug: train is a subsense of the first sense
    found = fetch("Zug", "German")

    sense = found.entries[0].senses[0]
    assert sense.definition
    assert sense.subsenses
    assert sense.subsenses[0].definition
    assert sense.subsenses[0].definition != sense.definition


def test_source_and_license_for_attribution():
    found = fetch("Zug", "German")

    assert found.origin.source == "api"
    assert found.origin.url
    assert found.origin.license
    assert found.origin.license_url


def test_english_noun_gives_definition_and_phonetics():
    found = fetch("bank", "English")

    entry = found.entries[0]
    assert entry.pos == "noun"
    assert entry.senses[0].definition
    assert entry.phonetics
    assert entry.phonetics.startswith("/")


def test_unknown_word_gives_none():
    assert asyncio.run(ADAPTER.fetch("Qwrtzxyplk", "German")) is None
