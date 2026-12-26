#!/bin/bash
# Host crontab entry point, run as the operator. No application restart.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
exec 9>retention.lock
flock -n 9 || exit 0
image=$(cat image.id)
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]]
exec docker run --rm --pull=never --network dmb-worldgraph-private-loopback \
  --cpus 0.65 --memory 640m --read-only --user "$(id -u):$(id -g)" \
  --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,src=$PWD/config.json,dst=/run/guest-config.json,readonly" \
  --mount "type=bind,src=$PWD/cleanup_expired_guest_graphs.py,dst=/run/cleanup.py,readonly" \
  --entrypoint /app/.venv/bin/python "$image" -B -u /run/cleanup.py --config /run/guest-config.json "$@"
