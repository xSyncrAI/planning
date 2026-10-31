#!/bin/sh
# Remove only recognizable, unused legacy verification profiles in this checkout.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

# Preserve credentials if Docker cannot establish whether resources still use them.
containers=$(docker ps -aq 2>/dev/null) || {
    printf 'Skipping old test-profile cleanup: Docker inventory unavailable.\n'
    exit 0
}
volumes=$(docker volume ls --format '{{.Name}}' 2>/dev/null) || {
    printf 'Skipping old test-profile cleanup: volume inventory unavailable.\n'
    exit 0
}
# Legacy profiles did not record their project names. Keep all of them if any
# verification volume remains, including volumes belonging to stopped projects.
case "$volumes" in
    *xsyncrai-check-*|*xsyncrai-launcher-check-*)
        printf 'Keeping old test profiles: verification volumes still exist.\n'
        exit 0 ;;
esac
mounts=''
for container in $containers; do
    sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$container" 2>/dev/null) || {
        printf 'Skipping old test-profile cleanup: container inspection unavailable.\n'
        exit 0
    }
    mounts="$mounts
$sources"
done
active="${SYNCRAI_CONFIG_DIR:-$ROOT/.env.compose}"
if [ -d "$active" ]; then active=$(CDPATH= cd -- "$active" && pwd -P); fi
for folder in "$ROOT"/.env.compose-check.*; do
    [ -d "$folder" ] && [ ! -L "$folder" ] || continue
    [ -f "$folder/verification" ] && [ ! -L "$folder/verification" ] || continue
    physical=$(CDPATH= cd -- "$folder" && pwd -P)
    [ "$physical" != "$active" ] || continue
    in_use=0
    while IFS= read -r source; do
        case "$source" in
            "$physical"|"$physical"/*|"$folder"|"$folder"/*) in_use=1 ;;
        esac
    done <<MOUNTS
$mounts
MOUNTS
    [ "$in_use" -eq 0 ] || continue
    # Refuse folders containing anything other than the known generated files.
    recognized=1
    for entry in "$folder"/* "$folder"/.[!.]* "$folder"/..?*; do
        [ -e "$entry" ] || [ -L "$entry" ] || continue
        if [ -L "$entry" ] || [ ! -f "$entry" ]; then recognized=0; break; fi
        case "${entry##*/}" in
            .env.database-compose.json|app.json|auth.json|client.json|evaluator.json|postgres-password|sync.json|verification|workflow.json) ;;
            *) recognized=0; break ;;
        esac
    done
    [ "$recognized" -eq 1 ] || continue
    rm -rf -- "$folder"
    printf 'Removed unused test profile: %s\n' "${folder##*/}"
done
