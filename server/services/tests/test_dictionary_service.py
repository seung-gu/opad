"""What a lookup returns: the whole word, where the meaning in the sentence is, and where the word came from."""

import asyncio

from adapter.outbound.fake.dictionary import FakeDictionaryAdapter
from adapter.outbound.fake.llm import FakeLLMAdapter
from domain.model.language import Gender
from domain.model.vocabulary import Entry, Form, MeaningIndex, Origin, Sense, Word
from services.dictionary_service import DEFAULT_DEFINITION, DictionaryService

SENTENCE = "I went to the bank."


def test_dictionary_path_returns_the_whole_word():
    entry = Entry(pos="noun", senses=(Sense(definition="financial institution", examples=("a bank loan",)),))
    word = Word(language="English", lemma="bank", entries=(entry,), origin=Origin(source="api", url="u"))
    dictionary = FakeDictionaryAdapter(word)
    llm = FakeLLMAdapter('{"lemma": "bank", "related_words": ["bank"], "level": "A2"}')

    result = asyncio.run(DictionaryService(dictionary, llm).lookup("bank", SENTENCE, "English"))

    assert dictionary.last_lemma == "bank"
    assert result.word == word
    assert result.index == MeaningIndex()
    assert result.meaning.definition == "financial institution"
    assert result.related_words == ("bank",)
    assert result.level == "A2"
    # One meaning only: no LLM call to pick it
    assert len(llm.calls) == 1


def test_llm_fallback_writes_a_word_with_one_entry():
    llm = FakeLLMAdapter(
        '{"lemma": "Bank", "definition": "a place that keeps money", "pos": "noun", "gender": "die",'
        ' "conjugations": {"plural": "Banken", "genitive": "Bank", "present": null, "feminine": "x"},'
        ' "related_words": ["Bank"], "level": "A2"}'
    )

    result = asyncio.run(DictionaryService(FakeDictionaryAdapter(None), llm).lookup("Bank", SENTENCE, "German"))

    assert result.word.origin == Origin(source="llm")
    assert result.word.lemma == "Bank"
    assert result.word.language == "German"
    assert result.entry == Entry(
        pos="noun",
        genders=(Gender(name="feminine", article="die"),),
        forms=(Form(name="genitive", text="Bank"), Form(name="plural", text="Banken")),
        senses=(Sense(definition="a place that keeps money"),),
    )
    assert result.index == MeaningIndex()
    assert result.level == "A2"
    assert result.related_words == ("Bank",)


def test_llm_fallback_that_is_not_json_still_gives_a_word():
    result = asyncio.run(
        DictionaryService(FakeDictionaryAdapter(None), FakeLLMAdapter("not json")).lookup("bank", SENTENCE, "English")
    )

    assert result.word.lemma == "bank"
    assert result.word.origin.source == "llm"
    assert result.meaning.definition == DEFAULT_DEFINITION
