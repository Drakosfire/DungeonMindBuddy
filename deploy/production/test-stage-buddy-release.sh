#!/usr/bin/env bash
set -euo pipefail
umask 077
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export TEST_ROOT=$scratch
printf -v revision '%040d' 1
printf -v rollback '%040d' 2
printf -v digest 'sha256:%064d' 3
printf -v candidate_id 'sha256:%064d' 4
printf -v rollback_id 'sha256:%064d' 5
export revision rollback digest candidate_id rollback_id
mkdir "$scratch/releases" "$scratch/bin"
sed -e "s|/etc/buddy-deploy|$scratch|" \
    -e "s|/run/lock/buddy-production-deploy.lock|$scratch/lock|g" \
    "$src/stage-buddy-release" > "$scratch/stage"
cat > "$scratch/bin/stat" <<'STUB'
#!/usr/bin/env bash
if [[ $1 == -Lc ]]; then printf '%s 600\n' "$(id -u)"; exit 0; fi
printf '0 700\n'
STUB
cat > "$scratch/bin/docker" <<'STUB'
#!/usr/bin/env bash
set -eu
printf '%s\n' "$*" >> "$TEST_ROOT/docker"
case "$*" in
  "info --format {{.DockerRootDir}}") printf '%s\n' "$TEST_ROOT" ;;
  "image inspect --format {{.Id}} ghcr.io/drakosfire/dungeonmindbuddy@$digest")
    [[ ${TEST_INSTALLED_CANDIDATE:-0} == 1 ]] || exit 1
    printf '%s\n' "$candidate_id" ;;
  "image inspect "*":$rollback")
    printf '%s %s\n' "$rollback_id" "$rollback" ;;
  "pull --platform linux/amd64 ghcr.io/drakosfire/dungeonmindbuddy@$digest")
    touch "$TEST_ROOT/pulled" ;;
  "run --rm --name buddy-doc-seed-probe-"*)
    [[ "$*" == *'--network=none --read-only --memory=256m --cpus=1 --pids-limit=64 --cap-drop=ALL --security-opt=no-new-privileges'* ]] || exit 89
    if [[ ${TEST_PROBE_STUCK:-0} == 1 ]]; then printf '%s' "$4" > "$TEST_ROOT/probe-owner"; exit 1; fi
    [[ ${TEST_NO_DOCUMENT_SEED:-0} != 1 ]] ;;
  'ps -aq --no-trunc --filter '*)
    if [[ ${TEST_PROBE_LIST_FAILURE:-0} == 1 ]]; then exit 92; fi
    if [[ -f "$TEST_ROOT/probe-owner" ]]; then printf '%064d\n' 7; fi ;;
  'inspect --format '*0000000000000000000000000000000000000000000000000000000000000007)
    [[ -f "$TEST_ROOT/probe-owner" ]] || exit 1
    printf '%064d ' 7
    if [[ ${TEST_PROBE_OTHER_OWNER:-0} == 1 ]]; then printf 'unrelated-owner'; else cat "$TEST_ROOT/probe-owner"; fi ;;
  'rm -f 0000000000000000000000000000000000000000000000000000000000000007')
    rm "$TEST_ROOT/probe-owner"
    touch "$TEST_ROOT/probe-cleaned" ;;
  "image inspect "*"@$digest")
    if [[ "$*" == *org.dungeonmindbuddy.serving-parent* ]]; then
      printf '%s %s linux/amd64 %s %s\n' "$candidate_id" "$revision" "${TEST_GUEST_BUILD-review=0;page=0;home=}" "${TEST_SERVING_PARENT-<no value>}"
    else
      printf '%s %s linux/amd64 %s\n' "$candidate_id" "$revision" "${TEST_GUEST_BUILD-review=0;page=0;home=}"
    fi ;;
  "image ls "*)
    if [[ -e "$TEST_ROOT/tag" ]]; then printf 'dungeonmindbuddy:%s\n' "$revision"; fi ;;
  "image tag ghcr.io/drakosfire/dungeonmindbuddy@$digest dungeonmindbuddy:$revision")
    printf '%s\n' "$candidate_id" > "$TEST_ROOT/tag" ;;
  "image inspect "*":$revision")
    printf '%s %s\n' "$(cat "$TEST_ROOT/tag")" "$revision" ;;
  *) exit 90 ;;
