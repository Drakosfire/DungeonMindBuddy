#!/usr/bin/env bash
# Isolated command-contract tests for the production activator.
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
export candidate rollback candidate_id rollback_id
export original_candidate_id=$candidate_id original_rollback_id=$rollback_id
printf -v successor '%040d' 8
printf -v successor_id 'sha256:%064d' 8
export successor successor_id
printf -v obsolete '%040d' 3
printf -v obsolete_id 'sha256:%064d' 3
printf -v obsolete_digest 'sha256:%064d' 33
printf -v extra_tag '%040d' 7
printf -v extra_digest 'sha256:%064d' 34
printf -v referenced '%040d' 4
printf -v referenced_id 'sha256:%064d' 4
printf -v staged '%040d' 5
printf -v staged_id 'sha256:%064d' 5
printf -v staged_alias '%040d' 6
export obsolete obsolete_id obsolete_digest extra_tag extra_digest referenced referenced_id staged_alias staged_id
printf -v live_container '%064x' 16
printf -v drained_container '%064x' 17
printf -v recovery_container '%064x' 18
printf -v oneoff_container '%064x' 19
# Use distinct leading prefixes, just as Docker-generated identifiers do.
drained_container="d${drained_container:1}"
recovery_container="e${recovery_container:1}"
export live_container drained_container recovery_container oneoff_container
export buddy_cache=kawf9lmjnqr7xnpceypatjkyx
mkdir -p "$scratch/releases" "$scratch/bin"
sed -e "s|/etc/buddy-deploy|$scratch|" \
    -e "s|/run/lock/buddy-production-deploy.lock|$scratch/lock|g" \
    -e "s|/usr/local/sbin/buddy-image-retention|$scratch/retention|" \
    -e 's|\$config_dir/serving"|$config_dir/receipt"|' \
    "$source_dir/activate-buddy-release" > "$scratch/activate"
sed -e "s|/etc/buddy-deploy|$scratch|" \
    -e "s|/run/lock/buddy-production-deploy.lock|$scratch/lock|" \
    -e '/^export PATH=/d' \
    -e 's/\$EUID == 0/1 == 1/' \
    -e 's/docker --context default inspect/docker inspect/' \
    -e 's|\$config_dir/serving"|$config_dir/receipt"|' \
    "$source_dir/buddy-image-retention" > "$scratch/retention"
chmod +x "$scratch/retention"
cat > "$scratch/compose.conf" <<'POLICY'
compose=(docker compose)
upstream=http://127.0.0.1:8000
persistent_root=/test/buddy
POLICY
printf 'candidate_tag=dungeonmindbuddy:%s\nrollback_tag=dungeonmindbuddy:%s\nrollback_revision=%s\n' \
  "$candidate" "$rollback" "$rollback" > "$scratch/releases/$candidate.conf"
printf 'candidate_id=%s\nrollback_id=%s\n' "$candidate_id" "$rollback_id" >> "$scratch/releases/$candidate.conf"

