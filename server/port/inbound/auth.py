"""AuthServicePort (register · authenticate)."""

from abc import ABC, abstractmethod

from domain.model.user import User


class AuthServicePort(ABC):
    """Registration and login."""

    @abstractmethod
    def register(self, email: str, password: str, name: str) -> User:
        """Create a user. Raises DuplicateError or ValidationError."""

    @abstractmethod
    def authenticate(self, email: str, password: str) -> User:
        """Check email and password. Raises ValidationError on bad credentials."""
