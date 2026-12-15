"""Runs the WIP, AS and MCP server in-process and routes HTTP between them."""
import httpx
import pytest

from wag_lab import common
from wag_lab.agent.client import Agent
from wag_lab.authz.app import create_app as create_as
from wag_lab.mcp_server.app import create_app as create_mcp
from wag_lab.wip.app import create_app as create_wip

WIP = "http://wip.test"
AS = "http://as.test"
MCP = "http://mcp.test/mcp"
ADMIN = {"Authorization": "Bearer admin-secret"}


class Lab:
    def __init__(self):
        self.wip = create_wip(base_url=WIP, tenant="acme-prod")
        self.authz = create_as(issuer=AS, resources=[MCP, "http://other.test/mcp"], admin_token="admin-secret")
        self.mcp = create_mcp(resource=MCP, as_issuer=AS)
        mounts = {
            WIP: httpx.ASGITransport(app=self.wip),
            AS: httpx.ASGITransport(app=self.authz),
            "http://mcp.test": httpx.ASGITransport(app=self.mcp),
        }
        common.set_http_client_factory(lambda: httpx.AsyncClient(mounts=mounts, timeout=5))
        self.issuer = self.wip.state.issuer

    def client(self):
        return common.http_client()

    async def register(self, **overrides):
        body = {"issuer": self.issuer, "tenant": "acme-prod",
                "allowed_scopes": ["tickets:read", "tickets:write"], **overrides}
        async with self.client() as c:
            r = await c.post(f"{AS}/admin/registrations", json=body, headers=ADMIN)
        assert r.status_code == 200, r.text
        return r.json()

    def agent(self, bootstrap="triage-bootstrap"):
        return Agent(MCP, WIP, bootstrap, verbose=False)

    async def wag(self, bootstrap="triage-bootstrap", audience=AS, scope=None):
        async with self.client() as c:
            r = await c.post(f"{WIP}/wag", json={"audience": audience, "scope": scope},
                             headers={"Authorization": f"Bearer {bootstrap}"})
        return r.json()["wag"]

    async def exchange(self, assertion, resource=MCP, scope=None):
        form = {"grant_type": common.GRANT_TYPE_JWT_BEARER, "assertion": assertion}
        if resource:
            form["resource"] = resource
        if scope:
            form["scope"] = scope
        async with self.client() as c:
            return await c.post(f"{AS}/token", data=form)


@pytest.fixture
def lab():
    return Lab()