cat > "$scratch/bin/stat" <<'STUB'
#!/usr/bin/env bash
if [[ $1 == -Lc ]]; then printf '%s 600\n' "$(id -u)"; exit 0; fi
[[ $1 == -c && $2 == '%u %a' && $3 == -- ]] || exit 91
printf '%s\n' "$4" >> "$TEST_ROOT/policy-checks"
printf '%s 600\n' "${TEST_OWNER:-0}"
STUB
cat > "$scratch/bin/mv" <<'STUB'
#!/usr/bin/env bash
set -eu
/usr/bin/mv "$@"
if [[ ${INTERRUPT_RECEIPT:-0} == 1 ]]; then kill -TERM "$PPID"; fi
if [[ ${INTERRUPT_ATTEMPT:-0} == 1 && ${*: -1} == "$TEST_ROOT/forward-attempt" ]]; then kill -TERM "$PPID"; fi
STUB
cat > "$scratch/bin/curl" <<'STUB'
#!/usr/bin/env bash
set -eu
candidate_id=$original_candidate_id
if [[ ${*: -1} == https://buddy.dungeonmind.net/health/ready ]]; then
  printf '%s\n' "$(cat "$TEST_ROOT/serving")" >> "$TEST_ROOT/public-checks"
  [[ ${FAIL_PUBLIC:-0} != 1 || $(cat "$TEST_ROOT/serving") != "$candidate_id" ]] || exit 22
  if [[ $(cat "$TEST_ROOT/serving") == "$candidate_id" ]]; then
    printf '%s' "${PUBLIC_CANDIDATE_STATUS:-200}"
  else
    printf '200'
  fi
fi
if [[ ${*: -1} == https://buddy.dungeonmind.net/api/auth/current-user ]]; then printf '%s' "${TEST_PUBLIC_AUTH_STATUS:-401}"; fi
if [[ ${FAIL_READY:-0} == 1 && ${*: -1} == */health/ready ]]; then
  [[ $(cat "$TEST_ROOT/serving") != "$candidate_id" ]] || exit 22
fi
STUB
cat > "$scratch/bin/docker" <<'STUB'
#!/usr/bin/env bash
set -eu
candidate_id=$original_candidate_id rollback_id=$original_rollback_id
case "$1 $2" in
  'buildx du')
    [[ "$*" == *"--builder default --filter id=$buddy_cache"* ]] || exit 101
    if [[ ! -e "$TEST_ROOT/cache-removed" ]]; then
      printf '%s %s %s %s\n' "$buddy_cache" "${CACHE_SHARED:-false}" "${CACHE_RECLAIMABLE:-true}" \
        "${CACHE_DESCRIPTION:-COPY scripts/prepare_patched_hermes.py}"
    fi ;;
  'buildx prune')
    [[ "$*" == "buildx prune --builder default --force --filter id=$buddy_cache --filter shared!=true --filter description~=prepare_patched_hermes[.]py|patches/hermes-agent" ]] || exit 102
    [[ $(cat "$TEST_ROOT/receipt") == "BUDDY_LIVE $candidate $candidate_id" ]] || exit 103
    if flock -n "$TEST_ROOT/lock" true; then exit 104; fi
    touch "$TEST_ROOT/cache-removed" ;;
  'image inspect')
    case "${*: -1}" in
      "dungeonmindbuddy:$candidate") printf '%s %s\n' "${CANDIDATE_PIN_OVERRIDE:-$candidate_id}" "$candidate" ;;
      "dungeonmindbuddy:$rollback") printf '%s %s\n' "$rollback_id" "$rollback" ;;
      "dungeonmindbuddy:$successor") printf '%s %s\n' "$successor_id" "$successor" ;;
      "dungeonmindbuddy:$obsolete")
        [[ ! -e "$TEST_ROOT/tag-deleted" ]] || exit 1
        if [[ "$4" == *Created* ]]; then
          printf '%s %s %s\n' "$obsolete_id" "$obsolete" "${TEST_IMAGE_CREATED:-2000-01-01T00:00:00Z}"
        else
          printf '%s\n' "$obsolete_id"
        fi ;;
      "ghcr.io/drakosfire/dungeonmindbuddy@$obsolete_digest")
        [[ ! -e "$TEST_ROOT/digest-deleted" ]] || exit 1
        printf '%s\n' "$obsolete_id" ;;
      "dungeonmindbuddy:$extra_tag")
        [[ ! -e "$TEST_ROOT/extra-tag-deleted" ]] || exit 1
        printf '%s\n' "$obsolete_id" ;;
      "ghcr.io/drakosfire/dungeonmindbuddy@$extra_digest")
        [[ ! -e "$TEST_ROOT/extra-digest-deleted" ]] || exit 1
        printf '%s\n' "$obsolete_id" ;;
      *) exit 92 ;;
    esac ;;
  'image ls')
    if [[ "$3" == --all && "$4" == --digests ]]; then
      [[ -e "$TEST_ROOT/tag-deleted" ]] || printf 'dungeonmindbuddy %s <none> %s\n' "$obsolete" "$obsolete_id"
      [[ -e "$TEST_ROOT/digest-deleted" ]] || printf 'ghcr.io/drakosfire/dungeonmindbuddy <none> %s %s\n' "$obsolete_digest" "$obsolete_id"
      if [[ ${TEST_EXTRA_ALIASES:-0} == 1 ]]; then
        [[ -e "$TEST_ROOT/extra-tag-deleted" ]] || printf 'dungeonmindbuddy %s <none> %s\n' "$extra_tag" "$obsolete_id"
        [[ -e "$TEST_ROOT/extra-digest-deleted" ]] || printf 'ghcr.io/drakosfire/dungeonmindbuddy <none> %s %s\n' "$extra_digest" "$obsolete_id"
      fi
      if [[ ${TEST_DANGLING:-0} == 1 && -e "$TEST_ROOT/digest-deleted" ]]; then
        printf '<none> <none> <none> %s\n' "$obsolete_id"
      fi
    elif [[ "$3" == --no-trunc ]]; then
      if [[ ${TEST_AUTO_RETENTION:-0} == 1 ]]; then
        printf 'dungeonmindbuddy:%s %s\n' "$obsolete" "$obsolete_id" \
          "$rollback" "$rollback_id" "$referenced" "$referenced_id" "$staged_alias" "$staged_id"
      fi
    else
      printf 'dungeonmindbuddy:%s\n' "$obsolete"
    fi ;;
  'image rm')
    [[ "$*" == "image rm --no-prune dungeonmindbuddy:$obsolete" || "$*" == "image rm --no-prune ghcr.io/drakosfire/dungeonmindbuddy@$obsolete_digest" || "$*" == "image rm --no-prune dungeonmindbuddy:$extra_tag" || "$*" == "image rm --no-prune ghcr.io/drakosfire/dungeonmindbuddy@$extra_digest" ]] || exit 96
    [[ $(cat "$TEST_ROOT/serving" ) == "$candidate_id" ]] || exit 97
    [[ $(cat "$TEST_ROOT/receipt") == "BUDDY_LIVE $candidate $candidate_id" ]] || exit 98
    if flock -n "$TEST_ROOT/lock" true; then exit 99; fi
    [[ ${FAIL_RETENTION:-0} != 1 ]] || exit 100
    if [[ ${FAIL_DIGEST:-0} == 1 && "${*: -1}" == "ghcr.io/drakosfire/dungeonmindbuddy@$obsolete_digest" ]]; then exit 111; fi
    if [[ ${TEST_COMPLETED_RETENTION:-0} == 1 ]]; then
      case "${*: -1}" in
        "dungeonmindbuddy:$obsolete") touch "$TEST_ROOT/tag-deleted" ;;
        "ghcr.io/drakosfire/dungeonmindbuddy@$obsolete_digest") touch "$TEST_ROOT/digest-deleted" ;;
        "dungeonmindbuddy:$extra_tag") touch "$TEST_ROOT/extra-tag-deleted" ;;
        *) touch "$TEST_ROOT/extra-digest-deleted" ;;
      esac
    fi
    printf '%s\n' "${*: -1}" >> "$TEST_ROOT/removals" ;;
  'ps -aq') printf 'stopped-container\n' ;;
  'container ls')
    if [[ "$*" == 'container ls --all --quiet --no-trunc --filter name=^/buddy-buddy-1$' ]]; then
      if [[ -s "$TEST_ROOT/serving" ]]; then printf '%s\n' "$live_container"; fi
      exit 0
    fi
    [[ "$*" == 'container ls --all --quiet --no-trunc --filter label=com.docker.compose.project=buddy --filter label=com.docker.compose.service=buddy' ]] || exit 105
    if [[ -s "$TEST_ROOT/serving" ]]; then printf '%s\n' "$live_container" "$oneoff_container"; fi
    if [[ ${TEST_FENCE_REMNANTS:-0} == 1 ]]; then
      for id in "$drained_container" "$recovery_container"; do
        [[ -e "$TEST_ROOT/removed-$id" ]] || printf '%s\n' "$id"
      done
    fi ;;
  'container rm')
    [[ $# == 3 && ( "$3" == "$drained_container" || "$3" == "$recovery_container" ) ]] || exit 106
    [[ $(cat "$TEST_ROOT/serving") == "$rollback_id" && ! -s "$TEST_ROOT/activations" ]] || exit 107
    if flock -n "$TEST_ROOT/lock" true; then exit 108; fi
    touch "$TEST_ROOT/removed-$3" ;;
  'diff '*)
    [[ "$2" == "$drained_container" || "$2" == "$recovery_container" ]] || exit 109
    if [[ "$2" == "$recovery_container" && ${EXTRA_FS_DATA:-0} == 1 ]]; then
      printf 'A /app/user-data\n'
    else
      printf 'C /usr\nC /usr/sbin\nA /usr/sbin/docker-init\nC /var/lib\nA /var/lib/buddy\n'
    fi ;;
  'compose ps') if [[ -s "$TEST_ROOT/serving" ]]; then printf 'buddy-container\n'; fi ;;
  'compose port') printf '127.0.0.1:8000\n' ;;
  'inspect --format')
    if [[ "$3" == *'org.opencontainers.image.revision'* && "${*: -1}" == buddy-buddy-1 ]]; then
      id=$(cat "$TEST_ROOT/serving")
      revision=$candidate
      if [[ "$id" == "$successor_id" ]]; then revision=$successor; fi
      printf '%s %s healthy\n' "$revision" "$id"
    elif [[ "$3" == *'.State.Status'* ]]; then
      case "${*: -1}" in
        buddy-buddy-1)
          [[ -s "$TEST_ROOT/serving" ]] || exit 1
          printf '%s /buddy-buddy-1 %s %s no False 1\n' "$live_container" "$(cat "$TEST_ROOT/serving")" "${TEST_SLOT_STATUS:-running}" ;;
        "$drained_container")
          printf '%s /buddy-erasure215-stopped-%s %s %s no False 1\n' "$drained_container" "${drained_container:0:12}" "$referenced_id" "${DRAINED_STATUS:-exited}" ;;
        "$recovery_container")
          printf '%s %s %s created unless-stopped False 1\n' "$recovery_container" "${RECOVERY_NAME:-/buddy-erasure215-recovery-${candidate_id:7:12}}" "$candidate_id" ;;
        "$oneoff_container") printf '%s /buddy-qa %s running no True -\n' "$oneoff_container" "$rollback_id" ;;
        *) exit 110 ;;
      esac
    elif [[ "$3" == *'{{range .Mounts}}{{.Type}}'* ]]; then
      printf 'bind {"Type":"bind","Destination":"/var/lib/buddy"}\n\n'
      if [[ "${*: -1}" == "$recovery_container" && ${EXTRA_MOUNT:-0} == 1 ]]; then printf 'volume {"Type":"volume"}\n'; fi
    elif [[ "$3" == *'println .Destination'* ]]; then
      printf '/var/lib/buddy\n'
    elif [[ "$3" == '{{range .Mounts}}'*'{{.Source}}{{end}}{{end}}' ]]; then
      printf '%s\n' "${TEST_LIVE_ROOT:-/test/buddy}"
    elif [[ "${*: -1}" == stopped-container ]]; then
      printf '%s\n' "${TEST_CONTAINER_IMAGE:-$referenced_id}"
    elif [[ "${3:-}" == *'.Config.Env'* ]]; then
      if [[ "${GUEST_ENV_MISSING:-0}" != 1 ]]; then
        printf '%s\n' 'DMB_HOSTED_GUEST_GRAPH_ENABLED=1' "DMB_HOSTED_GUEST_BUILD_ENABLED=${TEST_GUEST_BUILD_ENABLED:-0}" "DMB_HOSTED_GUEST_PLAN_ENABLED=${TEST_GUEST_PLAN_ENABLED:-0}" 'DMB_GUEST_GRAPH_SOURCE_SPACE=space:test' 'DMB_GUEST_GRAPH_SOURCE_REVISION=rev:test'
        if [[ "${TEST_LEGACY_ENV:-0}" != 1 ]]; then printf '%s\n' "DMB_HOSTED_GUEST_PLAY_ENABLED=${TEST_GUEST_PLAY_ENABLED:-0}" "DMB_HOSTED_GUEST_MEDIA_ENABLED=${TEST_GUEST_MEDIA_ENABLED:-0}"; fi
        if [[ "${TEST_GUEST_BUDDY_ENABLED:-0}" == 1 ]]; then
          printf '%s\n' "DMB_HOSTED_GUEST_CONVERSATION_ENABLED=${TEST_GUEST_CONVERSATION_ENABLED:-1}" 'DMB_HOSTED_GUEST_TURN_ENABLED=1' 'DMB_HOSTED_GUEST_BUILD_BUDDY_ENABLED=1'
        fi
        if [[ "${TEST_GUEST_PLAY_BUDDY_ENABLED:-0}" == 1 ]]; then printf '%s\n' 'DMB_HOSTED_GUEST_PLAY_BUDDY_ENABLED=1'; fi
        if [[ "${TEST_GUEST_BUILD_PROPOSALS_ENABLED:-0}" == 1 ]]; then printf '%s\n' 'DMB_HOSTED_GUEST_BUILD_PROPOSALS_ENABLED=1'; fi
        if [[ -n "${TEST_DOCUMENT_SHA:-}" ]]; then
          printf '%s\n' 'DMB_GUEST_DOCUMENT_BUNDLE=/run/buddy-guest-documents.json' "DMB_GUEST_DOCUMENT_BUNDLE_SHA256=$TEST_DOCUMENT_SHA"
        fi
      fi
        if [[ -n "${TEST_PRIOR_DOCUMENT_SHA:-}" ]]; then
          printf '%s\n' 'DMB_GUEST_PRIOR_DOCUMENT_BUNDLE=/run/buddy-guest-prior-documents.json' "DMB_GUEST_PRIOR_DOCUMENT_BUNDLE_SHA256=$TEST_PRIOR_DOCUMENT_SHA"
        fi
    elif [[ "${3:-}" == *'/run/buddy-guest-prior-documents.json'* ]]; then
      printf '%s false\n' "$TEST_ROOT/guest-document-bundles/$TEST_PRIOR_DOCUMENT_SHA.json"
    elif [[ "${3:-}" == *'/run/buddy-guest-documents.json'* ]]; then
      printf '%s false\n' "$TEST_ROOT/guest-document-bundles/$TEST_DOCUMENT_SHA.json"
    else
      id=$(cat "$TEST_ROOT/serving")
      health=healthy
      if [[ "$id" == "$rollback_id" ]]; then health=${TEST_SLOT_HEALTH:-healthy}; fi
      printf '%s %s /test/buddy\n' "$id" "$health"
    fi ;;
  'compose -f')
    [[ "$*" == 'compose -f - up -d --no-deps --no-build --pull never --timeout 120 --wait --wait-timeout 330 buddy' ]] || exit 93
    if [[ ${TEST_FENCE_REMNANTS:-0} == 1 ]]; then
      [[ -e "$TEST_ROOT/removed-$drained_container" && -e "$TEST_ROOT/removed-$recovery_container" ]] || exit 111
    fi
    payload=$(cat)
    case "$payload" in
      *"image: dungeonmindbuddy:$candidate"*) id=$candidate_id ;;
      *"image: dungeonmindbuddy:$rollback"*) id=$rollback_id ;;
      *"image: dungeonmindbuddy:$successor"*) id=$successor_id ;;
      *) exit 94 ;;
    esac
    printf '%s\n' "$payload" > "$TEST_ROOT/payload-$id"
    printf '%s\n' "$id" >> "$TEST_ROOT/activations"
    printf '%s\n' "$id" > "$TEST_ROOT/serving" ;;
  *) exit 95 ;;
