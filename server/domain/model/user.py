from datetime import datetime

from domain.model.base import Entity


class User(Entity):
    """Domain model representing a user."""

    name: str
    email: str
    created_at: datetime
    updated_at: datetime
    last_login: datetime | None = None
    password_hash: str | None = None
    provider: str = "email"
