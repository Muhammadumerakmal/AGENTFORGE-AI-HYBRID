import asyncio
import json
import time
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.auth.verification import AuthenticationError, verify_token


def test_verifier_accepts_valid_signature_and_rejects_wrong_audience():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    jwk["kid"] = "key-1"
    subject = str(uuid4())
    issuer = "https://example.test/auth/v1"

    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"keys": [jwk]}))
        async with httpx.AsyncClient(transport=transport) as client:
            claims = {
                "sub": subject,
                "iss": issuer,
                "aud": "authenticated",
                "role": "authenticated",
                "exp": int(time.time()) + 60,
            }
            token = jwt.encode(claims, private, algorithm="RS256", headers={"kid": "key-1"})
            assert (
                str(
                    (await verify_token(token, issuer, "https://example.test/jwks", client)).subject
                )
                == subject
            )
            claims["aud"] = "other"
            wrong = jwt.encode(claims, private, algorithm="RS256", headers={"kid": "key-1"})
            with pytest.raises(AuthenticationError):
                await verify_token(wrong, issuer, "https://example.test/jwks", client)

    asyncio.run(run())
