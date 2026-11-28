"""The services API routes call, typed by inbound port.

Routes import this, not bootstrap/api.py, so they never pull in the adapter modules.
bootstrap/api.py fills it with the real services.
"""

from dataclasses import dataclass

from port.inbound.article_submission import ArticleSubmissionServicePort
from port.inbound.auth import AuthServicePort
from port.inbound.dictionary import DictionaryServicePort


@dataclass
class ApiServices:
    auth: AuthServicePort
    dictionary: DictionaryServicePort
    article_submission: ArticleSubmissionServicePort
