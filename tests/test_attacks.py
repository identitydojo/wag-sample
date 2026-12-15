"""Lab 7: every way a WAG should be rejected."""
import json
import time
import uuid

import jwt
import pytest

from conftest import AS, MCP, WIP
from wag_lab.common import SigningKey, WAG_TYP

pytestmark = pytest.mark.asyncio


def base_claims(lab, **over):
    t = int(time.time())
    c = {"iss": lab.issuer, "sub": f"wimse://wip.test/issuers/acme-prod/agent/agent_forged",
         "aud": AS, "iat": t, "exp": t + 45, "jti": uuid.uuid4().hex, "tenant": "acme-prod",
         "scope": "tickets:read"}
    c.update(over)
    return {k: v for k, v in c.items() if v is not None}


def wip_key(lab):
    return lab.wip.state.keys[0]


async def assert_rejected(lab, assertion, error="invalid_grant", match=None, **kw):
    r = await lab.exchange(assertion, **kw)
    body = r.json()
    assert r.status_code == 400, body
    assert body["error"] == error, body
    if match:
        assert match in body["error_description"], body
    return body


async def test_unregistered_wip(lab):
    await assert_rejected(lab, await lab.wag(), match="not trusted")


async def test_tenant_mismatch(lab):
    await lab.register(tenant="some-other-customer")
    await assert_rejected(lab, await lab.wag(), match="not trusted")


async def test_wrong_typ(lab):
    await lab.register()
    await assert_rejected(lab, wip_key(lab).sign(base_claims(lab), typ="JWT"), match="typ")


async def test_id_token_shaped_jwt_rejected(lab):
    """An OIDC ID token or JWT-SVID from the same issuer is not a WAG."""
    await lab.register()
    await assert_rejected(lab, wip_key(lab).sign(base_claims(lab), typ="id+jwt"), match="typ")


async def test_wrong_audience(lab):
    await lab.register()
    await assert_rejected(lab, await lab.wag(audience="https://some-other-as.example"), match="aud")


async def test_expired(lab):
    await lab.register()
    t = int(time.time()) - 600
    a = wip_key(lab).sign(base_claims(lab, iat=t, exp=t + 45), typ=WAG_TYP)
    await assert_rejected(lab, a, match="expired")


async def test_too_long_lived(lab):
    await lab.register()
    t = int(time.time())
    a = wip_key(lab).sign(base_claims(lab, exp=t + 86400), typ=WAG_TYP)
    await assert_rejected(lab, a, match="lifetime")


async def test_missing_jti(lab):
    await lab.register()
    a = wip_key(lab).sign(base_claims(lab, jti=None), typ=WAG_TYP)
    await assert_rejected(lab, a)


async def test_replay(lab):
    await lab.register()
    wag = await lab.wag()
    assert (await lab.exchange(wag)).status_code == 200
    await assert_rejected(lab, wag, match="replay")


async def test_forged_with_attacker_key_same_kid(lab):
    await lab.register()
    evil = SigningKey(kid=wip_key(lab).kid)
    await assert_rejected(lab, evil.sign(base_claims(lab), typ=WAG_TYP))


async def test_embedded_key_header_is_ignored(lab):
    """An attacker can't smuggle their own key via jwk/jku."""
    await lab.register()
    evil = SigningKey()
    a = jwt.encode(base_claims(lab), evil.private, algorithm="ES256",
                   headers={"typ": WAG_TYP, "kid": evil.kid, "jwk": evil.public_jwk()})
    await assert_rejected(lab, a, match="jwk")


async def test_alg_none(lab):
    await lab.register()
    a = jwt.encode(base_claims(lab), None, algorithm="none", headers={"typ": WAG_TYP, "kid": wip_key(lab).kid})
    await assert_rejected(lab, a)


async def test_issuer_lookalike(lab):
    """Simple string comparison: a trailing slash is a different issuer."""
    await lab.register()
    a = wip_key(lab).sign(base_claims(lab, iss=lab.issuer + "/"), typ=WAG_TYP)
    await assert_rejected(lab, a, match="not trusted")


async def test_new_agent_cap(lab):
    await lab.register(max_agents=1)
    assert (await lab.exchange(await lab.wag())).status_code == 200
    await assert_rejected(lab, await lab.wag("fixer-bootstrap"), match="limit")


async def test_scope_beyond_policy(lab):
    await lab.register(allowed_scopes=["tickets:read"])
    await assert_rejected(lab, await lab.wag("fixer-bootstrap"), error="invalid_scope", scope="tickets:write")


async def test_scope_beyond_wip_assertion(lab):
    await lab.register()
    await assert_rejected(lab, await lab.wag(), error="invalid_scope", scope="tickets:write")


async def test_missing_resource(lab):
    await lab.register()
    await assert_rejected(lab, await lab.wag(), error="invalid_target", resource=None)


async def test_unknown_resource(lab):
    await lab.register()
    await assert_rejected(lab, await lab.wag(), error="invalid_target", resource="http://evil.test/mcp")


async def test_token_for_other_resource_rejected_by_mcp(lab):
    """Audience restriction: a token minted for another server doesn't work here."""
    await lab.register()
    tok = (await lab.exchange(await lab.wag(), resource="http://other.test/mcp")).json()["access_token"]
    async with lab.client() as c:
        r = await c.post(MCP, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                         headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401 and "audience" in r.json()["error_description"].lower()


async def test_wag_cannot_be_used_directly_at_mcp(lab):
    """The WAG goes to the AS only; the MCP server rejects it as a bearer token."""
    await lab.register()
    wag = await lab.wag()
    async with lab.client() as c:
        r = await c.post(MCP, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                         headers={"Authorization": f"Bearer {wag}"})
    assert r.status_code == 401


async def test_quiet_errors_hide_trusted_wips(lab):
    from wag_lab.authz.app import create_app
    import httpx
    from wag_lab import common
    quiet = create_app(issuer=AS, resources=[MCP], verbose_errors=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=quiet), base_url=AS) as c:
        r = await c.post("/token", data={"grant_type": common.GRANT_TYPE_JWT_BEARER, "assertion": await lab.wag(), "resource": MCP})
    assert r.json() == {"error": "invalid_grant", "error_description": "the grant was rejected"}
