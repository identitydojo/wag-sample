"""Workload Identity Provider (WIP).

In real deployments this is run by the agent platform (for example Claude
Managed Agents, or an agentic IdP such as Defakto). It:

  * gives every agent an opaque, immutable identifier (the `sub` of its WAGs)
  * publishes its signing keys through OIDC-style discovery
  * signs short-lived WAGs for an agent when the agent asks for one

How an agent proves to its own platform who it is (a Kubernetes service
account token, a SPIFFE JWT-SVID, a VM identity document...) is out of scope
for the WAG draft. This lab models it with a per-agent "bootstrap token".
"""
from __future__ import annotations

import secrets
import uuid
from urllib.parse import urlparse

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from wag_lab.common import WAG_TYP, SigningKey, env, now


class Agent(BaseModel):
    agent_id: str
    sub: str
    nickname: str
    bootstrap_token: str
    default_scope: str | None = None


class NewAgent(BaseModel):
    nickname: str
    default_scope: str | None = None


class WagRequest(BaseModel):
    audience: str  # the authorization server's issuer identifier
    scope: str | None = None


def create_app(
    base_url: str | None = None,
    tenant: str | None = None,
    lifetime: int | None = None,
    seed_demo_agents: bool = True,
) -> FastAPI:
    base_url = (base_url or env("WIP_BASE_URL", "http://localhost:8001")).rstrip("/")
    tenant = tenant or env("WIP_TENANT", "acme-prod")
    lifetime = lifetime or int(env("WAG_LIFETIME_SECONDS", "45"))
    issuer = f"{base_url}/issuers/{tenant}"
    issuer_path = urlparse(issuer).path
    host = urlparse(base_url).netloc

    app = FastAPI(title="Lab Workload Identity Provider")
    app.state.issuer = issuer
    app.state.tenant = tenant
    app.state.keys = [SigningKey()]  # first key signs; others are kept for rotation
    app.state.agents: dict[str, Agent] = {}

    def make_agent(nickname: str, default_scope: str | None, token: str | None = None) -> Agent:
        agent_id = f"agent_{uuid.uuid4().hex[:20]}"
        agent = Agent(
            agent_id=agent_id,
            # Opaque, immutable, never reassigned. Shape copied from a real platform:
            sub=f"wimse://{host}/issuers/{tenant}/agent/{agent_id}",
            nickname=nickname,
            bootstrap_token=token or secrets.token_urlsafe(24),
            default_scope=default_scope,
        )
        app.state.agents[agent.bootstrap_token] = agent
        return agent

    if seed_demo_agents:
        # Fixed tokens so the labs can be followed step by step. Lab only.
        make_agent("Ticket triage", "tickets:read", env("DEMO_TRIAGE_TOKEN", "triage-bootstrap"))
        make_agent("Ticket fixer", "tickets:read tickets:write", env("DEMO_FIXER_TOKEN", "fixer-bootstrap"))

    app.state.make_agent = make_agent

    # --- Discovery: the AS finds our keys from here -------------------------
    @app.get(f"{issuer_path}/.well-known/openid-configuration")
    def discovery():
        return {"issuer": issuer, "jwks_uri": f"{base_url}/jwks.json"}

    @app.get("/jwks.json")
    def jwks():
        return {"keys": [k.public_jwk() for k in app.state.keys]}

    # --- Platform admin: create an agent ------------------------------------
    @app.post("/agents")
    def create_agent(body: NewAgent):
        agent = make_agent(body.nickname, body.default_scope)
        return agent.model_dump()

    @app.get("/agents")
    def list_agents():
        return [
            {"agent_id": a.agent_id, "sub": a.sub, "nickname": a.nickname}
            for a in app.state.agents.values()
        ]

    # --- Agent: get a WAG ----------------------------------------------------
    @app.post("/wag")
    def issue_wag(body: WagRequest, authorization: str = Header(default="")):
        token = authorization.removeprefix("Bearer ").strip()
        agent = app.state.agents.get(token)
        if not agent:
            raise HTTPException(401, "unknown agent bootstrap credential")
        t = now()
        claims = {
            "iss": issuer,
            "sub": agent.sub,
            "aud": body.audience,
            "iat": t,
            "exp": t + lifetime,
            "jti": uuid.uuid4().hex,
            "tenant": tenant,
            "nickname": agent.nickname,  # display only, never for authorization
        }
        scope = body.scope or agent.default_scope
        if scope:
            claims["scope"] = scope
        wag = app.state.keys[0].sign(claims, typ=WAG_TYP)
        return {"wag": wag, "expires_in": lifetime, "issued_token_type": "urn:ietf:params:oauth:token-type:wag"}

    # --- Key rotation (lab 6) -----------------------------------------------
    @app.post("/rotate-keys")
    def rotate_keys():
        new = SigningKey()
        app.state.keys = [new] + app.state.keys[:1]  # keep previous key published
        return {"active_kid": new.kid, "published": [k.kid for k in app.state.keys]}

    return app


app = create_app()
