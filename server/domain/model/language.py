"""Language Value Object.

Encapsulates language-specific metadata used across the domain:
language codes, grammatical genders, word forms, and reflexive pronoun patterns.
"""

from domain.model.base import ValueObject


class Gender(ValueObject):
    """A grammatical gender of a language, with its definite article."""

    name: str  # e.g. "masculine"
    article: str  # e.g. "der"


class Language(ValueObject):
    """Immutable value object representing a supported language."""

    name: str
    code: str
    genders: tuple[Gender, ...] = ()
    # The forms of a word the dictionary shows, in the order shown: verb tenses, plural, and so on
    forms: tuple[str, ...] = ()
    reflexive_prefixes: tuple[str, ...] = ()
    reflexive_suffixes: tuple[str, ...] = ()

    def gender(self, name_or_article: str | None) -> Gender | None:
        """The gender with this name ("masculine") or definite article ("der")."""
        for gender in self.genders:
            if name_or_article in (gender.name, gender.article):
                return gender
        return None

    def strip_reflexive(self, word: str) -> str:
        """Strip reflexive pronouns from a verb lemma for API lookup.

        Handles prefix-style reflexives (e.g., "sich gewöhnen" → "gewöhnen")
        and suffix-style reflexives (e.g., "levantarse" → "levantar").

        Args:
            word: The word to strip reflexive pronoun from.

        Returns:
            The word with reflexive pronoun removed, or unchanged if none found.
        """
        word_lower = word.lower()
        for prefix in self.reflexive_prefixes:
            if word_lower.startswith(prefix):
                return word[len(prefix) :]
        for suffix in self.reflexive_suffixes:
            if word_lower.endswith(suffix):
                # Strip "se" (2 chars) — Spanish reflexive endings (arse/erse/irse)
                return word[:-2]
        return word


# ── Language instances ────────────────────────────────────────

GERMAN = Language(
    name="German",
    code="de",
    genders=(
        Gender(name="masculine", article="der"),
        Gender(name="feminine", article="die"),
        Gender(name="neuter", article="das"),
    ),
    forms=("present", "past", "participle", "auxiliary", "genitive", "plural"),
    reflexive_prefixes=("sich ", "mich ", "dich ", "uns ", "euch "),
    reflexive_suffixes=(),
)

ENGLISH = Language(
    name="English",
    code="en",
    forms=("present", "past", "participle", "plural"),
    reflexive_prefixes=(),
    reflexive_suffixes=(),
)

FRENCH = Language(
    name="French",
    code="fr",
    genders=(Gender(name="masculine", article="le"), Gender(name="feminine", article="la")),
    forms=("present", "past", "participle", "plural", "feminine"),
    reflexive_prefixes=("se ", "s'"),
    reflexive_suffixes=(),
)

SPANISH = Language(
    name="Spanish",
    code="es",
    genders=(Gender(name="masculine", article="el"), Gender(name="feminine", article="la")),
    forms=("present", "past", "participle", "plural", "feminine"),
    reflexive_prefixes=(),
    reflexive_suffixes=("arse", "erse", "irse"),
)

ITALIAN = Language(
    name="Italian",
    code="it",
    genders=(Gender(name="masculine", article="il"), Gender(name="feminine", article="la")),
    forms=("present", "past", "participle", "plural", "feminine"),
    reflexive_prefixes=(),
    reflexive_suffixes=(),
)

KOREAN = Language(
    name="Korean",
    code="ko",
    reflexive_prefixes=(),
    reflexive_suffixes=(),
)


# ── Registry ──────────────────────────────────────────────────

LANGUAGES: dict[str, Language] = {
    lang.name: lang
    for lang in (
        GERMAN,
        ENGLISH,
        FRENCH,
        SPANISH,
        ITALIAN,
        KOREAN,
    )
}


def get_language(name: str) -> Language | None:
    """Look up a Language by its full name (e.g., "German").

    Returns None for unsupported or unknown language names.
    """
    return LANGUAGES.get(name)
