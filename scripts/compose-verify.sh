#!/bin/sh
# Isolated disposable acceptance run. Never accepts an existing project or target.
set -eu
KEEP=0
case "${1:-}" in
  "") ;;
  --keep) KEEP=1 ;;
  *) printf "Usage: %s [--keep]\n" "$0" >&2; exit 2 ;;
esac
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
STATE=$(mktemp -d "${TMPDIR:-/tmp}/xsyncrai-compose-check.XXXXXX")
PROJECT="xsyncrai-check-$(date +%s)-$$"
export SYNCRAI_CONFIG_DIR="$STATE"
export SYNCRAI_UI_PORT=0 SYNCRAI_API_PORT=0 SYNCRAI_WORKFLOW_PORT=0
export SYNCRAI_DB_PORT=0 SYNCRAI_MAIL_PORT=0
compose() { docker compose --project-name "$PROJECT" --file "$ROOT/compose.yaml" --profile tools "$@"; }
cleanup() {
    result=$?
    trap - EXIT INT TERM
    if [ "$result" -ne 0 ]; then
        compose ps -a
        compose logs --tail 30 frontend api workflow scanner
    fi
    if [ "$KEEP" -eq 1 ] && [ "$result" -eq 0 ]; then
        printf "Verified project retained for browser review: %s\n" "$PROJECT"
        compose port frontend 5173
        printf "Private configuration: %s\n" "$STATE"
        printf "Cleanup: SYNCRAI_CONFIG_DIR='%s' docker compose -p %s -f compose.yaml down --volumes\n" "$STATE" "$PROJECT"
        return
    fi
    # Only this unique harness project, never the ordinary developer project.
    compose down --volumes --remove-orphans || result=1
    printf 'Private verification files retained at %s; Docker resources removed.\n' "$STATE"
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'Verification project: %s\n' "$PROJECT"
compose build
compose run --rm --no-deps admin prepare --verification
compose up -d --wait --wait-timeout 120 frontend api workflow postgres mailpit
# Start scanner separately: signature warmup must not prevent API liveness.
compose up -d scanner
compose run --rm --no-deps admin initialize
compose run --rm --no-deps admin initialize
for history in app workflow evaluation; do
    compose run --rm --no-deps admin current --history "$history"
done
compose ps -q | xargs docker inspect | compose run --rm --no-deps -T --entrypoint python admin -m localdev.audit
compose run --rm --no-deps admin check
compose exec -T scanner sh -c 'empty=$(mktemp -d); printf "Foreground yes\nTCPSocket 3311\n" > "$empty/check.conf"; if clamd -F -c "$empty/check.conf" --datadir="$empty" > "$empty/result" 2>&1; then exit 1; fi; grep -q "No supported database files found" "$empty/result"; printf "PASS scanner refuses empty signature database\n"'
compose exec -T scanner sh -c 'test -s /var/lib/clamav/main.cvd && test -s /var/lib/clamav/bytecode.cvd'
compose up -d --force-recreate --wait --wait-timeout 600 scanner
compose exec -T scanner sh -c 'test -s /var/lib/clamav/main.cvd && test -s /var/lib/clamav/bytecode.cvd'
compose run --rm --no-deps admin scanner
compose run --rm --no-deps admin seed
compose exec -T api python -c 'from pathlib import Path; [(Path("/data")/p/"localdev-sentinel").write_text("synthetic-retained") for p in ("quarantine","evidence")]; print("PASS file sentinels written as API user")'
compose up -d --force-recreate --wait --wait-timeout 120 postgres api
compose run --rm --no-deps admin retention
compose exec -T api python -c 'from pathlib import Path; assert all((Path("/data")/p/"localdev-sentinel").read_text()=="synthetic-retained" for p in ("quarantine","evidence")); print("PASS file sentinel retention")'
compose run --rm --no-deps admin database
compose stop workflow
if compose run --rm --no-deps admin diagnostic; then
    printf 'FAIL: stopped workflow unexpectedly returned success\n' >&2
    exit 1
fi
compose exec -T api python -c 'import urllib.request; assert urllib.request.urlopen("http://127.0.0.1:8000/health/live").status==200; print("PASS API liveness without workflow")'
compose up -d --wait workflow
if compose run --rm --no-deps -e SYNCRAI_SCANNER_TIMEOUT=1 admin scanner --scanner-host unavailable-scanner; then
    printf 'FAIL: unavailable scanner unexpectedly reported ready\n' >&2
    exit 1
fi
compose run --rm --no-deps admin diagnostic
printf 'PASS isolated environment verification\n'
