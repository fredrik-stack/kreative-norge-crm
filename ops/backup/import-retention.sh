#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
BACKUP_MODULE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=ops/backup/lib.sh
source "$BACKUP_MODULE_DIR/lib.sh"

mode="${1:-check}"
case "$mode" in
    init|check|run|recover|export|restore-check) ;;
    *) backup_die "unknown retention mode" ;;
esac
if [ "$mode" = restore-check ]; then exec 3<&0; fi
exec </dev/null
backup_load_config
[ "$BACKUP_ENVIRONMENT" = staging ] || backup_die "staging only"
[ "$mode" = restore-check ] || backup_acquire_lock
backup_repository_preflight
scratch="$(mktemp -d "$WORK_ROOT/retention.XXXXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
prefix=kn-import-erasure-staging-v1
history=/var/lib/kreative-norge-import-erasure
control() { "$PYTHON_BIN" "$BACKUP_MODULE_DIR/import_history.py" "$@"; }
head_name(){
    backup_borg list --json --glob-archives "$prefix-*" "$BORG_REPOSITORY" | control latest
}
append_checkpoint(){
    local name="$1" file="$2"
    backup_borg create --compression zstd,6 "$BORG_REPOSITORY::$name" - <"$file"
    [ "$(head_name)" = "$name" ] || backup_die "history generation mismatch"
    backup_borg extract --stdout "$BORG_REPOSITORY::$name" stdin >"$scratch/readback"
    cmp -s "$file" "$scratch/readback" || backup_die "off-site verification failed"
}
latest="$(head_name)"
if [ "$latest" = NONE ]; then
    [ "$mode" = init ] || backup_die "no authoritative history"
    [ ! -L "$history" ] || backup_die "unsafe history root"
    [ ! -e "$history" ] || [ -d "$history" ] || backup_die "expected history directory"
    install -d -o root -g root -m 0700 "$history"
    control pack "$history" >"$scratch/initial"
    [ "$(cat "$scratch/initial")" = '{}' ] || backup_die "cannot initialize over existing history"
    backup_select_compose
    count="$(backup_compose_exec "$API_SERVICE" python manage.py shell -c 'from crm.models import ImportJob, ImportErasureReceipt; print(ImportJob.objects.filter(workflow_version=2).count()+ImportErasureReceipt.objects.count())')"
    [ "$count" = 0 ] || backup_die "initialize before first upload only"
    append_checkpoint "$prefix-000000000000-sealed" "$scratch/initial"
    echo IMPORT_HISTORY_INITIALIZED
    exit
fi
[[ "$latest" =~ ^kn-import-erasure-staging-v1-([0-9]{12})-(pending|sealed)$ ]] || backup_die "invalid erasure archive"
number=$((10#${BASH_REMATCH[1]}))
state="${BASH_REMATCH[2]}"
backup_borg extract --stdout "$BORG_REPOSITORY::$latest" stdin >"$scratch/anchor"
if [ "$state" = pending ]; then
    [ "$mode" = recover ] || backup_die "retention interrupted, no restore release"
else
    [ "$mode" != recover ] || backup_die "no pending operation"
fi
if [ "$mode" = restore-check ]; then
    control restore-check "$scratch/anchor" <&3 >/dev/null
    exit
fi
if [ "$mode" = export ]; then
    [ "$#" = 2 ] || backup_die "provide an isolated, new destination"
    control unpack "$scratch/anchor" "$2"
    exit
fi
[ "$mode" != init ] || backup_die "history already exists"
[ "$(stat -c '%u:%g:%a' "$history")" = 0:0:700 ] || backup_die "unsafe history permissions"
backup_select_compose
api="$("${BACKUP_COMPOSE[@]}" ps -q "$API_SERVICE")"
[ -n "$api" ] || backup_die "expected running API"
image="$(docker inspect --format '{{.Image}}' "$api")"
pin="$(docker exec "$api" python manage.py shell -c 'from django.conf import settings; print(settings.IMPORT_WORKER_DATABASE_IDENTITY)')"
[[ "$pin" =~ ^postgresql:[0-9]+:crm_db$ ]] || backup_die "missing staging database pin"
operator=kn-import-retention
[ -z "$(docker ps -aq --filter "name=^/${operator}$")" ] || backup_die "previous operator exists"
[ "$(findmnt -n -o FSTYPE -T /run/kreative-norge-import-previews)" = tmpfs ] || backup_die "missing tmpfs"
operate(){
    docker run --name "$operator" --rm -e IMPORT_WORKER_ENVIRONMENT=staging --pull=never --network "container:$api" --volumes-from "$api" \
      --env-file "$COMPOSE_ENV_FILE" -e DB_HOST=db -e DB_PORT=5432 -e "IMPORT_PRIVATE_ROOT=$IMPORT_PRIVATE_ROOT" \
      --mount "type=bind,src=$history,dst=/run/kn-import-history" \
      "$image" python manage.py maintain_imports "$@" --history /run/kn-import-history --database-identity "$pin"
}
if [ "$mode" = recover ]; then
    mv "$scratch/anchor" "$scratch/pending"
    control resume "$scratch/pending" "$history" "$scratch/anchor"
    operate recover >"$scratch/result"
else
    digest="$(control compare "$scratch/anchor" "$history")"
    operate check >"$scratch/check"
    if [ "$mode" = check ]; then echo IMPORT_HISTORY_VERIFIED; exit; fi
    due="$("$PYTHON_BIN" -c 'import json,sys; print(int(json.load(sys.stdin)["expired"]))' <"$scratch/check")"
    if [ "$due" = 0 ]; then
        # Also retire old database receipts. No working data can expire on this path.
        operate notify --history-digest "$digest"
        exit
    fi
    number=$((number+1))
    selection="$(control prepare "$scratch/anchor" "$scratch/check" "$scratch/pending")"
    append_checkpoint "$(printf '%s-%012d-pending' "$prefix" "$number")" "$scratch/pending"
    operate apply --selection-digest "$selection" --history-digest "$digest" >"$scratch/result"
fi
control pack "$history" "$scratch/anchor" >"$scratch/new"
control settled "$scratch/pending" "$scratch/new"
recorded="$("$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["history_digest"])' <"$scratch/result")"
[ "$(control digest "$scratch/new")" = "$recorded" ] || backup_die "postcondition mismatch"
append_checkpoint "$(printf '%s-%012d-sealed' "$prefix" "$((number+1))")" "$scratch/new"
echo IMPORT_HISTORY_VERIFIED
