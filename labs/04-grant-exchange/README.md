# Lab 4: The grant exchange

Make sure the WIP is registered (lab 3). Now do by hand what the agent does in code.

```bash
WAG=$(python -m wag_lab.agent --print-wag)
curl -s localhost:8002/token \
  -d grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer \
  -d assertion=$WAG \
  -d resource=http://localhost:8003/mcp
```

```json
{"access_token":"eyJhbGciOiJFUzI1NiIs...","token_type":"Bearer","expires_in":300,"scope":"tickets:read"}
```

## What the request does *not* contain

- **No `client_id`, no client secret.** Client authentication is optional, and the AS must not
  require a client registration per agent. The signed WAG *is* the proof.
- **No `refresh_token` in the response.** When the token expires the agent simply asks its
  platform for a fresh WAG. Revocation (lab 6) takes effect within minutes.

## What the access token says

Decode it. The important claims:

```json
{
  "iss": "http://localhost:8002",
  "aud": "http://localhost:8003/mcp",
  "sub": "wimse://localhost:8001/issuers/acme-prod/agent/agent_a950...",
  "wip": "http://localhost:8001/issuers/acme-prod",
  "scope": "tickets:read",
  "wag_jti": "8287703e6f0844a2be98d36b0a4d0727"
}
```

| Claim | Why |
|---|---|
| `aud` = the `resource` you asked for | The token only works at that one MCP server (RFC 8707). |
| `sub` + `wip` | `sub` is only unique within its WIP, so both travel together. This is your audit identity. |
| `wag_jti` | Links every action back to the exact grant that authorised it. |

## Exercise

1. **Replay.** Run the same `curl` a second time with the same `$WAG`. Read the error.
2. **Wait it out.** Get a WAG, wait 80 seconds (45 s lifetime + 30 s skew), then exchange it.
3. **Forget the resource.** Drop the `-d resource=...` line. Which error code, and why that one?
4. **Ask for more.** Add `-d scope=tickets:write` with the triage agent's WAG. Which error code?
5. **Wrong AS.** `python -m wag_lab.agent --print-wag --audience https://other-as.example` and exchange it here.

Answers: `invalid_grant` (replay), `invalid_grant` (expired), `invalid_target`, `invalid_scope`,
`invalid_grant` (aud). The draft reserves `invalid_scope`/`invalid_target` for a specific refused
scope or resource, and `invalid_grant` for everything about the assertion itself.

Next: [Lab 5: Agent to MCP server](../05-agent-to-mcp/README.md)
