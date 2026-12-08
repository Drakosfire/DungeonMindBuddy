#!/usr/bin/env bash
# Isolated synthetic PostgreSQL 16/19 benchmark and logical rollback probe.
set -Eeuo pipefail

pg16_image='postgres:16@sha256:f1c3376c26f2609ab9f29f71f824103fe2fcd8ee0346485cb6122a4f93df6f94'
pg19_image='postgres@sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e'
name16="codex-pgbench16-$$"
name19="codex-pgbench19-$$"
network_name="codex-pgbench-net-$$"
run_token="$(python3 -c 'import uuid; print(uuid.uuid4())')"
scale=12
app_rows=1000
app_rows_explicit=0
tmpfs_size=8g
sample_duration=30
sustained_duration=300
repeats='1 2 3'
client_levels='1 8 32'
repository_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
app_image=''
app_image_ref=''
app_image_id='not-run'
app_package_source_verified=0
engine_only=0
smoke=0

usage() {
  cat >&2 <<'EOF'
usage: scripts/benchmark_postgres_major_transition.sh [--smoke]
       [--app-image IMAGE | --engine-only]
       [--pgbench-scale N] [--app-rows N] [--tmpfs-size Ng|Nm]
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --smoke)
      smoke=1
      shift
      ;;
    --app-image)
      if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        echo '--app-image requires a locally available Buddy image' >&2
        exit 2
      fi
      app_image=$2
      shift 2
      ;;
    --engine-only)
      engine_only=1
      shift
      ;;
    --pgbench-scale)
      if [ "$#" -lt 2 ] || ! [[ "$2" =~ ^[1-9][0-9]*$ ]]; then
        echo '--pgbench-scale requires a positive integer' >&2
        exit 2
      fi
      scale=$2
      shift 2
      ;;
    --app-rows)
      if [ "$#" -lt 2 ] || ! [[ "$2" =~ ^[1-9][0-9]{0,4}$ ]]; then
        echo '--app-rows must be an integer from 32 through 50000' >&2
        exit 2
      fi
      if (( $2 < 32 || $2 > 50000 )); then
        echo '--app-rows must be an integer from 32 through 50000' >&2
        exit 2
      fi
      app_rows=$2
      app_rows_explicit=1
      shift 2
      ;;
    --tmpfs-size)
      if [ "$#" -lt 2 ] || ! [[ "$2" =~ ^[1-9][0-9]*[mMgG]$ ]]; then
        echo '--tmpfs-size requires a positive size such as 8g or 8192m' >&2
        exit 2
      fi
      tmpfs_size=$2
      shift 2
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      usage
      exit 2
      ;;
  esac
done
if [ "$smoke" -eq 1 ]; then
  sample_duration=5
  sustained_duration=0
  repeats='1'
  client_levels='1 8'
  if [ "$app_rows_explicit" -eq 0 ]; then app_rows=128; fi
fi
if [ "$engine_only" -eq 1 ] && [ -n "$app_image" ]; then
  echo 'choose either --app-image or --engine-only' >&2
  exit 2
fi
if [ "$engine_only" -eq 0 ] && [ -z "$app_image" ]; then
  echo 'provide --app-image for app-service qualification, or select --engine-only explicitly' >&2
  exit 2
fi
if [ -n "${DOCKER_HOST-}" ] || [ -n "${DOCKER_CONTEXT-}" ]; then
  echo 'Refusing Docker host/context overrides; select the local Docker context.' >&2
  exit 2
fi
docker_endpoint="$(docker context inspect "$(docker context show)" --format '{{.Endpoints.docker.Host}}')"
case "$docker_endpoint" in
  unix://*) ;;
  *) echo 'Refusing a nonlocal Docker endpoint.' >&2; exit 2 ;;
esac
for image_ref in "$pg16_image" "$pg19_image"; do
  image_info="$(docker image inspect "$image_ref" --format '{{.Id}} {{.Os}}/{{.Architecture}}')" || {
    printf 'Pinned PostgreSQL image is not available locally: %s\n' "$image_ref" >&2
    exit 2
  }
  printf 'postgres_image=%s image=%s\n' "$image_ref" "$image_info"
done
if [ -n "$app_image" ]; then
  app_image_id="$(docker image inspect "$app_image" --format '{{.Id}}')" || {
    printf 'Buddy benchmark image is not available locally: %s\n' "$app_image" >&2
    exit 2
  }
  app_image_ref=$app_image
  app_image=$app_image_id
  if [ -n "$(git -C "$repository_root" status --porcelain -- src/application_state)" ]; then
    echo 'Refusing an image comparison with a modified application-state source tree' >&2
    exit 2
  fi
  python3 - "$repository_root" "$app_image_id" <<'PY'
import hashlib
import io
import json
import subprocess
import sys
import tarfile

root, image = sys.argv[1:]
archive = subprocess.check_output(['git', '-C', root, 'archive', 'HEAD', 'src/application_state'])
manifest = {}
with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
    for member in stream:
        if member.isfile() and member.name.endswith(('.py', '.ini', '.mako')):
            manifest[member.name.removeprefix('src/application_state/')] = hashlib.sha256(stream.extractfile(member).read()).hexdigest()
if not manifest:
    raise SystemExit('application-state source manifest is empty')
script = '''import application_state,hashlib,json,pathlib,sys
root=pathlib.Path(application_state.__file__).parent
paths=json.load(sys.stdin)
print(json.dumps({p:hashlib.sha256((root/p).read_bytes()).hexdigest() if (root/p).is_file() else None for p in paths},sort_keys=True))'''
result = subprocess.run(['docker', 'run', '--rm', '-i', '--network', 'none', '--entrypoint', 'python', image, '-c', script], input=json.dumps(manifest), text=True, capture_output=True, check=True)
actual = json.loads(result.stdout)
different = [path for path, digest in manifest.items() if actual.get(path) != digest]
if different:
    raise SystemExit(f'application-state image/source mismatch: {len(different)} files; first: {different[:5]}')
print(f'application_state_image_source_files_verified={len(manifest)}')
PY
  app_package_source_verified=1
fi

for container_name in "$name16" "$name19"; do
  if docker container inspect "$container_name" >/dev/null 2>&1; then
    printf 'Refusing to reuse existing container %s\n' "$container_name" >&2
    exit 1
  fi
