# Lab 2: Anatomy of a WAG

## Get one

The lab WIP has two demo agents, "Ticket triage" (bootstrap token `triage-bootstrap`) and
"Ticket fixer" (`fixer-bootstrap`). Ask the WIP for a WAG addressed to our AS:

```bash
curl -s localhost:8001/wag \
  -H "Authorization: Bearer triage-bootstrap" \
  -H "Content-Type: application/json" \
  -d '{"audience": "http://localhost:8002"}'
```

> The bootstrap token stands in for platform attestation (a Kubernetes service account
> token, a SPIFFE JWT-SVID...). How an agent proves itself to its own platform is out of
> scope for the WAG draft.

Decode it (paste into a JWT debugger you trust, or use the helper):

```bash
python -c "from wag_lab.agent.client import peek; import sys, json; print(json.dumps(peek(sys.argv[1]), indent=2))" \
  "$(python -m wag_lab.agent --print-wag)"
```

## Read it

```json
{
  "header": { "alg": "ES256", "kid": "key-e21df0f1", "typ": "oauth-wag+jwt" },
  "claims": {
    "iss": "http://localhost:8001/issuers/acme-prod",
    "sub": "wimse://localhost:8001/issuers/acme-prod/agent/agent_a950f94991a741b0b682",
    "aud": "http://localhost:8002",
    "iat": 1797340060,
    "exp": 1797340105,
    "jti": "8287703e6f0844a2be98d36b0a4d0727",
    "tenant": "acme-prod",
    "nickname": "Ticket triage",
    "scope": "tickets:read"
  }
}
```

| Field | Why it's there |
|---|---|
| `typ: oauth-wag+jwt` | Explicit typing (RFC 8725). Stops an ID token or other JWT from the same issuer being replayed as a WAG. The AS **must** reject any other `typ`. |
| `kid` | Which of the WIP's published keys signed it. The AS looks it up at the **registered** issuer. |
| `iss` | The WIP. Must match a registration by plain string comparison. |
| `sub` | The **agent identifier**. Opaque, never reused, unique *within this WIP*. Here shaped like a WIMSE URI, as a real platform does. |
| `aud` | One specific AS. A WAG for AS-1 is useless at AS-2. |
| `exp - iat` | 45 seconds. A stolen WAG is worth very little. |
| `jti` | Unique ID; lets the AS refuse a second use. |
| `tenant` | Which customer of a multi-tenant platform this is. |
| `nickname` | For humans in admin screens. **Never** used for authorization. |
| `scope` | What the platform *asserts* the agent should get. The AS decides. |

Note what is **not** there: no `client_id`, no secret, nothing the agent had to be
pre-registered for.

## Exercise

1. Get a WAG for the fixer agent. What differs? (`sub`, `nickname`, `scope`.)
2. Get two WAGs for the triage agent. What differs? (`jti`, times. `sub` stays the same.)
3. Fetch the WIP's discovery document and keys. Where would an AS look for the key with your `kid`?
   ```bash
   curl -s localhost:8001/issuers/acme-prod/.well-known/openid-configuration
   curl -s localhost:8001/jwks.json
   ```

Next: [Lab 3: Register a WIP](../03-register-wip/README.md)
