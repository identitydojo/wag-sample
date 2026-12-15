# Lab 0: Setup

You need three services running: the **WIP** (port 8001), the **AS** (8002) and the
**MCP server** (8003). Pick one way to run them.

## Option A: plain Python (recommended for the labs)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
scripts/run-local.sh
```

Leave that terminal open. You should see:

```
WIP   http://localhost:8001/issuers/acme-prod
AS    http://localhost:8002
MCP   http://localhost:8003/mcp
```

Open a second terminal (activate the venv there too) for the labs.

## Option B: Docker Compose

```bash
docker compose up --build wip authz mcp
```

Inside Docker the services call each other by name, so the identifiers change:

| | Option A | Option B |
|---|---|---|
| WIP issuer | `http://localhost:8001/issuers/acme-prod` | `http://wip:8001/issuers/acme-prod` |
| AS issuer | `http://localhost:8002` | `http://authz:8002` |
| MCP resource | `http://localhost:8003/mcp` | `http://mcp:8003/mcp` |

Run the agent inside the network with `docker compose run --rm agent <options>`, and pass the
Docker issuer to the registration script: `scripts/register-wip.sh http://localhost:8002 http://wip:8001/issuers/acme-prod`.
The lab text uses Option A values.

## Check

```bash
curl -s localhost:8002/.well-known/oauth-authorization-server
pytest -q        # 33 passed
```

Every service also has interactive API docs at `/docs` (for example http://localhost:8002/docs).

Next: [Lab 1: Why WAG](../01-why-wag/README.md)