done
if docker network inspect "$network_name" >/dev/null 2>&1; then
  printf 'Refusing to reuse existing network %s\n' "$network_name" >&2
  exit 1
fi

mkdir -p "$repository_root/out"
result_dir="$(mktemp -d "$repository_root/out/postgres-major.XXXXXXXX")"
client_logs_dir="$result_dir/client-logs"
mkdir "$client_logs_dir"
chmod 700 "$result_dir" "$client_logs_dir"
printf 'result_dir=%s\n' "$result_dir"
exec > >(tee -a "$result_dir/run.log") 2>&1
pgbench_results_file="$result_dir/pgbench-results.tsv"
app_results_file="$result_dir/app-results.jsonl"
conversation_results_file="$result_dir/conversation-results.jsonl"
contention_results_file="$result_dir/contention-results.jsonl"
timing_results_file="$result_dir/transfer-timings.tsv"
parity_results_file="$result_dir/restore-parity.tsv"
buddy_git_revision="$(git -C "$repository_root" rev-parse HEAD)"
if [ -n "$(git -C "$repository_root" status --porcelain)" ]; then buddy_source_dirty=1; else buddy_source_dirty=0; fi
production_dockerfile_sha256="$(sha256sum "$repository_root/Dockerfile.production" | cut -d ' ' -f1)"
benchmark_script_sha256="$(sha256sum "$repository_root/scripts/benchmark_postgres_major_transition.sh" | cut -d ' ' -f1)"
app_driver_sha256="$(sha256sum "$repository_root/scripts/benchmark_application_state_service.py" | cut -d ' ' -f1)"
summary_script_sha256="$(sha256sum "$repository_root/scripts/summarize_postgres_major_benchmark.py" | cut -d ' ' -f1)"
restore_adapter_sha256="$(sha256sum "$repository_root/scripts/postgres_major_restore_sql.py" | cut -d ' ' -f1)"
printf 'engine\tmode\tclients\trepeat\tduration_seconds\ttps\tavg_latency\tp50_ms\tp95_ms\tlatency_samples\tfailed_transactions\n' > "$pgbench_results_file"
: > "$app_results_file"
: > "$conversation_results_file"
: > "$contention_results_file"
printf 'event\tdump_ms\trestore_ms\tdump_bytes\tdump_sha256\n' > "$timing_results_file"
printf 'dataset\tsource_major\ttarget_major\tresult\tfingerprint\n' > "$parity_results_file"
python3 - "$result_dir/run-metadata.json" "$smoke" "$engine_only" "$scale" "$app_rows" "$tmpfs_size" "$pg16_image" "$pg19_image" "$app_image_id" "$buddy_git_revision" "$buddy_source_dirty" "$production_dockerfile_sha256" "$benchmark_script_sha256" "$app_driver_sha256" "$summary_script_sha256" "$app_package_source_verified" "$restore_adapter_sha256" <<'PY'
import json
import sys
from pathlib import Path

keys = (
    'smoke', 'engine_only', 'pgbench_scale', 'app_rows', 'tmpfs_size',
    'pg16_image', 'pg19_image', 'buddy_image_id', 'buddy_git_revision',
    'buddy_source_dirty', 'production_dockerfile_sha256',
    'benchmark_script_sha256', 'app_driver_sha256', 'summary_script_sha256', 'app_package_source_verified', 'restore_adapter_sha256',
)
values = sys.argv[2:]
metadata = {key: value for key, value in zip(keys, values)}
for key in ('smoke', 'engine_only', 'buddy_source_dirty', 'app_package_source_verified'):
    metadata[key] = metadata[key] == '1'
for key in ('pgbench_scale', 'app_rows'):
    metadata[key] = int(metadata[key])
Path(sys.argv[1]).write_text(json.dumps(metadata, sort_keys=True, indent=2) + '\n', encoding='utf-8')
PY
container16_id=''
container19_id=''
network_id=''
app_db='buddy_pg_major_benchmark'
app_run_id=''
app_rollback_failed=0
app_rollback_dump_ms='NA'
app_rollback_restore_ms='NA'
stats_pid=''
host_stats_pid=''
resource_file="$result_dir/docker-resource-samples.log"
host_resource_file="$result_dir/host-resource-samples.log"
cleanup() {
  local failed=0 actual_owner
  set +e
  if [ -n "$stats_pid" ]; then
    kill "$stats_pid" >/dev/null 2>&1
    wait "$stats_pid" >/dev/null 2>&1
    stats_pid=''
  fi
  if [ -n "$host_stats_pid" ]; then
    kill "$host_stats_pid" >/dev/null 2>&1
    wait "$host_stats_pid" >/dev/null 2>&1
    host_stats_pid=''
  fi
  for container_name in "$name16" "$name19"; do
    if docker container inspect "$container_name" >/dev/null 2>&1; then
      actual_owner="$(docker container inspect "$container_name" --format '{{index .Config.Labels "codex.run"}}')"
      if [ "$actual_owner" = "$run_token" ]; then
        docker rm -f "$container_name" >/dev/null 2>&1 || failed=1
      else
        printf 'Refusing to remove container with unexpected owner: %s\n' "$container_name" >&2
        failed=1
      fi
    fi
  done
  if docker network inspect "$network_name" >/dev/null 2>&1; then
    actual_owner="$(docker network inspect "$network_name" --format '{{index .Labels "codex.run"}}')"
    if [ "$actual_owner" = "$run_token" ]; then
      docker network rm "$network_name" >/dev/null 2>&1 || failed=1
    else
      printf 'Refusing to remove network with unexpected owner: %s\n' "$network_name" >&2
      failed=1
    fi
  fi
  for container_name in "$name16" "$name19"; do
    if docker container inspect "$container_name" >/dev/null 2>&1; then
      printf 'Benchmark container remains after cleanup: %s\n' "$container_name" >&2
      failed=1
    fi
  done
  if docker network inspect "$network_name" >/dev/null 2>&1; then
    printf 'Benchmark network remains after cleanup: %s\n' "$network_name" >&2
    failed=1
  fi
  set -e
  return "$failed"
}
trap 'exit 130' INT
trap 'exit 143' TERM
on_exit() { local status=$?; trap - EXIT; cleanup || status=1; exit "$status"; }
trap on_exit EXIT

