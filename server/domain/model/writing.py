"""Result of checking an article against the writing rules."""

from pydantic import BaseModel, ConfigDict


class CheckResult(BaseModel):
    """Result of checking an article. ok is False when anything in issues blocks it."""

    model_config = ConfigDict(frozen=True)

    issues: list[str] = []
    warnings: list[str] = []

    @property
    def ok(self) -> bool:
        return not self.issues
