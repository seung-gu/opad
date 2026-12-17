"""Vocabulary API routes: saving looked-up words and the vocabulary cards.

Endpoints:
- POST /dictionary/vocabulary: Save a looked-up word at the place it occurred
- DELETE /dictionary/vocabulary/{word_id}: Delete one saved word
- GET /dictionary/vocabularies: Get the vocabulary cards
- DELETE /dictionary/vocabularies/{card_id}: Delete a card: every saved word in it
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from adapter.inbound.api.dependencies import get_vocabulary_service
from adapter.inbound.api.error import auth_errors, server_errors, unavailable_errors, vocabulary_errors
from adapter.inbound.api.models.vocabulary import SavedWordResponse, VocabularyCardResponse, VocabularyRequest
from adapter.inbound.api.security import get_current_user_id
from domain.model.errors import DomainError, NotFoundError, PermissionDeniedError
from port.inbound.vocabulary import VocabularyServicePort

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dictionary", tags=["vocabulary"])


@router.post(
    "/vocabulary",
    response_model=SavedWordResponse,
    responses={**auth_errors(), **unavailable_errors(), **server_errors()},
)
async def add_vocabulary(
    request: VocabularyRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Save a looked-up word at the place it occurred. Saving at the same place again replaces the word there."""
    try:
        word = vocabulary.save(
            user_id=user_id,
            lookup=request.lookup,
            article_id=request.article_id,
            form=request.form,
            sentence=request.sentence,
            span_id=request.span_id,
        )
    except DomainError:
        raise HTTPException(status_code=500, detail="Failed to save vocabulary")

    logger.info(
        "Vocabulary added",
        extra={
            "word_id": word.id,
            "article_id": request.article_id,
            "lemma": word.lemma,
            "user_id": user_id,
        },
    )

    return SavedWordResponse.from_word(word)


@router.delete(
    "/vocabulary/{word_id}",
    responses={**auth_errors(), **unavailable_errors(), **vocabulary_errors(), **server_errors()},
)
async def delete_vocabulary_word(
    word_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Delete one saved word."""
    try:
        vocabulary.delete_word(user_id, word_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Vocabulary not found")
    except PermissionDeniedError:
        raise HTTPException(status_code=403, detail="You don't have permission to delete this vocabulary")
    except DomainError:
        raise HTTPException(status_code=500, detail="Failed to delete vocabulary")

    logger.info("Saved word deleted", extra={"word_id": word_id, "user_id": user_id})

    return {"message": "Vocabulary deleted successfully"}


@router.get(
    "/vocabularies",
    response_model=list[VocabularyCardResponse],
    responses={**auth_errors(), **unavailable_errors()},
)
async def get_vocabularies_list(
    user_id: Annotated[str, Depends(get_current_user_id)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
    language: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    """Get the vocabulary cards: one per entry of a word, most saved first."""
    limit = min(limit, 1000)

    cards = vocabulary.find_cards(user_id, language=language, skip=skip, limit=limit)

    logger.info(
        "Vocabulary cards retrieved",
        extra={"card_count": len(cards), "language": language, "user_id": user_id},
    )

    return [VocabularyCardResponse.from_card(card) for card in cards]


@router.delete(
    "/vocabularies/{card_id}",
    responses={**auth_errors(), **unavailable_errors(), **vocabulary_errors(), **server_errors()},
)
async def delete_vocabulary_card(
    card_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Delete a vocabulary card: every saved word in it."""
    try:
        vocabulary.delete_card(user_id, card_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Vocabulary not found")
    except PermissionDeniedError:
        raise HTTPException(status_code=403, detail="You don't have permission to delete this vocabulary")
    except DomainError:
        raise HTTPException(status_code=500, detail="Failed to delete vocabulary")

    logger.info("Vocabulary card deleted", extra={"card_id": card_id, "user_id": user_id})

    return {"message": "Vocabulary deleted successfully"}