network_id="$(docker network create --internal --label codex.goal=postgres19-upgrade --label codex.owner=codex-thread --label "codex.run=$run_token" "$network_name")"
container16_id="$(docker run -d --rm --name "$name16" --label codex.goal=postgres19-upgrade --label codex.owner=codex-thread --label "codex.run=$run_token" --network "$network_name" --network-alias pg16 --tmpfs "/var/lib/postgresql/data:rw,noexec,nosuid,size=$tmpfs_size" -e POSTGRES_USER=bench -e POSTGRES_PASSWORD=benchmark-only -e POSTGRES_DB=bench "$pg16_image" postgres -c shared_buffers=128MB -c max_connections=100 -c work_mem=4MB -c effective_cache_size=4GB -c maintenance_work_mem=64MB)"
container19_id="$(docker run -d --rm --name "$name19" --label codex.goal=postgres19-upgrade --label codex.owner=codex-thread --label "codex.run=$run_token" --network "$network_name" --network-alias pg19 --tmpfs "/var/lib/postgresql:rw,noexec,nosuid,size=$tmpfs_size" -e POSTGRES_USER=bench -e POSTGRES_PASSWORD=benchmark-only -e POSTGRES_DB=bench "$pg19_image" postgres -c shared_buffers=128MB -c max_connections=100 -c work_mem=4MB -c effective_cache_size=4GB -c maintenance_work_mem=64MB)"

client() {
  docker run --rm -i --user "$(id -u):$(id -g)" --network "$network_name" -v "$client_logs_dir:/bench" -e PGPASSWORD=benchmark-only "$pg19_image" "$@"
}
client16() {
  docker run --rm -i --user "$(id -u):$(id -g)" --network "$network_name" -v "$client_logs_dir:/bench" -e PGPASSWORD=benchmark-only "$pg16_image" "$@"
}
app_client() {
  local host=$1
  shift
  docker run --rm --read-only --network "$network_name" \
    --sysctl net.ipv4.tcp_tw_reuse=1 \
    --tmpfs /tmp:rw,noexec,nosuid,size=64m \
    -v "$repository_root/scripts/benchmark_application_state_service.py:/benchmark.py:ro" \
    -e "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL=postgresql://bench:benchmark-only@$host:5432/$app_db" \
    -e DMB_PG_MAJOR_BENCHMARK_WRITE_OK=1 \
    -e "DMB_PG_MAJOR_BENCHMARK_RUN_ID=$app_run_id" \
    -e PYTHONPATH=/app \
    -e PYTHONDONTWRITEBYTECODE=1 \
    --entrypoint python "$app_image" /benchmark.py "$@"
}

run_conversation_case() {
  local engine=$1 host=$2 clients=$3 repeat=$4 iterations=10 log_file verify_file start_fingerprint
  if [ "$smoke" -eq 1 ]; then iterations=1; fi
  log_file="$result_dir/conversation-$engine-c$clients-r$repeat.log"
  verify_file="$result_dir/conversation-$engine-start-c$clients-r$repeat.json"
  restore_app_baseline "$engine"
  app_client "$host" verify > "$verify_file" 2>&1 || { cat "$verify_file" >&2; exit 1; }
  start_fingerprint="$(json_fingerprint "$verify_file")"
  if [ "$start_fingerprint" != "$app_fingerprint16" ]; then
    printf 'Conversation starting fixture differs from baseline: engine=%s clients=%s repeat=%s\n' "$engine" "$clients" "$repeat" >&2
    exit 1
  fi
  mark_resource "conversation_start engine=$engine clients=$clients repeat=$repeat"
  if ! app_client "$host" conversation --clients "$clients" --iterations "$iterations" > "$log_file" 2>&1; then
    cat "$log_file" >&2
    exit 1
  fi
  cat "$log_file"
  python3 - "$log_file" "$conversation_results_file" "$repeat" <<'PY'
import json
import sys
from pathlib import Path
result = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if result.get('event') != 'conversation_benchmark' or result.get('errors'):
    raise SystemExit('invalid conversation benchmark output')
result['repeat'] = int(sys.argv[3])
with Path(sys.argv[2]).open('a', encoding='utf-8') as stream:
    stream.write(json.dumps(result, sort_keys=True) + '\n')
PY
  mark_resource "conversation_end engine=$engine clients=$clients repeat=$repeat"
}

run_contention_case() {
  local engine=$1 host=$2 repeat=$3 rounds=10 log_file verify_file start_fingerprint
  if [ "$smoke" -eq 1 ]; then rounds=1; fi
  log_file="$result_dir/contention-$engine-r$repeat.log"
  verify_file="$result_dir/contention-$engine-start-r$repeat.json"
  restore_app_baseline "$engine"
  app_client "$host" verify > "$verify_file" 2>&1 || { cat "$verify_file" >&2; exit 1; }
  start_fingerprint="$(json_fingerprint "$verify_file")"
  if [ "$start_fingerprint" != "$app_fingerprint16" ]; then
    printf 'Contention starting fixture differs from baseline: engine=%s repeat=%s\n' "$engine" "$repeat" >&2
    exit 1
  fi
  mark_resource "contention_start engine=$engine repeat=$repeat"
  if ! app_client "$host" contention --rounds "$rounds" > "$log_file" 2>&1; then
    cat "$log_file" >&2
    exit 1
  fi
  cat "$log_file"
  python3 - "$log_file" "$contention_results_file" "$repeat" <<'PY'
import json
import sys
from pathlib import Path
result = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if result.get('event') != 'contention_benchmark' or result.get('errors'):
    raise SystemExit('invalid contention benchmark output')
result['repeat'] = int(sys.argv[3])
with Path(sys.argv[2]).open('a', encoding='utf-8') as stream:
    stream.write(json.dumps(result, sort_keys=True) + '\n')
PY
  mark_resource "contention_end engine=$engine repeat=$repeat"
}
create_app_database() {
  local host=$1
  client psql -h "$host" -U bench -d postgres -X -v ON_ERROR_STOP=1 \
    -c "CREATE DATABASE $app_db WITH TEMPLATE=template0 ENCODING='UTF8' LC_COLLATE='en_US.utf8' LC_CTYPE='en_US.utf8'" >/dev/null
}
wait_ready() {
  host=$1
  attempt=0
  while [ "$attempt" -lt 90 ]; do
    if client pg_isready -q -h "$host" -U bench -d bench >/dev/null 2>&1; then return 0; fi
    attempt=$((attempt + 1))
    sleep 1
  done
  docker logs "$container16_id" >&2
  docker logs "$container19_id" >&2
  return 1
}
now_ns() { date +%s%N; }
ms_between() { printf '%s' "$((($2 - $1) / 1000000))"; }
mark_resource() {
  printf '# %s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" >> "$resource_file"
  printf '# %s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" >> "$host_resource_file"
}
wait_ready pg16
wait_ready pg19
docker stats --format '{{.Name}} cpu={{.CPUPerc}} memory={{.MemUsage}} block_io={{.BlockIO}} pids={{.PIDs}}' \
  "$container16_id" "$container19_id" >> "$resource_file" 2>&1 &
