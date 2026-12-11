"""Free Dictionary API response DTOs (only the fields we read) and their conversion to the domain Word.

Gender, phonetics and word forms are read from each entry here.
"""

from pydantic import BaseModel, Field

from domain.model.language import FRENCH, GERMAN, ITALIAN, SPANISH, Gender, Language
from domain.model.vocabulary import Entry, Form, Origin, Sense, Subsense, Word

# ── API response ─────────────────────────────────────────────


class ApiLicense(BaseModel):
    name: str | None = None
    url: str | None = None


class ApiSource(BaseModel):
    url: str | None = None
    license: ApiLicense | None = None


class ApiPronunciation(BaseModel):
    type: str = ""
    text: str = ""


class ApiForm(BaseModel):
    word: str = ""
    tags: list[str] = []


class ApiSubsense(BaseModel):
    definition: str = ""
    tags: list[str] = []
    examples: list[str] = []


class ApiSense(BaseModel):
    definition: str = ""
    tags: list[str] = []
    examples: list[str] = []
    subsenses: list[ApiSubsense] = []


class ApiEntry(BaseModel):
    pos: str = Field("", alias="partOfSpeech")
    pronunciations: list[ApiPronunciation] = []
    forms: list[ApiForm] = []
    senses: list[ApiSense] = []


class ApiResponse(BaseModel):
    entries: list[ApiEntry] = []
    source: ApiSource | None = None


# ── API response → domain Word ───────────────────────────────

_PHONETICS_SUPPORTED: set[str] = {"en"}
_MAX_EXAMPLES = 3


def to_word(response: ApiResponse, lemma: str, lang: Language) -> Word:
    """The domain Word of an API response. Entries without a sense are left out: there is nothing to pick."""
    entries = []
    for entry in response.entries:
        if entry.senses:
            entries.append(_to_entry(entry, lang))

    origin = Origin(source="api")
    if response.source:
        terms = response.source.license or ApiLicense()
        origin = Origin(source="api", url=response.source.url, license=terms.name, license_url=terms.url)

    return Word(language=lang.name, lemma=lemma, entries=tuple(entries), origin=origin)


def _to_entry(entry: ApiEntry, lang: Language) -> Entry:
    phonetics = _extract_phonetics(entry) if lang.code in _PHONETICS_SUPPORTED else None
    senses = []
    for sense in entry.senses:
        subsenses = []
        for sub in sense.subsenses:
            subsenses.append(Subsense(definition=sub.definition, examples=tuple(sub.examples[:_MAX_EXAMPLES])))
        senses.append(
            Sense(
                definition=sense.definition,
                examples=tuple(sense.examples[:_MAX_EXAMPLES]),
                subsenses=tuple(subsenses),
            )
        )
    return Entry(
        pos=entry.pos or None,
        genders=_extract_genders(entry, lang),
        phonetics=phonetics,
        forms=_extract_forms(entry, lang),
        senses=tuple(senses),
    )


# ── Gender extraction ────────────────────────────────────────


# The dictionary has no gender field: it tags senses with the gender, in English for every language.
# "by personal gender" (a word for a person, of the person's gender) comes with masculine and feminine.
_GENDER_TAGS: dict[str, dict[str, Gender]] = {
    GERMAN.code: {"masculine": GERMAN.gender("der"), "feminine": GERMAN.gender("die"), "neuter": GERMAN.gender("das")},
    FRENCH.code: {"masculine": FRENCH.gender("le"), "feminine": FRENCH.gender("la")},
    SPANISH.code: {"masculine": SPANISH.gender("el"), "feminine": SPANISH.gender("la")},
    ITALIAN.code: {"masculine": ITALIAN.gender("il"), "feminine": ITALIAN.gender("la")},
}


def _extract_genders(entry: ApiEntry, lang: Language) -> tuple[Gender, ...]:
    """The genders tagged on the entry's senses, in the language's order (the dictionary sorts tags).

    Not every sense has the tag (Zug's first one does not); a noun can take more than one (der/die/das Joghurt).
    """
    tags = _GENDER_TAGS.get(lang.code, {})
    found = set()
    for sense in entry.senses:
        for tag in sense.tags:
            if tag in tags:
                found.add(tags[tag])

    genders = []
    for gender in lang.genders:
        if gender in found:
            genders.append(gender)
    return tuple(genders)


# ── Phonetics extraction ─────────────────────────────────────


def _extract_phonetics(entry: ApiEntry) -> str | None:
    """Extract IPA pronunciation from entry."""
    for pron in entry.pronunciations:
        if pron.type == "ipa":
            return pron.text
    return None


# ── Form extraction ──────────────────────────────────────────

# Tags to skip during form extraction
_SKIP_TAGS = {"table-tags", "inflection-template", "class", "multiword-construction"}

# Required tags for verb form extraction
_PRESENT_TAGS = {"present", "singular", "third-person"}
_PRETERITE_TAGS = {"preterite", "singular", "third-person"}
_PARTICIPLE_TAGS = {"participle", "past"}


def _extract_verb_form(
    word: str,
    tags: set[str],
    result: dict[str, str],
    auxiliaries: list[str],
) -> None:
    """Extract verb conjugation form and update result in place."""
    if "auxiliary" in tags and word in ("haben", "sein"):
        if word not in auxiliaries:
            auxiliaries.append(word)
        return

    if _PRESENT_TAGS <= tags and "present" not in result:
        result["present"] = word
        return

    if "past" not in result:
        is_simple_past = tags == {"past"}
        is_preterite = _PRETERITE_TAGS <= tags and "subjunctive" not in tags
        if is_simple_past or is_preterite:
            result["past"] = word
            return

    if _PARTICIPLE_TAGS <= tags and "participle" not in result:
        result["participle"] = word


def _extract_noun_form(word: str, tags: set[str], result: dict[str, str]) -> None:
    """Extract noun declension form and update result in place."""
    for form_name in ("genitive", "plural", "feminine"):
        if form_name in tags and form_name not in result:
            result[form_name] = word
            return


def _extract_forms(entry: ApiEntry, lang: Language) -> tuple[Form, ...]:
    """The entry's forms that its language shows, in the language's order."""
    is_verb = "verb" in entry.pos.lower()

    found: dict[str, str] = {}
    auxiliaries: list[str] = []

    for form in entry.forms:
        tags = set(form.tags)
        if not form.word or not tags or tags & _SKIP_TAGS:
            continue

        if is_verb:
            _extract_verb_form(form.word, tags, found, auxiliaries)
        else:
            _extract_noun_form(form.word, tags, found)

    if auxiliaries:
        found["auxiliary"] = " / ".join(auxiliaries)

    forms = []
    for name in lang.forms:
        if name in found:
            forms.append(Form(name=name, text=found[name]))
    return tuple(forms)
