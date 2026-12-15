# Lab 5: Agent to MCP server, end to end

The agent starts knowing only two things: the MCP server's URL, and how to reach its own
platform. Everything else it **discovers**.

```bash
python -m wag_lab.agent --call list_tickets
```

Follow the numbered steps in the output:

| Step | Request | Learns |
|---|---|---|
| 1 | `POST /mcp` with no token | `401` + `WWW-Authenticate: Bearer resource_metadata="..."` |
| 2 | `GET /.well-known/oauth-protected-resource/mcp` (RFC 9728) | `resource` and `authorization_servers` |
| 3 | `GET <AS>/.well-known/oauth-authorization-server` (RFC 8414) | `token_endpoint`, and that `urn:ietf:params:oauth:grant-profile:wag` is supported |
| 4 | `POST <WIP>/wag` with `audience` = AS issuer | A WAG for exactly that AS |
| 5 | `POST <AS>/token` | Access token for exactly that resource |
| 6 | `POST /mcp` with `Authorization: Bearer ...` | `initialize`, `tools/list`, `tools/call` |

Step 3's check matters: `grant_types_supported` only says "JWT bearer", which many
assertion profiles share. The **grant profile** is what tells the agent this AS speaks WAG.

## The MCP server is boring, on purpose

Open `wag_lab/mcp_server/app.py`. There is no WAG code in it. It checks an ordinary access
token: signature from its AS, `typ: at+jwt`, `aud` equal to its own URL, expiry, and scope per
tool. The MCP extension adds no requirements to the MCP server at all. Supporting WAG is
the AS's job.

## Exercise

1. Run the triage agent and try to close a ticket:
   ```bash
   python -m wag_lab.agent --call close_ticket --args '{"id": 101}'
   ```
   Notice `tools/list` already hid `close_ticket`, and the call gets `403 insufficient_scope`.
2. Run the fixer agent instead (`--bootstrap fixer-bootstrap`). Then list tickets again. Who
   closed #101, according to the MCP server?
3. Create a brand-new agent at the platform and use it immediately. The AS has never heard of it:
   ```bash
   curl -s -X POST localhost:8001/agents -H "Content-Type: application/json" \
     -d '{"nickname": "Weekend on-call", "default_scope": "tickets:read"}'
   python -m wag_lab.agent --bootstrap <bootstrap_token from above> --call list_tickets
   curl -s localhost:8002/admin/agents -H "Authorization: Bearer admin-secret"
   ```

Next: [Lab 6: Policy, revocation and rotation](../06-policy-and-revocation/README.md)
