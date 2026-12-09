"""Writing rules: one list that tells a writer what to do and checks what was written.

A Rule holds the sentence a writer is given (our agents and Claude over MCP read the same guide)
and, where code can verify it, the check. Guide.text() makes the guide for one stage; Guide.check()
runs that stage's checks on what an agent wrote. A rule and its check sit together so they change
together. While an agent works, article.content is still the text before it, so checks compare
against that.
"""

import re
from collections.abc import Callable
from functools import cache
from string import Formatter
from typing import Literal

from pydantic import BaseModel, ConfigDict

from domain.model.article import Article
from domain.model.cefr import Level
from domain.model.language import ENGLISH, get_language

Stage = Literal["find", "rewrite", "review"]
Severity = Literal["issue", "warning"]


class CheckResult(BaseModel):
    """What a check found. issues send the text back to its writer; warnings are only reported."""

    model_config = ConfigDict(frozen=True)

    issues: list[str] = []
    warnings: list[str] = []

    @property
    def ok(self) -> bool:
        return not self.issues


class Rule(BaseModel):
    """One rule.

    guide is a template over {language}, {level}, {level_note} and {length}; a rule whose template
    needs a value the request does not have is left out of the guide. check gets the written text,
    the article as it was before (its content is the previous text) and value, and returns what is
    wrong, or None.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    stages: frozenset[Stage]
    guide: str | None = None
    check: Callable[[str, Article, float | None], str | None] | None = None
    severity: Severity = "issue"
    value: float | None = None


class Guide(BaseModel):
    model_config = ConfigDict(frozen=True)

    rules: tuple[Rule, ...]

    def text(self, stage: Stage, language: str, level: Level | None = None, length: str | None = None) -> str:
        """The guide for one stage, as a list of instructions."""
        values = {"language": language, "level": level, "level_note": _LEVEL_NOTES.get(level), "length": length}
        lines = []
        for rule in self.rules:
            if stage not in rule.stages or not rule.guide:
                continue
            needed = {field for _, field, _, _ in Formatter().parse(rule.guide) if field}
            if all(values.get(field) for field in needed):
                lines.append("- " + rule.guide.format(**values))
        return "\n".join(lines)

    def check(self, stage: Stage, text: str, article: Article) -> CheckResult:
        """Run this stage's checks on text that is about to replace article.content."""
        issues, warnings = [], []
        for rule in self.rules:
            if stage in rule.stages and rule.check:
                found = rule.check(text, article, rule.value)
                if found:
                    (issues if rule.severity == "issue" else warnings).append(found)
        return CheckResult(issues=issues, warnings=warnings)


# ── checks ──────────────────────────────────────────────────

_LEVEL_NOTES: dict[Level, str] = {
    "A1": "very common words and short, simple sentences in the present tense",
    "A2": "everyday words and simple sentences joined by basic connectors",
    "B1": "general vocabulary and clear sentences, with some subordinate clauses",
    "B2": "a wide vocabulary, including abstract and professional words, and more complex sentences",
    "C1": "academic and idiomatic vocabulary with complex, varied sentence structures",
    "C2": "literary and nuanced vocabulary with no simplification of structure",
}

# The marks must hug the text, as markdown requires: "Fill in: ___ and ___" is not bold.
# Bold may run over a line break, but not over a blank line.
_BOLD = re.compile(
    r"\*\*(?=\S)(?:[^*\n]|\n(?!\n))+?(?<=\S)\*\*"
    r"|(?<![_\w])__(?=[^\s_])(?:[^_\n]|\n(?!\n))+?(?<=[^\s_])__(?![_\w])"
)
# A bullet ("* item") has a space after the star, so it does not match.
_ITALIC = re.compile(
    r"(?<![*\w])\*(?=[^*\s])[^*\n]*?(?<=[^*\s])\*(?!\*)"
    r"|(?<![_\w])_(?=[^_\s])[^_\n]*?(?<=[^_\s])_(?![_\w])"
)


def _formatting(text: str, article: Article, value: float | None) -> str | None:
    found = []
    if _BOLD.search(text):
        found.append("bold (**word**)")
    if _ITALIC.search(_BOLD.sub("", text)):
        found.append("italics (*word*)")
    if "`" in text:
        found.append("backticks (`word`)")
    return f"The text uses {', '.join(found)}. Write the body as plain text." if found else None


@cache
def _word_list_section(language: str) -> re.Pattern[str]:
    """A line that is nothing but the title of a word list, as a heading or a label ("## Wortschatz", "Key vocabulary:").

    Titles in the article's language and in English (the guide is in English, so a writer may title
    the list in English). A title that only contains such a word ("# The Vocabulary of Climate
    Change") is fine. Known limit: a word list without such a title ("- Hund: dog") is not caught.
    """
    own = get_language(language)
    languages = [ENGLISH] if own in (None, ENGLISH) else [ENGLISH, own]
    names = "|".join(re.escape(name) for lang in languages for name in lang.word_list_names)
    modifiers = "|".join(re.escape(word) for lang in languages for word in lang.word_list_modifiers)
    before = rf"(?:(?:{modifiers})[ \t]+)?" if modifiers else ""
    return re.compile(rf"^[ \t]*(?:#{{1,6}}[ \t]*)?{before}(?:{names})[ \t]*:?[ \t]*$", re.IGNORECASE | re.MULTILINE)