esac
STUB
chmod +x "$scratch/bin/"*
export PATH="$scratch/bin:$PATH"

reset() {
  printf '%s\n' "$1" > "$scratch/serving"
  : > "$scratch/activations"
  : > "$scratch/public-checks"
}
run() {
  bash "$scratch/activate" "${1:-$candidate}" > "$scratch/stdout" 2> "$scratch/stderr"
}

printf 'do not truncate\n' > "$scratch/protected"
ln -s "$scratch/protected" "$scratch/lock"
if run; then exit 1; fi
[[ $(cat "$scratch/protected") == 'do not truncate' && ! -s "$scratch/activations" ]]
if BUDDY_DEPLOY_LOCK_HELD=1 run 9<>"$scratch/protected"; then exit 1; fi
grep -F 'missing inherited Buddy deployment lock' "$scratch/stderr"
rm "$scratch/lock"
reset "$rollback_id"
if FAIL_PUBLIC=1 run; then echo 'Failed release accepted' >&2; exit 1; fi
[[ ! -e "$scratch/completed/$candidate" ]]
reset "$rollback_id"
run
grep -Fx "BUDDY_LIVE $candidate $candidate_id" "$scratch/stdout"
[[ $(cat "$scratch/activations") == "$candidate_id" ]]
grep -Fx "BUDDY_COMPLETED $candidate $candidate_id" "$scratch/completed/$candidate"

