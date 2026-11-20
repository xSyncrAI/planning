#!/bin/sh
# Explicit demo entry point (xSyncrAI-021): dedicated project, fixed target, contained reset.
# The project, private folder and output are fixed below. Only published ports can be changed.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
# demo-constants-begin
PROJECT=xsyncrai-demo
CONFIG_DIR="$ROOT/.env.compose-demo"
OUTPUT_DIR="$ROOT/output/demo"
# demo-constants-end
DATABASE=xsyncrai_demo
SYNTHETIC_PYTHON="$ROOT/synthetic/.venv/bin/python"
LOCK="$CONFIG_DIR/.demo-lock"
TAKEOVER="$CONFIG_DIR/.demo-lock.takeover"
LOCK_VALUE=""
STAGING=""

usage() {
    printf 'Usage: %s setup|accounts|files|status|down\n' "$0"
    printf '       %s reset --confirm %s\n' "$0" "$DATABASE"
    printf 'setup creates two demo owners and prepares input files. Files are prepared, not submitted.\n'
    printf 'reset replaces only %s in the %s project. down retains volumes.\n' "$DATABASE" "$PROJECT"
}
refuse() {
    printf 'Refused: %s\n' "$1" >&2
    exit 3
}

ACTION="${1:-}"
case "$ACTION" in
    -h|--help|help) usage; exit 0 ;;
    setup|accounts|files|status|down)
        [ "$#" -eq 1 ] || { usage >&2; exit 2; } ;;
    reset)
        [ "$#" -eq 3 ] && [ "$2" = "--confirm" ] || { usage >&2; exit 2; }
        [ "$3" = "$DATABASE" ] || refuse "reset confirmation" ;;
    *) usage >&2; exit 2 ;;
esac

# The target cannot be selected from the environment.
if [ -n "${SYNCRAI_CONFIG_DIR:-}" ] && [ "$SYNCRAI_CONFIG_DIR" != "$CONFIG_DIR" ]; then
    refuse "SYNCRAI_CONFIG_DIR selects another target"
fi
if [ -n "${COMPOSE_PROJECT_NAME:-}" ] && [ "$COMPOSE_PROJECT_NAME" != "$PROJECT" ]; then
    refuse "COMPOSE_PROJECT_NAME selects another target"
fi
[ -z "${COMPOSE_FILE:-}" ] || refuse "COMPOSE_FILE selects another target"

valid_port() {
    case "$1" in ''|*[!0-9]*) return 1 ;; esac
    [ "$1" -ge 1 ] && [ "$1" -le 65535 ]
}
for pair in \
    "SYNCRAI_UI_PORT:${SYNCRAI_DEMO_UI_PORT:-5183}" \
    "SYNCRAI_API_PORT:${SYNCRAI_DEMO_API_PORT:-8010}" \
    "SYNCRAI_WORKFLOW_PORT:${SYNCRAI_DEMO_WORKFLOW_PORT:-8011}" \
    "SYNCRAI_DB_PORT:${SYNCRAI_DEMO_DB_PORT:-5443}" \
    "SYNCRAI_MAIL_PORT:${SYNCRAI_DEMO_MAIL_PORT:-8035}"; do
    valid_port "${pair#*:}" || refuse "invalid port"
    export "${pair%%:*}=${pair#*:}"
done
export SYNCRAI_CONFIG_DIR="$CONFIG_DIR"
ORIGIN="http://127.0.0.1:$SYNCRAI_UI_PORT"

compose() { docker compose --project-name "$PROJECT" --file "$ROOT/compose.yaml" --profile tools "$@"; }
admin() { compose run --rm --no-deps -T -e "SYNCRAI_DEMO_ORIGIN=$ORIGIN" admin "$@"; }
last_line() { printf '%s\n' "$1" | tail -n 1; }

