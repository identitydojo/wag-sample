#!/usr/bin/env bash
# Lab 2 shortcut: register the lab WIP at the AS.
# Usage: scripts/register-wip.sh [AS_URL] [WIP_ISSUER]
set -euo pipefail
AS_URL="${1:-http://localhost:8002}"
WIP_ISSUER="${2:-http://localhost:8001/issuers/acme-prod}"
curl -sS -X POST "$AS_URL/admin/registrations" \
  -H "Authorization: Bearer ${AS_ADMIN_TOKEN:-admin-secret}" \
  -H "Content-Type: application/json" \
  -d "{\"issuer\": \"$WIP_ISSUER\", \"tenant\": \"acme-prod\", \"allowed_scopes\": [\"tickets:read\", \"tickets:write\"], \"max_agents\": 10}"
echo
