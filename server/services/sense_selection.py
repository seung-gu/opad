"""Sense selection module — Step 2 of the dictionary lookup pipeline.

Given a word from the dictionary, asks an LLM which entry/sense/subsense matches the word's use
in the sentence.
"""

import logging
import re

from domain.model.token_usage import LLMCallResult
from domain.model.vocabulary import MeaningIndex, Word
from port.outbound.llm import LLMPort

logger = logging.getLogger(__name__)


async def select_meaning(
    sentence: str,
    word: str,
    found: Word,
    llm: LLMPort,
    model: str,
) -> tuple[MeaningIndex, LLMCallResult | None]:
    """Where the meaning of the clicked word is in the found word.

    Skips the LLM when the word has only one meaning. Falls back to the first sense when the LLM fails.

    Returns:
        (MeaningIndex, LLMCallResult | None).
    """
    if _has_one_meaning(found):
        return MeaningIndex(), None

    prompt = _build_sense_prompt(sentence, word, _format_sense_listing(found))

    try:
        content, stats = await llm.call(
            messages=[{"role": "user", "content": prompt}],
            model=model,
            temperature=0,
            timeout=15,
            max_tokens=10,
        )
        return read_label(found, content), stats
    except Exception as e:
        logger.warning(
            "Failed to select sense via LLM, using defaults",
            extra={"error": str(e)},
        )

    return MeaningIndex(), None


def read_label(found: Word, label: str) -> MeaningIndex:
    """The index in the LLM's answer ("1.0" or "1.0.2"), moved into the word's range. 0.0 when there is none."""
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", label)
    if not match:
        return MeaningIndex()

    entry = min(int(match.group(1)), len(found.entries) - 1)
    senses = found.entries[entry].senses
    sense = min(int(match.group(2)), len(senses) - 1)
    subsenses = senses[sense].subsenses

    subsense = None
    if match.group(3) and subsenses:
        subsense = min(int(match.group(3)), len(subsenses) - 1)
    return MeaningIndex(entry=entry, sense=sense, subsense=subsense)


def _has_one_meaning(found: Word) -> bool:
    if len(found.entries) != 1:
        return False
    senses = found.entries[0].senses
    return len(senses) == 1 and not senses[0].subsenses


def _format_sense_listing(found: Word) -> str:
    """The word's entries, senses and subsenses, numbered X.Y and X.Y.Z."""
    lines: list[str] = []
    for i, entry in enumerate(found.entries):
        lines.append(f"entries[{i}] ({entry.pos or 'unknown'}):")
        for j, sense in enumerate(entry.senses):
            lines.append(f"  {i}.{j} {sense.definition}")
            for k, sub in enumerate(sense.subsenses):
                lines.append(f"    {i}.{j}.{k} {sub.definition}")
    return "\n".join(lines)


def _build_sense_prompt(sentence: str, word: str, listing: str) -> str:
    """Wrap a sense listing with LLM instructions for sense selection."""
    return f"""Sentence: "{sentence}"
Word: "{word}"

Which definition best matches the word usage in this sentence?
Reply with the number only (e.g. 1.0 or 0.0.1 for a subsense).

{listing}"""
