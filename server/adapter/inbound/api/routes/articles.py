"""Article-related API routes."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from adapter.inbound.api.dependencies import (
    get_article_repo,
    get_article_submission_service,
    get_publish_service,
    get_vocab_repo,
)
from adapter.inbound.api.error import (
    article_errors,
    auth_errors,
    duplicate_article_errors,
    publish_errors,
    unavailable_errors,
)
from adapter.inbound.api.models.article import (
    ArticleListResponse,
    ArticleResponse,
    GenerateRequest,
    GenerateResponse,
    JobResponse,
    PublishRequest,
)
from adapter.inbound.api.models.error import DuplicateArticle
from adapter.inbound.api.models.user import UserResponse
from adapter.inbound.api.models.vocabulary import VocabularyResponse
from adapter.inbound.api.security import get_current_user_required
from domain.model.article import Article, ArticleInputs, ArticleStatus
from domain.model.errors import ArticleRejectedError, DomainError, DuplicateArticleError, EnqueueError
from port.inbound.article_submission import ArticleSubmissionServicePort
from port.inbound.publish import PublishServicePort
from port.outbound.repository.article import ArticleRepository
from port.outbound.repository.vocabulary import VocabularyRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/articles", tags=["articles"])


def _build_article_response(article: Article) -> dict:
    """Build article response dict from Article domain model."""
    created_at = article.created_at

    # Format timestamp
    if created_at.tzinfo is not None:
        formatted_time = created_at.isoformat()
    else:
        formatted_time = created_at.isoformat() + "Z"

    return {
        "id": article.id,
        "language": article.inputs.language,
        "level": article.inputs.level,
        "length": article.inputs.length,
        "topic": article.inputs.topic,
        "start": article.inputs.start,
        "status": article.status.value if isinstance(article.status, ArticleStatus) else article.status,
        "created_at": formatted_time,
        "user_id": article.user_id,
        "job_id": article.job_id,
        "inputs": {
            "language": article.inputs.language,
            "level": article.inputs.level,
            "length": article.inputs.length,
            "topic": article.inputs.topic,
        },
    }


def _check_ownership(article: Article, current_user: UserResponse, article_id: str, action: str = "access") -> None:
    """Check if the current user owns the article."""
    if not article.is_owned_by(current_user.id):
        logger.warning(
            f"Unauthorized {action} attempt",
            extra={"articleId": article_id, "articleUserId": article.user_id, "requestUserId": current_user.id},
        )
        raise HTTPException(status_code=403, detail=f"You don't have permission to {action} this article")


def _get_article_or_404(repo: ArticleRepository, article_id: str, check_deleted: bool = True) -> Article:
    """Retrieve article or raise 404."""
    article = repo.get_by_id(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    if check_deleted and article.is_deleted:
        raise HTTPException(status_code=404, detail="Article not found")
    return article


@router.get("", responses={**auth_errors(), **unavailable_errors()})
async def list_articles(
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    repo: Annotated[ArticleRepository, Depends(get_article_repo)],
    skip: int = 0,
    limit: int = 20,
    status: ArticleStatus | None = None,
    language: str | None = None,
    level: str | None = None,
):
    """Get article list with filters and pagination."""
    if limit > 100:
        limit = 100
    if limit < 1:
        limit = 1

    result = repo.find_many(
        skip,
        limit,
        status,
        language,
        level,
        current_user.id,
        exclude_deleted=True,
    )

    article_responses = []
    for article in result.items:
        try:
            article_responses.append(_build_article_response(article))
        except Exception as e:
            logger.warning("Skipping invalid article", extra={"articleId": article.id, "error": str(e)})

    logger.info(
        "Listed articles", extra={"count": len(article_responses), "total": result.total, "skip": skip, "limit": limit}
    )

    return ArticleListResponse(articles=article_responses, total=result.total, skip=skip, limit=limit)


@router.post(
    "",
    response_model=ArticleResponse,
    status_code=201,
    responses={**auth_errors(), **unavailable_errors(), **publish_errors()},
)
async def publish_article(
    request: PublishRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    publish: Annotated[PublishServicePort, Depends(get_publish_service)],
):
    """Save an article as it is, after the checks every saved article passes. No duplicate check."""
    try:
        article = publish.publish_new(current_user.id, request.content, request.language, request.source, request.level)
    except ArticleRejectedError as e:
        raise HTTPException(status_code=400, detail={"error": "rejected", "issues": e.issues})
    except DomainError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return ArticleResponse(**_build_article_response(article))


@router.post(
    "/generate",
    response_model=GenerateResponse,
    responses={**auth_errors(), **unavailable_errors(), **duplicate_article_errors()},
)
async def generate_article(
    request: GenerateRequest,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    article_submission: Annotated[ArticleSubmissionServicePort, Depends(get_article_submission_service)],
    force: bool = False,
):
    """Create article and start generation (unified endpoint)."""
    inputs = ArticleInputs(
        language=request.language,
        level=request.level,
        length=request.length,
        topic=request.topic,
    )

    try:
        article = article_submission.submit_generation(inputs, current_user.id, force)
    except DuplicateArticleError as e:
        existing_job = None
        if e.job_data:
            try:
                existing_job = JobResponse(**e.job_data)
            except Exception:
                pass
        duplicate = DuplicateArticle(
            error="Duplicate article detected",
            message="An article with identical parameters was created within the last 24 hours.",
            existing_job=existing_job,
            article_id=e.article_id,
        )
        raise HTTPException(status_code=409, detail=duplicate.model_dump(mode="json"))
    except EnqueueError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except DomainError as e:
        raise HTTPException(status_code=503, detail=str(e))

    return GenerateResponse(
        job_id=article.job_id,
        article_id=article.id,
        message="Article generation started. Use job_id to track progress.",
    )


@router.get(
    "/{article_id}",
    response_model=ArticleResponse,
    responses={**auth_errors(), **unavailable_errors(), **article_errors()},
)
async def get_article(
    article_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    repo: Annotated[ArticleRepository, Depends(get_article_repo)],
):
    """Get article metadata by ID."""
    article = _get_article_or_404(repo, article_id)
    _check_ownership(article, current_user, article_id)

    response_data = _build_article_response(article)
    return ArticleResponse(**response_data)


@router.get("/{article_id}/content", responses={**auth_errors(), **unavailable_errors(), **article_errors()})
async def get_article_content(
    article_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    repo: Annotated[ArticleRepository, Depends(get_article_repo)],
):
    """Get article content (markdown)."""
    from fastapi.responses import Response

    article = _get_article_or_404(repo, article_id)
    _check_ownership(article, current_user, article_id, "access")

    if not article.has_content:
        raise HTTPException(status_code=404, detail="Article content not found")

    return Response(content=article.content, media_type="text/markdown")


@router.get(
    "/{article_id}/vocabularies",
    response_model=list[VocabularyResponse],
    responses={**auth_errors(), **unavailable_errors(), **article_errors()},
)
async def get_article_vocabularies(
    article_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    repo: Annotated[ArticleRepository, Depends(get_article_repo)],
    vocab_repo: Annotated[VocabularyRepository, Depends(get_vocab_repo)],
):
    """Get vocabularies for a specific article."""
    article = _get_article_or_404(repo, article_id)
    _check_ownership(article, current_user, article_id, "access")

    vocabs = vocab_repo.find(article_id=article_id, user_id=current_user.id)

    logger.info(
        "Article vocabularies retrieved",
        extra={"articleId": article_id, "count": len(vocabs), "userId": current_user.id},
    )

    return [
        {
            "id": v.id,
            "article_id": v.article_id,
            "word": v.word,
            "lemma": v.lemma,
            "definition": v.definition,
            "sentence": v.sentence,
            "language": v.language,
            "related_words": v.related_words,
            "span_id": v.span_id,
            "created_at": v.created_at,
            "user_id": v.user_id,
            "pos": v.grammar.pos if v.grammar else None,
            "gender": v.grammar.gender if v.grammar else None,
            "phonetics": v.grammar.phonetics if v.grammar else None,
            "conjugations": v.grammar.conjugations if v.grammar else None,
            "level": v.level,
            "examples": v.grammar.examples if v.grammar else None,
        }
        for v in vocabs
    ]


@router.delete("/{article_id}", responses={**auth_errors(), **unavailable_errors(), **article_errors()})
async def delete_article(
    article_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user_required)],
    repo: Annotated[ArticleRepository, Depends(get_article_repo)],
):
    """Soft delete article."""
    article = _get_article_or_404(repo, article_id, check_deleted=False)
    _check_ownership(article, current_user, article_id, "delete")

    success = repo.delete(article_id)
    if not success:
        raise HTTPException(status_code=503, detail="Failed to delete article")

    logger.info("Article deleted via API", extra={"articleId": article_id, "userId": current_user.id})

    return {"success": True, "article_id": article_id, "message": "Article soft deleted (status='deleted')"}
