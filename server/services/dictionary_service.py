"""Dictionary lookup service — orchestrates the hybrid lookup pipeline.

Pipeline: Step 1 (lemma extraction) → Dictionary API → Step 2 (sense selection)
Falls back to full LLM when the hybrid pipeline fails.
Token usage is saved per LLM call through the TokenUsageRepository the service is given.
"""

import logging

from json_repair import repair_json

from domain.model.language import get_language
from domain.model.token_usage import LLMCallResult, TokenUsage
from domain.model.vocabulary import Entry, Form, MeaningIndex, Origin, Sense, Word, WordLookup
from port.inbound.dictionary import DictionaryServicePort
from port.outbound.dictionary import DictionaryPort
from port.outbound.llm import LLMPort
from port.outbound.nlp import NLPPort
from port.outbound.repository.token_usage import TokenUsageRepository
from services.lemma_extraction import LemmaResult, extract_lemma
from services.sense_selection import select_meaning

logger = logging.getLogger(__name__)

# Token limits for full LLM fallback
FULL_PROMPT_MAX_TOKENS = 2000

# Default messages
DEFAULT_DEFINITION = "Definition not found"


class DictionaryService(DictionaryServicePort):
    def __init__(
        self,
        dictionary: DictionaryPort,
        llm: LLMPort,
        nlp: NLPPort | None = None,
        token_usage_repo: TokenUsageRepository | None = None,
        reduced_llm_model: str = "openai/gpt-4.1-mini",
        full_llm_model: str = "openai/gpt-4.1-mini",
    ):
        self.dictionary = dictionary
        self.llm = llm
        self.nlp = nlp
        self.token_usage_repo = token_usage_repo
        self.reduced_llm_model = reduced_llm_model
        self.full_llm_model = full_llm_model

    async def lookup(
        self,
        word: str,
        sentence: str,
        language: str,
        user_id: str | None = None,
        article_id: str | None = None,
    ) -> WordLookup:
        """The word the clicked one belongs to, and the meaning it has in the sentence.

        The LLM writes the word when its lemma or the dictionary's entry is not found.
        """
        lemma = await self.find_lemma(word, sentence, language, user_id, article_id)
        found = await self.find(lemma["lemma"], language) if lemma else None
        if not lemma or not found:
            return await self.write_word(word, sentence, language, user_id, article_id)
        index = await self.pick_meaning(found, word, sentence, user_id, article_id)
        return WordLookup(word=found, index=index, related_words=lemma["related_words"], level=lemma["level"])

    async def find_lemma(
        self, word: str, sentence: str, language: str, user_id: str | None = None, article_id: str | None = None
    ) -> LemmaResult | None:
        """The word's lemma, the words of the sentence that form it, and its level. None when it cannot be told."""
        lemma, stats = await extract_lemma(
            word, sentence, language, self.llm, nlp=self.nlp, model=self.reduced_llm_model
        )
        if lemma is None:
            return None
        self._track(stats, user_id, article_id, {"word": word, "language": language, "step": "lemma_extraction"})
        logger.info("Lemma extracted", extra={"word": word, **lemma})
        return lemma

    async def find(self, lemma: str, language: str) -> Word | None:
        """The word as the dictionary has it. None when the dictionary has nothing or fails."""
        found = await self.dictionary.fetch(lemma=lemma, language=language)
        if not found:
            logger.info("Not found in the dictionary", extra={"lemma": lemma, "language": language})
        return found

    async def pick_meaning(
        self, found: Word, word: str, sentence: str, user_id: str | None = None, article_id: str | None = None
    ) -> MeaningIndex:
        """Where the meaning the word has in the sentence is in the found word."""
        index, stats = await select_meaning(sentence, word, found, self.llm, model=self.full_llm_model)
        self._track(stats, user_id, article_id, {"word": word, "language": found.language, "step": "sense_selection"})
        logger.info("Meaning picked", extra={"word": word, "lemma": found.lemma, "index": index.model_dump()})
        return index

    async def write_word(
        self, word: str, sentence: str, language: str, user_id: str | None = None, article_id: str | None = None
    ) -> WordLookup:
        """The word written by the LLM, for one the dictionary does not have: its lemma, meaning and grammar."""
        content, stats = await self.llm.call(
            messages=[{"role": "user", "content": _build_full_prompt(language, sentence, word)}],
            model=self.full_llm_model,
            max_tokens=FULL_PROMPT_MAX_TOKENS,
            temperature=0,
        )
        self._track(stats, user_id, article_id, {"word": word, "step": "full_llm_fallback"})

        result = repair_json(content, return_objects=True)
        if isinstance(result, dict):
            logger.info(
                "Word definition extracted (full LLM fallback)",
                extra={
                    "word": word,
                    "lemma": result.get("lemma", word),
                    "language": language,
                },
            )
            return WordLookup(
                word=_llm_word(result, word, language),
                related_words=result.get("related_words"),
                level=result.get("level"),
            )

        logger.warning(
            "Failed to parse JSON in fallback",
            extra={
                "word": word,
                "content_preview": content[:200] if content else None,
            },
        )
        entry = Entry(senses=(Sense(definition=DEFAULT_DEFINITION),))
        return WordLookup(word=Word(language=language, lemma=word, entries=(entry,), origin=Origin(source="llm")))

    def _track(self, stats: LLMCallResult | None, user_id: str | None, article_id: str | None, metadata: dict) -> None:
        """Save what an LLM call used, when there is a repository to save it in."""
        if self.token_usage_repo and user_id and stats:
            usage = TokenUsage.from_llm_result(
                stats, user_id, operation="dictionary_search", article_id=article_id, metadata=metadata
            )
            self.token_usage_repo.save(usage)


