"""Vocabulary API routes: saving looked-up words and the vocabulary cards.

Endpoints:
- POST /dictionary/vocabulary: Save a looked-up word where it occurred
- GET /dictionary/vocabularies: Get the vocabulary cards
- DELETE /dictionary/vocabularies/{card_id}: Delete a card with all its occurrences
- DELETE /dictionary/occurrences/{occurrence_id}: Remove one occurrence of a card
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from adapter.inbound.api.dependencies import get_vocabulary_service
from adapter.inbound.api.error import auth_errors, server_errors, unavailable_errors, vocabulary_errors
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.models.vocabulary import VocabularyCardResponse, VocabularyRequest
from adapter.inbound.api.security import get_current_user_required
from domain.model.errors import DomainError, NotFoundError, PermissionDeniedError
from port.inbound.vocabulary import VocabularyServicePort

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dictionary", tags=["vocabulary"])


@router.post(
    "/vocabulary",
    response_model=VocabularyCardResponse,
    responses={**auth_errors(), **unavailable_errors(), **server_errors()},
)
async def add_vocabulary(
    request: VocabularyRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Save a looked-up word where it occurred. Returns its card, this occurrence first."""
    try:
        card = vocabulary.save(
            user_id=current_user.id,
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
            "card_id": card.id,
            "occurrence_id": card.occurrences[0].id,
            "article_id": request.article_id,
            "lemma": card.lemma,
            "user_id": current_user.id,
        },
    )

    return VocabularyCardResponse.from_card(card)


@router.get(
    "/vocabularies",
    response_model=list[VocabularyCardResponse],
    responses={**auth_errors(), **unavailable_errors()},
)
async def get_vocabularies_list(
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
    language: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    """Get the vocabulary cards: one per entry of a word, most occurrences first."""
    limit = min(limit, 1000)

    cards = vocabulary.find_cards(current_user.id, language=language, skip=skip, limit=limit)

    logger.info(
        "Vocabulary cards retrieved",
        extra={"card_count": len(cards), "language": language, "user_id": current_user.id},
    )

    return [VocabularyCardResponse.from_card(card) for card in cards]


@router.delete(
    "/vocabularies/{card_id}",
    responses={**auth_errors(), **unavailable_errors(), **vocabulary_errors(), **server_errors()},
)
async def delete_vocabulary_card(
    card_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Delete a vocabulary card with all its occurrences."""
    try:
        vocabulary.delete(current_user.id, card_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Vocabulary not found")
    except PermissionDeniedError:
        raise HTTPException(status_code=403, detail="You don't have permission to delete this vocabulary")
    except DomainError:
        raise HTTPException(status_code=500, detail="Failed to delete vocabulary")

    logger.info("Vocabulary card deleted", extra={"card_id": card_id, "user_id": current_user.id})

    return {"message": "Vocabulary deleted successfully"}


@router.delete(
    "/occurrences/{occurrence_id}",
    responses={**auth_errors(), **unavailable_errors(), **vocabulary_errors(), **server_errors()},
)
async def delete_occurrence(
    occurrence_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    vocabulary: Annotated[VocabularyServicePort, Depends(get_vocabulary_service)],
):
    """Remove one place a saved word occurred. A card left with none is deleted."""
    try:
        vocabulary.remove_occurrence(current_user.id, occurrence_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Vocabulary not found")
    except PermissionDeniedError:
        raise HTTPException(status_code=403, detail="You don't have permission to delete this vocabulary")
    except DomainError:
        raise HTTPException(status_code=500, detail="Failed to delete vocabulary")

    logger.info("Occurrence deleted", extra={"occurrence_id": occurrence_id, "user_id": current_user.id})

    return {"message": "Vocabulary deleted successfully"}