stats_pid=$!
python3 - "$host_resource_file" <<'PY' &
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

destination = Path(sys.argv[1])
while True:
    cpu = next(line.split()[1:] for line in Path('/proc/stat').read_text().splitlines() if line.startswith('cpu '))
    memory = {
        fields[0].rstrip(':'): fields[1]
        for line in Path('/proc/meminfo').read_text().splitlines()
        if (fields := line.split()) and fields[0].rstrip(':') in {'MemAvailable', 'MemTotal'}
    }
    load = Path('/proc/loadavg').read_text().split()[:3]
    timestamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with destination.open('a', encoding='utf-8') as stream:
        stream.write(
            f"{timestamp} cpu_jiffies={' '.join(cpu)} "
            f"mem_available_kib={memory['MemAvailable']} "
            f"mem_total_kib={memory['MemTotal']} loadavg={' '.join(load)}\n"
        )
    time.sleep(1)
PY
host_stats_pid=$!
mark_resource 'benchmark_start'
printf 'docker_resource_samples=%s host_resource_samples=%s\n' "$resource_file" "$host_resource_file"

client pgbench --version
if ! client pgbench -i -s "$scale" -U bench -h pg16 bench > "$result_dir/init-16.log" 2>&1; then
  cat "$result_dir/init-16.log" >&2
  exit 1
fi
start_ns="$(now_ns)"
client pg_dump --format=custom --no-owner --no-privileges -h pg16 -U bench -d bench > "$result_dir/pgbench-16.dump"
dump16_ms="$(ms_between "$start_ns" "$(now_ns)")"
client16 pg_dump --format=custom --no-owner --no-privileges -h pg16 -U bench -d bench > "$result_dir/pgbench-16-client16.dump"
start_ns="$(now_ns)"
client pg_restore --exit-on-error --no-owner --no-privileges -h pg19 -U bench -d bench < "$result_dir/pgbench-16.dump"
restore19_ms="$(ms_between "$start_ns" "$(now_ns)")"

# This is an aggregate identity check across all pgbench tables, not a
# row-by-row fingerprint. APP-STATE has its own domain fingerprint checks.
identity_query="SELECT concat_ws(':', (SELECT count(*) FROM pgbench_accounts), (SELECT coalesce(sum(aid),0) FROM pgbench_accounts), (SELECT coalesce(sum(bid),0) FROM pgbench_accounts), (SELECT coalesce(sum(abalance),0) FROM pgbench_accounts), (SELECT count(*) FROM pgbench_branches), (SELECT coalesce(sum(bid),0) FROM pgbench_branches), (SELECT coalesce(sum(bbalance),0) FROM pgbench_branches), (SELECT count(*) FROM pgbench_tellers), (SELECT coalesce(sum(tid),0) FROM pgbench_tellers), (SELECT coalesce(sum(bid),0) FROM pgbench_tellers), (SELECT coalesce(sum(tbalance),0) FROM pgbench_tellers), (SELECT count(*) FROM pgbench_history), (SELECT coalesce(sum(tid),0) FROM pgbench_history), (SELECT coalesce(sum(bid),0) FROM pgbench_history), (SELECT coalesce(sum(aid),0) FROM pgbench_history), (SELECT coalesce(sum(delta),0) FROM pgbench_history))"
identity16="$(client psql -h pg16 -U bench -d bench -XAt -v ON_ERROR_STOP=1 -c "$identity_query")"
identity19="$(client psql -h pg19 -U bench -d bench -XAt -v ON_ERROR_STOP=1 -c "$identity_query")"
if [ "$identity16" != "$identity19" ]; then
  printf 'pgbench\t16\t19\tFAIL\tNA\n' >> "$parity_results_file"
  printf '16-to-19 data parity mismatch\n16=%s\n19=%s\n' "$identity16" "$identity19" >&2
  exit 1
fi
printf 'pgbench\t16\t19\tPASS\t%s\n' "$identity16" >> "$parity_results_file"
for host in pg16 pg19; do
  client psql -h "$host" -U bench -d bench -X -v ON_ERROR_STOP=1 \
    -c 'VACUUM (ANALYZE)' >/dev/null
done
printf 'shared_data=%s\n' "$identity16"
printf 'images=16:%s 19:%s\n' "$pg16_image" "$pg19_image"
printf 'host_cpus=%s host_mem_total_kib=%s host_mem_available_kib=%s loadavg=%s\n' "$(nproc)" "$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)" "$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)" "$(cut -d ' ' -f1-3 /proc/loadavg)"
docker version --format 'docker_client={{.Client.Version}} docker_server={{.Server.Version}}'
docker info --format 'docker_storage_driver={{.Driver}} docker_root={{.DockerRootDir}} docker_cpus={{.NCPU}} docker_mem_total_bytes={{.MemTotal}}'
printf 'kernel=%s\n' "$(uname -srmo)"
printf 'tmpfs_cap=%s per server internal_network=no_host_ports scale=%s app_rows=%s\n' "$tmpfs_size" "$scale" "$app_rows"
printf 'settings=shared_buffers_128MB max_connections_100 work_mem_4MB effective_cache_size_4GB maintenance_work_mem_64MB\n'
printf 'data_size_and_server_settings:\n'
settings_query="SELECT name||'='||setting||coalesce(unit,'') FROM pg_settings WHERE name = ANY(ARRAY['shared_buffers','max_connections','work_mem','effective_cache_size','maintenance_work_mem','max_locks_per_transaction','jit','default_toast_compression','autovacuum_max_parallel_workers','io_method']) ORDER BY name"
for host in pg16 pg19; do
  client psql -h "$host" -U bench -d bench -XAt -v ON_ERROR_STOP=1 -c "SELECT current_setting('server_version')||' database_bytes='||pg_database_size('bench')"
  client psql -h "$host" -U bench -d bench -XAt -v ON_ERROR_STOP=1 -c "$settings_query" | sed "s/^/$host /"
