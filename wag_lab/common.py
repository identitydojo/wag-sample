"""Shared helpers: constants from the WAG draft, key handling and HTTP clients.

Constants follow draft-carleton-workload-authz-grant-02.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from typing import Callable

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import ec

# --- Identifiers defined or reused by the WAG draft -------------------------
GRANT_TYPE_JWT_BEARER = "urn:ietf:params:oauth:grant-type:jwt-bearer"  # RFC 7523
GRANT_PROFILE_WAG = "urn:ietf:params:oauth:grant-profile:wag"
TOKEN_TYPE_WAG = "urn:ietf:params:oauth:token-type:wag"  # for RFC 8693 token exchange
WAG_TYP = "oauth-wag+jwt"
ACCESS_TOKEN_TYP = "at+jwt"  # RFC 9068

# --- HTTP client factory ----------------------------------------------------
# Services call each other over HTTP (the AS fetches the WIP's discovery
# document, the agent talks to everyone). Tests replace this factory with one
# that routes requests to in-process apps, so the whole flow runs without ports.
_client_factory: Callable[[], httpx.AsyncClient] = lambda: httpx.AsyncClient(timeout=10)


def http_client() -> httpx.AsyncClient:
    return _client_factory()


def set_http_client_factory(factory: Callable[[], httpx.AsyncClient]) -> None:
    global _client_factory
    _client_factory = factory


# --- Keys -------------------------------------------------------------------
class SigningKey:
    """An ES256 key pair with a kid, able to publish itself as a JWK."""

    def __init__(self, kid: str | None = None):
        self.kid = kid or f"key-{uuid.uuid4().hex[:8]}"
        self.private = ec.generate_private_key(ec.SECP256R1())

    def public_jwk(self) -> dict:
        jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(self.private.public_key()))
        jwk.update({"kid": self.kid, "use": "sig", "alg": "ES256"})
        return jwk

    def sign(self, claims: dict, typ: str) -> str:
        return jwt.encode(
            claims, self.private, algorithm="ES256", headers={"kid": self.kid, "typ": typ}
        )


def now() -> int:
    return int(time.time())


def env(name: str, default: str) -> str:
    return os.environ.get(name, default)
