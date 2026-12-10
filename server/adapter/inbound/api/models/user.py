"""API request and response models for users and authentication."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserResponse(BaseModel):
    """User model for API responses and authentication."""

    id: str = Field(..., description="User ID (MongoDB _id)")
    email: str = Field(..., description="User email")
    name: str = Field(..., description="Display name")
    created_at: datetime = Field(..., description="Account creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    last_login: datetime | None = Field(None, description="Last login timestamp")
    provider: str = Field("email", description="Authentication provider")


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
