"""VocabularyServicePort (find_known_words)."""

from abc import ABC, abstractmethod

from domain.model.cefr import Level


class VocabularyServicePort(ABC):
    """Words a learner already knows."""

    @abstractmethod
    def find_known_words(self, user_id: str | None, language: str, level: Level | None) -> list[str]:
        """The learner's most-saved words, from A1 up to one level above the target level."""
