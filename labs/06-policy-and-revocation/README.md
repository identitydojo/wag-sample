# Lab 6: Policy, revocation and key rotation

The WIP says **who** an agent is. The AS decides **what it may do**.

## Scope is decided in three layers

```
granted = what the WAG asserts  ∩  registration ceiling  ∩  per-agent override
```

(If the agent sends `scope=`, that must fit inside all three, or the AS answers `invalid_scope`.)

### Per-agent override

Let the fixer connect once so the AS has seen it, then take its write access away:

```bash
python -m wag_lab.agent --bootstrap fixer-bootstrap > /dev/null
FIXER=$(curl -s localhost:8002/admin/agents -H "Authorization: Bearer admin-secret" \
  | python -c "import sys,json; print([a['sub'] for a in json.load(sys.stdin) if a['nickname']=='Ticket fixer'][0])")

curl -s -X POST localhost:8002/admin/agents/scopes -H "Authorization: Bearer admin-secret" \
  -H "Content-Type: application/json" \
  -d "{\"iss\": \"http://localhost:8001/issuers/acme-prod\", \"sub\": \"$FIXER\", \"scopes\": [\"tickets:read\"]}"

python -m wag_lab.agent --bootstrap fixer-bootstrap --call close_ticket --args '{"id": 102}'
```

The WIP still asserts `tickets:write`. The AS no longer grants it.

## Revoke one agent

Something looks wrong with the triage agent. Cut it off, and only it:

```bash
python -m wag_lab.agent > /dev/null      # make sure the AS has seen it
TRIAGE=$(curl -s localhost:8002/admin/agents -H "Authorization: Bearer admin-secret" \
  | python -c "import sys,json; print([a['sub'] for a in json.load(sys.stdin) if a['nickname']=='Ticket triage'][0])")

curl -s -X POST localhost:8002/admin/agents/revoke -H "Authorization: Bearer admin-secret" \
  -H "Content-Type: application/json" \
  -d "{\"iss\": \"http://localhost:8001/issuers/acme-prod\", \"sub\": \"$TRIAGE\"}"

python -m wag_lab.agent                                  # triage: revoked
python -m wag_lab.agent --bootstrap fixer-bootstrap     # fixer: still fine
```

No secret was rotated, and no other agent noticed. Compare that with the shared API key in lab 1.

> **Question:** the triage agent got an access token a minute ago. Does it still work?
> Yes, until it expires (max 300 s here). There are no refresh tokens, so that is the
> longest a revoked agent keeps access. That's why access tokens must not far outlive the WAG.

## New-agent cap

Agents are accepted on first use, so a compromised platform could mint unlimited new ones.
`max_agents` on the registration caps that. Try registering with `"max_agents": 1` after a
restart, then run both demo agents.

## Key rotation

```bash
curl -s -X POST localhost:8001/rotate-keys
python -m wag_lab.agent --bootstrap fixer-bootstrap
```

The WAG now has a `kid` the AS hasn't cached. The AS re-fetches the key set **from the
registered issuer** once, finds the new key, and carries on (`key_for()` in the AS). With a
pasted-in JWKS registration (lab 3, exercise 3) rotation breaks until an admin updates it.
That is the trade-off between pinning and discovery.

Next: [Lab 7: Break it](../07-attacks/README.md)