# A conflicting completion marker must never be silently replaced.
printf 'BUDDY_COMPLETED %s %s\n' "$candidate" "$rollback_id" > "$scratch/completed/$candidate"
reset "$candidate_id"
if run; then echo 'Conflicting completion marker accepted' >&2; exit 1; fi
grep -Fx "BUDDY_COMPLETED $candidate $rollback_id" "$scratch/completed/$candidate"
printf 'BUDDY_COMPLETED %s %s\n' "$candidate" "$candidate_id" > "$scratch/completed/$candidate"

# The shared entry point refuses missing locks, mismatched receipts and public
# authentication failures before any image deletion.
if BUDDY_DEPLOY_LOCK_HELD=1 "$scratch/retention" "$candidate" "$candidate_id" "$rollback_id" --prune-images >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
grep -F 'missing inherited deployment lock' "$scratch/stderr"
(
  flock -n 9
  if BUDDY_DEPLOY_LOCK_HELD=1 TEST_PUBLIC_AUTH_STATUS=200 "$scratch/retention" "$candidate" "$candidate_id" "$rollback_id" --prune-images >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
  grep -F 'public auth check failed' "$scratch/stderr"
  if BUDDY_DEPLOY_LOCK_HELD=1 "$scratch/retention" "$candidate" "$rollback_id" "$rollback_id" --prune-images >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
  grep -F 'serving receipt changed' "$scratch/stderr"
  [[ ! -e "$scratch/removals" ]]
) 9>"$scratch/lock"

