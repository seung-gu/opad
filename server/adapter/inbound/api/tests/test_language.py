"""Tests for Language Value Object.

Tests cover Language immutability, genders and word forms, language instance
codes, and LANGUAGES registry structure and contents.
"""

import unittest

from pydantic import ValidationError

from domain.model.language import (
    ENGLISH,
    FRENCH,
    GERMAN,
    ITALIAN,
    KOREAN,
    LANGUAGES,
    SPANISH,
    Gender,
)


class TestLanguageImmutability(unittest.TestCase):
    """Test Language Value Object immutability."""

    def test_language_is_frozen(self):
        """Test that Language instances are frozen (immutable)."""
        with self.assertRaises(ValidationError):
            GERMAN.name = "Deutsch"

    def test_language_code_immutable(self):
        """Test that language code cannot be modified."""
        with self.assertRaises(ValidationError):
            ENGLISH.code = "en-US"

    def test_language_reflexive_prefixes_immutable(self):
        """Test that reflexive_prefixes tuple cannot be modified."""
        with self.assertRaises(ValidationError):
            FRENCH.reflexive_prefixes = ("se ", "s'", "m'")

    def test_genders_cannot_be_replaced(self):
        """Test that genders cannot be reassigned."""
        with self.assertRaises(ValidationError):
            GERMAN.genders = ()


class TestGender(unittest.TestCase):
    """Test Language.gender: finding a gender by its name or its article."""

    def test_by_name_or_article(self):
        """Test that a gender is found by its name and by its definite article."""
        masculine = Gender(name="masculine", article="der")
        self.assertEqual(GERMAN.gender("masculine"), masculine)
        self.assertEqual(GERMAN.gender("der"), masculine)
        self.assertEqual(FRENCH.gender("la"), Gender(name="feminine", article="la"))

    def test_a_gender_the_language_does_not_have(self):
        """Test that None, an unknown text, or a gender the language lacks gives None."""
        self.assertIsNone(GERMAN.gender(None))
        self.assertIsNone(GERMAN.gender("männlich"))
        self.assertIsNone(FRENCH.gender("neuter"))
        self.assertIsNone(ENGLISH.gender("masculine"))


class TestLanguageInstances(unittest.TestCase):
    """Test Language instance codes and properties."""

    def test_german_code(self):
        """Test German language code is 'de'."""
        self.assertEqual(GERMAN.code, "de")

    def test_english_code(self):
        """Test English language code is 'en'."""
        self.assertEqual(ENGLISH.code, "en")

    def test_french_code(self):
        """Test French language code is 'fr'."""
        self.assertEqual(FRENCH.code, "fr")

    def test_spanish_code(self):
        """Test Spanish language code is 'es'."""
        self.assertEqual(SPANISH.code, "es")

    def test_italian_code(self):
        """Test Italian language code is 'it'."""
        self.assertEqual(ITALIAN.code, "it")

    def test_korean_code(self):
        """Test Korean language code is 'ko'."""
        self.assertEqual(KOREAN.code, "ko")

    def test_german_genders_and_forms(self):
        """Test German has three genders and both verb and noun forms."""
        self.assertEqual([g.article for g in GERMAN.genders], ["der", "die", "das"])
        self.assertEqual(GERMAN.forms, ("present", "past", "participle", "auxiliary", "genitive", "plural"))

    def test_german_has_reflexive_prefixes(self):
        """Test German has reflexive prefix patterns."""
        self.assertGreater(len(GERMAN.reflexive_prefixes), 0)
        self.assertIn("sich ", GERMAN.reflexive_prefixes)

    def test_french_genders_and_forms(self):
        """Test French has two genders and a feminine form, but no genitive."""
        self.assertEqual([g.article for g in FRENCH.genders], ["le", "la"])
        self.assertIn("feminine", FRENCH.forms)
        self.assertNotIn("genitive", FRENCH.forms)

    def test_french_has_reflexive_prefixes(self):
        """Test French has reflexive prefix patterns."""
        self.assertGreater(len(FRENCH.reflexive_prefixes), 0)
        self.assertIn("se ", FRENCH.reflexive_prefixes)

    def test_spanish_genders(self):
        """Test Spanish has two genders."""
        self.assertEqual([g.article for g in SPANISH.genders], ["el", "la"])

    def test_italian_genders(self):
        """Test Italian has two genders."""
        self.assertEqual([g.article for g in ITALIAN.genders], ["il", "la"])

    def test_spanish_has_reflexive_suffixes(self):
        """Test Spanish has reflexive suffix patterns."""
        self.assertGreater(len(SPANISH.reflexive_suffixes), 0)
        self.assertIn("arse", SPANISH.reflexive_suffixes)

    def test_english_no_genders(self):
        """Test English has no genders."""
        self.assertEqual(ENGLISH.genders, ())

    def test_english_no_reflexive_patterns(self):
        """Test English has no reflexive prefix or suffix patterns."""
        self.assertEqual(len(ENGLISH.reflexive_prefixes), 0)
        self.assertEqual(len(ENGLISH.reflexive_suffixes), 0)

    def test_korean_no_genders(self):
        """Test Korean has no genders configured."""
        self.assertEqual(KOREAN.genders, ())
        self.assertEqual(KOREAN.forms, ())


class TestLanguagesRegistry(unittest.TestCase):
    """Test LANGUAGES registry structure and contents."""

    def test_languages_registry_has_six_entries(self):
        """Test LANGUAGES registry contains exactly 6 languages."""
        self.assertEqual(len(LANGUAGES), 6)

    def test_languages_registry_keys_are_names(self):
        """Test LANGUAGES registry keys are language names."""
        self.assertIn("German", LANGUAGES)
        self.assertIn("English", LANGUAGES)
        self.assertIn("French", LANGUAGES)
        self.assertIn("Spanish", LANGUAGES)
        self.assertIn("Italian", LANGUAGES)
        self.assertIn("Korean", LANGUAGES)

    def test_languages_registry_contains_german(self):
        """Test LANGUAGES registry contains German instance."""
        self.assertIs(LANGUAGES["German"], GERMAN)

    def test_languages_registry_contains_english(self):
        """Test LANGUAGES registry contains English instance."""
        self.assertIs(LANGUAGES["English"], ENGLISH)

    def test_languages_registry_contains_french(self):
        """Test LANGUAGES registry contains French instance."""
        self.assertIs(LANGUAGES["French"], FRENCH)

    def test_languages_registry_contains_spanish(self):
        """Test LANGUAGES registry contains Spanish instance."""
        self.assertIs(LANGUAGES["Spanish"], SPANISH)

    def test_languages_registry_contains_italian(self):
        """Test LANGUAGES registry contains Italian instance."""
        self.assertIs(LANGUAGES["Italian"], ITALIAN)

    def test_languages_registry_contains_korean(self):
        """Test LANGUAGES registry contains Korean instance."""
        self.assertIs(LANGUAGES["Korean"], KOREAN)

    def test_languages_registry_values_have_matching_names(self):
        """Test all Language instances in registry have matching names."""
        for name, lang in LANGUAGES.items():
            self.assertEqual(lang.name, name)

    def test_languages_registry_all_have_codes(self):
        """Test all languages in registry have non-empty codes."""
        for name, lang in LANGUAGES.items():
            self.assertIsNotNone(lang.code)
            self.assertTrue(len(lang.code) > 0)


if __name__ == "__main__":
    unittest.main()
