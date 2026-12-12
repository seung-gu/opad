"""Tests for the Free Dictionary API adapter: turning an API response into the domain Word.

Tests cover language lookup, reflexive pronoun stripping, gender, phonetics and form extraction,
and the whole response → Word conversion.
"""

import unittest

from adapter.outbound.free_dictionary.dto import (
    ApiEntry,
    ApiResponse,
    _extract_forms,
    _extract_genders,
    _extract_phonetics,
    to_word,
)
from domain.model.language import ENGLISH, FRENCH, GERMAN, ITALIAN, LANGUAGES, SPANISH, get_language
from domain.model.vocabulary import Form, Origin


def _entry(pos: str = "noun", tags: list[str] | None = None, **fields) -> ApiEntry:
    """An API entry with one sense carrying these tags."""
    senses = fields.pop("senses", [{"definition": "test", "tags": tags or []}])
    return ApiEntry.model_validate({"partOfSpeech": pos, "senses": senses, **fields})


def _forms(entry: ApiEntry, lang=GERMAN) -> dict[str, str]:
    return {form.name: form.text for form in _extract_forms(entry, lang)}


class TestGetLanguage(unittest.TestCase):
    """Test language lookup."""

    def test_supported_german(self):
        """Test German language lookup."""
        self.assertEqual(get_language("German").code, "de")

    def test_supported_english(self):
        """Test English language lookup."""
        self.assertEqual(get_language("English").code, "en")

    def test_supported_french(self):
        """Test French language lookup."""
        self.assertEqual(get_language("French").code, "fr")

    def test_supported_spanish(self):
        """Test Spanish language lookup."""
        self.assertEqual(get_language("Spanish").code, "es")

    def test_supported_italian(self):
        """Test Italian language lookup."""
        self.assertEqual(get_language("Italian").code, "it")

    def test_supported_korean(self):
        """Test Korean language lookup."""
        self.assertEqual(get_language("Korean").code, "ko")

    def test_unsupported_language(self):
        """Test unsupported language returns None."""
        self.assertIsNone(get_language("Japanese"))

    def test_case_sensitive(self):
        """Test that language names are case-sensitive."""
        self.assertIsNone(get_language("german"))
        self.assertIsNone(get_language("GERMAN"))

    def test_empty_string(self):
        """Test empty string returns None."""
        self.assertIsNone(get_language(""))

    def test_all_supported_languages(self):
        """Test all languages in LANGUAGES registry."""
        for name, lang in LANGUAGES.items():
            self.assertEqual(get_language(name).code, lang.code)


class TestStripReflexive(unittest.TestCase):
    """Test Language.strip_reflexive() for API lookup."""

    # German
    def test_strip_sich_german(self):
        """Test stripping 'sich' from German reflexive verbs."""
        self.assertEqual(GERMAN.strip_reflexive("sich gewöhnen"), "gewöhnen")

    def test_strip_sich_case_insensitive(self):
        """Test case-insensitive stripping."""
        self.assertEqual(GERMAN.strip_reflexive("Sich freuen"), "freuen")

    def test_no_reflexive_unchanged(self):
        """Test non-reflexive verbs remain unchanged."""
        self.assertEqual(GERMAN.strip_reflexive("gehen"), "gehen")

    def test_english_no_strip(self):
        """Test English doesn't strip reflexive pronouns."""
        from domain.model.language import ENGLISH

        self.assertEqual(ENGLISH.strip_reflexive("sich test"), "sich test")

    def test_other_pronouns(self):
        """Test other reflexive pronouns are stripped."""
        self.assertEqual(GERMAN.strip_reflexive("mich erinnern"), "erinnern")
        self.assertEqual(GERMAN.strip_reflexive("dich setzen"), "setzen")

    def test_german_uns_euch(self):
        """Test German uns/euch reflexive pronouns."""
        self.assertEqual(GERMAN.strip_reflexive("uns treffen"), "treffen")
        self.assertEqual(GERMAN.strip_reflexive("euch beeilen"), "beeilen")

    def test_german_non_reflexive_noun(self):
        """Test German non-reflexive words stay unchanged."""
        self.assertEqual(GERMAN.strip_reflexive("Haus"), "Haus")

    # French
    def test_french_strip_se(self):
        """Test stripping 'se' from French reflexive verbs."""
        self.assertEqual(FRENCH.strip_reflexive("se lever"), "lever")
        self.assertEqual(FRENCH.strip_reflexive("Se coucher"), "coucher")

    def test_french_strip_s_apostrophe(self):
        """Test stripping s' from French reflexive verbs."""
        self.assertEqual(FRENCH.strip_reflexive("s'asseoir"), "asseoir")
        self.assertEqual(FRENCH.strip_reflexive("S'habiller"), "habiller")

    def test_french_no_reflexive(self):
        """Test French non-reflexive verbs stay unchanged."""
        self.assertEqual(FRENCH.strip_reflexive("manger"), "manger")

    # Spanish
    def test_spanish_strip_arse(self):
        """Test stripping -arse suffix from Spanish reflexive verbs."""
        self.assertEqual(SPANISH.strip_reflexive("levantarse"), "levantar")
        self.assertEqual(SPANISH.strip_reflexive("bañarse"), "bañar")

    def test_spanish_strip_erse(self):
        """Test stripping -erse suffix from Spanish reflexive verbs."""
        self.assertEqual(SPANISH.strip_reflexive("ponerse"), "poner")
        self.assertEqual(SPANISH.strip_reflexive("moverse"), "mover")

    def test_spanish_strip_irse(self):
        """Test stripping -irse suffix from Spanish reflexive verbs."""
        self.assertEqual(SPANISH.strip_reflexive("dormirse"), "dormir")
        self.assertEqual(SPANISH.strip_reflexive("vestirse"), "vestir")

    def test_spanish_no_reflexive(self):
        """Test Spanish non-reflexive words stay unchanged."""
        self.assertEqual(SPANISH.strip_reflexive("comer"), "comer")
        self.assertEqual(SPANISH.strip_reflexive("ese"), "ese")
        self.assertEqual(SPANISH.strip_reflexive("base"), "base")