reset "$rollback_id"
for unsafe in DRAINED_STATUS=running RECOVERY_NAME=/unknown EXTRA_MOUNT=1 EXTRA_FS_DATA=1; do
  if env TEST_FENCE_REMNANTS=1 "$unsafe" bash "$scratch/activate" "$candidate" > "$scratch/stdout" 2> "$scratch/stderr"; then exit 1; fi
  grep -F 'Buddy Compose slot contains an unverified container; serving rollback was left running' "$scratch/stderr"
  [[ ! -s "$scratch/activations" && $(cat "$scratch/serving") == "$rollback_id" ]]
  [[ ! -e "$scratch/removed-$drained_container" && ! -e "$scratch/removed-$recovery_container" ]]
done
TEST_FENCE_REMNANTS=1 run
grep -Fx "BUDDY_FENCE_CONTAINER_RETIRED $drained_container" "$scratch/stdout"
grep -Fx "BUDDY_FENCE_CONTAINER_RETIRED $recovery_container" "$scratch/stdout"
grep -Fx "BUDDY_LIVE $candidate $candidate_id" "$scratch/stdout"

reset "$candidate_id"
run
[[ ! -s "$scratch/activations" ]]

reset "$rollback_id"
if FAIL_READY=1 run; then exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
[[ $(cat "$scratch/serving") == "$rollback_id" ]]
[[ $(cat "$scratch/activations") == "$candidate_id"$'\n'"$rollback_id" ]]

reset "$rollback_id"
if FAIL_PUBLIC=1 run; then exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
[[ ! -s "$scratch/stdout" ]]
[[ $(cat "$scratch/serving") == "$rollback_id" ]]
[[ $(cat "$scratch/public-checks") == "$candidate_id"$'\n'"$rollback_id" ]]

reset "$rollback_id"
if PUBLIC_CANDIDATE_STATUS=302 run; then exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
[[ ! -s "$scratch/stdout" ]]
[[ $(cat "$scratch/serving") == "$rollback_id" ]]

reset "$candidate_id"
if FAIL_PUBLIC=1 run; then exit 1; fi
grep -F 'already serving candidate did not pass public readiness' "$scratch/stderr"
[[ ! -s "$scratch/stdout" && ! -s "$scratch/activations" ]]

reset "$rollback_id"
for unapproved in "../../compose" "cccccccccccccccccccccccccccccccccccccccc"; do
  if run "$unapproved"; then exit 1; fi
  [[ ! -s "$scratch/activations" && $(cat "$scratch/serving") == "$rollback_id" ]]
done
if CANDIDATE_PIN_OVERRIDE="$rollback_id" run; then exit 1; fi
grep -F 'staged image does not match' "$scratch/stderr"
if TEST_OWNER=1000 run; then exit 1; fi
grep -F 'deployment policy is not controlled by root' "$scratch/stderr"
(
  flock -n 9
  : > "$scratch/policy-checks"
  if run; then exit 1; fi
  grep -F 'another Buddy deploy is active' "$scratch/stderr"
  [[ ! -s "$scratch/policy-checks" ]]
) 9> "$scratch/lock"
[[ ! -s "$scratch/activations" ]]
reset "$rollback_id"
if INTERRUPT_RECEIPT=1 run; then exit 1; fi
[[ $(cat "$scratch/activations") == "$candidate_id" ]]
grep -Fx "BUDDY_LIVE $candidate $candidate_id" "$scratch/receipt"
printf 'candidate_tag=dungeonmindbuddy:%s\ncandidate_id=%s\nrollback_tag=dungeonmindbuddy:%s\nrollback_id=%s\nrollback_revision=%s\n' \
  "$staged" "$staged_id" "$rollback" "$rollback_id" "$rollback" > "$scratch/releases/$staged.conf"
printf 'guest_graph_enabled=1\nguest_graph_space=space:test\nguest_graph_revision=rev:test\n' >> "$scratch/releases/$staged.conf"
printf 'dungeonmindbuddy:%s %s\n' \
  "$candidate" "$candidate_id" "$rollback" "$rollback_id" \
  "$referenced" "$referenced_id" "$staged_alias" "$staged_id" \
  "$obsolete" "$obsolete_id" > "$scratch/retire-images"
reset "$rollback_id"
if FAIL_PUBLIC=1 run; then exit 1; fi
[[ ! -e "$scratch/removals" ]]
reset "$rollback_id"
if FAIL_RETENTION=1 run; then exit 1; fi
grep -F 'release is healthy and recorded; image retention did not finish' "$scratch/stderr"
[[ $(cat "$scratch/activations") == "$candidate_id" && ! -e "$scratch/removals" ]]
run
[[ $(cat "$scratch/removals") == "dungeonmindbuddy:$obsolete" ]]
printf 'candidate_id=%s\n' "$obsolete_id" >> "$scratch/releases/$staged.conf"
if run; then exit 1; fi
[[ $(cat "$scratch/removals") == "dungeonmindbuddy:$obsolete" && $(cat "$scratch/serving") == "$candidate_id" ]]
rm "$scratch/retire-images"
sed -i '$d' "$scratch/releases/$staged.conf"
rm "$scratch/removals"
reset "$candidate_id"
TEST_AUTO_RETENTION=1 TEST_IMAGE_CREATED=2099-01-01T00:00:00Z run
[[ ! -e "$scratch/removals" ]]
# Age alone does not establish completion. A proven completed record is
# protected by App-fence pins until those pins are explicitly retired.
printf 'candidate_tag=dungeonmindbuddy:%s\ncandidate_id=%s\nrollback_tag=dungeonmindbuddy:%s\nrollback_id=%s\nrollback_revision=%s\nregistry_digest=%s\n' \
  "$obsolete" "$obsolete_id" "$rollback" "$rollback_id" "$rollback" "$obsolete_digest" > "$scratch/releases/$obsolete.conf"