done
dump16_bytes="$(wc -c < "$result_dir/pgbench-16.dump" | tr -d ' ')"
dump16_sha256="$(sha256sum "$result_dir/pgbench-16.dump" | cut -d ' ' -f1)"
printf '16_to_19_dump_ms=%s restore_ms=%s dump_bytes=%s dump_sha256=%s\n' "$dump16_ms" "$restore19_ms" "$dump16_bytes" "$dump16_sha256"
printf 'pgbench_16_to_19\t%s\t%s\t%s\t%s\n' "$dump16_ms" "$restore19_ms" "$dump16_bytes" "$dump16_sha256" >> "$timing_results_file"

sample_p95() {
  prefix=$1
  python3 - "$client_logs_dir/$prefix" <<'PY'
from glob import glob
from math import ceil
import sys
values = []
for path in glob(sys.argv[1] + '.*'):
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            fields = line.split()
            if len(fields) >= 3 and fields[2] not in {'failed', 'skipped'}:
                values.append(float(fields[2]) / 1000.0)
if not values:
    print('NA NA 0')
else:
    values.sort()
    p50 = values[ceil(0.50 * len(values)) - 1]
    p95 = values[ceil(0.95 * len(values)) - 1]
    print(f'{p50:.6f} {p95:.6f} {len(values)}')
PY
}
run_case() {
  engine=$1
  host=$2
  mode=$3
  clients=$4
  repeat=$5
  duration=$6
  workers=$clients
  if [ "$workers" -gt 4 ]; then workers=4; fi
  mark_resource "pgbench_setup_start engine=$engine mode=$mode clients=$clients repeat=$repeat"
  reset_log="$result_dir/$engine-reset-$mode-c$clients-r$repeat.log"
  if [ "$engine" = 16 ]; then
    reset_archive="$result_dir/pgbench-16-client16.dump"
    reset_client=client16
  else
    reset_archive="$result_dir/pgbench-16.dump"
    reset_client=client
  fi
  if ! "$reset_client" pg_restore --exit-on-error --clean --if-exists --no-owner --no-privileges \
    -h "$host" -U bench -d bench < "$reset_archive" > "$reset_log" 2>&1; then
    cat "$reset_log" >&2
    exit 1
  fi
  client psql -h "$host" -U bench -d bench -X -v ON_ERROR_STOP=1 \
    -c 'VACUUM ANALYZE pgbench_accounts' \
    -c 'ANALYZE pgbench_branches, pgbench_tellers, pgbench_history' >/dev/null
  log_file="$result_dir/$engine-$mode-c$clients-r$repeat.log"
  arguments=(pgbench -M prepared -n -T "$duration" -c "$clients" -j "$workers" -P 30 --exit-on-abort --failures-detailed --verbose-errors -U bench -h "$host")
  if [ "$mode" = read-only ]; then arguments+=(-S); fi
  if [ "$repeat" != warmup ]; then
    prefix="$engine-$mode-c$clients-r$repeat"
    arguments+=(--log --sampling-rate=0.002 --log-prefix="/bench/$prefix")
  else
    prefix=''
  fi
  mark_resource "pgbench_start engine=$engine mode=$mode clients=$clients repeat=$repeat"
  if client "${arguments[@]}" bench > "$log_file" 2>&1; then
    tps="$(awk -F ' = ' '/^tps =/ { print $2 }' "$log_file")"
    latency="$(awk -F ' = ' '/^latency average/ { print $2 }' "$log_file")"
    failures="$(awk -F ': ' '/^number of failed transactions/ { print $2 }' "$log_file")"
    failure_count="${failures%% *}"
    if [ -z "$tps" ] || [ -z "$latency" ] || ! [[ "$failure_count" =~ ^[0-9]+$ ]]; then
      printf 'Could not parse complete pgbench result; retained log: %s\n' "$log_file" >&2
      cat "$log_file" >&2
      exit 1
    fi
    if [ "$failure_count" -ne 0 ]; then
      printf 'pgbench reported %s failed transactions; retained log: %s\n' "$failure_count" "$log_file" >&2
      cat "$log_file" >&2
      exit 1
    fi
    if [ -n "$prefix" ]; then read -r p50 p95 samples < <(sample_p95 "$prefix"); else p50='NA'; p95='NA'; samples=0; fi
    if [ "$repeat" != warmup ] && [ "$samples" -eq 0 ]; then
      printf 'No sampled transaction latencies; retained log: %s\n' "$log_file" >&2
      cat "$log_file" >&2
      exit 1
    fi
    if [ "$repeat" != warmup ]; then
      printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$engine" "$mode" "$clients" "$repeat" "$duration" "$tps" "$latency" "$p50" "$p95" "$samples" "$failure_count" \
        >> "$pgbench_results_file"
    fi
    printf '%s mode=%s clients=%s repeat=%s duration=%s tps=%s avg_latency=%s sampled_p50_ms=%s sampled_p95_ms=%s latency_samples=%s failures=%s\n' "$engine" "$mode" "$clients" "$repeat" "$duration" "$tps" "$latency" "$p50" "$p95" "$samples" "$failures"
    mark_resource "pgbench_end engine=$engine mode=$mode clients=$clients repeat=$repeat"
  else
    cat "$log_file" >&2
    exit 1
  fi
}

