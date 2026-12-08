#!/usr/bin/env bash
# Opt-in test using isolated Docker databases only; never connects to an existing database.
set -Eeuo pipefail
umask 077
[[ ${DMB_PG19_DISPOSABLE_BACKUP_TEST:-} == 1 ]] || { echo 'Set DMB_PG19_DISPOSABLE_BACKUP_TEST=1 for the isolated Docker test.' >&2; exit 2; }
recovery=${DMB_PG19_RECOVERY_IMAGE:-}
[[ "$recovery" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo 'Set DMB_PG19_RECOVERY_IMAGE to an exact local recovery image ID.' >&2; exit 2; }
[[ $(docker image inspect --format '{{.Id}}' "$recovery") == "$recovery" ]]
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P); token="pg19autovac-$(cat /proc/sys/kernel/random/uuid)"; net="$token-net"
cleanup() {
 while read -r id; do
  [ -z "$id" ] && continue
  [ "$(docker inspect -f '{{index .Config.Labels "buddy.pg19.test"}}' "$id")" = "$token" ] && docker rm -f "$id" >/dev/null
 done < <(docker ps -aq --filter "label=buddy.pg19.test=$token")
 if [ "$(docker network inspect -f '{{index .Labels "buddy.pg19.test"}}' "$net" 2>/dev/null || :)" = "$token" ]; then docker network rm "$net" >/dev/null; fi
 while read -r id; do
  [ -z "$id" ] && continue
  [ "$(docker volume inspect -f '{{index .Labels "buddy.pg19.test"}}' "$id")" = "$token" ] && docker volume rm "$id" >/dev/null
 done < <(docker volume ls -q --filter "label=buddy.pg19.test=$token")
}
trap cleanup EXIT
printf 'token=%s\n' "$token"
docker network create --internal --label "buddy.pg19.test=$token" "$net" >/dev/null
for major in 16 19; do
 if [ "$major" = 16 ]; then image='postgres:16@sha256:f1c3376c26f2609ab9f29f71f824103fe2fcd8ee0346485cb6122a4f93df6f94'; mount=/var/lib/postgresql/data; else image='postgres@sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e'; mount=/var/lib/postgresql; fi
 volume=$(docker volume create --label "buddy.pg19.test=$token"); name="$token-pg$major"
 docker run -d --rm --pull never --name "$name" --label "buddy.pg19.test=$token" --network "$net" --network-alias "pg$major" --mount "type=volume,src=$volume,dst=$mount" -e POSTGRES_HOST_AUTH_METHOD=trust "$image" postgres -c autovacuum_naptime=1s -c autovacuum_vacuum_threshold=1 -c autovacuum_vacuum_scale_factor=0 -c autovacuum_analyze_threshold=1 -c autovacuum_analyze_scale_factor=0 >/dev/null
 for i in $(seq 1 90); do docker exec "$name" pg_isready -U postgres -d postgres >/dev/null 2>&1 && break; [ "$i" != 90 ] || exit 1; sleep 1; done
 docker run --rm -i --pull never --label "buddy.pg19.test=$token" --network "$net" -e PYTHONPATH=/guard --mount "type=bind,src=$root/deploy/production/pg19-cutover-program,dst=/guard,readonly" --entrypoint /app/.venv/bin/python "$recovery" - "pg$major" < "$root/tests/fixtures/pg19_autovacuum_probe.py"
done