printf 'BUDDY_COMPLETED %s %s\n' "$obsolete" "$obsolete_id" > "$scratch/completed/$obsolete"
mkdir -p "$scratch/app-fence-packets/packet"
printf '{"schema":"buddy_app_fence_packet_v2","candidate_id":"%s","rollback_id":"%s","recovery_id":"%s"}\n' \
  "$obsolete_id" "$rollback_id" "$staged_id" > "$scratch/app-fence-packets/packet/manifest.json"
if TEST_COMPLETED_RETENTION=1 run; then echo 'Malformed v2 packet accepted' >&2; exit 1; fi
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
printf '{"schema":"buddy_app_fence_packet_v1","candidate_id":"%s","rollback_id":"%s","recovery_id":"%s","backup_id":null}\n' \
  "$obsolete_id" "$rollback_id" "$staged_id" > "$scratch/app-fence-packets/packet/manifest.json"
if TEST_COMPLETED_RETENTION=1 run; then echo 'Null backup pin accepted' >&2; exit 1; fi
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
printf '{"schema":"buddy_app_fence_packet_v1","candidate_id":"%s","rollback_id":"%s","recovery_id":"%s"}\n' \
  "$obsolete_id" "$rollback_id" "$staged_id" > "$scratch/app-fence-packets/packet/manifest.json"
TEST_COMPLETED_RETENTION=1 run
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
rm -r "$scratch/app-fence-packets"
TEST_CONTAINER_IMAGE="$obsolete_id" TEST_COMPLETED_RETENTION=1 run
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
# A pending release's rollback pin protects a completed image.
sed -i "s/$rollback_id/$obsolete_id/" "$scratch/releases/$staged.conf"
TEST_COMPLETED_RETENTION=1 run
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
sed -i "s/$obsolete_id/$rollback_id/" "$scratch/releases/$staged.conf"
TEST_COMPLETED_RETENTION=1 bash "$scratch/activate" "$candidate" --preview-images > "$scratch/stdout"
grep -Fx "BUDDY_COMPLETED_ELIGIBLE dungeonmindbuddy:$obsolete $obsolete_id" "$scratch/stdout"
[[ -f "$scratch/releases/$obsolete.conf" && ! -e "$scratch/removals" ]]
if FAIL_DIGEST=1 TEST_EXTRA_ALIASES=1 TEST_COMPLETED_RETENTION=1 run; then echo 'Interrupted cleanup accepted' >&2; exit 1; fi
[[ -e "$scratch/tag-deleted" && ! -e "$scratch/digest-deleted" && -f "$scratch/releases/$obsolete.conf" && -f "$scratch/completed/$obsolete" ]]
TEST_DANGLING=1 TEST_EXTRA_ALIASES=1 TEST_COMPLETED_RETENTION=1 bash "$scratch/activate" "$candidate" --prune-images > "$scratch/stdout"
[[ -f "$scratch/releases/$obsolete.conf" && -f "$scratch/completed/$obsolete" ]]
TEST_EXTRA_ALIASES=1 TEST_COMPLETED_RETENTION=1 bash "$scratch/activate" "$candidate" --prune-images > "$scratch/stdout"
grep -Fx "BUDDY_APPROVAL_RETIRED dungeonmindbuddy:$obsolete $obsolete_id" "$scratch/stdout"
[[ ! -e "$scratch/releases/$obsolete.conf" && ! -e "$scratch/completed/$obsolete" ]]
grep -Fx "dungeonmindbuddy:$obsolete" "$scratch/removals"
grep -Fx "ghcr.io/drakosfire/dungeonmindbuddy@$obsolete_digest" "$scratch/removals"
grep -Fx "dungeonmindbuddy:$extra_tag" "$scratch/removals"
grep -Fx "ghcr.io/drakosfire/dungeonmindbuddy@$extra_digest" "$scratch/removals"
rm "$scratch/removals" "$scratch/tag-deleted" "$scratch/digest-deleted" "$scratch/extra-tag-deleted" "$scratch/extra-digest-deleted"

