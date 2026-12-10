"""The services API routes call, typed by inbound port.

It holds only port types, so code that needs the type (routes, tests, later the MCP server)
does not depend on bootstrap/api.py. bootstrap/api.py fills it with the real services.
"""

from dataclasses import dataclass

from port.inbound.article_submission import ArticleSubmissionServicePort
from port.inbound.auth import AuthServicePort
from port.inbound.dictionary import DictionaryServicePort
from port.inbound.publish import PublishServicePort


@dataclass
class ApiServices:
    auth: AuthServicePort
    dictionary: DictionaryServicePort
    article_submission: ArticleSubmissionServicePort
    publish: PublishServicePort