DER, DIE, DAS = GERMAN.genders
LE, LA = FRENCH.genders
EL, _ = SPANISH.genders


class TestExtractGenders(unittest.TestCase):
    """Genders from the senses' tags, to the language's genders."""

    def test_the_tag_to_the_languages_gender(self):
        self.assertEqual(_extract_genders(_entry(tags=["masculine"]), GERMAN), (DER,))
        self.assertEqual(_extract_genders(_entry(tags=["neuter"]), GERMAN), (DAS,))
        self.assertEqual(_extract_genders(_entry(tags=["feminine"]), FRENCH), (LA,))
        self.assertEqual(_extract_genders(_entry(tags=["masculine"]), SPANISH), (EL,))
        self.assertEqual(_extract_genders(_entry(tags=["feminine"]), ITALIAN), (ITALIAN.gender("la"),))

    def test_a_sense_further_down_has_it(self):
        # Zug: the first sense has no gender tag, the next ones do
        senses = [{"definition": "a", "tags": []}, {"definition": "b", "tags": ["masculine"]}]
        self.assertEqual(_extract_genders(_entry(senses=senses), GERMAN), (DER,))

    def test_several_in_the_languages_order(self):
        # Joghurt: the dictionary sorts the tags; German puts der first
        self.assertEqual(_extract_genders(_entry(tags=["feminine", "masculine", "neuter"]), GERMAN), (DER, DIE, DAS))
        # enfant: a word for a person, of the person's gender
        tags = ["by personal gender", "feminine", "masculine"]
        self.assertEqual(_extract_genders(_entry(tags=tags), FRENCH), (LE, LA))

    def test_a_gender_the_language_does_not_have(self):
        self.assertEqual(_extract_genders(_entry(tags=["masculine"]), ENGLISH), ())
        self.assertEqual(_extract_genders(_entry(tags=["neuter"]), FRENCH), ())

    def test_no_gender(self):
        self.assertEqual(_extract_genders(_entry(pos="verb", tags=["transitive"]), GERMAN), ())
        self.assertEqual(_extract_genders(_entry(pos="noun"), GERMAN), ())


class TestExtractPhonetics(unittest.TestCase):
    """Test IPA pronunciation extraction."""

    def test_first_ipa(self):
        prons = [
            {"type": "phonetic", "text": "hoont"},
            {"type": "ipa", "text": "/hʊnt/"},
            {"type": "ipa", "text": "/x/"},
        ]
        self.assertEqual(_extract_phonetics(_entry(pronunciations=prons)), "/hʊnt/")

    def test_no_ipa(self):
        self.assertIsNone(_extract_phonetics(_entry(pronunciations=[{"type": "written", "text": "hunt"}])))
        self.assertIsNone(_extract_phonetics(_entry()))


