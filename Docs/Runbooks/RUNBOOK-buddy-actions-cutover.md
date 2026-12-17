# Publish and deploy a Buddy image from GitHub Actions

Use this for a reviewed image-only release on the existing production Compose
configuration. Use the [production runbook](RUNBOOK-buddy-production-deployment.md)
for dependency, schema, proxy and persistent-state changes. For migration 0172,
retain the separate paired backup rehearsal and migration procedure.

## Routine image update

For an existing host with unchanged deployment configuration and compatible
data and schema, use [Publish and approve one release](#publish-and-approve-one-release)
and the activation steps below. Confirm the observed serving parent, pin the
candidate and compatible rollback image, keep the existing protected staging
and activation steps, confirm readiness, and smoke the changed workflow where
applicable. Use the one-time setup only when provisioning or changing that setup.
Reuse evidence for unchanged behavior on a serving port. Compare the effective
code and release settings and check differences that can affect the change.

Use the [production runbook](RUNBOOK-buddy-production-deployment.md) for first
deployment or for the affected boundary when changing database or persistent
state, dependencies that affect deployment, permissions, proxy, or recovery
compatibility. Record pending evidence and its owner at the delivery gate
where it applies.

## Publish and activate in one run

For an approved compatible image-only change, dispatch the publisher on main
with `activate=true`. Keep the current guest settings and authorized document
digest. Use the exact healthy predecessor from its receipt. This example is
for the full guest Build proposals mode only. Verify the intended guest mode,
serving revision, image, schema compatibility and release holds before dispatch.

```bash
gh workflow run publish-buddy-image.yml --ref main \
  -f revision="${revision:?}" -f serving_parent="${rollback_revision:?}" \
  -f hosted_guest_graph=true -f hosted_guest_build=true -f hosted_guest_plan=true \
  -f hosted_guest_play=true -f hosted_guest_media=true -f hosted_guest_buddy=true \
  -f hosted_guest_play_buddy=true -f hosted_guest_build_proposals=true \
  -f activate=true -f rollback_revision="$rollback_revision" \
  -f rollback_id="${rollback_image_id:?}" -f document_digest="${document_digest:?}" \
  -f release_mode=guest-build-proposals-documents-serving
```

Publication still defaults to build and publish only. The publisher records
the manifest digest and verifies its config digest against the local image ID.
Activation uses these outputs in the existing protected production queue.
Keep BUDDY_DEPLOY_KEY in buddy-production only. The activation call explicitly
passes that secret by name and the called job binds the production environment.
Omitting the mapping left the key empty in run 50090694198. Never put the key
in the build environment or inherit unrelated secrets.
Require a successful activation job, staged and live receipts, public checks
and the affected signed-in smoke check. If activation fails, reconcile receipts
and the healthy serving identity before using the separate deployment dispatch
below with the published digest and candidate ID. Do not rebuild just to retry.
Use the existing separate procedures for forward-only changes and App fences.

## Observe an Actions run

Use one observer for each run. Run `python3 scripts/watch_buddy_run.py RUN_ID`
with the numeric ID from the Actions URL. For frequent use supply a read-only
Actions token via GH_TOKEN or GITHUB_TOKEN in the environment. Public requests
share a limited anonymous quota. The observer reads only the selected Buddy run
and never dispatches work. It reports the attempt, UTC and conclusion. A 502
here identifies the GitHub API read path. Compare its request ID and time with
the deployment logs before attributing any outage to Buddy.

Exit 0 means GitHub reported success, 1 means a completed non-success, and 2
means unknown. Recheck the same run after an unknown outcome. Consecutive
transient errors get up to four retries with jitter and server delay hints
within a 20-minute observation window. Start another observation for a longer
migration. Never use a polling failure as permission to retry a release.

## Submit parallel release work

### Combine compatible work before dispatch

Release a lone eligible change immediately. When several approved changes
are waiting, or when an active release finishes, check the live receipt
once and group compatible changes **before publication**. The agent making
the dispatch owns the run through verification. Other owners follow that
run and verify their affected workflows. Use the existing PR threads for
coordination. No new queue or periodic delay is required.

1. Pick the newest already-approved candidate containing the waiting changes
   on the same release line. Compare the full range from the verified live
   revision. Include intervening changes in the review. For main, inspect
   `git log --first-parent --oneline "$rollback_revision..$revision"` and
   `git diff --stat "$rollback_revision" "$revision"`. Verify ancestry with
   `git merge-base --is-ancestor "$rollback_revision" "$revision"` and check
   that each included merge is on that first-parent line and still effective.
2. Require the same healthy parent SHA and image, guest configuration,
   document digest, schema and recovery compatibility. Respect each owner's
   release authority, holds and first-release assignments. A pending approval,
   migration, data fence, incompatible writer, overlay or uncertain range
   ends the group. Release only an eligible prefix. Never deploy an arbitrary
   main tip or skip an intervening change by omitting it from the record.
3. Record included PRs, exact destination and parent, and per-change smoke
   checks in the dispatch owner's PR. Recheck for an existing matching run
   before dispatch. Use [one compatible activation](#publish-and-activate-in-one-run).
   Link its run and receipt to each included PR. Verify each changed behavior
   before closing its release obligation. If a qualified image already exists,
   use the separate digest dispatch instead of rebuilding.
4. Leave dispatched and running requests alone. On unknown status, observe
   the existing run and reconcile receipts. If the parent changed, reassess
   eligibility against the new live identity before publishing anything.

For example, two approved UI fixes with the same release settings followed
by a migration can ship together at the second fix's SHA. The migration keeps
its own fence. If the second fix has a release hold, only the first can ship.
If the first is held, neither can ship on that line.

Track [combined publications](https://github.com/Drakosfire/DungeonMindBuddy/actions/workflows/publish-buddy-image.yml)
and [standalone deployments](https://github.com/Drakosfire/DungeonMindBuddy/actions/workflows/deploy-buddy.yml)
by run ID. For a combined publication check the activation job explicitly.

GitHub runs one deployment at a time and allows up to 100 pending runs. It
orders the queue by when requests start waiting for the concurrency group.
One run owns staging, activation, public checks, and the resulting receipt.
The host deployment lock also protects against simultaneous host commands.

If another release changes the expected serving revision or image ID, the
host rejects the queued request before staging. Check the new serving receipt,
requalify rollback compatibility, and submit fresh pins. For a serving overlay,
its owner must also rebuild and publish against the new serving parent.
The queue continues with the next request. Inspect each run for its own
`BUDDY_STAGED`, `BUDDY_LIVE`, and public readiness results.

If an App-fence run reports a live candidate but image retention is incomplete,
do not repeat the migration. An operator can retry only retention while that
exact candidate is still healthy and serving. Use the same six pinned values
from the original reviewed request, in this order: revision, registry digest,
candidate image ID, prior revision, prior image ID, packet digest.

```bash
read -r -a fence_pins -p 'Six original App-fence pins: '
[[ ${#fence_pins[@]} == 6 ]]
sudo /usr/bin/python3 -I - "${fence_pins[@]}" <<'EOF'
import fcntl, os, stat, sys
path = '/run/lock/buddy-production-deploy.lock'
fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
opened, named = os.fstat(fd), os.lstat(path)
if (not stat.S_ISREG(opened.st_mode) or opened.st_uid != 0
        or opened.st_mode & 0o022
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)):
    raise SystemExit('Untrusted Buddy deployment lock')
fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
os.dup2(fd, 9)
os.set_inheritable(9, True)
env = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': '/root',
       'BUDDY_DEPLOY_LOCK_HELD': '1'}
program = '/usr/local/sbin/deploy-buddy-app-fence'
os.execve(program, [program, '--retry-retention', *sys.argv[1:]], env)
EOF
```

The retry revalidates the sealed packet, serving identity and v2 restore
qualification, then retries the v2 artifact cleanup and shared image retention.
It does not rerun migration or activation.

## One-time production setup

1. An operator installs the reviewed deploy/production/deploy-buddy-release as
   /usr/local/sbin/deploy-buddy-release (root:root, mode 0755). Use a dedicated
   buddy-deploy OS account with no password login or Docker membership. Keep its
   SSH authorized-keys file and parent directories under operator control.
   Install only the public half of the Actions key, with this prefix:

   ```text
   restrict,command="/usr/bin/sudo -n /usr/local/sbin/deploy-buddy-release \"$SSH_ORIGINAL_COMMAND\""
   ```

   Append the key type and public key on the same line. The forced command only
   accepts one fixed-format request with immutable candidate and rollback pins. Use a sudoers drop-in installed with visudo that
   grants that account only the fixed executable:

   ```sudoers
   buddy-deploy ALL=(root) NOPASSWD: /usr/local/sbin/deploy-buddy-release
   ```

   Replace the prior activation-only sudoers grant and forced command. Install
   the reviewed dispatcher, shared retention helper, and all callers from the
   same pinned revision. Obtain the reviewed installer hash and the five new
   and current installed hashes from the release handoff. Use `missing` for an
   absent helper. Enter each five-hash list in this fixed order: `buddy-image-retention`,
   `stage-buddy-release`, `deploy-buddy-app-fence`, `activate-buddy-release`,
   `deploy-buddy-release`. From the pinned checkout, run:

   ```bash
   read -r -p 'Reviewed installer SHA-256: ' installer_sha
   read -r -a new_hashes -p 'Five reviewed new hashes: '
   read -r -a old_hashes -p 'Five current installed hashes (or missing): '
   [[ ${#new_hashes[@]} == 5 && ${#old_hashes[@]} == 5 ]]
   sudo bash -s -- "$PWD/deploy/production" "$installer_sha" "${new_hashes[@]}" "${old_hashes[@]}" <<'EOF'
   set -euo pipefail
   source_dir=$1; installer_sha=$2; shift 2
   [[ "$installer_sha" =~ ^[0-9a-f]{64}$ ]]
   tmp=$(mktemp /usr/local/sbin/.buddy-bootstrap.XXXXXX)
   trap 'rm -f -- "$tmp"' EXIT
   install -o root -g root -m 0755 "$source_dir/install-buddy-helpers" "$tmp"
   [[ "$(sha256sum "$tmp" | cut -d' ' -f1)" == "$installer_sha" ]]
   "$tmp" "$source_dir" "$@"
   EOF
   ```

   Verify installed hashes against the reviewed revision. Git history holds the
   prior helpers for recovery. The lock prevents Buddy deployment helpers from
   running during installation; it does not stop unrelated Docker operations.

2. Create /etc/buddy-deploy and its releases subdirectory as root:root with
   mode 0700. Install compose.conf as root:root, mode 0600. This Bash file
   fixes the Docker context, project, project directory, protected env file
   and existing Compose files. All referenced files and their parent
   directories must be writable only by trusted production operators.
   Use the exact serving configuration, leaving off the release-specific image
   override. If that override changes anything besides the image, incorporate
   its non-image settings in the trusted base first. Keep every argument
   absolute where it denotes a file or directory.

   ```bash
   compose=(/usr/bin/docker --context default compose --project-name buddy
     --project-directory /path/to/current/launch-directory
     --env-file /path/to/current/compose.env
     -f /path/to/current/compose.production.yaml
     -f /path/to/current/compose.host.yaml)
   upstream=http://127.0.0.1:8080
   persistent_root=/srv/dungeonmindbuddy
   ```

   Use the actual production loopback port and bind mount, and keep the
   current container's protected environment file selection. Never store
   application secrets in either deployment policy file.

3. Create the GitHub environment buddy-production and restrict deployments to
   main. Manual dispatch starts the job. The server-side release record below
   provides operator authorization and binds the exact candidate and rollback.
   Set BUDDY_DEPLOY_HOST to the SSH hostname or IP and BUDDY_DEPLOY_KNOWN_HOSTS
   to the independently verified host-key line for that exact name. Set the
   environment secret BUDDY_DEPLOY_KEY to the dedicated private key.

4. Restrict the separate `buddy-image-release` environment to the `main`
   branch and set its `BUDDY_IMAGE_PUBLICATION_ENABLED` variable to `true`.
   This environment needs no production SSH key.

## Publish and approve one release

Run **Publish Buddy release image** on GitHub Actions from `main`, with the
full reviewed first-parent commit as `revision`. Copy the immutable registry
reference from the successful run summary. The image uses the default guest
build configuration unless `hosted_guest_graph` is explicitly selected. The
selected build uses a separate registry tag and records `graph=1` in its guest
configuration label. This build option alone does not enable the backend or
select the authorized snapshot; verify those settings during activation. For the guest Build editor, also select `hosted_guest_build=true`; it requires guest Graph, uses a distinct image tag, and records `graph=1;build=1` in the guest configuration label. Both flags default off. Derive the expected local image ID from the manifest:

```bash
candidate_image_id=$(docker buildx imagetools inspect --raw "$registry_ref" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["config"]["digest"])')
registry_digest=${registry_ref##*@}
```

For an App reader fence from main, also supply `serving_parent` with
the currently serving source SHA. Leave `serving_pr` empty. The publisher
verifies that the candidate is on main's first-parent history and attaches
the predecessor to the image label. The reader-fence dispatcher checks the
label against the sealed packet and the healthy serving identity.

For a guest Graph serving overlay, first merge its reviewed PR into the exact
serving branch. Set the protected `buddy-image-release` environment variable
`BUDDY_SERVING_RELEASE_BRANCH` to that branch. Dispatch the publisher from
`main` with `hosted_guest_graph=true`, the merged PR number in `serving_pr`,
its merge SHA in `revision`, and the currently serving source SHA in
`serving_parent`. The publisher verifies the PR is merged to that configured
branch and its merge is the current branch tip. The specified live serving
SHA must either be its first parent or an ancestor of that parent with an
identical Git tree. The image label records the exact specified live SHA, which
must also match the rollback source used in staging. Keep the serving and
rollback image pins unchanged until staging and activation.

Set `registry_digest` to the `sha256:…` portion of that registry reference.
Verify the candidate's compatibility with the current schema and data.
Record the currently serving healthy image as the compatible rollback.
The rollback image must already be tagged and present on the host.
Dispatch **Deploy Buddy (image only)** from main using the approved values:

```bash
gh workflow run deploy-buddy.yml --ref main \
  -f revision="$revision" -f registry_digest="$registry_digest" \
  -f candidate_id="$candidate_image_id" -f rollback_revision="$rollback_revision" \
  -f rollback_id="$rollback_image_id" -f release_mode="${release_mode:-default}" \
  -f document_digest="${document_digest:-}"
```

The production operator authorizes the exact request before dispatch. For an
App-fence release, use the sealed packet acceptance described below as that
authorization. The
`buddy-production` environment restricts the workflow to main. The dispatcher
checks the healthy serving rollback, stages, and activates under a single lock.
Confirm both `BUDDY_STAGED` and `BUDDY_LIVE` with the candidate image ID.

Until the production operator replaces the activation-only forced command,
continue staging as root and dispatch with the revision alone. After the
forced command changes, the dispatcher requires all candidate and rollback pins.

Before staging either guest mode, install a root-owned, root-only `/etc/buddy-deploy/guest-graph.conf` containing the authorized baseline as shell assignments `guest_graph_space=<space>` and `guest_graph_revision=<revision>`. Use the exact approved identifiers; the helper validates and freezes them in the release record. Changing them cannot retarget an existing staged release. Do not include credentials.

For a main-line guest Graph image, choose `guest-graph` as the workflow release mode.
For a guest Graph serving overlay, choose `guest-graph-serving` instead. That
mode requires the candidate's serving-parent label to equal the rollback source
SHA; ordinary guest mode rejects a labeled serving image. The default
release mode continues to accept only the default build.

The command pulls by registry digest, verifies the candidate and rollback
identities, and creates `/etc/buddy-deploy/releases/<full-candidate-sha>.conf`
under the deployment lock. Confirm the resulting `BUDDY_STAGED` receipt.
Guest records also contain the enabled switch and the two validated baseline identifiers. For a guest Build image, use `guest-build` for a main-line release or `guest-build-serving` for a serving overlay. The stage helper requires the Build-specific image label and records `guest_build_enabled=1`; the activator sets and verifies the Build runtime switch only for the candidate. Rollback uses the existing base Compose configuration. The activator supplies and verifies them for the candidate only; rollback uses the existing base Compose policy. Release records contain these literal fields:

For the merged guest Buddy discussion capability, select `hosted_guest_buddy=true`
alongside guest Graph, Build, Plan, Play, and media when publishing the reviewed
serving image. Use `guest-buddy-documents-serving` for staging, with the document
template digest as the workflow document digest. The image identity includes `buddy=1`;
the stage record binds it to the candidate and activation checks all three guest
conversation switches. This does not enable guest Buddy effects or establish a
live-provider test. Existing release modes remain available with Buddy off.

To include guest Play discussion, also select `hosted_guest_play_buddy=true`.
Use `guest-play-buddy-documents-serving` when staging; it requires the distinct
`play-buddy=1` image identity and records the candidate-only Play Buddy switch.
An earlier Buddy-only image cannot be staged as a Play Buddy release.

For guest Build proposals, also select `hosted_guest_build_proposals=true` and
stage with `guest-build-proposals-documents-serving` and the same document
template digest as the workflow document digest. Its distinct `build-proposals=1` image
identity and staged setting enable the candidate's existing Build proposal flow.
A Play Buddy-only image is rejected for this mode. Rollback uses the base
Compose policy; this switch alone does not establish production acceptance.

For a serving release that includes approved guest source pages, install a root-owned
`/etc/buddy-deploy/guest-documents-template.json` and a root-owned
`/etc/buddy-deploy/guest-document-bundles` directory. The template is UTF-8 JSON
with `version: 1` and a `documents` list of `{title, markdown}` objects. Compute
its lowercase SHA-256 and pass it as the workflow document digest, after the literal mode
`guest-build-documents-serving`. Stage binds the template to the existing approved
Graph policy, stores a content-addressed read-only bundle, and records its digest.
Keep that artifact for provenance and rollback. A changed template or existing
release record is rejected. Activation verifies the bundle digest and mounts only
that bundle read-only for the candidate; rollback does not inherit the mount.

```bash
candidate_tag=dungeonmindbuddy:<full-candidate-sha>
candidate_id=sha256:<candidate-image-id>
rollback_revision=<full-current-serving-sha>
rollback_tag=dungeonmindbuddy:<full-current-serving-sha>
rollback_id=sha256:<current-serving-image-id>
registry_digest=sha256:<immutable-registry-manifest-digest>
```

## Activate and verify

Dispatch **Deploy Buddy (image only)** from main with the candidate and rollback pins above.
It waits for the fixed Buddy service to become ready, with pulling and building
disabled. It checks the serving image, health, data mount and loopback binding.
If the candidate fails, it attempts to restore the verified prior image and
reports the failure even when rollback succeeds. If rollback fails, follow the
production runbook. Use the release log's BUDDY_LIVE line to confirm the image
identity, then verify the public HTTPS readiness and signed-out auth response.
Only one deploy may run at a time. Do not run a manual Compose cutover
concurrently with this workflow.

## Retire obsolete image tags

After confirming public HTTPS readiness, the activator records the serving
revision and image ID in `/etc/buddy-deploy/serving` and emits the same
`BUDDY_LIVE` receipt. After a healthy, public-ready routine activation, it also
records an identity-bound completion marker. Restaging invalidates that marker
under the deployment lock before any pull. The shared retention helper uses
valid completion markers, not age, to identify superseded routine approvals.
It removes their eligible Buddy tag and GHCR digest aliases before removing the
approval and marker. Unmarked legacy and pending approvals stay protected until
explicitly reconciled. Unknown aliases or hidden images keep their receipt and
produce `BUDDY_IMAGE_RETAINED` output for investigation.

The optional root-owned `/etc/buddy-deploy/retire-images` list separately
approves exact obsolete tags; it does not by itself remove registry digests.

The operator writes one approved obsolete tag and full Docker image ID per
line, separated by one space. Use only `dungeonmindbuddy:<full-sha>` tags.
Update the list under `/run/lock/buddy-production-deploy.lock`. Retained
release approvals must use the literal assignments shown above or be written by the staging
command. Malformed approvals or a changed image ID stop retention.

The serving and rollback images, pending approval pins, App-fence packet pins,
and all running and stopped container image IDs are protected. A cleanup
failure leaves the healthy release serving. Correct the retirement policy and repeat the same
activation to retry cleanup. Check the serving receipt before deciding
whether recovery is needed.

To preview or apply image retention manually as root, use the current serving
revision from the receipt. The helper reacquires the production lock and checks
the healthy image, public readiness and signed-out auth. These modes do not
recreate the service.

```bash
sudo bash -c '
  set -euo pipefail
  read -r marker revision image < /etc/buddy-deploy/serving
  test "$marker" = BUDDY_LIVE
  /usr/local/sbin/activate-buddy-release "$revision" --preview-images
'
```

After checking the eligible tags, repeat with `--prune-images` to apply.
The apply mode recalculates eligibility under the lock. Check the
`BUDDY_COMPLETED_ELIGIBLE`, `BUDDY_IMAGE_RETIRED`, `BUDDY_APPROVAL_RETIRED`,
and `BUDDY_IMAGE_RETAINED` output and disk free space. Neither mode prunes volumes.

## Retire obsolete build cache

For the shared default BuildKit builder, the operator can add a root-owned
`/etc/buddy-deploy/retire-cache` file under the same lock. Put one approved
full cache ID per line. Use the builder's disk-usage report to confirm each
record belongs to Buddy and is obsolete. The activator only prunes approved
records that still match the Buddy Hermes setup or patch instructions and
report as non-shared and reclaimable. It verifies each ID is gone afterward.
An absent list disables cache removal. Cache failure leaves the healthy
release serving and can be retried through the same activation.

## Reusable App reader-fence operator

The v2 packet uses the same Actions deployment workflow and shared host lock.
The release operator installs the versioned host program once, from a root-owned
staging copy of the reviewed source. Use
[install-reusable-app-fence](../../deploy/production/install-reusable-app-fence)
with the current trusted helper SHA-256 and a root-owned JSON host policy.
Install the operator that sets `ACTIONS_PREFLIGHT_AND_FINAL_ARCHIVE_REQUIRED`
before dispatching releases through the automatic preflight workflow.
The policy has exactly `postgres_image`, `postgres_server_version`, and
`production_postgres_container`. Confirm those values against the current
official App database runtime. Capture `BUDDY_APP_FENCE_PROGRAM_INSTALLED`
and verify the reported program hash matches the manifest. The installer
preserves already installed v1 programs.

Run **Publish Buddy App backup utility** from main with the healthy
predecessor revision, registry digest, and image ID. Use the resulting
`BUDDY_APP_BACKUP` receipt to add `backup_registry_digest` and `backup_id`
to the v2 manifest. Put the same tool ID in `release.json` as `backup_tool`,
and include the exact `source_schema` and `target_schema`. Other fixed
fields come from the installed program policy. Set recovery revision and
image to the candidate. The host applies the program's fixed recovery
entry point. During preparation and before applying the transition, the
operator verifies that the candidate and forward recovery images both match
the exact `guest_build` label in the sealed manifest. The recovery entry
point pauses Buddy turn dispatch and preserves history and
citation routes. The reviewed packet pins the fixed recovery configuration. The Actions
preflight qualifies it against an isolated restored archive before draining writes.

The v2 contract covers reader-fence migrations that preserve the protected
data domains. The host pulls the backup utility by digest, verifies its
purpose and predecessor identity, and checks actual App revisions before
and after migration. App data, paths, commands, and recovery code stay with
their existing host owners. Changes to the installed recovery behavior or
PostgreSQL policy require a separately reviewed bootstrap.

## Forward-only activation on the current App schema

Use **Deploy Buddy (image only)** with `forward_only=true` when the new
image can write App records the current reader cannot decode and there is
no schema migration. Use the exact currently serving source and image for
the predecessor inputs on the first attempt. Preserve the existing guest
mode and document pins. Install the reviewed helper bundle before selecting
this option.

The host saves the forward-only setting with the staged release. Before
replacing Buddy, it records the exact candidate, staged approval digest and
observed slot image under the deployment lock. After an activation failure, the
host preserves the attempt and leaves the slot as-is for forward recovery.
Retry the exact release or publish a reviewed successor with the attempted
source and image as its parent. The
review must verify that the successor can read any state the attempted image
could have committed. Recovery requires the pinned Compose slot or an empty
slot. The host refuses an unrelated container or changed approval.

The pending attempt blocks normal rollback and App-fence dispatch. The host
clears it after the candidate passes readiness and the serving receipt is
durable. Confirm `BUDDY_LIVE` and the signed-in workflow after recovery.

## App reader-fence releases

Use **Deploy Buddy (App reader fence)** for an approved incompatible App reader
fence. The ordinary image-only workflow cannot safely migrate first and then
claim its old image is still a compatible rollback. This is a separate nonroutine
path; normal releases keep using **Deploy Buddy (image only)**.

The App-fence workflow uses the same `buddy-production` environment, SSH recipient
and pinned host key, GitHub deployment queue and host lock. Its fixed request is:

```text
app-fence <candidate-sha> <registry-digest> <candidate-image-id> <healthy-serving-sha> <healthy-serving-image-id> <packet-manifest-sha256>
```

Publish the candidate through Actions with the current guest build options and
the exact serving parent. A changed serving source requires a new lineage,
qualification and release record.

Bootstrap the data-only path once per vetted recovery program. Under the
production lock, install the reviewed `deploy-buddy-app-fence` helper and put
its recovery program in `/etc/buddy-deploy/app-fence-programs/<operator-sha256>`.
This root-owned directory contains `operator.py`, `dogfood_engine_transport.py`
and `policy.json`. Keep directories mode0700 and files mode0600. The policy
contains the fixed release configuration for that program, including backup
tool, production PostgreSQL pins and recovery behavior. The server refuses any
submitted release that changes these fixed fields. Keep the forced SSH command,
deploy key and sudoers grant scoped to the existing dispatcher. A new recovery
program or infrastructure policy requires a separately reviewed installation.

Review the cutover in this order:

1. Before dispatch, review the pinned release, operator, and focused source
   checks privately through the release lane. Review the exact
   `manifest.json`, `release.json`, and `qualification.json` together. Have
   an independent reviewer verify the manifest fingerprint against these files.
   Merge only the fingerprint as one lowercase SHA-256 line in
   `deploy/production/app-fence-releases/<candidate-sha>.sha256`.
2. During dispatch, the host dispatcher selects the root-owned program by
   the reviewed operator SHA-256, verifies the installed program files
   against the manifest, and requires every fixed release setting to match
   the installed policy. The operator then checks that the running App
   database uses the pinned PostgreSQL container and image and queries its
   server version read-only. These checks run before cutover and are the
   verification gate for an existing installation. A separate installation
   receipt is unnecessary. If the gate fails because the program or policy
   is missing or mismatched, have the production operator reconcile the
   installation with the reviewed release before retrying.

   If Actions reports `FileNotFoundError` before `BUDDY_STAGED`, the
   dispatcher reports the exception type without the missing path. Ask the
   production operator to use approved root access on the host. Ordinary
   SSH access can reach the host, but `/etc/buddy-deploy` is root-owned with
   mode `0700`. A permission error from that account does not show whether a
   file exists.

   Using the reviewed manifest's `files["operator.py"]` digest, check the
   directory and each expected file from a root shell:

   ```bash
   program_dir="/etc/buddy-deploy/app-fence-programs/<operator-sha256>"
   stat -c '%F %a %U %n' "$program_dir" \
     "$program_dir/operator.py" "$program_dir/dogfood_engine_transport.py" \
     "$program_dir/policy.json"
   sha256sum "$program_dir/operator.py" "$program_dir/dogfood_engine_transport.py"
   ```

   Compare the code hashes with the manifest and verify the installed policy
   privately against the packet. If a required file is missing, restore the
   reviewed installation through the installer above. If all three files
   match, continue checking the dispatcher's other host prerequisites. Before
   rerunning, confirm the sealed packet still names the healthy serving
   predecessor.

   Actions invokes the installed operator under the production lock.
   The operator captures a production backup while the
   predecessor serves. It restores the backup in isolation, verifies its
   fingerprint, rehearses the migration, and checks forward recovery and
   worker cleanup. It records the private proof and emits
   `BUDDY_APP_PREFLIGHT_PASSED` with the exact candidate pins. A failure
   leaves the predecessor serving.
3. The same run drains Buddy writers, captures a fresh production backup,
   and repeats the isolated restore and parity checks. It rechecks the live
   App stamp and writer closure before starting production migration. A
   failed final rehearsal leaves the migration unapplied.

Keep release and recovery metadata out of the public repository. The approved
fingerprint authorizes the workflow to test the pinned release. The fresh
production restore receipt is produced by that workflow and gates migration.

For v2, package the reviewed inputs with the offline builder. Use the exact
reviewed program directory and a new private output directory. The pins file
contains the manifest fields except `files`, which the builder computes.

```bash
python3 deploy/production/build_app_fence_packet.py \
  --pins "$pins" --release "$release" --qualification "$qualification" \
  --program "$reviewed_program" --output "$private_output"
```

The builder checks the packet with the dispatcher validator, preserves the
reviewed release and qualification bytes, and emits the fingerprint file and
private `release-data.json`. Send only the fingerprint through the PR. The
existing private review, host policy check, and final drained archive gate
still apply.

Stage a private environment secret `BUDDY_APP_FENCE_<candidate-sha>` in
`buddy-production`. Its value is a JSON object keyed by the three filenames.
Each value is the complete original UTF-8 file text, including the final
newline. Use manual dispatch from main with the exact pins. Actions checks
the submitted manifest against the reviewed fingerprint, then sends the JSON
on the authenticated deploy connection under standing authorization. It
never prints or publishes the release data. Remove the private secret after
deployment and recovery checks finish.

The server stages the data atomically under the existing deployment lock in
`/etc/buddy-deploy/app-fence-packets/<candidate-sha>`. It validates the submitted
manifest digest, every file hash and installed policy, and copies executable
files from the root-owned program. It preserves existing local journals.
No executable content or caller-selected host paths cross the SSH request.

`manifest.json` has exactly these fields:

- `schema`: `buddy_app_fence_packet_v1`.
- `candidate_revision`, `registry_digest`, `candidate_id`, `rollback_revision`,
  `rollback_id`: exact dispatch pins.
- `recovery_revision`, `recovery_id`: the separately qualified forward recovery;
  neither may be the incompatible initial rollback. It may share candidate code
  only when a distinct, explicitly qualified recovery configuration is recorded.
- `source_schema`, `target_schema`: exact App heads; target must advance.
- `guest_build`: exact published guest configuration label.
- `files`: SHA-256 map containing exactly the four other sealed files.

`release.json` belongs to the operator implementation and must bind
`candidate_source`/`candidate_image`, `old_source`/`old_image`, and
`recovery_source`/`recovery_image` to the manifest. The qualification object has
exactly `status: accepted`, `evidence_sha256` and the manifest's
`candidate_revision`, `candidate_id`, `recovery_revision`, `recovery_id`,
`source_schema`, `target_schema` fields. Its evidence hash identifies the actual
accepted source verification and release review record. The operator records
both rehearsal proofs at runtime. The merged record and manual dispatch
authorize staging and cutover for those exact pins. The final drained-archive
rehearsal still gates activation. A changed candidate, rollback, schema
transition, recovery plan or sealed contents requires a new reviewed record.

The sealed operator implements `prepare` then `apply` under inherited FD9. It
must verify that FD9 is the existing production lock instead of opening a second
lock on the same file. It owns bounded graceful drain, final consistent backup,
required restore/parity/reader evidence, exact migrations, configuration-preserving
activation, and failure recovery. It must handle interruption safely, close its
workers/connections and record uncertain states. Before migration, restarting the
unchanged compatible old release may be valid; after an incompatible fence it
must use the qualified forward recovery or stop for coordinated recovery. Never
automatically restore over production. Include the exact recovery images/artifacts
in the packet's preparation; the transport pulls only the candidate registry digest.

The operator may retain a drained predecessor and a never-started recovery
container for investigation. Docker rename preserves Compose labels, so these
copies are still members of the production Buddy service. For a new packet,
use `buddy-erasure<revision>-stopped-<container-id-prefix>` or
`buddy-dogfood<revision>-stopped-<container-id-prefix>` for the predecessor and
`buddy-erasure<revision>-recovery-<image-id-prefix>` or
`buddy-dogfood<revision>-recovery-<image-id-prefix>` for recovery. Use the
numeric App revision and a 12-character hex prefix. Disable the drained
predecessor's restart policy and keep durable state in bind mounts.

Before an image-only cutover, the activator confirms the healthy rollback is
running and checks its Compose service slot under the deployment lock. It
removes only recognized stopped fence containers whose bind mounts match the
running service and whose writable layer shows only Docker init or mount
scaffolding. This step leaves the images and mounts in place. If inspection
finds an unexpected container or writable state, retain it and investigate
before retrying. The healthy rollback keeps serving.

The transport rechecks the sealed packet around both phases, requires the expected
healthy serving identity before preparation and after it, and validates the pulled
candidate's image, source, platform, serving-parent and guest labels. It emits
`BUDDY_STAGED` only after preparation, and `BUDDY_LIVE` only after successful apply
leaves the exact candidate healthy. Any nonzero operator result remains a failed
workflow, even if forward recovery succeeds. A lost connection or missing receipt
requires journal/serving reconciliation; never blindly replay migration work.

Dispatch the new workflow from `main` with the six request pins above. Confirm its
stage/live receipts and public readiness/signed-out401 checks, then perform the
release-specific signed-in smoke. Retain the Actions URL, packet digest, immutable
registry digest, source/image, recovery outcome and app evidence in the owning
handoff. Installing this transport alone does not qualify APP0212 or any packet.

### App-fence host storage

After a reusable App-fence release reaches the exact healthy serving image and
passes public readiness and signed-out auth, the installed helper performs
storage cleanup under the deployment lock. It can remove the temporary local
backup utility download by its verified registry digest when no other packet,
image reference or container pins it. The utility remains reproducible from
the immutable registry artifact. It also removes a superseded never-started
recovery container after verifying its completed journal, exact identity,
configuration, and writable layer. The current release and the prior schema's
recovery container remain protected. Record the before and after Docker disk
usage and the cleanup disposition alongside the Actions run. Shared layers
can make the disk usage delta smaller than the image's nominal size.

Normal Buddy image and builder retention continues through the ordinary
cutover path. App-fence cleanup keeps database restore archives, active and
failed release evidence, and stopped service containers for the existing
retirement path. Prune a production archive only under a separately approved
retention policy with a verified recoverable copy. Incomplete cleanup leaves the
healthy cutover receipt intact and is visible as `BUDDY_APP_FENCE_CLEANUP`.
The first release with a reusable operator has no older reusable recovery
container to retire.
