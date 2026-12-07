"""GuideServicePort (get_guide)."""

from abc import ABC, abstractmethod

from domain.model.cefr import Level
from domain.model.guide import Stage


class GuideServicePort(ABC):
    """The writing rules as a guide for whoever writes."""

    @abstractmethod
    def get_guide(self, stage: Stage, language: str, level: Level | None = None, length: str | None = None) -> str:
        """The rules for one stage, as a list of instructions."""
