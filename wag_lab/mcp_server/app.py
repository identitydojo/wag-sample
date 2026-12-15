"""A tiny MCP server protected by OAuth access tokens.

The MCP extension for workload identity federation adds *nothing* to the MCP
server: it validates ordinary access tokens from its authorization server.
All WAG handling lives in the AS. That is the point of the design.

The MCP part is deliberately minimal (JSON-RPC over HTTP POST with JSON
responses: initialize, tools/list, tools/call) so the auth flow stays visible.
"""
from __future__ import annotations

from urllib.parse import urlparse

import jwt
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from wag_lab.common import ACCESS_TOKEN_TYP, env, http_client

TICKETS = [
    {"id": 101, "title": "VPN drops every hour", "status": "open"},
    {"id": 102, "title": "Reset MFA for new hire", "status": "open"},
    {"id": 103, "title": "Printer on floor 3 offline", "status": "closed"},
]

TOOLS = {
    "list_tickets": {
        "scope": "tickets:read",
        "description": "List helpdesk tickets.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "close_ticket": {
        "scope": "tickets:write",
        "description": "Close a ticket by id.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    },
}


def create_app(resource: str | None = None, as_issuer: str | None = None) -> FastAPI:
    resource = resource or env("MCP_RESOURCE", "http://localhost:8003/mcp")
    as_issuer = (as_issuer or env("AS_ISSUER", "http://localhost:8002")).rstrip("/")
    parsed = urlparse(resource)
    base = f"{parsed.scheme}://{parsed.netloc}"
    prm_url = f"{base}/.well-known/oauth-protected-resource{parsed.path}"

    app = FastAPI(title="Lab MCP server (tickets)")
    app.state.jwks = None
    app.state.tickets = [dict(t) for t in TICKETS]

    def prm():
        # RFC 9728 Protected Resource Metadata, as required by MCP Authorization.
        return {
            "resource": resource,
            "authorization_servers": [as_issuer],
            "scopes_supported": sorted({t["scope"] for t in TOOLS.values()}),
            "bearer_methods_supported": ["header"],
        }

    app.get(f"/.well-known/oauth-protected-resource{parsed.path}")(prm)
    app.get("/.well-known/oauth-protected-resource")(prm)

    def unauthorized(desc: str, error: str = "invalid_token", status: int = 401, scope: str | None = None):
        challenge = f'Bearer resource_metadata="{prm_url}", error="{error}", error_description="{desc}"'
        if scope:
            challenge += f', scope="{scope}"'
        return JSONResponse({"error": error, "error_description": desc}, status_code=status,
                            headers={"WWW-Authenticate": challenge})

    async def as_keys(force: bool = False):
        if app.state.jwks is None or force:
            async with http_client() as c:
                meta = (await c.get(f"{as_issuer}/.well-known/oauth-authorization-server")).json()
                app.state.jwks = (await c.get(meta["jwks_uri"])).json()
        return app.state.jwks

    async def validate(token: str) -> dict:
        header = jwt.get_unverified_header(token)
        if header.get("typ") != ACCESS_TOKEN_TYP:
            raise jwt.InvalidTokenError("not an access token")
        for force in (False, True):
            for k in (await as_keys(force))["keys"]:
                if k.get("kid") == header.get("kid"):
                    return jwt.decode(token, jwt.PyJWK(k), algorithms=["ES256"], audience=resource,
                                      issuer=as_issuer, options={"require": ["exp", "sub", "aud"]})
        raise jwt.InvalidTokenError("unknown signing key")

    @app.post(parsed.path)
    async def mcp(request: Request):
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer "):
            return unauthorized("access token required")
        try:
            claims = await validate(auth.removeprefix("Bearer "))
        except jwt.PyJWTError as e:
            return unauthorized(str(e))
        granted = set(claims.get("scope", "").split())

        msg = await request.json()
        method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}

        def result(r):
            return {"jsonrpc": "2.0", "id": mid, "result": r}

        if method == "initialize":
            return result({"protocolVersion": "2025-11-25", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "lab-tickets", "version": "1.0"}})
        if method == "tools/list":
            return result({"tools": [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"]}
                                     for n, t in TOOLS.items() if t["scope"] in granted]})
        if method == "tools/call":
            name = params.get("name")
            tool = TOOLS.get(name)
            if not tool:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
            if tool["scope"] not in granted:
                return unauthorized(f"{name} needs {tool['scope']}", "insufficient_scope", 403, tool["scope"])
            who = claims.get("sub")
            if name == "list_tickets":
                text = "\n".join(f"#{t['id']} [{t['status']}] {t['title']}" for t in app.state.tickets)
            else:
                tid = (params.get("arguments") or {}).get("id")
                for t in app.state.tickets:
                    if t["id"] == tid:
                        t["status"] = "closed"
                text = f"ticket #{tid} closed by {who}"
            return result({"content": [{"type": "text", "text": text}], "isError": False})
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}

    return app


app = create_app()
