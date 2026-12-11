"""Free Dictionary API adapter.

Implements DictionaryPort: fetches a word from the Free Dictionary API (Wiktionary data). The
response is read and turned into the domain Word in dto.py.

API Documentation: https://freedictionaryapi.com
"""

import logging
from urllib.parse import quote

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from adapter.outbound.free_dictionary.dto import ApiResponse, to_word
from domain.model.language import get_language
from domain.model.vocabulary import Word

logger = logging.getLogger(__name__)

FREE_DICTIONARY_API_BASE_URL = "https://freedictionaryapi.com/api/v1/entries"
API_TIMEOUT_SECONDS = 5.0


class FreeDictionaryAdapter:
    """Adapter that fetches words from the Free Dictionary API."""

    async def fetch(self, lemma: str, language: str) -> Word | None:
        """Fetch a word with all its entries.

        Args:
            lemma: The word to look up.
            language: Full language name (e.g., "German", "English").

        Returns:
            The word, or None when it is not found, has no entries, the language is not
            supported, or the request fails.
        """
        lang = get_language(language)

        if not lang:
            logger.debug(
                "Language not supported by Free Dictionary API",
                extra={"language": language},
            )
            return None

        # Strip reflexive pronouns for API lookup (e.g., "sich gewöhnen" -> "gewöhnen")
        lookup_word = lang.strip_reflexive(lemma)
        url = f"{FREE_DICTIONARY_API_BASE_URL}/{lang.code}/{quote(lookup_word, safe='')}"

        try:
            async with httpx.AsyncClient(timeout=API_TIMEOUT_SECONDS) as client:
                response = await _fetch_with_retry(client, url)

                if response.status_code == 404:
                    logger.debug(
                        "Word not found in Free Dictionary API",
                        extra={"word": lemma, "language": language},
                    )
                    return None

                response.raise_for_status()
                word = to_word(ApiResponse.model_validate(response.json()), lemma, lang)

                if not word.entries:
                    logger.debug(
                        "Free Dictionary API returned no entries",
                        extra={"word": lemma, "language": language},
                    )
                    return None

                logger.debug(
                    "Free Dictionary API lookup successful",
                    extra={"word": lemma, "language": language, "entry_count": len(word.entries)},
                )
                return word

        except httpx.HTTPStatusError as e:
            logger.warning(
                "Free Dictionary API HTTP error",
                extra={"word": lemma, "language": language, "status_code": e.response.status_code},
            )
            return None
        except httpx.RequestError as e:
            logger.warning(
                "Free Dictionary API request error",
                extra={"word": lemma, "language": language, "error_type": type(e).__name__},
            )
            return None
        except Exception as e:
            logger.error(
                "Unexpected error calling Free Dictionary API",
                extra={"word": lemma, "language": language, "error": str(e)},
                exc_info=True,
            )
            return None


# ── HTTP helpers ─────────────────────────────────────────────


@retry(
    retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    reraise=True,
)
async def _fetch_with_retry(client: httpx.AsyncClient, url: str) -> httpx.Response:
    """Fetch URL with automatic retry on transient failures."""
    return await client.get(url)
