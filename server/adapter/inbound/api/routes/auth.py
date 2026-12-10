"""Authentication routes (register, login)."""

import logging
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from adapter.inbound.api.api_services import ApiServices
from adapter.inbound.api.dependencies import get_services
from adapter.inbound.api.error import (
    auth_errors,
    login_errors,
    register_errors,
    server_errors,
    unavailable_errors,
)
from adapter.inbound.api.models import UserResponse
from adapter.inbound.api.security import create_access_token, get_current_user_required
from domain.model.errors import DomainError, DuplicateError, ValidationError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    """Request model for user registration."""

    email: EmailStr
    password: str
    name: str


class LoginRequest(BaseModel):
    """Request model for user login."""

    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    """Response model for authentication."""

    token: str
    user: dict


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**unavailable_errors(), **register_errors(), **server_errors()},
)
async def register(request: RegisterRequest, services: ApiServices = Depends(get_services)):
    """Register a new user."""
    try:
        user = services.auth.register(request.email, request.password, request.name)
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
async def login(request: LoginRequest, services: ApiServices = Depends(get_services)):
    """Login user and return JWT token."""
    try:
        user = services.auth.authenticate(request.email, request.password)
    except ValidationError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id)
    user_response = {k: v for k, v in asdict(user).items() if k != "password_hash"}

    logger.info("User logged in", extra={"userId": user.id, "email": request.email})
    return AuthResponse(token=token, user=user_response)


@router.get("/me", responses={**auth_errors(), **unavailable_errors()})
async def get_me(current_user: UserResponse = Depends(get_current_user_required)):
    """Get current authenticated user info."""
    user_dict = current_user.model_dump()
    user_response = {k: v for k, v in user_dict.items() if k != "password_hash"}
    return user_response
