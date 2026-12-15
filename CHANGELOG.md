# Changelog

All notable changes to this workshop are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Every release names the WAG draft it was built against, because the spec is still an
Internet-Draft and may change.

## [Unreleased]

### Added
- MIT license, this changelog and contributing guidelines.
- 80-second animated explainer of WAG (`docs/media/wag-explained.mp4`, GIF preview in the README)
  and the script that renders it (`docs/media/source/render.py`).

## [0.1.0] - 2026-12-15

Built against **draft-carleton-workload-authz-grant-02** (2 November 2026) and the
experimental MCP workload identity federation extension.

### Added
- Workload Identity Provider (`wag_lab/wip`): per-agent identifiers in WIMSE URI form,
  OIDC-style discovery and JWKS, 45-second `oauth-wag+jwt` grants, key rotation.
- Authorization server (`wag_lab/authz`): WIP registration (inline JWKS, `jwks_uri` or
  discovery), tenant pinning, first-use agent acceptance with a cap, single-use `jti`,
  three-layer scope policy, per-agent revocation, resource-bound access tokens, no
  refresh tokens, RFC 8414 metadata advertising the WAG grant profile.
- MCP tickets server (`wag_lab/mcp_server`): RFC 9728 protected resource metadata,
  `WWW-Authenticate` challenges and per-tool scopes.
- Agent CLI (`python -m wag_lab.agent`) that walks the full discovery and exchange flow.
- Labs 0 to 8, `docs/spec-notes.md` and a comparison of WAG with API keys, ID-JAG and SPIFFE.
- 33 tests: happy paths and 20 attacks the AS must reject.
- Docker Compose setup and GitHub Actions CI (unit tests and an end-to-end Compose run).

### Fixed
- CI workflow quoting so the file parses.
- Added `python-multipart`, which the token endpoint needs to read form data.

[Unreleased]: https://github.com/identitydojo/wag-sample/compare/f62da97...main
[0.1.0]: https://github.com/identitydojo/wag-sample/tree/f62da97