printf '%s\n' "$buddy_cache" > "$scratch/retire-cache"
reset "$rollback_id"
if FAIL_PUBLIC=1 run; then exit 1; fi
[[ ! -e "$scratch/cache-removed" ]]
reset "$rollback_id"
if CACHE_SHARED=true run; then exit 1; fi
grep -F 'release is healthy and recorded; build cache retention did not finish' "$scratch/stderr"
[[ $(cat "$scratch/activations") == "$candidate_id" && ! -e "$scratch/cache-removed" ]]
if CACHE_RECLAIMABLE=false run; then exit 1; fi
if CACHE_DESCRIPTION='unrelated cache' run; then exit 1; fi
[[ ! -e "$scratch/cache-removed" ]]
run
[[ -e "$scratch/cache-removed" ]]
run
# A staged guest candidate gets its pinned baseline; rollback does not inherit it.
printf 'guest_graph_enabled=1\nguest_graph_space=space:test\nguest_graph_revision=rev:test\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
run
grep -F 'DMB_HOSTED_GUEST_GRAPH_ENABLED: "1"' "$scratch/payload-$candidate_id"
grep -F 'DMB_GUEST_GRAPH_SOURCE_SPACE: "space:test"' "$scratch/payload-$candidate_id"
grep -F 'DMB_GUEST_GRAPH_SOURCE_REVISION: "rev:test"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if GUEST_ENV_MISSING=1 run; then echo 'Candidate missing guest settings accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
if grep -F 'DMB_HOSTED_GUEST_GRAPH_ENABLED' "$scratch/payload-$rollback_id"; then echo 'Rollback inherited candidate settings' >&2; exit 1; fi
# Build is candidate-only, checked at runtime, and requires Graph.
printf 'guest_build_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_BUILD_ENABLED: "1"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=0 run; then echo 'Candidate missing guest Build switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
if grep -F 'DMB_HOSTED_GUEST_BUILD_ENABLED' "$scratch/payload-$rollback_id"; then echo 'Rollback inherited guest Build' >&2; exit 1; fi
mkdir "$scratch/guest-document-bundles"
printf '%s' '{"version":1,"graph_space":"space:test","graph_revision":"rev:test","documents":[{"title":"Source","markdown":"A clue."}]}' > "$scratch/bundle"
TEST_DOCUMENT_SHA=$(sha256sum "$scratch/bundle" | cut -d' ' -f1)
export TEST_DOCUMENT_SHA
cp "$scratch/bundle" "$scratch/guest-document-bundles/$TEST_DOCUMENT_SHA.json"
printf 'guest_document_sha=%s\n' "$TEST_DOCUMENT_SHA" >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 run
grep -F "DMB_GUEST_DOCUMENT_BUNDLE_SHA256: \"$TEST_DOCUMENT_SHA\"" "$scratch/payload-$candidate_id"
grep -F '/run/buddy-guest-documents.json:ro' "$scratch/payload-$candidate_id"
printf '%s' '{"version":1,"graph_space":"space:test","graph_revision":"rev:prior","documents":[{"title":"Prior","markdown":"Old clue."}]}' > "$scratch/prior-bundle"
TEST_PRIOR_DOCUMENT_SHA=$(sha256sum "$scratch/prior-bundle" | cut -d' ' -f1)
export TEST_PRIOR_DOCUMENT_SHA
cp "$scratch/prior-bundle" "$scratch/guest-document-bundles/$TEST_PRIOR_DOCUMENT_SHA.json"
printf 'guest_prior_document_sha=%s\n' "$TEST_PRIOR_DOCUMENT_SHA" >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 run
grep -F "DMB_GUEST_PRIOR_DOCUMENT_BUNDLE_SHA256: \"$TEST_PRIOR_DOCUMENT_SHA\"" "$scratch/payload-$candidate_id"
grep -F '/run/buddy-guest-prior-documents.json:ro' "$scratch/payload-$candidate_id"
printf ' ' >> "$scratch/guest-document-bundles/$TEST_PRIOR_DOCUMENT_SHA.json"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 run; then echo 'Changed prior guest bundle accepted' >&2; exit 1; fi
grep -F 'prior guest document bundle digest mismatch' "$scratch/stderr"
sed -i '/^guest_prior_document_sha=/d' "$scratch/releases/$candidate.conf"
unset TEST_PRIOR_DOCUMENT_SHA
printf 'guest_plan_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_PLAN_ENABLED: "1"' "$scratch/payload-$candidate_id"
printf 'guest_play_enabled=1\nguest_media_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_PLAY_ENABLED: "1"' "$scratch/payload-$candidate_id"
grep -F 'DMB_HOSTED_GUEST_MEDIA_ENABLED: "1"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=0 TEST_GUEST_MEDIA_ENABLED=1 run; then echo 'Missing Play switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=0 run; then echo 'Missing media switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
printf 'guest_buddy_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_BUILD_BUDDY_ENABLED: "1"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 TEST_GUEST_CONVERSATION_ENABLED=0 run; then echo 'Missing guest conversation switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
! grep -q 'DMB_HOSTED_GUEST_BUILD_BUDDY_ENABLED' "$scratch/payload-$rollback_id"
printf 'guest_play_buddy_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 TEST_GUEST_PLAY_BUDDY_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_PLAY_BUDDY_ENABLED: "1"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 run; then echo 'Missing Play Buddy switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
! grep -q 'DMB_HOSTED_GUEST_PLAY_BUDDY_ENABLED' "$scratch/payload-$rollback_id"
printf 'guest_build_proposals_enabled=1\n' >> "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 TEST_GUEST_PLAY_BUDDY_ENABLED=1 TEST_GUEST_BUILD_PROPOSALS_ENABLED=1 run
grep -F 'DMB_HOSTED_GUEST_BUILD_PROPOSALS_ENABLED: "1"' "$scratch/payload-$candidate_id"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 TEST_GUEST_PLAY_BUDDY_ENABLED=1 run; then echo 'Missing Build proposals switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
! grep -q 'DMB_HOSTED_GUEST_BUILD_PROPOSALS_ENABLED' "$scratch/payload-$rollback_id"
sed -i '/^guest_play_buddy_enabled=/d' "$scratch/releases/$candidate.conf"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 TEST_GUEST_PLAY_ENABLED=1 TEST_GUEST_MEDIA_ENABLED=1 TEST_GUEST_BUDDY_ENABLED=1 run; then echo 'Build proposals accepted without Play Buddy' >&2; exit 1; fi
grep -F 'guest Build proposals require guest Play Buddy' "$scratch/stderr"
printf 'guest_play_buddy_enabled=1\n' >> "$scratch/releases/$candidate.conf"
sed -i '/^guest_build_proposals_enabled=/d' "$scratch/releases/$candidate.conf"
sed -i '/^guest_play_buddy_enabled=/d' "$scratch/releases/$candidate.conf"
sed -i '/^guest_buddy_enabled=/d' "$scratch/releases/$candidate.conf"
sed -i '/^guest_plan_enabled=/d' "$scratch/releases/$candidate.conf"
reset "$rollback_id"
if run; then echo 'Play without Plan accepted' >&2; exit 1; fi
grep -F 'guest Play requires guest Plan' "$scratch/stderr"
printf 'guest_plan_enabled=1\n' >> "$scratch/releases/$candidate.conf"
sed -i '/^guest_play_enabled=/d; /^guest_media_enabled=/d' "$scratch/releases/$candidate.conf"
reset "$rollback_id"
TEST_LEGACY_ENV=1 TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=1 run
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 TEST_GUEST_PLAN_ENABLED=0 run; then echo 'Candidate missing guest Plan switch accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
sed -i '/^guest_plan_enabled=/d' "$scratch/releases/$candidate.conf"
reset "$rollback_id"
if TEST_GUEST_BUILD_ENABLED=1 FAIL_PUBLIC=1 run; then echo 'Failed guest release accepted' >&2; exit 1; fi
grep -Fx "BUDDY_ROLLED_BACK $rollback $rollback_id" "$scratch/stderr"
if grep -F 'buddy-guest-documents.json' "$scratch/payload-$rollback_id"; then echo 'Rollback inherited guest document bundle' >&2; exit 1; fi
printf ' ' >> "$scratch/guest-document-bundles/$TEST_DOCUMENT_SHA.json"
if TEST_GUEST_BUILD_ENABLED=1 run; then echo 'Changed document bundle accepted' >&2; exit 1; fi
grep -F 'guest document bundle digest mismatch' "$scratch/stderr"
sed -i '/^guest_document_sha=/d' "$scratch/releases/$candidate.conf"
sed -i '/^guest_graph_enabled=/d' "$scratch/releases/$candidate.conf"
if TEST_GUEST_BUILD_ENABLED=1 run; then echo 'Guest Build without Graph accepted' >&2; exit 1; fi
grep -F 'guest Build requires guest Graph' "$scratch/stderr"
sed -i '/^guest_build_enabled=/d' "$scratch/releases/$candidate.conf"
printf 'forward_only=1\n' >> "$scratch/releases/$candidate.conf"
rm -f -- "$scratch/completed/$candidate"
reset "$rollback_id"
if FAIL_PUBLIC=1 run; then exit 1; fi
[[ $(<"$scratch/activations") == "$candidate_id" && ! -e "$scratch/completed/$candidate" ]]
grep -F 'candidate did not become healthy; retry or recover forward' "$scratch/stderr"
release_digest=$(sha256sum "$scratch/releases/$candidate.conf" | cut -d' ' -f1)
grep -Fx "$candidate $candidate_id $release_digest $rollback_id" "$scratch/forward-attempt"
reset "$referenced_id"
if run; then exit 1; fi
grep -F 'Buddy Compose slot differs from the pinned forward attempt' "$scratch/stderr"
[[ ! -s "$scratch/activations" ]]
reset ''
: > "$scratch/serving"
run || { cat "$scratch/stderr" >&2; exit 1; }
[[ $(<"$scratch/activations") == "$candidate_id" && ! -e "$scratch/forward-attempt" ]]
grep -Fx "BUDDY_LIVE $candidate $candidate_id" "$scratch/stdout"

