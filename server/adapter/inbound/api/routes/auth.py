"""Authentication routes (register, login)."""

import logging
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from adapter.inbound.api.dependencies import get_auth_service
from adapter.inbound.api.error import (
    auth_errors,
    login_errors,
    register_errors,
    server_errors,
    unavailable_errors,
)
from adapter.inbound.api.models.user import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from adapter.inbound.api.security import create_access_token, get_current_user_required
from domain.model.errors import DomainError, DuplicateError, ValidationError
from port.inbound.auth import AuthServicePort

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**unavailable_errors(), **register_errors(), **server_errors()},
)
async def register(request: RegisterRequest, auth: Annotated[AuthServicePort, Depends(get_auth_service)]):
    """Register a new user."""
    try:
        user = auth.register(request.email, request.password, request.name)
    except DuplicateError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except DomainError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

    token = create_access_token(user.id)
    user_response = {k: v for k, v in asdict(user).items() if k != "password_hash"}

    logger.info("User registered", extra={"userId": user.id, "email": request.email})
    return AuthResponse(token=token, user=user_response)


@router.post("/login", response_model=AuthResponse, responses={**unavailable_errors(), **login_errors()})
async def login(request: LoginRequest, auth: Annotated[AuthServicePort, Depends(get_auth_service)]):
    """Login user and return JWT token."""
    try:
        user = auth.authenticate(request.email, request.password)
    except ValidationError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id)
    user_response = {k: v for k, v in asdict(user).items() if k != "password_hash"}

    logger.info("User logged in", extra={"userId": user.id, "email": request.email})
    return AuthResponse(token=token, user=user_response)


@router.get("/me", responses={**auth_errors(), **unavailable_errors()})
async def get_me(current_user: Annotated[UserResponse, Depends(get_current_user_required)]):
    """Get current authenticated user info."""
    user_dict = current_user.model_dump()
    user_response = {k: v for k, v in user_dict.items() if k != "password_hash"}
    return user_response
