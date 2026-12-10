"""Dictionary API routes for word definitions.

This module handles HTTP concerns for dictionary search.
Business logic is delegated to the dictionary service.

Endpoints:
- POST /dictionary/search: Search for word definition and lemma from sentence context
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from adapter.inbound.api.dependencies import get_dictionary_service
from adapter.inbound.api.error import auth_errors, llm_error, llm_errors, server_errors, unavailable_errors
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.models.vocabulary import SearchRequest, SearchResponse
from adapter.inbound.api.security import get_current_user_required
from port.inbound.dictionary import DictionaryServicePort
from port.outbound.llm import LLMError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


@router.post(
    "/search",
    response_model=SearchResponse,
    responses={**auth_errors(), **unavailable_errors(), **llm_errors(), **server_errors()},
)
async def search_word(
    request: SearchRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    dictionary: Annotated[DictionaryServicePort, Depends(get_dictionary_service)],
):
    """Search for word definition and lemma using hybrid approach.

    This endpoint uses a hybrid approach combining:
    1. LLM (reduced prompt): Extracts lemma, related_words, and CEFR level
    2. Free Dictionary API: Provides definition, POS, pronunciation, and forms

    If the hybrid approach fails, falls back to full LLM.

    Requires authentication to prevent API abuse.
    """
    try:
        result = await dictionary.lookup(
            word=request.word,
            sentence=request.sentence,
            language=request.language,
            user_id=current_user.id,
            article_id=request.article_id,
        )

        return SearchResponse(
            lemma=result.lemma,
            definition=result.definition,
            related_words=result.related_words,
            pos=result.grammar.pos,
            gender=result.grammar.gender,
            phonetics=result.grammar.phonetics,
            conjugations=result.grammar.conjugations,
            level=result.level,
            examples=result.grammar.examples,
        )

    except HTTPException:
        raise
    except LLMError as e:
        logger.exception("LLM error", extra={"word": request.word})
        raise llm_error(e)
    except Exception as e:
        logger.error(
            "Unexpected error in dictionary search", extra={"error": str(e), "word": request.word}, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Internal server error")
