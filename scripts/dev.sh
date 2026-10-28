#!/usr/bin/env bash
# Start xSyncrAI with the supported local Node runtime; no installation or shell-profile edits.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"

node_is_supported() {
  "$1" -e 'const [major, minor] = process.versions.node.split(".").map(Number); process.exit(major === 24 && minor >= 19 ? 0 : 1)' >/dev/null 2>&1
}

# Prefer the current runtime when compatible, otherwise use Homebrew's parallel Node 24.
SELECTED_NODE="$(command -v node || true)"
if [[ -z "$SELECTED_NODE" ]] || ! node_is_supported "$SELECTED_NODE"; then
  SELECTED_NODE=""
  for candidate in /opt/homebrew/opt/node@24/bin/node /usr/local/opt/node@24/bin/node; do
    if [[ -x "$candidate" ]] && node_is_supported "$candidate"; then
      SELECTED_NODE="$candidate"
      break
    fi
  done
fi

if [[ -z "$SELECTED_NODE" ]]; then
  printf '%s\n' 'Node 24 (>=24.19.0 <25) is required. Install it with: brew install node@24' >&2
  exit 1
fi

export PATH="$(dirname -- "$SELECTED_NODE"):$PATH"
PYTHON_LAUNCHER="$(command -v python3.13 || command -v python3 || true)"
if [[ -z "$PYTHON_LAUNCHER" ]]; then
  printf '%s\n' 'Python is required to run the launcher. See the README prerequisites.' >&2
  exit 1
fi

cd -- "$PROJECT_ROOT"
printf 'Using Node %s\n' "$("$SELECTED_NODE" --version)"
# exec preserves Ctrl+C handling and the Python launcher's exit status.
exec "$PYTHON_LAUNCHER" "$SCRIPT_DIR/dev.py" "$@"
