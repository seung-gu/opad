"""Unit tests for sense selection — Step 2 of dictionary lookup.

Tests cover:
- select_meaning(): no LLM call when the word has one meaning, the LLM's answer read as an index,
  and the first sense when the LLM fails
- read_label(): "X.Y" and "X.Y.Z" read into the word's range
- the prompt: sentence, word and the numbered listing of entries, senses and subsenses
"""

import asyncio
from unittest.mock import AsyncMock

import pytest

from domain.model.token_usage import LLMCallResult
from domain.model.vocabulary import Entry, MeaningIndex, Origin, Sense, Subsense, Word
from services.sense_selection import read_label, select_meaning

STATS = LLMCallResult(model="gpt-4.1-mini", prompt_tokens=100, completion_tokens=10, total_tokens=110, estimated_cost=0)

# Zug: an entry whose first sense has two subsenses and a second sense, then a second entry
ZUG = Word(
    language="German",
    lemma="Zug",
    entries=(
        Entry(
            pos="noun",
            senses=(
                Sense(definition="procession", subsenses=(Subsense(definition="train"), Subsense(definition="column"))),
                Sense(definition="move in a game"),
            ),
        ),
        Entry(pos="name", senses=(Sense(definition="a surname"),)),
    ),
    origin=Origin(source="api"),
)


def _llm(answer: str) -> AsyncMock:
    llm = AsyncMock()
    llm.call.return_value = (answer, STATS)
    return llm


def _select(found: Word, llm) -> tuple[MeaningIndex, LLMCallResult | None]:
    return asyncio.run(select_meaning("Der Zug fährt ab.", "Zug", found, llm, model="openai/gpt-4.1-mini"))


class TestSelectMeaning:
    def test_one_meaning_needs_no_llm(self):
        word = Word(
            language="German",
            lemma="Haus",
            entries=(Entry(senses=(Sense(definition="house"),)),),
            origin=Origin(source="api"),
        )
        llm = _llm("1.0")

        assert _select(word, llm) == (MeaningIndex(), None)
        llm.call.assert_not_called()

    def test_a_sense_with_subsenses_asks_the_llm(self):
        word = ZUG.model_copy(update={"entries": ZUG.entries[:1]})
        index, _ = _select(word, _llm("0.0.1"))

        assert index == MeaningIndex(entry=0, sense=0, subsense=1)

    def test_the_llm_answer_is_the_index(self):
        llm = _llm("1.0")

        assert _select(ZUG, llm) == (MeaningIndex(entry=1, sense=0), STATS)
        kwargs = llm.call.call_args.kwargs
        assert kwargs["model"] == "openai/gpt-4.1-mini"
        assert kwargs["temperature"] == 0
        assert kwargs["timeout"] == 15
        assert kwargs["max_tokens"] == 10

    def test_prompt_has_the_sentence_word_and_numbered_listing(self):
        llm = _llm("0.0")
        _select(ZUG, llm)
        prompt = llm.call.call_args.kwargs["messages"][0]["content"]

        assert 'Sentence: "Der Zug fährt ab."' in prompt
        assert 'Word: "Zug"' in prompt
        assert "Reply with the number only" in prompt
        assert "entries[0] (noun):\n  0.0 procession\n    0.0.0 train\n    0.0.1 column\n  0.1 move in a game" in prompt
        assert "entries[1] (name):\n  1.0 a surname" in prompt

    @pytest.mark.parametrize("error", [RuntimeError("LLM failed"), TimeoutError("timeout"), ValueError("bad")])
    def test_llm_failure_falls_back_to_the_first_sense(self, error):
        llm = AsyncMock()
        llm.call.side_effect = error

        assert _select(ZUG, llm) == (MeaningIndex(), None)


class TestReadLabel:
    def test_sense_and_subsense(self):
        assert read_label(ZUG, "0.1") == MeaningIndex(entry=0, sense=1)
        assert read_label(ZUG, "0.0.1") == MeaningIndex(entry=0, sense=0, subsense=1)

    def test_label_inside_other_text(self):
        assert read_label(ZUG, "The answer is 1.0.") == MeaningIndex(entry=1, sense=0)

    def test_out_of_range_numbers_are_moved_into_range(self):
        assert read_label(ZUG, "5.0") == MeaningIndex(entry=1, sense=0)
        assert read_label(ZUG, "0.9") == MeaningIndex(entry=0, sense=1)
        assert read_label(ZUG, "0.0.9") == MeaningIndex(entry=0, sense=0, subsense=1)

    def test_no_label_is_the_first_sense(self):
        assert read_label(ZUG, "I don't know") == MeaningIndex()
        assert read_label(ZUG, "") == MeaningIndex()

    def test_subsense_of_a_sense_without_subsenses_is_dropped(self):
        assert read_label(ZUG, "0.1.2") == MeaningIndex(entry=0, sense=1)
        assert read_label(ZUG, "1.0.0") == MeaningIndex(entry=1, sense=0)