class TestExtractForms(unittest.TestCase):
    """Forms by part of speech, kept only when the language shows them, in the language's order.

    - Verbs: present, past, participle, auxiliary
    - Other parts of speech: genitive, plural, feminine
    """

    def test_noun_forms_in_the_languages_order(self):
        entry = _entry(
            forms=[
                {"word": "Hunde", "tags": ["plural"]},
                {"word": "Hundes", "tags": ["genitive"]},
            ]
        )
        self.assertEqual(
            _extract_forms(entry, GERMAN), (Form(name="genitive", text="Hundes"), Form(name="plural", text="Hunde"))
        )

    def test_a_form_the_language_does_not_show_is_left_out(self):
        entry = _entry(forms=[{"word": "Hündin", "tags": ["feminine"]}, {"word": "Hunde", "tags": ["plural"]}])
        self.assertEqual(_forms(entry, GERMAN), {"plural": "Hunde"})

        entry = _entry(forms=[{"word": "chatte", "tags": ["feminine"]}, {"word": "chats", "tags": ["plural"]}])
        self.assertEqual(_forms(entry, FRENCH), {"plural": "chats", "feminine": "chatte"})

    def test_verb_forms(self):
        entry = _entry(
            pos="verb",
            forms=[
                {"word": "fährt", "tags": ["present", "singular", "third-person"]},
                {"word": "fuhr", "tags": ["past"]},
                {"word": "gefahren", "tags": ["participle", "past"]},
                {"word": "haben", "tags": ["auxiliary"]},
                {"word": "sein", "tags": ["auxiliary"]},
            ],
        )
        self.assertEqual(
            _forms(entry), {"present": "fährt", "past": "fuhr", "participle": "gefahren", "auxiliary": "haben / sein"}
        )

    def test_verb_preterite_is_the_past(self):
        entry = _entry(pos="verb", forms=[{"word": "ging", "tags": ["preterite", "singular", "third-person"]}])
        self.assertEqual(_forms(entry), {"past": "ging"})

    def test_skipped_forms(self):
        entry = _entry(
            pos="verb",
            forms=[
                {"word": "habe gefahren", "tags": ["multiword-construction", "perfect"]},
                {"word": "strong", "tags": ["table-tags"]},
                {"word": "de-conj", "tags": ["inflection-template"]},
                {"word": "fahren", "tags": []},
                {"word": "", "tags": ["past"]},
                {"word": "fährt", "tags": ["present", "singular", "third-person"]},
            ],
        )
        self.assertEqual(_forms(entry), {"present": "fährt"})

    def test_no_forms(self):
        self.assertEqual(_extract_forms(_entry(), GERMAN), ())


# Zug: one sense with two subsenses, then a second sense; and an entry without senses
ZUG_RESPONSE = {
    "word": "Zug",
    "entries": [
        {
            "partOfSpeech": "noun",
            "pronunciations": [{"type": "ipa", "text": "/tsuːk/"}],
            "forms": [{"word": "Züge", "tags": ["plural"]}, {"word": "Zuges", "tags": ["genitive"]}],
            "senses": [
                {
                    "definition": "procession",
                    "tags": ["masculine"],
                    "examples": ["Ein Zug zog vorbei.", "b", "c", "d"],
                    "subsenses": [
                        {"definition": "train", "examples": ["Der Zug fährt ab."]},
                        {"definition": "column of soldiers"},
                    ],
                },
                {"definition": "move in a game", "examples": ["Du bist am Zug."]},
            ],
        },
        {"partOfSpeech": "name", "senses": []},
    ],
    "source": {
        "url": "https://en.wiktionary.org/wiki/Zug",
        "license": {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0/"},
    },
}


class TestToWord(unittest.TestCase):
    """The whole API response as the domain Word."""

    def setUp(self):
        self.word = to_word(ApiResponse.model_validate(ZUG_RESPONSE), "Zug", GERMAN)

    def test_word_and_origin(self):
        self.assertEqual(self.word.language, "German")
        self.assertEqual(self.word.lemma, "Zug")
        self.assertEqual(
            self.word.origin,
            Origin(
                source="api",
                url="https://en.wiktionary.org/wiki/Zug",
                license="CC BY-SA 4.0",
                license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            ),
        )

    def test_entries_without_senses_are_left_out(self):
        self.assertEqual(len(self.word.entries), 1)

    def test_entry_grammar(self):
        entry = self.word.entries[0]
        self.assertEqual(entry.pos, "noun")
        self.assertEqual(entry.genders, (DER,))
        self.assertIsNone(entry.phonetics)  # IPA only for English
        self.assertEqual(entry.forms, (Form(name="genitive", text="Zuges"), Form(name="plural", text="Züge")))

    def test_senses_and_subsenses(self):
        senses = self.word.entries[0].senses
        self.assertEqual([s.definition for s in senses], ["procession", "move in a game"])
        self.assertEqual(senses[0].examples, ("Ein Zug zog vorbei.", "b", "c"))  # at most three
        self.assertEqual([sub.definition for sub in senses[0].subsenses], ["train", "column of soldiers"])
        self.assertEqual(senses[0].subsenses[0].examples, ("Der Zug fährt ab.",))
        self.assertEqual(senses[0].subsenses[1].examples, ())

    def test_english_phonetics(self):
        response = ApiResponse.model_validate(
            {
                "entries": [
                    {
                        "partOfSpeech": "noun",
                        "pronunciations": [{"type": "ipa", "text": "/dɒɡ/"}],
                        "senses": [{"definition": "dog"}],
                    }
                ]
            }
        )
        word = to_word(response, "dog", ENGLISH)
        self.assertEqual(word.entries[0].phonetics, "/dɒɡ/")
        self.assertEqual(word.origin, Origin(source="api"))


if __name__ == "__main__":
    unittest.main()