run_app_case() {
  local engine=$1 host=$2 clients=$3 repeat=$4 log_file warmup_log verify_file start_fingerprint
  log_file="$result_dir/app-$engine-service-c$clients-r$repeat.log"
  warmup_log="$result_dir/app-$engine-warmup-c$clients-r$repeat.log"
  verify_file="$result_dir/app-$engine-start-c$clients-r$repeat.json"
  mark_resource "app_warmup_start engine=$engine clients=$clients repeat=$repeat"
  if ! app_client "$host" run --clients "$clients" --duration-seconds "$warmup_duration" \
    --warmup-seconds 0 > "$warmup_log" 2>&1; then
    cat "$warmup_log" >&2
    exit 1
  fi
  mark_resource "app_warmup_end engine=$engine clients=$clients repeat=$repeat"
  restore_app_baseline "$engine"
  if ! app_client "$host" verify > "$verify_file" 2>&1; then
    cat "$verify_file" >&2
    exit 1
  fi
  start_fingerprint="$(json_fingerprint "$verify_file")"
  if [ "$start_fingerprint" != "$app_fingerprint16" ]; then
    printf 'APP-STATE measured starting fixture differs from baseline: engine=%s clients=%s repeat=%s\n' "$engine" "$clients" "$repeat" >&2
    exit 1
  fi
  mark_resource "app_service_start engine=$engine clients=$clients repeat=$repeat"
  if app_client "$host" run --clients "$clients" \
    --duration-seconds "$sample_duration" --warmup-seconds 0 \
    > "$log_file" 2>&1; then
    cat "$log_file"
    python3 - "$log_file" "$app_results_file" "$repeat" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if result.get('event') != 'service_benchmark':
    raise SystemExit('unexpected APP-STATE benchmark output')
result['repeat'] = int(sys.argv[3])
with Path(sys.argv[2]).open('a', encoding='utf-8') as stream:
    stream.write(json.dumps(result, sort_keys=True) + '\n')
PY
    mark_resource "app_service_end engine=$engine clients=$clients repeat=$repeat"
  else
    cat "$log_file" >&2
    python3 - "$app_results_file" "$engine" "$clients" "$repeat" "$log_file" <<'PY'
import json
import sys
from pathlib import Path

with Path(sys.argv[1]).open('a', encoding='utf-8') as stream:
    stream.write(json.dumps({'event': 'service_benchmark_failed', 'engine': sys.argv[2],
                             'clients': int(sys.argv[3]), 'repeat': int(sys.argv[4]),
                             'log_file': sys.argv[5]}, sort_keys=True) + '\n')
PY
    exit 1
  fi
}

restore_app_baseline() {
  local engine=$1 archive host
  if [ "$engine" = 16 ]; then
    archive="$result_dir/app-state-16.dump"
    host=pg16
    client16 psql -h "$host" -U bench -d postgres -X -v ON_ERROR_STOP=1 \
      -c "DROP DATABASE IF EXISTS $app_db WITH (FORCE)" >/dev/null
    client16 psql -h "$host" -U bench -d postgres -X -v ON_ERROR_STOP=1 \
      -c "CREATE DATABASE $app_db WITH TEMPLATE=template0 ENCODING='UTF8' LC_COLLATE='en_US.utf8' LC_CTYPE='en_US.utf8'" >/dev/null
    client16 pg_restore --exit-on-error --no-owner --no-privileges -h "$host" -U bench -d "$app_db" < "$archive"
    client16 psql -h "$host" -U bench -d "$app_db" -X -v ON_ERROR_STOP=1 \
      -c 'ANALYZE content.work_object' >/dev/null
  else
    archive="$result_dir/app-state-19.dump"
    host=pg19
    client psql -h "$host" -U bench -d postgres -X -v ON_ERROR_STOP=1 \
      -c "DROP DATABASE IF EXISTS $app_db WITH (FORCE)" >/dev/null
    client psql -h "$host" -U bench -d postgres -X -v ON_ERROR_STOP=1 \
      -c "CREATE DATABASE $app_db WITH TEMPLATE=template0 ENCODING='UTF8' LC_COLLATE='en_US.utf8' LC_CTYPE='en_US.utf8'" >/dev/null
    client pg_restore --exit-on-error --no-owner --no-privileges -h "$host" -U bench -d "$app_db" < "$archive"
    client psql -h "$host" -U bench -d "$app_db" -X -v ON_ERROR_STOP=1 \
      -c 'ANALYZE content.work_object' >/dev/null
  fi
}

json_fingerprint() {
  python3 - "$1" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    print(json.load(stream)["fingerprint"])
PY
}

# Synthetic-only PG19-to-PG16 probe. Never apply this adaptation to an
# authority backup without an independently reviewed recovery procedure.
reverse_restore_probe() {
  local archive=$1 target=$2 prefix=$3
  client pg_restore -f - --no-owner --no-privileges < "$archive" > "$prefix.sql" || return
  python3 "$repository_root/scripts/postgres_major_restore_sql.py" "$prefix.sql" "$prefix.pg16.sql" || return
  client16 psql -X -v ON_ERROR_STOP=1 --single-transaction -h pg16 -U bench -d "$target" < "$prefix.pg16.sql"
}