def _llm_word(result: dict, word: str, language: str) -> Word:
    """The word the LLM wrote: one entry with the one meaning it has in the sentence."""
    lang = get_language(language)
    genders = ()
    forms = []
    if lang:
        gender = lang.gender(result.get("gender"))
        if gender:
            genders = (gender,)
        conjugations = result.get("conjugations")
        if isinstance(conjugations, dict):
            for name in lang.forms:
                if conjugations.get(name):
                    forms.append(Form(name=name, text=conjugations[name]))

    entry = Entry(
        pos=result.get("pos"),
        genders=genders,
        forms=tuple(forms),
        senses=(Sense(definition=result.get("definition") or DEFAULT_DEFINITION),),
    )
    return Word(language=language, lemma=result.get("lemma", word), entries=(entry,), origin=Origin(source="llm"))


def _build_full_prompt(language: str, sentence: str, word: str) -> str:
    """Build prompt for full LLM fallback — extracts lemma, definition, grammar."""
    prompt = f"""You are analyzing a {language} sentence to find the complete dictionary form of a clicked word.

Sentence: "{sentence}"
Clicked word: "{word}"

CRITICAL INSTRUCTIONS:
1. The clicked word may be part of a SEPARABLE VERB or COMPOUND WORD where parts are split across the sentence.
2. You MUST scan the ENTIRE sentence from start to end to find ALL parts that belong together with the clicked word.
3. Common patterns include separable verbs (verb stem + prefix/particle), compound words (base + prefix/suffix), and inflected forms (return the infinitive/base form).
4. The lemma MUST be the COMPLETE combined form as it appears in dictionaries, not just the clicked word or its stem.
5. If you find separated parts, combine them in the correct order (prefix + stem, or stem + particle).

Analyze the sentence structure carefully. Look for particles, prefixes, or other words that grammatically belong with "{word}".

IMPORTANT: If the word is part of a separable verb or compound word, identify ONLY the grammatical components that form the same lexical unit (lemma). Do NOT include prepositions, objects, or other words that are grammatically separate, even if they are semantically related.

Return ONLY valid JSON:
{{
  "lemma": "complete dictionary form (nouns: WITHOUT article, e.g. 'Rennfahren' not 'das Rennfahren')",
  "definition": "meaning in this sentence context",
  "related_words": ["only grammatical parts of the lemma from the sentence, NOT articles (der/die/das/dem/den/ein/eine)"],
  "pos": "part of speech (noun/verb/adjective/adverb/preposition/conjunction/etc)",
  "gender": "grammatical gender if applicable (der/die/das for German, le/la for French, el/la for Spanish nouns). Use null if not applicable.",
  "conjugations": {{
    "present": "3rd person singular present (for verbs only, null for non-verbs)",
    "past": "3rd person singular past/preterite (for verbs only, null for non-verbs)",
    "participle": "past participle (for verbs only, null for non-verbs)",
    "auxiliary": "haben or sein (for German verbs only, null otherwise)",
    "genitive": "genitive form (for nouns only, null for non-nouns)",
    "plural": "plural form (for nouns only, null for non-nouns)"
  }},
  "level": "CEFR level of this word (A1/A2/B1/B2/C1/C2)"
}}

IMPORTANT: related_words must contain ONLY the grammatical parts of the lemma (e.g., separable verb prefix + stem, reflexive pronoun for reflexive verbs). The order in related_words must match the exact order these words appear in the provided sentence: {sentence}."""
    if language == "German":
        prompt += """

IMPORTANT for German language:
1. Separable verbs (trennbare Verben): If the clicked word is part of a separable verb with separable prefixes (ab-, aus-, ein-, mit-, vor-, etc.), identify ALL components including the prefix and any associated prepositions. The lemma must include the complete separable prefix.
2. Reflexive verbs (reflexive Verben): If the clicked word is part of a reflexive verb construction requiring "sich", include "sich" in the related_words array. The lemma should be the complete reflexive form.
3. Prepositional verbs (Präpositionalverben): If the verb requires a specific preposition (e.g., "von", "mit", "auf"), include that preposition in the related_words array.

For all these cases, scan the ENTIRE sentence to find ALL words that belong to the same lexical unit and include them in related_words.
        """
    return prompt
