# Workload Authorization Grant (WAG) workshop

**An Identity Dojo hands-on workshop.** Build and break a working implementation of the
Workload Authorization Grant: the OAuth-based standard that gives every AI agent its own
short-lived, traceable identity instead of a shared API key.

> Built against **draft-carleton-workload-authz-grant-02** (2 November 2026) and the MCP
> *workload identity federation* extension (experimental). WAG is an Internet-Draft, not
> an RFC. Names and rules may change; see [docs/spec-notes.md](docs/spec-notes.md) for
> exactly what this code implements.

## Watch first (80 seconds)

[![WAG explained: single sign-on for AI agents](docs/media/wag-explained.gif)](docs/media/wag-explained.mp4)

The problem with shared API keys, the four parties, the grant exchange step by step, what's
inside a WAG, and revoking one agent. [Full-quality MP4](docs/media/wag-explained.mp4) ·
[how it was made](docs/media/source/render.py).

## What you'll build

```mermaid
sequenceDiagram
    autonumber
    participant Admin as AS administrator
    participant WIP as Workload Identity Provider<br/>(agent platform)
    participant Agent
    participant AS as Authorization Server
    participant MCP as MCP server
    Admin->>AS: Register WIP issuer once (keys via discovery)
    Agent->>MCP: Call with no token
    MCP-->>Agent: 401 + resource_metadata
    Agent->>MCP: GET protected resource metadata
    Agent->>AS: GET AS metadata (supports WAG profile?)
    Agent->>WIP: Give me a WAG for aud = AS
    WIP-->>Agent: WAG (typ oauth-wag+jwt, 45 s)
    Agent->>AS: POST /token jwt-bearer + assertion + resource
    AS->>WIP: Fetch keys (registered issuer only)
    AS-->>Agent: Access token (aud = MCP server, no refresh token)
    Agent->>MCP: Call tools with Bearer token
```

| Component | Folder | Plays the role of |
|---|---|---|
| Workload Identity Provider | `wag_lab/wip` | The agent's platform (e.g. Claude Managed Agents, Defakto). Names agents, signs WAGs. |
| Authorization Server | `wag_lab/authz` | Your company's AS / IdP in front of MCP servers. **All WAG validation lives here.** |
| MCP server | `wag_lab/mcp_server` | A helpdesk "tickets" tool server. Validates normal access tokens; knows nothing about WAG. |
| Agent | `wag_lab/agent` | An agent that discovers everything and exchanges its WAG. |

## The labs

| # | Lab | You will |
|---|---|---|
| 0 | [Setup](labs/00-setup/README.md) | Start the three services (Docker or plain Python) |
| 1 | [Why WAG](labs/01-why-wag/README.md) | See what goes wrong with shared API keys, meet the four parties |
| 2 | [Anatomy of a WAG](labs/02-anatomy/README.md) | Get a WAG and read every header field and claim |
| 3 | [Register a WIP](labs/03-register-wip/README.md) | Trust a platform once: issuer, tenant, keys |
| 4 | [The grant exchange](labs/04-grant-exchange/README.md) | Swap a WAG for an access token with `curl` |
| 5 | [Agent to MCP server](labs/05-agent-to-mcp/README.md) | Run the full discovery-to-tool-call flow |
| 6 | [Policy, revocation and rotation](labs/06-policy-and-revocation/README.md) | Narrow scopes, cut off one agent, rotate keys |
| 7 | [Break it](labs/07-attacks/README.md) | 20 attacks the AS must reject, and the line of code that stops each |
| 8 | [In the real world](labs/08-real-world/README.md) | Real issuers, and WAG vs API keys, ID-JAG and SPIFFE |

Time: about 2 to 2.5 hours. Prerequisites: Python 3.11+ or Docker, `curl`, and a basic
idea of OAuth 2.0 and JWTs (Identity Dojo's OAuth and OIDC lessons cover both).

## Quick start

```bash
pip install -r requirements-dev.txt
scripts/run-local.sh            # terminal 1: WIP :8001, AS :8002, MCP :8003
scripts/register-wip.sh         # terminal 2: trust the WIP at the AS
python -m wag_lab.agent --call list_tickets
pytest                          # 33 tests: happy paths and attacks
```

## Read the code in this order

1. `wag_lab/authz/app.py` → `token()`: the whole validation pipeline, numbered and
   labelled with draft sections.
2. `wag_lab/wip/app.py` → `issue_wag()`: what a platform puts in a WAG.
3. `wag_lab/agent/client.py` → `connect()`: the discovery chain an agent follows.
4. `tests/test_attacks.py`: what must fail, and why.

## This is a teaching implementation

It uses real libraries (PyJWT, `cryptography`) and follows the draft closely, but it keeps
state in memory, runs over plain HTTP and models agent-to-platform authentication with a
lab-only bootstrap token. Don't deploy it. See [docs/spec-notes.md](docs/spec-notes.md#where-the-lab-differs-from-production).

## Contributing and license

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Changes are recorded in
[CHANGELOG.md](CHANGELOG.md). Released under the [MIT License](LICENSE).

## Sources

- [draft-carleton-workload-authz-grant](https://datatracker.ietf.org/doc/html/draft-carleton-workload-authz-grant) ([draft repo](https://github.com/pcarleton/draft-carleton-workload-authz-grant))
- [MCP extension: workload identity federation](https://github.com/modelcontextprotocol/ext-auth/blob/main/specification/experimental/workload-identity-federation.mdx)
- [Claude Managed Agents: accept Workload Authorization Grants](https://platform.claude.com/docs/en/managed-agents/accept-workload-authorization-grants)
- [Announcement: Workload Authorization Grant](https://claude.com/blog/workload-authorization-grant)

---
Part of [Identity Dojo](https://www.identitydojo.com), free IAM and identity security training.