benchmark_app_service() {
  app_run_id="$(python3 -c 'import uuid; print(uuid.uuid4())')"
  printf 'app_image_ref=%s app_image_id=%s app_run_id=%s pgbench_scale=%s app_rows=%s\n' "$app_image_ref" "$app_image_id" "$app_run_id" "$scale" "$app_rows"
  create_app_database pg16
  if app_client pg16 prepare --rows "$app_rows" > "$result_dir/app-prepare-16.log" 2>&1; then
    cat "$result_dir/app-prepare-16.log"
  else
    cat "$result_dir/app-prepare-16.log" >&2
    exit 1
  fi
  start_ns="$(now_ns)"
  client16 pg_dump --format=custom --no-owner --no-privileges \
    -h pg16 -U bench -d "$app_db" > "$result_dir/app-state-16.dump"
  app_dump16_ms="$(ms_between "$start_ns" "$(now_ns)")"
  start_ns="$(now_ns)"
  client pg_dump --format=custom --no-owner --no-privileges \
    -h pg16 -U bench -d "$app_db" > "$result_dir/app-state-19.dump"
  app_dump19_ms="$(ms_between "$start_ns" "$(now_ns)")"
  create_app_database pg19
  if app_client pg19 prepare --rows "$app_rows" > "$result_dir/app-prepare-19.log" 2>&1; then
    cat "$result_dir/app-prepare-19.log"
  else
    cat "$result_dir/app-prepare-19.log" >&2
    exit 1
  fi
  client psql -h pg19 -U bench -d postgres -X -v ON_ERROR_STOP=1 \
    -c "DROP DATABASE $app_db WITH (FORCE)" >/dev/null
  create_app_database pg19
  start_ns="$(now_ns)"
  client pg_restore --exit-on-error --no-owner --no-privileges -h pg19 -U bench -d "$app_db" \
    < "$result_dir/app-state-19.dump"
  app_restore19_ms="$(ms_between "$start_ns" "$(now_ns)")"
  client psql -h pg19 -U bench -d "$app_db" -X -v ON_ERROR_STOP=1 \
    -c 'ANALYZE content.work_object' >/dev/null
  for host in pg16 pg19; do
    if app_client "$host" verify > "$result_dir/app-verify-$host.json" 2>&1; then
      cat "$result_dir/app-verify-$host.json"
    else
      cat "$result_dir/app-verify-$host.json" >&2
      exit 1
    fi
  done
  app_fingerprint16="$(json_fingerprint "$result_dir/app-verify-pg16.json")"
  app_fingerprint19="$(json_fingerprint "$result_dir/app-verify-pg19.json")"
  if [ "$app_fingerprint16" != "$app_fingerprint19" ]; then
    printf 'app_state\t16\t19\tFAIL\tNA\n' >> "$parity_results_file"
    printf 'APP-STATE fixture parity mismatch\n16=%s\n19=%s\n' "$app_fingerprint16" "$app_fingerprint19" >&2
    exit 1
  fi
  printf 'app_state\t16\t19\tPASS\t%s\n' "$app_fingerprint16" >> "$parity_results_file"
  printf 'app_fixture_fingerprint=%s dump16_ms=%s dump19_ms=%s restore19_ms=%s\n' \
    "$app_fingerprint16" "$app_dump16_ms" "$app_dump19_ms" "$app_restore19_ms"
  app_dump_bytes="$(wc -c < "$result_dir/app-state-19.dump" | tr -d ' ')"
  app_dump_sha256="$(sha256sum "$result_dir/app-state-19.dump" | cut -d ' ' -f1)"
  printf 'app_16_to_19\t%s\t%s\t%s\t%s\n' \
    "$app_dump19_ms" "$app_restore19_ms" "$app_dump_bytes" "$app_dump_sha256" \
    >> "$timing_results_file"

  # The contested-pointer case is separate from independent-World throughput.
  for repeat in $repeats; do
    if [ $((repeat % 2)) -eq 1 ]; then
      run_contention_case 16 pg16 "$repeat"
      run_contention_case 19 pg19 "$repeat"
    else
      run_contention_case 19 pg19 "$repeat"
      run_contention_case 16 pg16 "$repeat"
    fi
  done

  # Each measured conversation run starts from the same restored fixture.
  for repeat in $repeats; do
    for clients in $client_levels; do
      if [ $((repeat % 2)) -eq 1 ]; then
        run_conversation_case 16 pg16 "$clients" "$repeat"
        run_conversation_case 19 pg19 "$clients" "$repeat"
      else
        run_conversation_case 19 pg19 "$clients" "$repeat"
        run_conversation_case 16 pg16 "$clients" "$repeat"
      fi
    done
  done

  for repeat in $repeats; do
    for clients in $client_levels; do
      restore_app_baseline 16
      restore_app_baseline 19
      if [ $((repeat % 2)) -eq 1 ]; then
        run_app_case 16 pg16 "$clients" "$repeat"
        run_app_case 19 pg19 "$clients" "$repeat"
      else
        run_app_case 19 pg19 "$clients" "$repeat"
        run_app_case 16 pg16 "$clients" "$repeat"
      fi
    done
  done

  # Preserve PG19's last measured writes so rollback parity covers new data.
  client16 psql -h pg16 -U bench -d postgres -X -v ON_ERROR_STOP=1 \
    -c "DROP DATABASE IF EXISTS $app_db WITH (FORCE)" >/dev/null
  client16 psql -h pg16 -U bench -d postgres -X -v ON_ERROR_STOP=1 \
    -c "CREATE DATABASE $app_db WITH TEMPLATE=template0 ENCODING='UTF8' LC_COLLATE='en_US.utf8' LC_CTYPE='en_US.utf8'" >/dev/null
  start_ns="$(now_ns)"
  if client pg_dump --format=custom --no-owner --no-privileges \
    -h pg19 -U bench -d "$app_db" > "$result_dir/app-state-reverse.dump" \
    2> "$result_dir/app-state-reverse-dump.log"; then
    app_rollback_dump_ms="$(ms_between "$start_ns" "$(now_ns)")"
  else
    cat "$result_dir/app-state-reverse-dump.log" >&2
    app_rollback_dump_ms='NA'
    app_rollback_failed=1
  fi
  if [ "$app_rollback_failed" -eq 0 ]; then
    start_ns="$(now_ns)"
    if reverse_restore_probe "$result_dir/app-state-reverse.dump" "$app_db" "$result_dir/app-state-reverse" \
      > "$result_dir/app-state-reverse-restore.log" 2>&1; then
      app_rollback_restore_ms="$(ms_between "$start_ns" "$(now_ns)")"
    else
      cat "$result_dir/app-state-reverse-restore.log" >&2
      app_rollback_restore_ms='NA'
      app_rollback_failed=1
    fi
  fi
  if [ "$app_rollback_failed" -eq 0 ]; then
    for host in pg16 pg19; do
      if app_client "$host" verify > "$result_dir/app-rollback-verify-$host.json" 2>&1; then
        cat "$result_dir/app-rollback-verify-$host.json"
      else
        cat "$result_dir/app-rollback-verify-$host.json" >&2
        app_rollback_failed=1
      fi
    done
  fi
  if [ "$app_rollback_failed" -eq 0 ]; then
    app_rollback_fingerprint16="$(json_fingerprint "$result_dir/app-rollback-verify-pg16.json")"
    app_rollback_fingerprint19="$(json_fingerprint "$result_dir/app-rollback-verify-pg19.json")"
    if [ "$app_rollback_fingerprint16" != "$app_rollback_fingerprint19" ]; then
      printf 'APP-STATE reverse-restore parity mismatch\n16=%s\n19=%s\n' \
        "$app_rollback_fingerprint16" "$app_rollback_fingerprint19" >&2
      app_rollback_failed=1
    elif [ "$app_rollback_fingerprint19" = "$app_fingerprint19" ]; then
      printf 'APP-STATE rollback source did not retain measured writes\n' >&2
      app_rollback_failed=1
    fi
  fi
  if [ "$app_rollback_failed" -eq 0 ]; then
    printf 'app_state\t19\t16\tPASS\t%s\n' "$app_rollback_fingerprint19" >> "$parity_results_file"
    printf 'app_rollback_result=PASS fingerprint=%s dump_ms=%s restore_ms=%s dump_bytes=%s\n' \
      "$app_rollback_fingerprint19" "$app_rollback_dump_ms" \
      "$app_rollback_restore_ms" "$(wc -c < "$result_dir/app-state-reverse.dump" | tr -d ' ')"
  else
    printf 'app_state\t19\t16\tFAIL\tNA\n' >> "$parity_results_file"
    printf 'app_rollback_result=FAIL evidence=%s\n' "$result_dir/app-state-reverse"
  fi
  if [ -f "$result_dir/app-state-reverse.dump" ]; then
    rollback_dump_bytes="$(wc -c < "$result_dir/app-state-reverse.dump" | tr -d ' ')"
    rollback_dump_sha256="$(sha256sum "$result_dir/app-state-reverse.dump" | cut -d ' ' -f1)"
  else
    rollback_dump_bytes='NA'
    rollback_dump_sha256='NA'
  fi
  printf 'app_19_to_16\t%s\t%s\t%s\t%s\n' \
    "$app_rollback_dump_ms" "$app_rollback_restore_ms" \
    "$rollback_dump_bytes" "$rollback_dump_sha256" >> "$timing_results_file"
}

