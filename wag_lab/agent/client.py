"""An agent that reaches an MCP server with a WAG instead of a shared API key.

Run:  python -m wag_lab.agent --help

Steps (each printed as it happens):
  1. Call the MCP server with no token -> 401 + where its metadata lives
  2. Read Protected Resource Metadata (RFC 9728) -> which AS protects it
  3. Read AS metadata (RFC 8414) -> does it accept the WAG grant profile?
  4. Ask our own platform's WIP for a WAG with aud = that AS
  5. Exchange the WAG at the AS token endpoint for an access token
  6. Call the MCP server with the access token
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import re
import sys

from wag_lab.common import GRANT_PROFILE_WAG, GRANT_TYPE_JWT_BEARER, env, http_client


def peek(jwt_str: str) -> dict:
    """Decode a JWT without verifying it, for display only."""
    def part(p):
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    h, c, _ = jwt_str.split(".")
    return {"header": part(h), "claims": part(c)}


class AgentError(Exception):
    pass


class Agent:
    def __init__(self, mcp_url: str, wip_url: str, bootstrap_token: str, verbose: bool = True):
        self.mcp_url, self.wip_url, self.bootstrap = mcp_url, wip_url.rstrip("/"), bootstrap_token
        self.verbose = verbose
        self.access_token: str | None = None
        self.last_wag: str | None = None
        self._id = 0

    def log(self, step: str, detail=None):
        if self.verbose:
            print(f"\n== {step}")
            if detail is not None:
                print(json.dumps(detail, indent=2) if not isinstance(detail, str) else detail)

    async def connect(self, scope: str | None = None) -> dict:
        async with http_client() as c:
            r = await c.post(self.mcp_url, json={"jsonrpc": "2.0", "id": 0, "method": "initialize"})
            if r.status_code != 401:
                raise AgentError(f"expected 401 from MCP server, got {r.status_code}")
            challenge = r.headers.get("www-authenticate", "")
            self.log("1. MCP server says 401", challenge)
            m = re.search(r'resource_metadata="([^"]+)"', challenge)
            if not m:
                raise AgentError("no resource_metadata in WWW-Authenticate")

            prm = (await c.get(m.group(1))).json()
            self.log("2. Protected Resource Metadata", prm)
            as_issuer = prm["authorization_servers"][0]

            meta = (await c.get(f"{as_issuer}/.well-known/oauth-authorization-server")).json()
            self.log("3. Authorization Server metadata", meta)
            if GRANT_PROFILE_WAG not in meta.get("authorization_grant_profiles_supported", []):
                raise AgentError("this AS does not accept WAGs")
            if meta["issuer"] != as_issuer:
                raise AgentError("AS metadata issuer mismatch")

            r = await c.post(f"{self.wip_url}/wag", json={"audience": meta["issuer"], "scope": scope},
                             headers={"Authorization": f"Bearer {self.bootstrap}"})
            if r.status_code != 200:
                raise AgentError(f"WIP refused to issue a WAG: {r.text}")
            self.last_wag = r.json()["wag"]
            self.log("4. WAG from our platform's WIP (decoded)", peek(self.last_wag))

            form = {"grant_type": GRANT_TYPE_JWT_BEARER, "assertion": self.last_wag, "resource": prm["resource"]}
            if scope:
                form["scope"] = scope
            r = await c.post(meta["token_endpoint"], data=form)
            body = r.json()
            if r.status_code != 200:
                self.log("5. Token request REJECTED", body)
                raise AgentError(f"{body.get('error')}: {body.get('error_description')}")
            self.access_token = body["access_token"]
            self.log("5. Access token from the AS (decoded)", {**body, "access_token": peek(self.access_token)})
            return body

    async def rpc(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        async with http_client() as c:
            r = await c.post(self.mcp_url, json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}},
                             headers={"Authorization": f"Bearer {self.access_token}"})
        body = r.json()
        self.log(f"6. MCP {method} -> HTTP {r.status_code}", body)
        if r.status_code != 200:
            raise AgentError(f"{body.get('error')}: {body.get('error_description')}")
        return body


def main(argv=None):
    p = argparse.ArgumentParser(description="WAG workshop agent")
    p.add_argument("--mcp", default=env("AGENT_MCP_URL", "http://localhost:8003/mcp"), help="MCP server URL")
    p.add_argument("--wip", default=env("AGENT_WIP_URL", "http://localhost:8001"), help="your platform's WIP base URL")
    p.add_argument("--bootstrap", default="triage-bootstrap", help="agent's credential at its own platform")
    p.add_argument("--scope", help="scope to request, e.g. 'tickets:read'")
    p.add_argument("--call", help="tool to call, e.g. list_tickets")
    p.add_argument("--args", default="{}", help="tool arguments as JSON")
    p.add_argument("--print-wag", action="store_true", help="only fetch and print a raw WAG for the AS")
    p.add_argument("--audience", default=env("AS_ISSUER", "http://localhost:8002"), help="AS issuer, used with --print-wag")
    a = p.parse_args(argv)

    async def run():
        agent = Agent(a.mcp, a.wip, a.bootstrap)
        if a.print_wag:
            async with http_client() as c:
                r = await c.post(f"{a.wip.rstrip('/')}/wag", json={"audience": a.audience, "scope": a.scope},
                                 headers={"Authorization": f"Bearer {a.bootstrap}"})
                print(r.json()["wag"])
            return
        await agent.connect(a.scope)
        await agent.rpc("initialize")
        await agent.rpc("tools/list")
        if a.call:
            await agent.rpc("tools/call", {"name": a.call, "arguments": json.loads(a.args)})

    try:
        asyncio.run(run())
    except AgentError as e:
        print(f"\nAGENT STOPPED: {e}", file=sys.stderr)
        sys.exit(1)
