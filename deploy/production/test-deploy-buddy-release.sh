#!/usr/bin/env bash
set -euo pipefail
umask 077
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export TEST_ROOT=$scratch
printf -v candidate '%040d' 1
printf -v rollback '%040d' 2
printf -v candidate_id 'sha256:%064d' 1
printf -v rollback_id 'sha256:%064d' 2
export candidate candidate_id rollback rollback_id
request="$candidate $candidate_id $candidate_id $rollback $rollback_id default"
sed -e "s|^export PATH=.*|export PATH=\"$scratch:\$PATH\"|" \
    -e "s|/run/lock/buddy-production-deploy.lock|$scratch/lock|g" \
    -e "s|/etc/buddy-deploy|$scratch|g" \
    -e "s|/usr/local/sbin/|$scratch/|g" \
    "$source_dir/deploy-buddy-release" > "$scratch/deploy"
cat > "$scratch/docker" <<'MOCK'
#!/usr/bin/env bash
if [[ ${TEST_CANDIDATE:-0} == 1 ]]; then
  printf '%s %s healthy\n' "$candidate" "$candidate_id"
else
  printf '%s %s %s\n' "$rollback" "$rollback_id" "${TEST_HEALTH:-healthy}"
fi
MOCK
cat > "$scratch/stage-buddy-release" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
[[ $BUDDY_DEPLOY_LOCK_HELD == 1 && /proc/self/fd/9 -ef $TEST_ROOT/lock ]]
flock -n 9
if flock -n "$TEST_ROOT/lock" true; then exit 97; fi
printf 'stage\n' >> "$TEST_ROOT/calls"
printf '%s\n' "${BUDDY_FORWARD_ONLY:-0}" > "$TEST_ROOT/forward-mode"
exit "${TEST_STAGE_EXIT:-0}"
MOCK
cat > "$scratch/deploy-buddy-app-fence" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
[[ $BUDDY_DEPLOY_LOCK_HELD == 1 && /proc/self/fd/9 -ef $TEST_ROOT/lock ]]
cat > "$TEST_ROOT/fence-input"
MOCK
cat > "$scratch/deploy-buddy-pg19-cutover" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
[[ $BUDDY_DEPLOY_LOCK_HELD == 1 && /proc/self/fd/9 -ef $TEST_ROOT/lock ]]
flock -n 9
if flock -n "$TEST_ROOT/lock" true; then exit 97; fi
printf '%s\n' "$1" > "$TEST_ROOT/pg19-digest"
MOCK
sed 's/stage\\n/activate\\n/' "$scratch/stage-buddy-release" > "$scratch/activate-buddy-release"
chmod +x "$scratch/"{docker,stage-buddy-release,activate-buddy-release,deploy-buddy-app-fence,deploy-buddy-pg19-cutover}

printf 'do not truncate\n' > "$scratch/protected"
ln -s "$scratch/protected" "$scratch/lock"
if bash "$scratch/deploy" "$request" >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
[[ $(cat "$scratch/protected") == 'do not truncate' && ! -e "$scratch/calls" ]]
if BUDDY_DEPLOY_LOCK_HELD=1 bash "$scratch/deploy" "$request" 9<>"$scratch/protected" >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
grep -F 'missing inherited Buddy deployment lock' "$scratch/stderr"
[[ $(cat "$scratch/protected") == 'do not truncate' ]]
rm "$scratch/lock"
mkfifo "$scratch/lock"
if BUDDY_DEPLOY_LOCK_HELD=1 bash "$scratch/deploy" "$request" 9<>"$scratch/lock" >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
grep -F 'missing inherited Buddy deployment lock' "$scratch/stderr"
rm "$scratch/lock"
sed 's/opened.st_uid != os.geteuid()/opened.st_uid != os.geteuid() + 1/' "$scratch/deploy" > "$scratch/foreign-deploy"
if bash "$scratch/foreign-deploy" "$request" >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
grep -F 'untrusted deployment lock' "$scratch/stderr"
[[ ! -e "$scratch/calls" ]]
fence_request="app-fence $candidate $candidate_id $candidate_id $rollback $rollback_id ${candidate_id#sha256:}"
pg19_request="pg19-cutover ${candidate_id#sha256:}"
env -u BUDDY_DEPLOY_LOCK_HELD bash "$scratch/deploy" "$pg19_request"
[[ $(cat "$scratch/pg19-digest") == "${candidate_id#sha256:}" ]]
rm "$scratch/pg19-digest"
if bash "$scratch/deploy" "$pg19_request extra"; then exit 1; fi
[[ ! -e "$scratch/pg19-digest" ]]
printf 'sealed packet input' | bash "$scratch/deploy" "$fence_request"
[[ $(cat "$scratch/fence-input") == 'sealed packet input' ]]
printf 'from pathlib import Path\nimport os\nPath(os.environ["TEST_ROOT"], "injected").touch()\n' > "$scratch/sitecustomize.py"
printf 'from pathlib import Path\nimport os\nPath(os.environ["TEST_ROOT"], "injected").touch()\n' > "$scratch/fcntl.py"
(cd "$scratch" && printf 'sealed packet input' | PYTHONPATH="$scratch" bash "$scratch/deploy" "$fence_request")
[[ ! -e "$scratch/injected" && $(cat "$scratch/fence-input") == 'sealed packet input' ]]
if bash "$scratch/deploy" "$request extra"; then exit 1; fi
if bash "$scratch/deploy" "$request"$'\nextra'; then exit 1; fi
if TEST_HEALTH=unhealthy bash "$scratch/deploy" "$request"; then exit 1; fi
[[ ! -e $scratch/calls ]]
(
  flock -n 8
  if bash "$scratch/deploy" "$request"; then exit 1; fi
) 8>"$scratch/lock"
[[ ! -e $scratch/calls ]]
if TEST_STAGE_EXIT=2 bash "$scratch/deploy" "$request"; then exit 1; fi
[[ $(<"$scratch/calls") == stage ]]
: > "$scratch/calls"
bash "$scratch/deploy" "$request"
[[ $(<"$scratch/calls") == $'stage\nactivate' ]]
if TEST_CANDIDATE=1 bash "$scratch/deploy" "$request"; then exit 1; fi
mkdir "$scratch/releases"
touch "$scratch/releases/$candidate.conf"
: > "$scratch/calls"
TEST_CANDIDATE=1 bash "$scratch/deploy" "$request"
[[ $(<"$scratch/calls") == $'stage\nactivate' ]]
[[ $(<"$scratch/forward-mode") == 0 ]]
touch "$scratch/forward-attempt"
: > "$scratch/calls"
if bash "$scratch/deploy" "$request"; then exit 1; fi
if bash "$scratch/deploy" "$fence_request"; then exit 1; fi
if bash "$scratch/deploy" "$pg19_request"; then exit 1; fi
[[ ! -e "$scratch/pg19-digest" ]]
[[ ! -s "$scratch/calls" ]]
TEST_HEALTH=unhealthy bash "$scratch/deploy" "$request forward-only"
[[ $(<"$scratch/calls") == $'stage\nactivate' && $(<"$scratch/forward-mode") == 1 ]]
printf '%s\n' 'Restricted request, stale rollback, locking, and stage-before-activate checks passed.'
