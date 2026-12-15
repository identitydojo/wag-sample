# Lab 3: Register a WIP at the AS

Trust is set up **once per platform**, by an AS administrator. Agents are never registered.

## First, see it fail

```bash
WAG=$(python -m wag_lab.agent --print-wag)
curl -s localhost:8002/token \
  -d grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer \
  -d assertion=$WAG -d resource=http://localhost:8003/mcp
```

```json
{"error":"invalid_grant","error_description":"the Workload Identity Provider is not trusted here; an AS administrator must register it"}
```

The description says **who must act**, as the draft recommends.

## Register

```bash
curl -s -X POST localhost:8002/admin/registrations \
  -H "Authorization: Bearer admin-secret" -H "Content-Type: application/json" \
  -d '{
        "issuer": "http://localhost:8001/issuers/acme-prod",
        "tenant": "acme-prod",
        "allowed_scopes": ["tickets:read", "tickets:write"],
        "max_agents": 10
      }'
```

(`scripts/register-wip.sh` does the same.)

| Field | Meaning |
|---|---|
| `issuer` | Exact `iss` to trust. `.../acme-prod/` with a trailing slash would be a *different* issuer. |
| `tenant` | Pin the customer. Without it, a registration trusts **every** tenant under a shared issuer. |
| `allowed_scopes` | Ceiling for every agent from this WIP, whatever the WAG asserts. |
| `max_agents` | Agents are accepted on first use, so cap how many new ones can appear. |
| `jwks` / `jwks_uri` | Optional. Paste keys in, or give a key URL. If both are absent the AS uses discovery. |

## Where the keys come from

Look at `load_jwks()` in `wag_lab/authz/app.py`. In discovery mode the AS:

1. fetches `<registered issuer>/.well-known/openid-configuration`
2. checks the document's `issuer` equals the registered issuer
3. fetches `jwks_uri` from it

It **never** follows a key or URL found inside the assertion. Lab 7 shows why.

## Exercise

1. Re-run the failing `curl` above with a fresh WAG. It works now. Look at `"scope"` in the response.
2. List what the AS knows: `curl -s localhost:8002/admin/registrations -H "Authorization: Bearer admin-secret"`
3. Restart the services, then register with pasted keys instead:
   ```bash
   KEYS=$(curl -s localhost:8001/jwks.json)
   curl -s -X POST localhost:8002/admin/registrations -H "Authorization: Bearer admin-secret" \
     -H "Content-Type: application/json" \
     -d "{\"issuer\":\"http://localhost:8001/issuers/acme-prod\",\"tenant\":\"acme-prod\",\"allowed_scopes\":[\"tickets:read\"],\"jwks\":$KEYS}"
   ```
   What happens to this registration when the WIP rotates its keys (lab 6)?

Next: [Lab 4: The grant exchange](../04-grant-exchange/README.md)
