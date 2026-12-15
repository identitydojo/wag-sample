#!/usr/bin/env bash
# Start the three services on localhost without Docker. Ctrl+C stops all.
set -euo pipefail
cd "$(dirname "$0")/.."
trap 'kill 0' EXIT
uvicorn wag_lab.wip.app:app --port 8001 --log-level warning &
uvicorn wag_lab.authz.app:app --port 8002 --log-level warning &
uvicorn wag_lab.mcp_server.app:app --port 8003 --log-level warning &
sleep 1
echo "WIP   http://localhost:8001/issuers/acme-prod"
echo "AS    http://localhost:8002"
echo "MCP   http://localhost:8003/mcp"
wait
