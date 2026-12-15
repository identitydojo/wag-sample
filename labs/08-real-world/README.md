# Lab 8: In the real world

## Real issuers look like this

Claude Managed Agents publishes one issuer per customer, for example
`https://identity.anthropic.com/issuers/iss_abcdefghijklmnopqrstuv`. Its WAGs use `ES256`,
carry `tenant` set to that trailing ID, have subjects shaped like
`wimse://identity.anthropic.com/issuers/iss_.../agent/agent_...`, and expire within
45 seconds. Keys come from `/.well-known/openid-configuration` under the issuer URL. The
lab WIP copies these shapes, so registering a real issuer at the lab AS is mostly a
matter of the registration body:

```json
{
  "issuer": "https://identity.anthropic.com/issuers/iss_abcdefghijklmnopqrstuv",
  "tenant": "iss_abcdefghijklmnopqrstuv",
  "allowed_scopes": ["tickets:read"]
}
```

(You'd also need the AS reachable over HTTPS at the issuer you put in the agent's `aud`.)
Agentic IdPs such as Defakto issue WAGs today, and Okta has announced support is coming.
An enterprise IdP can sit between agent platforms and MCP servers, so each server trusts one
company IdP instead of every platform.

See the [Claude Managed Agents guide](https://platform.claude.com/docs/en/managed-agents/accept-workload-authorization-grants)
for the full claim list (it adds `workspace`, `agent_id`, `platform` and others, which an AS
may use in policy but which only mean something within their WIP).

## WAG compared

| | Shared API key | Per-agent API key | SPIFFE / workload identity federation | ID-JAG | **WAG** |
|---|---|---|---|---|---|
| Acts for | Nobody in particular | One agent | One workload | **A person** (user's SSO session) | **An agent** (no user needed) |
| Credential from | Secret store | Secret store | Workload's own platform | User's enterprise IdP | Agent's platform (WIP) |
| Long-lived secret? | Yes | Yes, many | No | No | No |
| Per-agent audit | No | Yes | Yes | User, not agent | Yes, `(iss, sub)` |
| Revoke one | No | Yes, rotate | Depends | Per user | Yes, AS policy |
| Setup per new agent | Share the key | Issue + distribute | Often per-workload config | None | **None** (first-use) |
| Built on | Nothing | Nothing | JWT-SVID / OIDC tokens | RFC 7523 + token exchange | RFC 7523 JWT bearer, explicit `typ` |

WAG reuses ID-JAG's conventions (`scope`, `tenant`, `aud_tenant`, grant profiles) and fits
the SPIFFE pattern of "platform credential exchanged for an access token". A WIP can itself
accept a Kubernetes token or JWT-SVID from the agent before it issues the WAG. It can also
show up in RFC 8693 token exchange as `urn:ietf:params:oauth:token-type:wag`.

## Where to go next

- Add **DPoP** to the token request and MCP calls (the draft's open issue on proof of possession).
- Replace the MCP stub with the official MCP Python SDK and keep the AS as-is.
- Put an "enterprise IdP" in the middle: accept WAGs from two platforms, issue one kind of
  token to all your MCP servers.
- Follow the draft: https://datatracker.ietf.org/doc/html/draft-carleton-workload-authz-grant

Back to the [workshop overview](../../README.md).