esac
STUB
cat > "$scratch/bin/df" <<'STUB'
#!/usr/bin/env bash
if [[ ${TEST_AFTER_PULL_LOW:-0} == 1 && -e "$TEST_ROOT/pulled" ]]; then
  printf 'Avail\n1\n'
else
  printf 'Avail\n%s\n' "${TEST_DOCKER_AVAILABLE:-8589934592}"
fi
STUB
chmod +x "$scratch/bin/"*
export PATH="$scratch/bin:$PATH"
record="$scratch/releases/$revision.conf"
run() { bash "$scratch/stage" "$revision" "$digest" "$candidate_id" "$rollback" "$rollback_id" "$@"; }
refuse() {
  if run >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Unexpected staging success' >&2; exit 1; fi
  grep -F -- "$1" "$scratch/stderr"
  [[ ! -s "$scratch/stdout" ]]
}
printf 'do not truncate\n' > "$scratch/protected"
ln -s "$scratch/protected" "$scratch/lock"
if run >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
[[ $(cat "$scratch/protected") == 'do not truncate' && ! -e "$record" ]]
if BUDDY_DEPLOY_LOCK_HELD=1 run 9<>"$scratch/protected" >"$scratch/stdout" 2>"$scratch/stderr"; then exit 1; fi
grep -F 'missing inherited Buddy deployment lock' "$scratch/stderr"
rm "$scratch/lock"
(
  flock -n 9
  refuse 'another Buddy deploy is active'
  [[ ! -e "$scratch/docker" && ! -e "$record" ]]
) 9>"$scratch/lock"
TEST_DOCKER_AVAILABLE=8589934591 refuse 'Docker storage has less than 8 GiB free'
! grep -q '^pull ' "$scratch/docker"
[[ ! -e "$record" ]]
TEST_DOCKER_AVAILABLE=1 TEST_INSTALLED_CANDIDATE=1 refuse 'Docker storage has less than 8 GiB free'
run >"$scratch/stdout"
: > "$scratch/docker"
TEST_DOCKER_AVAILABLE=1 TEST_INSTALLED_CANDIDATE=1 run >"$scratch/stdout"
! grep -q '^pull ' "$scratch/docker"
rm "$record" "$scratch/tag"
: > "$scratch/docker"
TEST_AFTER_PULL_LOW=1 refuse 'Docker storage has less than 8 GiB free'
[[ -e "$scratch/pulled" && ! -e "$record" && ! -e "$scratch/tag" ]]
TEST_AFTER_PULL_LOW=1 TEST_INSTALLED_CANDIDATE=1 refuse 'Docker storage has less than 8 GiB free'
rm "$scratch/pulled"
: > "$scratch/docker"
TEST_GUEST_BUILD= refuse 'registry image does not match'
[[ ! -e "$scratch/tag" && ! -e "$record" ]]
printf '%s\n' "$rollback_id" > "$scratch/tag"
refuse 'candidate tag does not match'
[[ $(cat "$scratch/tag") == "$rollback_id" && ! -e "$record" ]]
rm "$scratch/tag"
run
run
grep -Fx "candidate_id=$candidate_id" "$record"
grep -Fx "rollback_id=$rollback_id" "$record"
grep -Fx "registry_digest=$digest" "$record"
[[ $(grep -c '^image tag ' "$scratch/docker") == 1 ]]
mkdir "$scratch/completed"
printf 'BUDDY_COMPLETED %s %s\n' "$revision" "$candidate_id" > "$scratch/completed/$revision"
printf '# different approval\n' >> "$record"
refuse 'existing release policy differs'
[[ -f "$scratch/completed/$revision" ]]
sed -i '$d' "$record"
# An interrupted or failed restage invalidates the prior completion marker.
TEST_DOCKER_AVAILABLE=1 refuse 'Docker storage has less than 8 GiB free'
[[ ! -e "$scratch/completed/$revision" && -f "$record" ]]
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Guest image accepted as default' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
if run invalid-mode >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Invalid mode accepted' >&2; exit 1; fi
grep -F 'invalid staging mode' "$scratch/stderr"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run guest-graph >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Missing baseline accepted' >&2; exit 1; fi
grep -F 'missing guest Graph baseline policy' "$scratch/stderr"
printf 'guest_graph_space=space:test\nguest_graph_revision=rev:test\n' > "$scratch/guest-graph.conf"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run guest-graph
grep -Fx 'guest_graph_enabled=1' "$record"
grep -Fx 'guest_graph_space=space:test' "$record"
grep -Fx 'guest_graph_revision=rev:test' "$record"
printf 'guest_graph_space=space:changed\nguest_graph_revision=rev:test\n' > "$scratch/guest-graph.conf"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run guest-graph >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Retargeted baseline accepted' >&2; exit 1; fi
grep -F 'existing release policy differs' "$scratch/stderr"
printf 'guest_graph_space=space:test\nguest_graph_revision=rev:test\n' > "$scratch/guest-graph.conf"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run guest-graph
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' TEST_SERVING_PARENT=wrong run guest-graph-serving >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Wrong serving parent accepted' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' TEST_SERVING_PARENT="$rollback" run guest-graph-serving
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' TEST_SERVING_PARENT="$rollback" run guest-graph >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Serving image accepted without parent verification' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
# Guest Build requires a distinct image configuration and a pinned guest Graph baseline.
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1' run guest-build >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Graph-only image accepted as guest Build' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-serving
grep -Fx 'guest_build_enabled=1' "$record"
grep -Fx 'guest_graph_enabled=1' "$record"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-serving
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT=wrong run guest-build-serving >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Wrong Build serving parent accepted' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' run guest-graph >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Build approval silently downgraded' >&2; exit 1; fi
grep -F 'existing release policy differs' "$scratch/stderr"
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' run guest-graph >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Build image accepted as Graph-only' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' run guest-build
grep -Fx 'guest_build_enabled=1' "$record"
rm "$record" "$scratch/tag"
mkdir "$scratch/guest-document-bundles"
printf '%s' '{"version":1,"documents":[{"title":"Source","markdown":"A clue."}]}' > "$scratch/guest-documents-template.json"
template_sha=$(sha256sum "$scratch/guest-documents-template.json" | cut -d' ' -f1)
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving invalid >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Invalid template digest accepted' >&2; exit 1; fi
grep -F 'invalid guest document template digest' "$scratch/stderr"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" TEST_NO_DOCUMENT_SEED=1 run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Image without document seeding accepted' >&2; exit 1; fi
grep -F 'candidate image lacks guest document seeding' "$scratch/stderr"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" TEST_PROBE_STUCK=1 run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Failed probe accepted' >&2; exit 1; fi
[[ -e "$scratch/probe-cleaned" && ! -e "$scratch/probe-owner" ]]
rm "$scratch/probe-cleaned"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" TEST_PROBE_STUCK=1 TEST_PROBE_OTHER_OWNER=1 run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Foreign probe removed' >&2; exit 1; fi
[[ -e "$scratch/probe-owner" && ! -e "$scratch/probe-cleaned" ]]
grep -F 'document probe cleanup uncertain' "$scratch/stderr"
rm "$scratch/probe-owner"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" TEST_PROBE_LIST_FAILURE=1 run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Uncertain probe cleanup accepted' >&2; exit 1; fi
grep -F 'document probe cleanup uncertain' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving "$template_sha"
bundle_sha=$(sed -n 's/^guest_document_sha=//p' "$record")
[[ "$bundle_sha" =~ ^[0-9a-f]{64}$ && -f "$scratch/guest-document-bundles/$bundle_sha.json" ]]
python3 - "$scratch/guest-document-bundles/$bundle_sha.json" <<'PY'
import json, sys
bundle = json.load(open(sys.argv[1]))
assert bundle['graph_space'] == 'space:test' and bundle['graph_revision'] == 'rev:test'
assert bundle['documents'] == [{'title': 'Source', 'markdown': 'A clue.'}]
PY
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving "$template_sha"
printf ' ' >> "$scratch/guest-documents-template.json"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Changed template accepted' >&2; exit 1; fi
grep -F 'invalid guest document template' "$scratch/stderr"
printf '%s' '{"version":1,"documents":[{"title":"Source","markdown":"A clue."}]}' > "$scratch/guest-documents-template.json"
printf ' ' >> "$scratch/guest-document-bundles/$bundle_sha.json"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Changed existing bundle accepted' >&2; exit 1; fi
grep -F 'guest document bundle differs from its digest' "$scratch/stderr"
rm "$scratch/guest-documents-template.json"
ln -s "$scratch/bundle-symlink-target" "$scratch/guest-documents-template.json"
printf '%s' '{}' > "$scratch/bundle-symlink-target"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-build-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Symlink template accepted' >&2; exit 1; fi
grep -F 'symlink in deployment policy' "$scratch/stderr"
rm "$scratch/guest-documents-template.json" "$scratch/guest-document-bundles/$bundle_sha.json" "$record" "$scratch/tag"
printf '%s' '{"version":1,"documents":[{"title":"Source","markdown":"A clue."}]}' > "$scratch/guest-documents-template.json"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1' TEST_SERVING_PARENT="$rollback" run guest-plan-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Build-only image accepted as guest Plan' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1' TEST_SERVING_PARENT="$rollback" run guest-plan-documents-serving "$template_sha"
grep -Fx 'guest_plan_enabled=1' "$record"
grep -Fx 'guest_build_enabled=1' "$record"
grep -Fx "guest_document_sha=$bundle_sha" "$record"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1' TEST_SERVING_PARENT=wrong run guest-plan-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Wrong Plan serving parent accepted' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
rm "$record" "$scratch/tag"
printf '%s' '{"version":1,"graph_space":"space:test","graph_revision":"rev:prior","documents":[{"title":"Prior","markdown":"Old clue"}]}' > "$scratch/prior-bundle"
prior_sha=$(sha256sum "$scratch/prior-bundle" | cut -d' ' -f1)
printf 'guest_prior_document_sha=%s\n' "$prior_sha" >> "$scratch/guest-graph.conf"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1' TEST_SERVING_PARENT="$rollback" run guest-plan-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Missing prior bundle accepted' >&2; exit 1; fi
grep -F 'missing prior guest document bundle' "$scratch/stderr"
cp "$scratch/prior-bundle" "$scratch/guest-document-bundles/$prior_sha.json"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1' TEST_SERVING_PARENT="$rollback" run guest-plan-documents-serving "$template_sha"
grep -Fx "guest_prior_document_sha=$prior_sha" "$record"
sed -i '/^guest_prior_document_sha=/d' "$scratch/guest-graph.conf"
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1' TEST_SERVING_PARENT="$rollback" run guest-play-media-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Plan-only image accepted as Play/media' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1' TEST_SERVING_PARENT="$rollback" run guest-play-media-documents-serving "$template_sha"
grep -Fx 'guest_play_enabled=1' "$record"
grep -Fx 'guest_media_enabled=1' "$record"
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1' TEST_SERVING_PARENT="$rollback" run guest-buddy-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Image without Buddy accepted' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1' TEST_SERVING_PARENT="$rollback" run guest-buddy-documents-serving "$template_sha"
grep -Fx 'guest_buddy_enabled=1' "$record"
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1' TEST_SERVING_PARENT="$rollback" run guest-play-buddy-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Old Buddy image accepted as Play Buddy' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1;play-buddy=1' TEST_SERVING_PARENT="$rollback" run guest-play-buddy-documents-serving "$template_sha"
grep -Fx 'guest_play_buddy_enabled=1' "$record"
rm "$record" "$scratch/tag"
if TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1;play-buddy=1' TEST_SERVING_PARENT="$rollback" run guest-build-proposals-documents-serving "$template_sha" >"$scratch/stdout" 2>"$scratch/stderr"; then echo 'Old Play Buddy image accepted as Build proposals' >&2; exit 1; fi
grep -F 'registry image does not match' "$scratch/stderr"
TEST_GUEST_BUILD='review=0;page=0;home=;graph=1;build=1;plan=1;play=1;media=1;buddy=1;play-buddy=1;build-proposals=1' TEST_SERVING_PARENT="$rollback" run guest-build-proposals-documents-serving "$template_sha"
grep -Fx 'guest_build_proposals_enabled=1' "$record"
grep -Fx 'guest_play_buddy_enabled=1' "$record"
rm "$record" "$scratch/tag"
BUDDY_FORWARD_ONLY=1 run
grep -Fx 'forward_only=1' "$record"
BUDDY_FORWARD_ONLY=1 run
if run; then echo 'Forward-only policy silently downgraded' >&2; exit 1; fi
printf 'Staging, idempotency, conflict, guest mode and lock checks passed.\n'
