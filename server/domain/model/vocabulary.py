"""Vocabulary domain models.

A word as the dictionary has it is a value: a Word has entries, an entry has its grammar and its
senses, and a sense has its subsenses. A word spelled the same can have several entries (Bank:
plural Bänke or Banken), each with its own grammar. A WordLookup is a word looked up in its
sentence, with the meaning it has there.

A SavedWord is a word a learner saved, at the place it occurred. A VocabularyCard is the saved
words of one entry of a word: it is made when the vocabulary is read, and never stored.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import Field, model_validator

from domain.model.base import Entity, ValueObject
from domain.model.cefr import Level
from domain.model.errors import PermissionDeniedError
from domain.model.language import Gender

# ── The word, as the dictionary has it ───────────────────


class Subsense(ValueObject):
    definition: str
    examples: tuple[str, ...] = ()


class Sense(ValueObject):
    definition: str
    examples: tuple[str, ...] = ()
    subsenses: tuple[Subsense, ...] = ()


class Form(ValueObject):
    """A form of the word, e.g. the plural "Bänke". name is one of its language's forms."""

    name: str
    text: str


class Entry(ValueObject):
    """One entry of a word: its grammar and its senses."""

    pos: str | None = None
    genders: tuple[Gender, ...] = ()  # a noun can take more than one: der/die/das Joghurt
    phonetics: str | None = None
    forms: tuple[Form, ...] = ()
    senses: tuple[Sense, ...] = ()


class Origin(ValueObject):
    """Where a word came from.

    api: the dictionary (Wiktionary). Its license (CC BY-SA) asks for the source to be shown.
    llm: written by the LLM because the dictionary had nothing.
    """

    source: Literal["api", "llm"]
    url: str | None = None
    license: str | None = None
    license_url: str | None = None


class Word(ValueObject):
    language: str
    lemma: str
    entries: tuple[Entry, ...] = ()
    origin: Origin

    def numbered_meanings(self) -> str:
        """The word's entries, senses and subsenses, numbered X.Y and X.Y.Z: a MeaningIndex to read off, not count."""
        lines: list[str] = []
        for i, entry in enumerate(self.entries):
            lines.append(f"entries[{i}] ({entry.pos or 'unknown'}):")
            for j, sense in enumerate(entry.senses):
                lines.append(f"  {i}.{j} {sense.definition}")
                for k, sub in enumerate(sense.subsenses):
                    lines.append(f"    {i}.{j}.{k} {sub.definition}")
        return "\n".join(lines)


class MeaningIndex(ValueObject):
    """Where a meaning is in a word: its entry, sense, and subsense if it is one. "1.0.2" in the LLM's answer."""

    entry: int = 0
    sense: int = 0
    subsense: int | None = None


class WordLookup(ValueObject):
    """A word looked up in its sentence: the whole word, the meaning it has in the sentence, and the
    words of the sentence that form it (a separable verb's prefix, a reflexive pronoun)."""

    word: Word
    index: MeaningIndex = MeaningIndex()
    related_words: tuple[str, ...] | None = None
    level: Level | None = None

    @model_validator(mode="after")
    def _index_in_word(self) -> WordLookup:
        # A lookup also comes back from the web to be saved, so the index is checked against the word
        entries = self.word.entries
        if not 0 <= self.index.entry < len(entries):
            raise ValueError("index.entry is not an entry of the word")
        senses = entries[self.index.entry].senses
        if not 0 <= self.index.sense < len(senses):
            raise ValueError("index.sense is not a sense of the entry")
        subsense = self.index.subsense
        if subsense is not None and not 0 <= subsense < len(senses[self.index.sense].subsenses):
            raise ValueError("index.subsense is not a subsense of the sense")
        return self

    @property
    def entry(self) -> Entry:
        return self.word.entries[self.index.entry]

    @property
    def sense(self) -> Sense:
        return self.entry.senses[self.index.sense]

    @property
    def meaning(self) -> Sense | Subsense:
        if self.index.subsense is None:
            return self.sense
        return self.sense.subsenses[self.index.subsense]


# ── The learner's vocabulary ─────────────────────────────

# What a card stands for: one entry of a word, or one sense of that entry
CardUnit = Literal["entry", "sense"]


class SavedWord(Entity):
    """A word a learner saved, at the place it occurred: its entry in the dictionary and the sense it has there.

    One per place: saving at the same place again replaces it. The place is the user, article and span,
    or for a word met outside OPAD, which has neither, the user, the lemma and the sentence.
    """

    user_id: str
    language: str
    article_id: str | None = None  # None when the word was met outside OPAD, e.g. in a book
    span_id: str | None = None  # None outside OPAD, and on words saved before the words of an article had span ids
    form: str  # the word as it is written in the sentence
    sentence: str
    lemma: str
    entry: Entry
    sense: str  # the definition of the entry's sense the word has in the sentence
    subsense: str | None = None  # the definition of that sense's subsense, when it has one of them
    related_words: list[str] | None = None
    level: Level | None = None
    origin: Origin
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def meaning(self) -> str:
        """What the word means in its sentence: the subsense when it has one, else the sense."""
        return self.subsense or self.sense

    def card_key(self, unit: CardUnit = "entry") -> tuple:
        """What tells this word's card from the learner's other cards.

        The dictionary gives an entry no id, so its part of speech and first sense tell it from the
        word's other entries, and a sense is told by its definition. If the dictionary rewords one,
        the words saved after are another card. A word the LLM wrote has only the one meaning it
        wrote, in other words each time, so those are one card when the part of speech is the same.
        """
        key = (self.language, self.lemma, self.entry.pos, self.origin.source)
        if self.origin.source == "llm":
            return key
        key += (first_definition(self.entry),)
        if unit == "sense":
            key += (self.sense,)
        return key

    def check_ownership(self, user_id: str) -> None:
        """Raises PermissionDeniedError when the word is not this user's."""
        if self.user_id != user_id:
            raise PermissionDeniedError("Not authorized to access this vocabulary")


class VocabularyCard(ValueObject):
    """The saved words of one entry of a word (or of one sense of it), newest first. Made when read, never stored."""

    words: tuple[SavedWord, ...]  # never empty

    @property
    def id(self) -> str:
        """The id of the word saved first: any of the card's words tells which card it is."""
        return self.words[-1].id

    @property
    def language(self) -> str:
        return self.words[0].language

    @property
    def lemma(self) -> str:
        return self.words[0].lemma

    @property
    def entry(self) -> Entry:
        """The entry as the dictionary had it when the word was last saved."""
        return self.words[0].entry

    @property
    def origin(self) -> Origin:
        return self.words[0].origin

    @property
    def level(self) -> Level | None:
        """The level as it was when the word was first saved."""
        return self.words[-1].level

    @property
    def count(self) -> int:
        return len(self.words)


def group_cards(words: list[SavedWord], unit: CardUnit = "entry") -> list[VocabularyCard]:
    """The cards of these saved words: the words of the same entry (or sense) are one card."""
    groups: dict[tuple, list[SavedWord]] = {}
    for word in sorted(words, key=lambda word: word.created_at, reverse=True):
        groups.setdefault(word.card_key(unit), []).append(word)
    return [VocabularyCard(words=tuple(group)) for group in groups.values()]


def first_definition(entry: Entry) -> str | None:
    """The definition of the entry's first sense: what tells an entry from the word's other entries."""
    if not entry.senses:
        return None
    return entry.senses[0].definition