def _vocabulary_list(text: str, article: Article, value: float | None) -> str | None:
    if _word_list_section(article.inputs.language).search(text):
        return "The text has a vocabulary list or glossary section. Remove it."
    return None


def _words(text: str) -> int:
    """Words in the text. Markdown marks (#, *, -) are not words."""
    return sum(1 for token in text.split() if any(char.isalnum() for char in token))


def _empty(text: str, article: Article, value: float | None) -> str | None:
    return "The article is empty. Hand in the whole article." if _words(text) == 0 else None


def _target(article: Article) -> int | None:
    """The requested length, but no more than the text before: a short article is not padded."""
    requested = article.inputs.length
    if not (requested and requested.isdecimal()):
        return None
    before = _words(article.content or "")
    return min(int(requested), before) if before else int(requested)


def _too_long(text: str, article: Article, value: float | None) -> str | None:
    target = _target(article)
    words = _words(text)
    if target and words > target * (1 + (value or 0)):
        return f"The text has {words} words, more than the target of about {target}. Shorten it."
    return None


def _too_short(text: str, article: Article, value: float | None) -> str | None:
    target = _target(article)
    words = _words(text)
    if target and words < target * (1 - (value or 0)):
        return f"The text has {words} words; the target is about {target}."
    return None


GUIDE = Guide(
    rules=(
        Rule(name="not_empty", stages={"rewrite", "review"}, check=_empty),
        Rule(name="language", stages={"rewrite", "review"}, guide="Write the article in {language}."),
        Rule(
            name="level",
            stages={"rewrite"},
            guide="Match CEFR level {level}: use {level_note}. "
            "Simplify sentence structures while keeping the original meaning and key information.",
        ),
        Rule(name="fix", stages={"review"}, guide="Fix grammar errors and sentences that do not flow well."),
        Rule(
            name="level_words",
            stages={"review"},
            guide="Replace vocabulary too difficult for CEFR level {level} with simpler words.",
        ),
        Rule(
            name="clear_errors_only",
            stages={"review"},
            guide="Fix clear errors only. Do not rephrase the writer's stylistic choices, and keep the markdown structure.",
        ),
        Rule(
            name="length",
            stages={"rewrite", "review"},
            guide="Aim for about {length} words. If the article you were given is shorter, keep it short. "
            "Do not pad it to reach the target length.",
        ),
        # Length is held to the target when the article is rewritten. Review only fixes errors, and a
        # rewrite at the edge of the limit would leave it no room for a word more.
        Rule(name="length_long", stages={"rewrite"}, check=_too_long, value=0.25),
        Rule(name="length_short", stages={"rewrite", "review"}, check=_too_short, severity="warning", value=0.25),
        Rule(
            name="facts",
            stages={"rewrite"},
            guide="Never invent information that is not in the original article. Keep the main facts, context and details.",
        ),
        Rule(
            name="known_words",
            stages={"rewrite"},
            guide="Call find_known_words and prefer those words where they fit naturally. Do not force words that do not fit.",
        ),
        Rule(
            name="engaging",
            stages={"rewrite"},
            guide="Make the text engaging and educational, suitable as reading material for language learners.",
        ),
        Rule(
            name="quotes",
            stages={"rewrite", "review"},
            guide="Keep direct quotes from people exactly as they are written.",
        ),
        Rule(
            name="formatting",
            stages={"rewrite", "review"},
            guide="Structure the text with markdown headings. Write the body as plain text: "
            "no bold, italics, backticks or any other formatting to mark words.",
            check=_formatting,
        ),
        Rule(
            name="vocabulary_list",
            stages={"rewrite", "review"},
            guide="Do not add a vocabulary list, a key-words section or a glossary.",
            check=_vocabulary_list,
        ),
        Rule(
            name="source_section",
            stages={"rewrite", "review"},
            guide="Do not write a source section or link the original article. It is added afterwards.",
        ),
        # find: no code checks. Whether the picked article was read is checked where it is picked
        # (FinderAgent), and articles under 200 words are refused when they are fetched (NewsSearchService).
        Rule(name="query_language", stages={"find"}, guide="Write search queries in {language}."),
        Rule(
            name="read_candidates",
            stages={"find"},
            guide="Read two or three promising results with fetch_article before you pick. "
            "A title alone does not show the level or the length.",
        ),
        Rule(name="topic_first", stages={"find"}, guide="Pick the article that fits the topic best."),
        Rule(name="pick_level", stages={"find"}, guide="Among those, prefer one close to CEFR level {level}."),
        Rule(name="pick_length", stages={"find"}, guide="Then prefer one close to about {length} words."),
        Rule(
            name="no_exact_match",
            stages={"find"},
            guide="Level and length do not have to match: the article is rewritten afterwards.",
        ),
        Rule(
            name="one_subject",
            stages={"find"},
            guide="Prefer an article about one subject. Avoid roundups of unrelated news.",
        ),
        Rule(name="unopened", stages={"find"}, guide="If an article cannot be opened, open another one."),
    )
)