warmup_duration=15
if [ "$sample_duration" -eq 5 ]; then warmup_duration=3; fi
if [ -n "$app_image" ]; then
  mark_resource 'app_service_suite_start'
  benchmark_app_service
  mark_resource 'app_service_suite_end'
fi
if [ -z "$app_image" ]; then
  if [ "$engine_only" -eq 1 ]; then
    printf 'app_service_benchmark=skipped reason=engine_only\n'
  else
    printf 'app_service_benchmark=skipped reason=no_app_image\n'
  fi
fi
for engine in 16 19; do
  if [ "$engine" = 16 ]; then host=pg16; else host=pg19; fi
  run_case "$engine" "$host" read-only 8 warmup "$warmup_duration"
  run_case "$engine" "$host" mixed 8 warmup "$warmup_duration"
done
for repeat in $repeats; do
  for mode in read-only mixed; do
    for clients in $client_levels; do
      if [ $((repeat % 2)) -eq 1 ]; then
        run_case 16 pg16 "$mode" "$clients" "$repeat" "$sample_duration"
        run_case 19 pg19 "$mode" "$clients" "$repeat" "$sample_duration"
      else
        run_case 19 pg19 "$mode" "$clients" "$repeat" "$sample_duration"
        run_case 16 pg16 "$mode" "$clients" "$repeat" "$sample_duration"
      fi
    done
  done
done
if [ "$sustained_duration" -gt 0 ]; then
  for engine in 19 16; do
    if [ "$engine" = 16 ]; then host=pg16; else host=pg19; fi
    run_case "$engine" "$host" mixed 8 sustained "$sustained_duration"
  done
fi

client psql -h pg16 -U bench -d postgres -X -v ON_ERROR_STOP=1 -c 'CREATE DATABASE rollback OWNER bench' >/dev/null
start_ns="$(now_ns)"
client pg_dump --format=custom --no-owner --no-privileges -h pg19 -U bench -d bench > "$result_dir/pgbench-19.dump"
dump19_ms="$(ms_between "$start_ns" "$(now_ns)")"
start_ns="$(now_ns)"
if ! reverse_restore_probe "$result_dir/pgbench-19.dump" rollback "$result_dir/pgbench-reverse" > "$result_dir/pgbench-reverse-restore.log" 2>&1; then
  cat "$result_dir/pgbench-reverse-restore.log" >&2
  exit 1
fi
restore16_ms="$(ms_between "$start_ns" "$(now_ns)")"
identity19="$(client psql -h pg19 -U bench -d bench -XAt -v ON_ERROR_STOP=1 -c "$identity_query")"
identity_rollback="$(client psql -h pg16 -U bench -d rollback -XAt -v ON_ERROR_STOP=1 -c "$identity_query")"
if [ "$identity19" != "$identity_rollback" ]; then
  printf 'pgbench\t19\t16\tFAIL\tNA\n' >> "$parity_results_file"
  printf '19-to-16 rollback data parity mismatch\n19=%s\n16_restore=%s\n' "$identity19" "$identity_rollback" >&2
  exit 1
fi
printf 'pgbench\t19\t16\tPASS\t%s\n' "$identity_rollback" >> "$parity_results_file"
printf '19_to_16_rollback_dump_ms=%s restore_ms=%s dump_bytes=%s parity=%s\n' "$dump19_ms" "$restore16_ms" "$(wc -c < "$result_dir/pgbench-19.dump" | tr -d ' ')" "$identity_rollback"
rollback_pgbench_bytes="$(wc -c < "$result_dir/pgbench-19.dump" | tr -d ' ')"
rollback_pgbench_sha256="$(sha256sum "$result_dir/pgbench-19.dump" | cut -d ' ' -f1)"
printf 'pgbench_19_to_16\t%s\t%s\t%s\t%s\n' \
  "$dump19_ms" "$restore16_ms" "$rollback_pgbench_bytes" "$rollback_pgbench_sha256" \
  >> "$timing_results_file"
printf 'host_load_end=%s\n' "$(cut -d ' ' -f1-3 /proc/loadavg)"
cleanup
container19_id=''
container16_id=''
network_id=''
trap - EXIT INT TERM
for container_name in "$name16" "$name19"; do
  if docker container inspect "$container_name" >/dev/null 2>&1; then
    printf 'Benchmark container remains after cleanup: %s\n' "$container_name" >&2
    exit 1
  fi
done
if docker network inspect "$network_name" >/dev/null 2>&1; then
  printf 'Benchmark network remains after cleanup: %s\n' "$network_name" >&2
  exit 1
fi
printf 'cleanup=verified\n'
if [ "$app_rollback_failed" -eq 1 ]; then printf 'FAILED\n' > "$result_dir/run-status"; else printf 'PASS\n' > "$result_dir/run-status"; fi
python3 "$repository_root/scripts/summarize_postgres_major_benchmark.py" "$result_dir"
if [ "$app_rollback_failed" -eq 1 ]; then exit 1; fi
