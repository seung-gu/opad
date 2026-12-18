"""get_current_user_id gives the WorkOS user id of a valid access token and refuses any other request.

/mcp is opened only with its AuthKit login; the login itself is tested in mcp/tests/test_login.py.
"""

import asyncio

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastmcp.server.auth.providers.jwt import JWTVerifier, RSAKeyPair

from adapter.inbound.api.main import create_mcp_app
from adapter.inbound.api.security import get_current_user_id

ISSUER = "https://api.workos.com/user_management/client_test"
KEYS = RSAKeyPair.generate()
VERIFIER = JWTVerifier(public_key=KEYS.public_key, issuer=ISSUER)


def _user_id(token: str | None) -> str:
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token) if token else None
    return asyncio.run(get_current_user_id(credentials, VERIFIER))


def test_a_valid_token_gives_its_workos_user_id():
    assert _user_id(KEYS.create_token(subject="user_01ANNA", issuer=ISSUER)) == "user_01ANNA"


@pytest.mark.parametrize(
    "token",
    [
        None,
        KEYS.create_token(subject="user_01ANNA", issuer="https://someone-else.example.com"),
        KEYS.create_token(subject="user_01ANNA", issuer=ISSUER, expires_in_seconds=-60),
        RSAKeyPair.generate().create_token(subject="user_01ANNA", issuer=ISSUER),
    ],
    ids=["missing", "other issuer", "expired", "other signing key"],
)
def test_any_other_request_is_401(token):
    with pytest.raises(HTTPException) as refused:
        _user_id(token)
    assert refused.value.status_code == 401


def test_mcp_is_not_opened_without_authkit_domain(monkeypatch):
    monkeypatch.delenv("AUTHKIT_DOMAIN", raising=False)

    assert create_mcp_app() is None
