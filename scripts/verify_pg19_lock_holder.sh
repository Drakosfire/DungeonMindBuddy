#!/usr/bin/env bash
# Opt-in synthetic integration check; it never connects to an existing database.
set -Eeuo pipefail
umask 077
[[ ${DMB_PG19_DISPOSABLE_HOLDER_TEST:-} == 1 ]] || { echo 'Set DMB_PG19_DISPOSABLE_HOLDER_TEST=1 for the isolated Docker test.' >&2; exit 2; }
image=${DMB_PG19_RECOVERY_IMAGE:-}
[[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo 'Set DMB_PG19_RECOVERY_IMAGE to an exact local recovery image ID.' >&2; exit 2; }
[[ $(docker image inspect --format '{{.Id}}' "$image") == "$image" ]]
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
token="pg19holderprobe$(cat /proc/sys/kernel/random/uuid | tr -d -)"; net="$token-net"
cleanup() {
 local id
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
if docker network inspect "$net" >/dev/null 2>&1; then echo network_collision >&2; exit 1; fi
docker network create --internal --label "buddy.pg19.test=$token" "$net" >/dev/null
for major in 16 19; do
 if [ "$major" = 16 ]; then server='postgres:16@sha256:f1c3376c26f2609ab9f29f71f824103fe2fcd8ee0346485cb6122a4f93df6f94'; mount=/var/lib/postgresql/data; else server='postgres@sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e'; mount=/var/lib/postgresql; fi
 name="$token-pg$major"; volume=$(docker volume create --label "buddy.pg19.test=$token")
 docker run -d --rm --pull never --name "$name" --label "buddy.pg19.test=$token" --network "$net" --network-alias "pg$major" --cpus .75 --memory 768m --mount "type=volume,src=$volume,dst=$mount" -e POSTGRES_HOST_AUTH_METHOD=trust "$server" postgres -c max_prepared_transactions=10 >/dev/null
 for i in $(seq 1 90); do if docker exec "$name" pg_isready -U postgres -d postgres >/dev/null 2>&1; then break; fi; if [ "$i" = 90 ]; then echo not_ready >&2; exit 43; fi; sleep 1; done
done
docker run --rm -i --pull never --label "buddy.pg19.test=$token" --network "$net" --cpus .5 --memory 512m -e PYTHONPATH=/guard --mount "type=bind,src=$root/deploy/production/pg19-cutover-program/lock_holder.py,dst=/guard/lock_holder.py,readonly" --entrypoint /app/.venv/bin/python "$image" - pg16 pg19 < "$root/tests/fixtures/pg19_lock_holder_probe.py"
