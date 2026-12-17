"""Authentication: checks the WorkOS AuthKit access token and gives the caller's user id.

The web signs in through AuthKit and sends the session's access token as a Bearer token. MCP clients
such as claude.ai sign in through AuthKit too and call /mcp with their own token. Either way the user id
is the token's `sub`, the WorkOS user id, so OPAD keeps no user table of its own.
"""

import os
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.server.auth.providers.workos import AuthKitProvider

_bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_token_verifier() -> JWTVerifier:
    """Verifier for AuthKit session tokens (signature, issuer, expiry), one per process to keep its key cache."""
    client_id = os.environ["WORKOS_CLIENT_ID"]
    return JWTVerifier(
        jwks_uri=f"https://api.workos.com/sso/jwks/{client_id}",
        issuer=f"https://api.workos.com/user_management/{client_id}",
    )


async def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[JWTVerifier, Depends(get_token_verifier)],
) -> str:
    """Return the WorkOS user id of a valid access token. Raises 401 when the token is missing or invalid."""
    token = await verifier.verify_token(credentials.credentials) if credentials else None
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token.claims["sub"]


def create_mcp_auth() -> AuthKitProvider | None:
    """Login for /mcp: MCP clients sign in on the AuthKit page. None when AUTHKIT_DOMAIN is not set.

    AUTHKIT_DOMAIN is the AuthKit address with https:// (e.g. https://example.authkit.app), and
    BASE_URL the API's public address; the tokens are made out to BASE_URL/mcp.
    """
    domain = os.environ.get("AUTHKIT_DOMAIN")
    if not domain:
        return None
    return AuthKitProvider(authkit_domain=domain, base_url=os.environ["BASE_URL"])
