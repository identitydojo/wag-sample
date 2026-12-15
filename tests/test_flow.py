"""Happy paths: the flows the labs walk through."""
import jwt
import pytest

from conftest import ADMIN, AS, MCP
from wag_lab.agent.client import AgentError, peek
from wag_lab.common import WAG_TYP

pytestmark = pytest.mark.asyncio


async def test_wag_shape(lab):
    wag = peek(await lab.wag())
    assert wag["header"]["typ"] == WAG_TYP
    assert wag["header"]["alg"] == "ES256"
    c = wag["claims"]
    assert c["iss"] == lab.issuer and c["aud"] == AS
    assert c["sub"].startswith("wimse://wip.test/issuers/acme-prod/agent/agent_")
    assert c["exp"] - c["iat"] == 45
    assert {"jti", "tenant", "nickname", "scope"} <= c.keys()


async def test_discovery_metadata(lab):
    async with lab.client() as c:
        meta = (await c.get(f"{AS}/.well-known/oauth-authorization-server")).json()
        prm = (await c.get("http://mcp.test/.well-known/oauth-protected-resource/mcp")).json()
    assert "urn:ietf:params:oauth:grant-profile:wag" in meta["authorization_grant_profiles_supported"]
    assert "urn:ietf:params:oauth:grant-type:jwt-bearer" in meta["grant_types_supported"]
    assert prm["resource"] == MCP and prm["authorization_servers"] == [AS]


async def test_full_flow_read_only_agent(lab):
    await lab.register()
    agent = lab.agent()
    tok = await agent.connect()
    assert tok["scope"] == "tickets:read"
    assert "refresh_token" not in tok  # MUST NOT be issued
    at = peek(agent.access_token)["claims"]
    assert at["aud"] == MCP and at["wip"] == lab.issuer
    tools = (await agent.rpc("tools/list"))["result"]["tools"]
    assert [t["name"] for t in tools] == ["list_tickets"]
    out = await agent.rpc("tools/call", {"name": "list_tickets", "arguments": {}})
    assert "VPN drops" in out["result"]["content"][0]["text"]


async def test_read_only_agent_cannot_write(lab):
    await lab.register()
    agent = lab.agent()
    await agent.connect()
    with pytest.raises(AgentError, match="insufficient_scope"):
        await agent.rpc("tools/call", {"name": "close_ticket", "arguments": {"id": 101}})


async def test_fixer_can_write_and_is_traceable(lab):
    await lab.register()
    agent = lab.agent("fixer-bootstrap")
    await agent.connect()
    out = await agent.rpc("tools/call", {"name": "close_ticket", "arguments": {"id": 101}})
    sub = peek(agent.last_wag)["claims"]["sub"]
    assert sub in out["result"]["content"][0]["text"]


async def test_agents_accepted_on_first_use_without_registration(lab):
    await lab.register()
    async with lab.client() as c:
        new = (await c.post("http://wip.test/agents", json={"nickname": "Brand new", "default_scope": "tickets:read"})).json()
        before = (await c.get(f"{AS}/admin/agents", headers=ADMIN)).json()
    assert before == []
    await lab.agent(new["bootstrap_token"]).connect()
    async with lab.client() as c:
        after = (await c.get(f"{AS}/admin/agents", headers=ADMIN)).json()
    assert [a["sub"] for a in after] == [new["sub"]]


async def test_revoke_one_agent_leaves_others_working(lab):
    await lab.register()
    triage, fixer = lab.agent(), lab.agent("fixer-bootstrap")
    await triage.connect()
    await fixer.connect()
    sub = peek(triage.last_wag)["claims"]["sub"]
    async with lab.client() as c:
        r = await c.post(f"{AS}/admin/agents/revoke", json={"iss": lab.issuer, "sub": sub}, headers=ADMIN)
    assert r.status_code == 200
    with pytest.raises(AgentError, match="revoked"):
        await triage.connect()
    await fixer.connect()  # unaffected


async def test_as_narrows_scope_per_agent(lab):
    await lab.register()
    fixer = lab.agent("fixer-bootstrap")
    await fixer.connect()
    sub = peek(fixer.last_wag)["claims"]["sub"]
    async with lab.client() as c:
        await c.post(f"{AS}/admin/agents/scopes", json={"iss": lab.issuer, "sub": sub, "scopes": ["tickets:read"]}, headers=ADMIN)
    tok = await fixer.connect()
    assert tok["scope"] == "tickets:read"


async def test_registration_ceiling_wins_over_wip_assertion(lab):
    await lab.register(allowed_scopes=["tickets:read"])
    tok = await lab.agent("fixer-bootstrap").connect()  # WIP asserts read+write
    assert tok["scope"] == "tickets:read"


async def test_key_rotation(lab):
    await lab.register()
    await lab.agent().connect()  # AS caches the old key set
    async with lab.client() as c:
        await c.post("http://wip.test/rotate-keys")
    await lab.agent().connect()  # unknown kid -> AS refetches keys


async def test_inline_jwks_registration(lab):
    jwks = {"keys": [k.public_jwk() for k in lab.wip.state.keys]}
    await lab.register(jwks=jwks)
    await lab.agent().connect()


async def test_access_token_lifetime_bounded(lab):
    await lab.register()
    tok = await lab.agent().connect()
    assert tok["expires_in"] <= 300
