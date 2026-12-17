#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || ! "$1" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
  echo "Usage: $0 <task-slug> <command> [arguments...]" >&2
  exit 2
fi

projects="$HOME/Projects"
expected_uuid="48fa5d10-fe99-4557-9fc9-d8a2a4b41ac8"
task_root="$projects/.codex/$1"
shift

verify_directory() {
  local path="$1" parent
  if [[ "$(realpath -m -- "$path")" != "$path" ]]; then
    echo "Buddy lab path must stay under Projects without symlink redirects: $path" >&2
    exit 1
  fi
  parent="$path"
  while [[ ! -e "$parent" ]]; do
    parent="$(dirname -- "$parent")"
  done
  if [[ ! -d "$parent" || ! -w "$parent" ||
        "$(findmnt -T "$parent" -nr -o UUID | awk NF | sort -u)" != "$expected_uuid" ]]; then
    echo "Buddy labs require writable Projects storage ($expected_uuid): $parent" >&2
    exit 1
  fi
}

export TMPDIR="$task_root/scratch"
export UV_CACHE_DIR="$projects/.cache/uv"
export UV_PROJECT_ENVIRONMENT="$task_root/cache/venv"
for path in "$TMPDIR" "$UV_CACHE_DIR" "$UV_PROJECT_ENVIRONMENT"; do
  verify_directory "$path"
done

# Refuse to start when there is no room for normal system operation. This is a
# preflight, not a reservation or a limit on writes by the launched command.
minimum_free_bytes=$((10 * 1024 * 1024 * 1024))
available_bytes="$(df -B1 --output=avail "$projects" | tail -n 1 | tr -d '[:space:]')"
if [[ ! "$available_bytes" =~ ^[0-9]+$ ]] || (( available_bytes < minimum_free_bytes )); then
  echo "Buddy lab requires at least $minimum_free_bytes free bytes on Projects; available: ${available_bytes:-unknown}" >&2
  exit 1
fi
mkdir -p -- "$TMPDIR" "$UV_CACHE_DIR"
exec "$@"
