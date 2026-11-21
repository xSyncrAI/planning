#!/bin/sh
# Manual live-demo entry point. Setup submits no upload or analysis; retained queued jobs can resume.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
if [ ! -x "$ROOT/backend/.venv/bin/python" ]; then
    printf 'The existing backend virtual environment is required. See backend/README.md.\n' >&2
    exit 1
fi
export PYTHONPATH="$ROOT:$ROOT/backend"
exec "$ROOT/backend/.venv/bin/python" -m localdev.openai_demo "$@"
