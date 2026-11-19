#!/bin/sh
# Explicit developer entry point: build, initialize and verify the local environment.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
export SYNCRAI_CONFIG_DIR="${SYNCRAI_CONFIG_DIR:-$ROOT/.env.compose}"
compose() { docker compose --file "$ROOT/compose.yaml" --profile tools "$@"; }
usage() {
    printf 'Usage: %s [up|down|check|status|logs]\n' "$0"
    printf 'Default: up. Builds, prepares private settings, starts services, explicitly initializes the database, and checks dependencies.\n'
    printf 'down retains database and evidence volumes.\n'
}
case "${1:-up}" in
    -h|--help|help) usage; exit 0 ;;
    up|down|check|status|logs) ACTION="${1:-up}" ;;
    *) usage >&2; exit 2 ;;
esac
if [ "$#" -gt 1 ]; then usage >&2; exit 2; fi
if ! docker info >/dev/null 2>&1; then
    printf 'Docker is unavailable. Start Docker Desktop or your Docker engine and try again.\n' >&2
    exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
    printf 'Docker Compose is required.\n' >&2
    exit 1
fi
case "$ACTION" in
    up)
        mkdir -m 700 -p "$SYNCRAI_CONFIG_DIR"
        "$ROOT/scripts/compose-cleanup.sh"
        printf 'Building the local environment...\n'
        compose build
        compose run --rm --no-deps admin prepare
        printf 'Starting services and waiting for PostgreSQL...\n'
        compose up -d --wait --wait-timeout 120 frontend api workflow postgres mailpit
        compose up -d scanner
        printf 'Explicitly initializing/upgrading the selected Compose database...\n'
        compose run --rm --no-deps admin initialize
        compose up -d --wait --wait-timeout 120 workflow-worker
        printf 'Checking connectivity, database access, local email, and scanning...\n'
        compose run --rm --no-deps admin check
        printf '\nEnvironment ready.\nUI: http://%s/overview\nMailpit: http://%s\n' "$(compose port frontend 5173)" "$(compose port mailpit 8025)"
        printf 'Open the UI and click Run demo. Stop with: ./scripts/compose.sh down\n'
        ;;
    down) compose down ;;
    check) compose run --rm --no-deps admin check ;;
    status) compose ps ;;
    logs) compose logs --tail 50 frontend api workflow workflow-worker postgres mailpit scanner ;;
esac
