# Lab 7: Break it

Every attack below is a test in `tests/test_attacks.py`. Run them:

```bash
pytest tests/test_attacks.py -v
```

Then, for each one, find the check in `token()` (`wag_lab/authz/app.py`) that stops it, comment it
out, and watch the test fail. Put it back afterwards.

| Attack | Test | Stopped by |
|---|---|---|
| WAG from a platform nobody registered | `test_unregistered_wip` | Step 2: issuer must match one registration |
| Another customer of the same platform | `test_tenant_mismatch` | Step 2: tenant claim pinned in the registration |
| Look-alike issuer (`.../acme-prod/`) | `test_issuer_lookalike` | Step 2: exact string comparison, no normalising |
| A normal JWT or ID token from the WIP | `test_wrong_typ`, `test_id_token_shaped_jwt_rejected` | Step 1: `typ` must be `oauth-wag+jwt` |
| Signed with the attacker's key, real `kid` | `test_forged_with_attacker_key_same_kid` | Step 3: signature with the registered issuer's keys |
| Attacker's key embedded in the header (`jwk`) | `test_embedded_key_header_is_ignored` | Step 1: keys never come from the assertion |
| `alg: none` | `test_alg_none` | Step 3: algorithm allow-list |
| WAG meant for another AS | `test_wrong_audience` (and lab 4) | Step 3: `aud` must be this AS |
| Old WAG | `test_expired` | Step 3: `exp` |
| WAG valid for a day | `test_too_long_lived` | Step 3: lifetime cap per registration |
| WAG without `jti` | `test_missing_jti` | Step 3: required claims |
| Same WAG twice | `test_replay` | Step 4: single-use `jti` |
| Flood of brand-new agents | `test_new_agent_cap` | Step 5: `max_agents` |
| Ask for more than policy allows | `test_scope_beyond_policy` | Step 7 |
| Ask for more than the WIP asserted | `test_scope_beyond_wip_assertion` | Step 7 |
| No `resource` / someone else's resource | `test_missing_resource`, `test_unknown_resource` | Step 6 |
| Token for server A used at server B | `test_token_for_other_resource_rejected_by_mcp` | MCP server checks `aud` |
| Present the WAG directly to the MCP server | `test_wag_cannot_be_used_directly_at_mcp` | MCP server only takes `at+jwt` from its AS |
| Probe which platforms an AS trusts | `test_quiet_errors_hide_trusted_wips` | `AS_VERBOSE_ERRORS=false` |

## Discussion

1. The attacker steals a WAG in transit. What can they do with it, and for how long?
   (Exchange it once, at one AS, within ~45 s, if the real agent hasn't used it first.)
2. The attacker steals an **access token**. What now? (Use it at one MCP server, with its
   scopes, until it expires. This is why the draft lists **proof of possession**, such as
   DPoP, as an open issue.)
3. The attacker takes over the WIP's domain name. Which ASes are affected? (Every AS that
   registered that issuer. Trust in a WIP is trust in its DNS and its keys.)
4. Why key agents on `(iss, sub)` and never `sub` alone? Write a test that would fail if
   the AS used `sub` only. (Hint: two WIPs, same `sub` string.)

Next: [Lab 8: In the real world](../08-real-world/README.md)
