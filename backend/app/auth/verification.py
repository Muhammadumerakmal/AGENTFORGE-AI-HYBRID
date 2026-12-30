"""Verify Supabase user access tokens; never derive a principal from client input."""

from dataclasses import dataclass
from uuid import UUID

import httpx
import jwt
from jwt import PyJWK


class AuthenticationError(Exception):
    """A token is invalid or its signing keys cannot be verified."""


@dataclass(frozen=True)
class Principal:
    subject: UUID


async def verify_token(
    token: str, issuer: str, jwks_url: str, client: httpx.AsyncClient
) -> Principal:
    """Fetch trusted keys, then validate signature and required claims; fail closed."""
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") not in {"ES256", "RS256"} or not isinstance(header.get("kid"), str):
            raise AuthenticationError("Invalid token")
        response = await client.get(jwks_url, timeout=5.0)
        response.raise_for_status()
        keys = response.json().get("keys", [])
        matching = [key for key in keys if key.get("kid") == header["kid"]]
        if len(matching) != 1:
            raise AuthenticationError("Invalid token")
        key = PyJWK.from_dict(matching[0], algorithm=header["alg"])
        claims = jwt.decode(
            token,
            key.key,
            algorithms=[header["alg"]],
            issuer=issuer,
            audience="authenticated",
            options={"require": ["iss", "aud", "sub", "exp"]},
        )
        if claims.get("role") != "authenticated":
            raise AuthenticationError("Invalid token")
        return Principal(subject=UUID(claims["sub"]))
    except (
        jwt.PyJWTError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        httpx.HTTPError,
    ) as exc:
        raise AuthenticationError("Token verification failed") from exc
