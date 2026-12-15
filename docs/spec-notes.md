# What this code implements, rule by rule

Spec: **draft-carleton-workload-authz-grant-02** (Informational, 2 November 2026).
"§" numbers below refer to that draft; check them against the current version before
relying on them.

## Identifiers

| Thing | Value | Where in code |
|---|---|---|
| Grant type | `urn:ietf:params:oauth:grant-type:jwt-bearer` (RFC 7523) | `common.GRANT_TYPE_JWT_BEARER` |
| Grant profile (AS metadata) | `urn:ietf:params:oauth:grant-profile:wag` in `authorization_grant_profiles_supported` | `authz.metadata()` |
| Token type (RFC 8693) | `urn:ietf:params:oauth:token-type:wag` | `common.TOKEN_TYPE_WAG` |
| JWT `typ` | `oauth-wag+jwt` (MUST; anything else rejected) | `common.WAG_TYP` |

## WAG claims

| Claim | Rule | Lab behaviour |
|---|---|---|
| `iss` | Required. The WIP's issuer, an https URL with no query or fragment. | Plain http in the lab (see below). Matched by exact string comparison. |
| `sub` | Required. Agent identifier: opaque, immutable, never reassigned, unique within its WIP, case-sensitive. | `wimse://<host>/issuers/<tenant>/agent/<id>`. AS keys agents on **(iss, sub)**. |
| `aud` | Required. The AS issuer as one value. AS MUST accept that, MAY accept its token endpoint. | Both accepted. |
| `exp`, `iat`, `jti` | Required. | All required; 30 s clock skew; max lifetime per registration (default 300 s). |
| `scope` | Optional. WIP asserts, AS decides; AS may grant a subset. | Granted = asserted ∩ registration ceiling ∩ per-agent override. |
| `nickname` | Optional. Display only, never for authorization. ≤ 64 chars suggested. | Stored for the admin view only. |
| `tenant` | From ID-JAG conventions. Needed when one issuer serves many customers. | Registration may pin it. |
| `client_id` | Not defined by WAG. | Not read. |

## Token request (§6)

- Form parameters: `grant_type`, `assertion`, `resource` (RECOMMENDED by the draft; required
  by the MCP extension and by this AS), optional `scope`.
- Client authentication is optional; the AS **must not** require per-agent client registration.
- Access token audience is restricted to `resource`.
- **No refresh tokens.** Access token lifetime should not significantly outlive the assertion
  (lab: 300 s, like the Claude Managed Agents example).

## Validation order in `authz.token()`

1. `grant_type` is jwt-bearer → else `unsupported_grant_type`
2. Header `typ` is `oauth-wag+jwt`; no `jku`/`jwk`/`x5u`/`x5c` → else `invalid_grant`
3. `iss` (+ tenant claim) matches **exactly one** registration → else `invalid_grant`
4. Signature verified with keys of *that* registration only (inline JWKS, `jwks_uri`, or
   discovery under the registered issuer whose `issuer` must match). Unknown `kid` triggers
   one re-fetch for rotation.
5. `aud`, `exp`, `iat` (not in future), lifetime cap, required claims
6. `jti` single use (the draft leaves replay rejection as an open issue)
7. First-use agent acceptance with a per-registration cap; revoked agents refused
8. `resource` present and known → else `invalid_target`
9. Scope policy → `invalid_scope` for a specific refused scope
10. Issue access token: `aud` = resource, `sub` = agent, `wip` = issuer, no refresh token

`error_description` says who must act (an AS administrator or the Platform). Set
`AS_VERBOSE_ERRORS=false` to return a generic message, because detailed errors can reveal
which WIPs an AS trusts to unauthenticated callers (§10).

## Open issues in the draft (not implemented)

- Proof of possession / sender-constrained tokens (DPoP, mTLS)
- Whether `jti` replay rejection is mandatory (the lab does it anyway)
- Agent ownership

## Where the lab differs from production

| Lab | Production |
|---|---|
| `http://` issuers and endpoints | `https://` only; issuer must be an https URL |
| Agent proves itself to its WIP with a static bootstrap token | Platform attestation: Kubernetes service account token, SPIFFE JWT-SVID, cloud instance identity |
| In-memory registrations, agents, jti cache | Durable, replicated storage; shared replay cache across AS nodes |
| Admin API behind one static token | Real admin authentication, audit log of registrations and revocations |
| One signing key per service, generated at start | Managed keys (KMS/HSM), scheduled rotation, overlap windows |
| Minimal MCP (JSON-RPC over POST) | Full MCP Streamable HTTP transport via an MCP SDK |
