"""FastAPI authentication based exclusively on the provider's verified subject."""

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.verification import AuthenticationError, Principal, verify_token
from app.config import Settings

bearer = HTTPBearer(auto_error=False)


def get_settings() -> Settings:
    return Settings()


bearer_dependency = Depends(bearer)
settings_dependency = Depends(get_settings)


async def current_user(
    credentials: HTTPAuthorizationCredentials | None = bearer_dependency,
    settings: Settings = settings_dependency,
) -> Principal:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials or credentials.scheme.lower() != "bearer":
        raise unauthorized
    if not settings.supabase_url or not settings.supabase_jwks_url:
        raise HTTPException(status_code=503, detail="Authentication service not configured")
    issuer = settings.supabase_url.rstrip("/") + "/auth/v1"
    try:
        async with httpx.AsyncClient(follow_redirects=False) as client:
            return await verify_token(
                credentials.credentials, issuer, settings.supabase_jwks_url, client
            )
    except AuthenticationError:
        raise unauthorized from None
