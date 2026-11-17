#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
for candidate in "$(command -v node || true)" /opt/homebrew/opt/node@24/bin/node /usr/local/opt/node@24/bin/node; do
  if [[ -x "$candidate" ]] && "$candidate" -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a===24&&b>=19?0:1)' >/dev/null 2>&1; then
    export PATH="$(dirname -- "$candidate"):$PATH"
    break
  fi
done
cd -- "$PROJECT_ROOT"
if [[ ! -x backend/.venv/bin/python ]]; then
  printf '%s\n' 'Set up backend/.venv using backend/README.md first.' >&2
  exit 1
fi
exec backend/.venv/bin/python -m localdev.connectivity_smoke "$@"
