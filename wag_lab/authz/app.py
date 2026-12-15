"""Authorization Server (AS) that accepts Workload Authorization Grants.

This is the heart of the workshop. Read `token()` top to bottom: every check
is labelled with the part of draft-carleton-workload-authz-grant-02 it comes from.

The AS trusts a Workload Identity Provider (WIP) once, by *registration*.
It never registers individual agents: a new agent is accepted the first
time it presents a valid WAG, and AS policy decides what it may do.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

import jwt
from fastapi import FastAPI, Form, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from wag_lab.common import (
    ACCESS_TOKEN_TYP,
    GRANT_PROFILE_WAG,
    GRANT_TYPE_JWT_BEARER,
    WAG_TYP,
    SigningKey,
    env,
    http_client,
    now,
)

ALLOWED_ALGS = ["ES256", "RS256", "EdDSA"]  # never "none", never HS* with public keys
CLOCK_SKEW = 30  # seconds of leeway for exp/iat


# --- Data model ---------------------------------------------------------------
class Registration(BaseModel):
    """One trusted WIP. Created once by an AS administrator."""

    issuer: str  # must equal the WAG's `iss` exactly
    tenant: str | None = None  # if set, the WAG's `tenant` claim must equal it
    tenant_claim: str = "tenant"
    jwks: dict | None = None  # option 1: keys pasted in
    jwks_uri: str | None = None  # option 2: keys fetched from a URL
    # option 3 (default): OIDC/RFC 8414 discovery under the issuer URL
    allowed_scopes: list[str] = []  # ceiling for every agent from this WIP
    max_agents: int = 100  # cap on first-use agents (draft §10)
    max_assertion_lifetime: int = 300  # reject WAGs that live longer than this


class AgentAction(BaseModel):
    """Admin action on one agent, identified by (iss, sub), never sub alone."""

    iss: str
    sub: str
    scopes: list[str] | None = None


@dataclass
class SeenAgent:
    registration_id: str
    iss: str
    sub: str
    nickname: str | None
    first_seen: int
    last_seen: int
    revoked: bool = False
    scopes: list[str] | None = None  # per-agent override (subset of the ceiling)


@dataclass
class State:
    issuer: str
    resources: set[str]
    registrations: dict[str, Registration] = field(default_factory=dict)
    agents: dict[tuple[str, str], SeenAgent] = field(default_factory=dict)  # key: (iss, sub)
    jwks_cache: dict[str, dict] = field(default_factory=dict)
    seen_jti: dict[str, int] = field(default_factory=dict)
    key: SigningKey = field(default_factory=SigningKey)


class OAuthError(Exception):
    def __init__(self, error: str, description: str, status: int = 400):
        self.error, self.description, self.status = error, description, status


# --- App ----------------------------------------------------------------------
def create_app(
    issuer: str | None = None,
    resources: list[str] | None = None,
    admin_token: str | None = None,
    access_token_lifetime: int | None = None,
    verbose_errors: bool | None = None,
) -> FastAPI:
    issuer = (issuer or env("AS_ISSUER", "http://localhost:8002")).rstrip("/")
    resources = resources or env("AS_RESOURCES", "http://localhost:8003/mcp").split(",")
    admin_token = admin_token or env("AS_ADMIN_TOKEN", "admin-secret")
    at_lifetime = access_token_lifetime or int(env("ACCESS_TOKEN_LIFETIME_SECONDS", "300"))
    if verbose_errors is None:
        verbose_errors = env("AS_VERBOSE_ERRORS", "true") == "true"

    app = FastAPI(title="Lab Authorization Server (WAG)")
    st = State(issuer=issuer, resources=set(resources))
    app.state.st = st
    token_endpoint = f"{issuer}/token"

    def require_admin(authorization: str):
        if authorization != f"Bearer {admin_token}":
            raise HTTPException(401, "admin token required")

    @app.exception_handler(OAuthError)
    async def oauth_error(_, exc: OAuthError):
        desc = exc.description if verbose_errors else "the grant was rejected"
        return JSONResponse({"error": exc.error, "error_description": desc}, status_code=exc.status)

    # --- Metadata (RFC 8414) -------------------------------------------------
    @app.get("/.well-known/oauth-authorization-server")
    def metadata():
        return {
            "issuer": issuer,
            "token_endpoint": token_endpoint,
            "jwks_uri": f"{issuer}/jwks.json",
            "grant_types_supported": [GRANT_TYPE_JWT_BEARER],
            # The grant type alone doesn't say "WAG"; the grant profile does.
            "authorization_grant_profiles_supported": [GRANT_PROFILE_WAG],
            "token_endpoint_auth_methods_supported": ["none"],
        }

    @app.get("/jwks.json")
    def jwks():
        return {"keys": [st.key.public_jwk()]}

    # --- Admin API: register a WIP once ------------------------------------
    @app.post("/admin/registrations")
    def register(body: Registration, authorization: str = Header(default="")):
        require_admin(authorization)
        reg_id = f"reg_{uuid.uuid4().hex[:8]}"
        st.registrations[reg_id] = body
        return {"id": reg_id, **body.model_dump()}

    @app.get("/admin/registrations")
    def registrations(authorization: str = Header(default="")):
        require_admin(authorization)
        return {k: v.model_dump() for k, v in st.registrations.items()}

    @app.get("/admin/agents")
    def agents(authorization: str = Header(default="")):
        require_admin(authorization)
        return [a.__dict__ for a in st.agents.values()]

    @app.post("/admin/agents/revoke")
    def revoke(body: AgentAction, authorization: str = Header(default="")):
        require_admin(authorization)
        agent = st.agents.get((body.iss, body.sub))
        if not agent:
            raise HTTPException(404, "agent never seen")
        agent.revoked = True
        return agent.__dict__

    @app.post("/admin/agents/scopes")
    def set_scopes(body: AgentAction, authorization: str = Header(default="")):
        require_admin(authorization)
        agent = st.agents.get((body.iss, body.sub))
        if not agent:
            raise HTTPException(404, "agent never seen")
        agent.scopes = body.scopes
        return agent.__dict__

    # --- Key loading ---------------------------------------------------------
    async def load_jwks(reg_id: str, reg: Registration, force: bool = False) -> dict:
        if reg.jwks:
            return reg.jwks
        if not force and reg_id in st.jwks_cache:
            return st.jwks_cache[reg_id]
        async with http_client() as client:
            uri = reg.jwks_uri
            if not uri:
                # Discovery under the *registered* issuer, never a URL from the assertion.
                meta = (await client.get(f"{reg.issuer}/.well-known/openid-configuration")).json()
                if meta.get("issuer") != reg.issuer:
                    raise OAuthError("invalid_grant", "WIP metadata issuer mismatch; an AS administrator must fix the registration")
                uri = meta["jwks_uri"]
            keys = (await client.get(uri)).json()
        st.jwks_cache[reg_id] = keys
        return keys

    async def key_for(reg_id: str, reg: Registration, kid: str | None):
        for attempt in (False, True):  # unknown kid -> refetch once (key rotation)
            keyset = await load_jwks(reg_id, reg, force=attempt)
            for k in keyset.get("keys", []):
                if kid is None or k.get("kid") == kid:
                    return jwt.PyJWK(k)
            if reg.jwks:
                break
        raise OAuthError("invalid_grant", "no key at the registered issuer matches the assertion kid")

    # --- Token endpoint -----------------------------------------------------
    @app.post("/token")
    async def token(
        grant_type: str = Form(...),
        assertion: str = Form(None),
        resource: str = Form(None),
        scope: str = Form(None),
    ):
        # Client authentication is optional for WAG and the AS MUST NOT require a
        # per-agent client registration (§6), so there is no client_id here.
        if grant_type != GRANT_TYPE_JWT_BEARER:
            raise OAuthError("unsupported_grant_type", "only the JWT bearer grant (WAG profile) is supported")
        if not assertion:
            raise OAuthError("invalid_request", "assertion is required")

        # 1. Header: typ MUST be oauth-wag+jwt (§5, RFC 8725 explicit typing).
        try:
            header = jwt.get_unverified_header(assertion)
            unverified = jwt.decode(assertion, options={"verify_signature": False})
        except jwt.PyJWTError:
            raise OAuthError("invalid_grant", "assertion is not a well-formed JWT")
        if header.get("typ") != WAG_TYP:
            raise OAuthError("invalid_grant", f"assertion typ must be {WAG_TYP}")
        for bad in ("jku", "jwk", "x5u", "x5c"):
            if bad in header:  # keys never come from the assertion itself
                raise OAuthError("invalid_grant", f"assertion header must not carry '{bad}'")

        # 2. Match the issuer to exactly one registration (§6.1).
        iss = unverified.get("iss")
        matches = [
            (rid, r)
            for rid, r in st.registrations.items()
            if r.issuer == iss  # simple string comparison, no normalisation
            and (r.tenant is None or unverified.get(r.tenant_claim) == r.tenant)
        ]
        if len(matches) != 1:
            raise OAuthError(
                "invalid_grant",
                "the Workload Identity Provider is not trusted here; an AS administrator must register it",
            )
        reg_id, reg = matches[0]

        # 3. Signature with keys of the matched issuer only; then standard claims.
        key = await key_for(reg_id, reg, header.get("kid"))
        if header.get("alg") not in ALLOWED_ALGS:
            raise OAuthError("invalid_grant", "assertion alg not allowed")
        try:
            claims = jwt.decode(
                assertion,
                key=key,
                algorithms=ALLOWED_ALGS,
                audience=[issuer, token_endpoint],  # aud = our issuer (MAY also accept token endpoint)
                issuer=reg.issuer,
                leeway=CLOCK_SKEW,
                options={"require": ["iss", "sub", "aud", "exp", "iat", "jti"]},
            )
        except jwt.ExpiredSignatureError:
            raise OAuthError("invalid_grant", "assertion expired; the agent should request a fresh WAG")
        except jwt.InvalidAudienceError:
            raise OAuthError("invalid_grant", "assertion aud is not this authorization server")
        except jwt.PyJWTError as e:
            raise OAuthError("invalid_grant", f"assertion rejected: {e}")
        if claims["iat"] > now() + CLOCK_SKEW:
            raise OAuthError("invalid_grant", "assertion issued in the future")
        if claims["exp"] - claims["iat"] > reg.max_assertion_lifetime:
            raise OAuthError("invalid_grant", "assertion lifetime too long; the Platform must issue shorter-lived WAGs")

        # 4. Replay: single-use jti (optional in the draft, cheap to do).
        for j, exp in list(st.seen_jti.items()):
            if exp < now() - CLOCK_SKEW:
                del st.seen_jti[j]
        if claims["jti"] in st.seen_jti:
            raise OAuthError("invalid_grant", "assertion already used (jti replay)")
        st.seen_jti[claims["jti"]] = claims["exp"]

        # 5. Agent identity: key on (iss, sub), never sub alone. Accept on first use.
        agent_key = (claims["iss"], claims["sub"])
        agent = st.agents.get(agent_key)
        if agent is None:
            count = sum(1 for a in st.agents.values() if a.registration_id == reg_id)
            if count >= reg.max_agents:
                raise OAuthError("invalid_grant", "new-agent limit reached for this WIP; an AS administrator must raise it")
            agent = SeenAgent(reg_id, claims["iss"], claims["sub"], claims.get("nickname"), now(), now())
            st.agents[agent_key] = agent
        agent.last_seen = now()
        agent.nickname = claims.get("nickname")  # display only
        if agent.revoked:
            raise OAuthError("invalid_grant", "this agent's access was revoked by an AS administrator")

        # 6. Resource (RFC 8707). Required here, as the MCP extension requires it.
        if not resource:
            raise OAuthError("invalid_target", "resource is required")
        if resource not in st.resources:
            raise OAuthError("invalid_target", f"unknown resource {resource}")

        # 7. Scope: the WIP *asserts*, the AS *decides* (§6.2).
        allowed = set(reg.allowed_scopes)
        if agent.scopes is not None:
            allowed &= set(agent.scopes)
        asserted = set(claims["scope"].split()) if claims.get("scope") else None
        requested = set(scope.split()) if scope else None
        if requested is not None:
            if asserted is not None and not requested <= asserted:
                raise OAuthError("invalid_scope", "requested scope exceeds what the WIP asserted")
            if not requested <= allowed:
                raise OAuthError("invalid_scope", "requested scope not permitted for this agent; an AS administrator must grant it")
            granted = requested
        else:
            granted = allowed & asserted if asserted is not None else allowed
        if not granted:
            raise OAuthError("invalid_grant", "this agent has no permitted scopes")

        # 8. Issue an access token bound to the resource. No refresh token (§6).
        t = now()
        exp = min(t + at_lifetime, claims["exp"] + at_lifetime)
        access_token = st.key.sign(
            {
                "iss": issuer,
                "aud": resource,
                "sub": claims["sub"],
                "wip": claims["iss"],  # sub is only unique within its WIP
                "client_id": claims["sub"],  # RFC 9068 wants one; WAG gives it no meaning
                "scope": " ".join(sorted(granted)),
                "iat": t,
                "exp": exp,
                "jti": uuid.uuid4().hex,
                "wag_jti": claims["jti"],  # audit trail back to the grant
            },
            typ=ACCESS_TOKEN_TYP,
        )
        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": exp - t,
            "scope": " ".join(sorted(granted)),
        }

    return app


app = create_app()
