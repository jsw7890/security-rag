#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if git log -p --all -S 'service_role' 2>/dev/null | rg -q .; then
  echo "FAIL: service_role found in history"
  exit 1
fi
if git log -p --all -S 'eyJhbGci' 2>/dev/null | rg -q .; then
  echo "FAIL: jwt-like secret in history"
  exit 1
fi
echo "OK: no service_role / jwt literal in git log -p -S scans"
exit 0