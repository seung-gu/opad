"""Vocabulary domain models.

A word as the dictionary has it is a value: a Word has entries, an entry has its grammar and its
senses, and a sense has its subsenses. A word spelled the same can have several entries (Bank:
plural Bänke or Banken), each with its own grammar. A WordLookup is a word looked up in its
sentence, with the meaning it has there.

A VocabularyCard is one entry of a word in a learner's vocabulary, with each place the word
occurred (Occurrence). Picking a sense or one of its subsenses in the same entry is the same card.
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
    pending: to be looked up in the dictionary again later.
    """

    source: Literal["api", "llm"]
    pending: bool = False
    url: str | None = None
    license: str | None = None
    license_url: str | None = None


class Word(ValueObject):
    language: str
    lemma: str
    entries: tuple[Entry, ...] = ()
    origin: Origin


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
    def meaning(self) -> Sense | Subsense:
        sense = self.entry.senses[self.index.sense]
        if self.index.subsense is None:
            return sense
        return sense.subsenses[self.index.subsense]


# ── The learner's vocabulary ─────────────────────────────


class Occurrence(Entity):
    """A place the word occurred: the sentence of an article it was saved from."""

    article_id: str
    form: str  # the word as it is written in the sentence
    sentence: str
    meaning: str  # what it means in this sentence: one of the entry's senses or subsenses
    related_words: list[str] | None = None
    span_id: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VocabularyCard(Entity):
    """One entry of a word in a learner's vocabulary, with the places it occurred, newest first."""

    user_id: str
    language: str
    lemma: str
    entry: Entry
    level: Level | None = None  # as it was when the word was first saved
    origin: Origin
    occurrences: list[Occurrence] = []

    def matches(self, entry: Entry, origin: Origin) -> bool:
        """Whether the entry is this card's: the same part of speech and the same first sense.

        The dictionary gives an entry no id, so its first sense tells it from the other entries.
        If the dictionary rewords that sense, the next save makes a new card for the same entry.
        An entry the LLM wrote has only the one meaning it wrote, in other words each time, so
        two of those are the same card when the part of speech is.
        """
        if self.entry.pos != entry.pos:
            return False
        if self.origin.source == "llm" and origin.source == "llm":
            return True
        return first_definition(self.entry) == first_definition(entry)

    def find_occurrence(self, article_id: str, meaning: str) -> Occurrence | None:
        """The occurrence a save of this meaning from this article stands for.

        The same meaning from the same article. On a card the LLM wrote, any occurrence from the same
        article: the LLM writes the meaning in other words each time.
        """
        for existing in self.occurrences:
            if existing.article_id != article_id:
                continue
            if self.origin.source == "llm" or existing.meaning == meaning:
                return existing
        return None

    def add(self, occurrence: Occurrence) -> None:
        """Add a place the word occurred. One saved before for it (`find_occurrence`) is replaced, keeping its id."""
        existing = self.find_occurrence(occurrence.article_id, occurrence.meaning)
        if existing:
            self.occurrences.remove(existing)
            occurrence = occurrence.model_copy(update={"id": existing.id})
        self.occurrences.insert(0, occurrence)

    def remove(self, occurrence_id: str) -> None:
        self.occurrences = [o for o in self.occurrences if o.id != occurrence_id]

    def check_ownership(self, user_id: str) -> None:
        """Raises PermissionDeniedError when the card is not this user's."""
        if self.user_id != user_id:
            raise PermissionDeniedError("Not authorized to access this vocabulary")

    @property
    def count(self) -> int:
        return len(self.occurrences)


def first_definition(entry: Entry) -> str | None:
    """The definition of the entry's first sense: what tells an entry from the word's other entries."""
    if not entry.senses:
        return None
    return entry.senses[0].definition
