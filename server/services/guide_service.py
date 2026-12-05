"""Guide service: the writing rules of domain/model/guide.py behind an inbound port. No LLM, no I/O."""

from domain.model.article import Article
from domain.model.cefr import Level
from domain.model.guide import GUIDE, CheckResult, Guide, Stage
from port.inbound.guide import GuideServicePort


class GuideService(GuideServicePort):
    def __init__(self, guide: Guide = GUIDE):
        self.guide = guide

    def get_guide(self, stage: Stage, language: str, level: Level | None = None, length: str | None = None) -> str:
        return self.guide.text(stage, language, level, length)

    def check(self, stage: Stage, text: str, article: Article) -> CheckResult:
        return self.guide.check(stage, text, article)