# ----- single operator lock ----------------------------------------------------------------
# A symlink is created atomically with its content, so a lock never exists without an owner.
# The value is host:pid:start time, which detects a reused process ID.
process_start() { LC_ALL=C ps -o lstart= -p "$1" 2>/dev/null | sed 's/^ *//;s/ *$//;s/[: ]/_/g'; }
my_lock_value() { printf '%s:%s:%s' "$(hostname)" "$$" "$(process_start "$$")"; }
holder_is_gone() {
    # Anything uncertain counts as a live holder: only a provably dead one loses the lock.
    value=$1
    holder_host=${value%%:*}
    rest=${value#*:}
    holder_pid=${rest%%:*}
    holder_start=${rest#*:}
    [ "$holder_host" = "$(hostname)" ] || return 1
    case "$holder_pid" in ''|*[!0-9]*) return 1 ;; esac
    if ! kill -0 "$holder_pid" 2>/dev/null; then
        # kill also fails without permission, so ps must agree that the process is absent.
        ! ps -p "$holder_pid" >/dev/null 2>&1
        return
    fi
    current=$(process_start "$holder_pid")
    [ -n "$current" ] && [ -n "$holder_start" ] && [ "$current" != "$holder_start" ]
}
acquire_lock() {
    LOCK_VALUE=$(my_lock_value)
    [ -n "$(process_start "$$")" ] || refuse "cannot identify this process for the lock"
    if ln -s "$LOCK_VALUE" "$LOCK" 2>/dev/null; then
        return 0
    fi
    # Only the takeover holder may judge and replace a stale lock. A second operator refuses
    # here, so a lock acquired after the judgment cannot be overwritten.
    if ! ln -s "$LOCK_VALUE" "$TAKEOVER" 2>/dev/null; then
        if holder_is_gone "$(readlink "$TAKEOVER" 2>/dev/null || true)"; then
            refuse "a lock takeover was interrupted; confirm no demo command runs, then remove $TAKEOVER"
        fi
        refuse "busy: another demo command holds the lock"
    fi
    current=$(readlink "$LOCK" 2>/dev/null || true)
    if [ -z "$current" ]; then
        if ln -s "$LOCK_VALUE" "$LOCK" 2>/dev/null; then
            rm -f "$TAKEOVER"
            return 0
        fi
        rm -f "$TAKEOVER"
        refuse "busy: another demo command holds the lock"
    fi
    if ! holder_is_gone "$current"; then
        rm -f "$TAKEOVER"
        refuse "busy: another demo command holds the lock"
    fi
    ln -s "$LOCK_VALUE" "$LOCK.new.$$"
    mv -f "$LOCK.new.$$" "$LOCK"
    rm -f "$TAKEOVER"
    printf 'Replaced a lock whose process no longer exists.\n'
}
release_lock() {
    # Only this process's own lock is ever removed.
    if [ -n "$LOCK_VALUE" ] && [ "$(readlink "$LOCK" 2>/dev/null || true)" = "$LOCK_VALUE" ]; then
        rm -f "$LOCK"
    fi
}
cleanup() {
    release_lock
    if [ -n "$STAGING" ]; then rm -rf -- "$STAGING"; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# ----- preflight steps 1 and 2: no Docker call and no private folder -----------------------
loose() { [ -n "$(find "$1" -prune \( -perm -040 -o -perm -004 -o -perm -020 -o -perm -002 \) 2>/dev/null)" ]; }
check_private_folder() {
    [ ! -L "$CONFIG_DIR" ] || refuse "private folder is a symbolic link"
    [ -e "$CONFIG_DIR" ] || return 0
    [ -d "$CONFIG_DIR" ] || refuse "private folder"
    [ ! -e "$CONFIG_DIR/.env.database-compose.json" ] || refuse "ordinary profile"
    found=0
    for entry in "$CONFIG_DIR"/* "$CONFIG_DIR"/.[!.]* "$CONFIG_DIR"/..?*; do
        [ -e "$entry" ] || [ -L "$entry" ] || continue
        case "${entry##*/}" in .demo-lock|.demo-lock.takeover) ;; *) found=1 ;; esac
    done
    [ "$found" -eq 1 ] || return 0
    [ -f "$CONFIG_DIR/demo-claim.json" ] || refuse "private claim"
    for file in demo-claim.json demo-owners.json; do
        [ -e "$CONFIG_DIR/$file" ] || continue
        [ -r "$CONFIG_DIR/$file" ] && [ -s "$CONFIG_DIR/$file" ] || refuse "$file is unreadable or empty"
        if loose "$CONFIG_DIR/$file"; then refuse "$file is not private"; fi
    done
}
check_no_journal() {
    [ ! -e "$CONFIG_DIR/reset-state.json" ] || refuse "reset incomplete; run reset"
}
check_fixture_tools() {
    [ -x "$SYNTHETIC_PYTHON" ] || refuse "synthetic/.venv is missing; see synthetic/README.md"
}
build_fixtures() {
    STAGING=$(mktemp -d "${TMPDIR:-/tmp}/xsyncrai-demo-staging.XXXXXX")
    (cd "$ROOT" && "$SYNTHETIC_PYTHON" -m synthetic.demo stage --staging "$STAGING/inputs") \
        || refuse "fixture inventory"
    (cd "$ROOT" && "$SYNTHETIC_PYTHON" -m synthetic.demo check-output --out "$OUTPUT_DIR") \
        || refuse "prepared output folder"
}
publish_fixtures() {
    (cd "$ROOT" && "$SYNTHETIC_PYTHON" -m synthetic.demo publish --staging "$STAGING/inputs" --out "$OUTPUT_DIR")
}
check_docker() {
    docker info >/dev/null 2>&1 || refuse "Docker is unavailable"
    docker compose version >/dev/null 2>&1 || refuse "Docker Compose is required"
}

# ----- preflight bootstrap, then steps 3 to 5 ------------------------------------------------
preflight_services() {
    # Permitted bootstrap effects only (design D6, class B).
    mkdir -m 700 -p "$CONFIG_DIR"
    acquire_lock
    compose build admin api
    admin demo-bootstrap
    compose up -d scanner
    compose up -d --wait --wait-timeout 120 postgres mailpit api
    # fault-point: preflight-services
    admin demo-preflight
}
provision_and_owners() {
    admin demo-provision
    if [ -n "$STAGING" ]; then publish_fixtures; fi
    # fault-point: before-owners
    admin demo-accounts
}

cmd_setup() {
    check_private_folder
    check_no_journal
    check_fixture_tools
    build_fixtures
    check_docker
    preflight_services
    provision_and_owners
    compose build workflow workflow-worker sync-worker frontend
    compose up -d --wait --wait-timeout 120 workflow workflow-worker sync-worker frontend
    print_status
}
cmd_accounts() {
    check_private_folder
    check_no_journal
    check_docker
    preflight_services
    provision_and_owners
}
cmd_files() {
    check_fixture_tools
    build_fixtures
    publish_fixtures
    printf 'Prepared, not submitted: %s\n' "$OUTPUT_DIR"
}
print_status() {
    admin demo-status
    count=0
    if [ -d "$OUTPUT_DIR" ]; then count=$(find "$OUTPUT_DIR" -type f | wc -l | tr -d ' '); fi
    printf 'Prepared output: %s files in %s. None has been submitted.\n' "$count" "$OUTPUT_DIR"
    if [ -f "$OUTPUT_DIR/manifest.json" ] && grep -q '"pdf_bytes_compared_with_golden": false' "$OUTPUT_DIR/manifest.json"; then
        printf 'Limit: PDF bytes were not compared; the toolchain differs from the recorded one.\n'
    fi
}
cmd_status() {
    [ -f "$CONFIG_DIR/demo-claim.json" ] || refuse "no demo environment; run setup"
    check_docker
    print_status
}
cmd_down() {
    [ -d "$CONFIG_DIR" ] || refuse "no demo environment"
    check_docker
    acquire_lock
    compose down
}

# ----- reset (design D7) ---------------------------------------------------------------------
reset_admin() { admin "$1" --confirm "$DATABASE" ${2:+--services $2}; }
running_services() {
    docker ps --filter "label=com.docker.compose.project=$PROJECT" \
        --format '{{.Label "com.docker.compose.service"}}'
}
restartable_running() {
    list=$(running_services) || return 1
    result=""
    for service in $list; do
        case "$service" in api|workflow|workflow-worker|sync-worker|frontend) result="$result $service" ;; esac
    done
    printf '%s\n' "${result# }"
}
quiet_check() {
    list=$(running_services) || return 1
    for service in $list; do
        case "$service" in postgres|mailpit|scanner) ;; *) return 1 ;; esac
    done
    for volume in quarantine evidence; do
        holders=$(docker ps -q --filter "volume=${PROJECT}_$volume") || return 1
        [ -z "$holders" ] || return 1
    done
}
evidence_count() {
    for volume in quarantine evidence; do
        owner=$(docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' "${PROJECT}_$volume") || return 1
        [ "$owner" = "$PROJECT" ] || return 1
    done
    output=$(compose run --rm --no-deps -T \
        -v "${PROJECT}_quarantine:/scan/quarantine:ro" -v "${PROJECT}_evidence:/scan/evidence:ro" \
        --entrypoint python admin -m localdev.evidence count) || return 1
    last_line "$output"
}
evidence_prepare() {
    compose run --rm --no-deps -T \
        -v "${PROJECT}_quarantine:/scan/quarantine:ro" -v "${PROJECT}_evidence:/scan/evidence:ro" \
        --entrypoint python admin -m localdev.evidence prepare
}
evidence_remove() {
    compose run --rm --no-deps -T \
        -v "${PROJECT}_quarantine:/scan/quarantine" -v "${PROJECT}_evidence:/scan/evidence" \
        --entrypoint python admin -m localdev.evidence remove
}

release_reset() {
    # The journal goes last, so an incomplete release stays recoverable by a rerun.
    reset_admin demo-reset-lift || refuse "$1; release incomplete, journal kept; rerun reset"
    # fault-point: after-lift
    restart_recorded || refuse "$1; release incomplete, journal kept; rerun reset"
    # fault-point: before-release-finish
    reset_admin demo-reset-finish || refuse "$1; release incomplete, journal kept; rerun reset"
    refuse "$1; database and files unchanged"
}
restart_recorded() {
    # The journal's service list decides, so a rerun restores what the first run stopped.
    output=$(reset_admin demo-reset-services) || return 1
    services=$(last_line "$output")
    if [ -n "$services" ]; then
        # shellcheck disable=SC2086
        compose up -d --wait --wait-timeout 120 $services
    fi
}
stay_fenced() {
    refuse "$1; past the point of no return, journal kept; resolve it and rerun reset"
}
quiesce() {
    # $1 is the failure action: release_reset before the destructive point, else stay_fenced.
    on_failure=$1
    compose stop api workflow workflow-worker sync-worker frontend || "$on_failure" "services did not stop"
    # fault-point: step-3-stopped
    quiet_check || "$on_failure" "another writer is running"
    # fault-point: step-3
    reset_admin demo-reset-fence || "$on_failure" "database fence"
    # fault-point: step-4
    count=$(evidence_count) || "$on_failure" "evidence count failed"
    # fault-point: step-5-counted
    if [ "$plan" = "remove" ]; then
        REMOVE_FILES=1
    elif [ "$count" != "0" ]; then
        evidence_prepare || "$on_failure" "$count evidence files exist; attribution failed"
        REMOVE_FILES=1
    fi
    quiet_check || "$on_failure" "another writer is running"
    # fault-point: step-5
}
replace_database() {
    if [ "${REMOVE_FILES:-0}" = "1" ]; then
        reset_admin demo-reset-mark-removing || stay_fenced "file journal"
        # fault-point: before-file-removal
        evidence_remove || stay_fenced "file removal"
        # fault-point: after-file-removal
        count=$(evidence_count) || stay_fenced "post-removal count"
        [ "$count" = "0" ] || stay_fenced "unexpected files after removal"
        quiet_check || stay_fenced "writer after file removal"
    fi
    reset_admin demo-reset-mark-replacing || stay_fenced "journal"
    # fault-point: step-6
    reset_admin demo-reset-create || stay_fenced "replacement database"
    # fault-point: step-7
    reset_admin demo-reset-drop || stay_fenced "dropping the old database"
    # fault-point: step-8
    rename_and_continue
}
rename_and_continue() {
    reset_admin demo-reset-rename || stay_fenced "renaming the replacement"
    # fault-point: step-9
    mark_and_postcheck
}
mark_and_postcheck() {
    reset_admin demo-reset-mark-replaced || stay_fenced "journal"
    postcheck
}
postcheck() {
    # A rerun can arrive here after services restarted, so stop them before checking again.
    compose stop api workflow workflow-worker sync-worker frontend || stay_fenced "services did not stop"
    # fault-point: step-10-marked
    count=$(evidence_count) || stay_fenced "evidence count failed"
    [ "$count" = "0" ] || stay_fenced "$count evidence files appeared; no login has access"
    quiet_check || stay_fenced "another writer is running; no login has access"
    # fault-point: step-10
    reset_admin demo-reset-initialize || stay_fenced "initialization"
    # fault-point: step-11
    restart_recorded || stay_fenced "restarting services"
    # fault-point: step-12-started
    reset_admin demo-reset-finish || stay_fenced "journal"
    printf 'Reset complete: %s is empty, marked and migrated. Run setup to create the owners.\n' "$DATABASE"
}
cmd_reset() {
    [ ! -L "$CONFIG_DIR" ] && [ -d "$CONFIG_DIR" ] || refuse "private claim"
    [ ! -e "$CONFIG_DIR/.env.database-compose.json" ] || refuse "ordinary profile"
    [ -f "$CONFIG_DIR/demo-claim.json" ] || refuse "private claim"
    check_docker
    acquire_lock
    compose up -d --wait --wait-timeout 120 postgres
    # fault-point: step-1-started
    output=$(reset_admin demo-reset-check) || refuse "target proof"
    plan=$(last_line "$output")
    # fault-point: step-1
    case "$plan" in
        start)
            recorded=$(restartable_running) || refuse "service listing"
            reset_admin demo-reset-begin "$recorded" || refuse "journal"
            # fault-point: step-2
            quiesce release_reset
            replace_database ;;
        quiesce)
            quiesce release_reset
            replace_database ;;
        remove)
            quiesce stay_fenced
            replace_database ;;
        redo)
            quiesce stay_fenced
            replace_database ;;
        rename) rename_and_continue ;;
        postcheck) postcheck ;;
        *) refuse "unknown reset state" ;;
    esac
}

case "$ACTION" in
    setup) cmd_setup ;;
    accounts) cmd_accounts ;;
    files) cmd_files ;;
    status) cmd_status ;;
    down) cmd_down ;;
    reset) cmd_reset ;;
esac