reset "$rollback_id"
if PUBLIC_CANDIDATE_STATUS=503 run; then exit 1; fi
printf 'candidate_tag=dungeonmindbuddy:%s\ncandidate_id=%s\nrollback_tag=dungeonmindbuddy:%s\nrollback_id=%s\nrollback_revision=%s\nforward_only=1\n' \
  "$successor" "$successor_id" "$candidate" "$candidate_id" "$candidate" > "$scratch/releases/$successor.conf"
reset "$candidate_id"
if TEST_SLOT_STATUS=exited FAIL_READY=1 TEST_LIVE_ROOT=/test/foreign run "$successor"; then exit 1; fi
[[ ! -s "$scratch/activations" && -f "$scratch/forward-attempt" ]]
TEST_SLOT_STATUS=exited FAIL_READY=1 run "$successor" || { cat "$scratch/stderr" >&2; exit 1; }
[[ $(<"$scratch/activations") == "$successor_id" && ! -e "$scratch/forward-attempt" ]]
grep -Fx "BUDDY_LIVE $successor $successor_id" "$scratch/stdout"

reset "$rollback_id"
if INTERRUPT_ATTEMPT=1 run; then exit 1; fi
[[ ! -s "$scratch/activations" && -f "$scratch/forward-attempt" ]]
if INTERRUPT_ATTEMPT=1 run "$successor"; then exit 1; fi
[[ ! -s "$scratch/activations" && -f "$scratch/forward-attempt" ]]
TEST_SLOT_HEALTH=unhealthy run "$successor" || { cat "$scratch/stderr" >&2; exit 1; }
[[ $(<"$scratch/activations") == "$successor_id" && ! -e "$scratch/forward-attempt" ]]
printf 'Activation, no-op, rollback, image, guest baseline and cache retention checks passed.\n'
