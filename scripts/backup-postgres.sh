#!/bin/sh
set -eu
umask 077
days=${BACKUP_RETENTION_DAYS:-14}
case "$days" in ''|*[!0-9]*) echo "Invalid retention" >&2; exit 1;; esac
[ "$days" -ge 1 ] && [ "$days" -le 365 ] || exit 1
mkdir -p /backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
tmp=$(mktemp /backups/.warimara-XXXXXX)
trap 'rm -f "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
pg_dump --format=custom --no-owner --no-privileges --file="$tmp"
pg_restore --list "$tmp" >/dev/null
suffix=${tmp##*-}
mv "$tmp" "/backups/warimara-$stamp-$suffix.dump"
find /backups -maxdepth 1 -type f -name 'warimara-*.dump' -mtime +"$days" -exec rm -f {} \;
echo "PostgreSQL backup verified (archive listing): $stamp"
