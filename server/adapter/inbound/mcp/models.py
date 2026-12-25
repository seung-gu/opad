"""What the MCP tools take and return, when it is more than plain values."""

from pydantic import BaseModel, Field

from domain.model.vocabulary import Word, WordLookup


class LookUpWordResponse(BaseModel):
    """A word as the dictionary has it, with its meanings numbered."""

    word: Word
    meanings: str = Field(description="Its meanings, numbered entry.sense or entry.sense.subsense")


class SaveWordRequest(BaseModel):
    """A word to save, with the sentence it was in and the meaning it has there."""

    word: str = Field(min_length=1, max_length=100, description="The marked word, as it is written in the sentence")
    sentence: str = Field(
        min_length=1,
        max_length=2000,
        description="The whole sentence with its blanks filled in, without exercise hints. Never make one up",
    )
    lookup: WordLookup = Field(
        description="word: the word look_up_words returned, unchanged, with every entry and sense. index: "
        "the number of the meaning it has in the sentence, as look_up_words numbered it. level: its CEFR level. A word it did not "
        "find you write yourself: one entry with one sense in English, and origin source llm"
    )
