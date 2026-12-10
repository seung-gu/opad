"""HTTP error responses the API routes raise, written into OpenAPI.

Routes spread these into `responses=`. FastAPI already writes the success response and its own 422.
"""

from fastapi import HTTPException, status
from pydantic import BaseModel

from adapter.inbound.api.models.error import DuplicateArticleResponse, ErrorResponse, PublishRejectedResponse
from port.outbound.llm import LLMError, LLMRateLimitError, LLMTimeoutError

# Why an LLM call failed, by status code. The response detail and OpenAPI share these.
LLM_ERROR_REASONS = {
    status.HTTP_502_BAD_GATEWAY: "The LLM failed, for example its key is wrong",
    status.HTTP_503_SERVICE_UNAVAILABLE: "The LLM is rate limited or overloaded. Try again later",
    status.HTTP_504_GATEWAY_TIMEOUT: "The LLM did not respond in time. Try again later",
}


def _error(description: str, model: type[BaseModel] = ErrorResponse) -> dict:
    """One OpenAPI response. Its body is `{"detail": "<sentence>"}` unless another model is given."""
    return {"model": model, "description": description}


def llm_error(error: LLMError) -> HTTPException:
    """Turn a failed LLM call into an HTTP error. A timeout or a rate limit may pass if tried again later."""
    if isinstance(error, LLMTimeoutError):
        code = status.HTTP_504_GATEWAY_TIMEOUT
    elif isinstance(error, LLMRateLimitError):
        code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        # A wrong key (LLMAuthError) is the server's fault, not the user's login, so it is not a 401
        code = status.HTTP_502_BAD_GATEWAY
    return HTTPException(code, LLM_ERROR_REASONS[code])


def auth_errors() -> dict:
    """401 from `get_current_user_required`."""
    return {
        status.HTTP_401_UNAUTHORIZED: _error(
            "No token, or the token is invalid, expired or for a user that no longer exists"
        )
    }


def unavailable_errors() -> dict:
    """503: something the route needs is down or overloaded. The LLM's 503 is here too."""
    return {
        status.HTTP_503_SERVICE_UNAVAILABLE: _error(
            "The database, the job queue or the LLM is unavailable or overloaded, or saving failed. Try again later"
        )
    }


def llm_errors() -> dict:
    """502 and 504 when an LLM call fails. Its 503 is in `unavailable_errors`."""
    return {
        status.HTTP_502_BAD_GATEWAY: _error(LLM_ERROR_REASONS[status.HTTP_502_BAD_GATEWAY]),
        status.HTTP_504_GATEWAY_TIMEOUT: _error(LLM_ERROR_REASONS[status.HTTP_504_GATEWAY_TIMEOUT]),
    }


def article_errors() -> dict:
    """403 and 404 for a route that takes an article id."""
    return {
        status.HTTP_403_FORBIDDEN: _error("The article belongs to another user"),
        status.HTTP_404_NOT_FOUND: _error("The article, or its content, was not found"),
    }


def vocabulary_errors() -> dict:
    """403 and 404 for a route that takes a vocabulary id."""
    return {
        status.HTTP_403_FORBIDDEN: _error("The vocabulary entry belongs to another user"),
        status.HTTP_404_NOT_FOUND: _error("The vocabulary entry was not found"),
    }


def job_errors() -> dict:
    """404 for a route that takes a job id."""
    return {status.HTTP_404_NOT_FOUND: _error("The job was not found or has expired")}


def publish_errors() -> dict:
    """400 when the publish checks reject an article."""
    return {
        status.HTTP_400_BAD_REQUEST: _error(
            "Rejected by the publish checks; nothing was saved", model=PublishRejectedResponse
        )
    }


def duplicate_article_errors() -> dict:
    """409 when the same article was asked for within 24 hours."""
    return {
        status.HTTP_409_CONFLICT: _error(
            "An article with the same inputs was made in the last 24 hours. Send force=true to make it again",
            model=DuplicateArticleResponse,
        )
    }


def register_errors() -> dict:
    """400 and 409 from registering."""
    return {
        status.HTTP_400_BAD_REQUEST: _error("The password is too weak"),
        status.HTTP_409_CONFLICT: _error("The email is already registered"),
    }


def login_errors() -> dict:
    """401 from logging in."""
    return {status.HTTP_401_UNAUTHORIZED: _error("Wrong email or password")}


def server_errors() -> dict:
    """500 for a failure the route did not expect."""
    return {status.HTTP_500_INTERNAL_SERVER_ERROR: _error("Unexpected server error")}
