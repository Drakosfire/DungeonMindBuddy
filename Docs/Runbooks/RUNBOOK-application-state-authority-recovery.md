# RUNBOOK — Buddy APP-STATE durable authority and recovery

**Status:** ACTIVE operator procedure (born 2026-09-07, post-tmpfs-loss rebrief)
**Authority:** [Application-state architecture](../Design/ARCHITECTURE-application-state-layer.md) and this operator procedure.
**Substrate:** `compose.postgres.app-state.yml` — `dungeonbuddy-app-state-pg19` on `127.0.0.1:54332`, with an explicitly selected external PG19 volume

**Upgrading an existing PG16 authority:** complete the [local PG19 transition](RUNBOOK-buddy-local-postgres19-transition.md) before starting this Compose definition. It requires a separately restored and verified PG19 volume. Keep the shared PG16 server running for its other databases; never mount its volume under PG19.

### Establishing or replacing authority

The original temporary App database was lost before a source backup could be
captured. Provision a new empty authority only when absence or loss is verified.
Prove migration to head, fingerprint, external backup, clean-target restore,
fingerprint parity, and survival through container replacement. Reconstructing
historical rows from files is a separate governed operation. If a valid source
exists, preserve it and follow the source-bearing migration and rollback
procedures instead of bootstrapping empty state.

### Graph support generations

APP 0294 records changes to the page, map and binding inputs that can alter
a graph display independently of Core history. Each managed World has a
token. Changes to shared media storage, truncation and unresolved owners
also invalidate a shared token. A token grants no access. Reuse requires
both tokens on the same active binding plus independent principal, revision
and Core source checks. Use a fresh display if any check is unavailable.

Stop writers and verify the target database, owner and recovery copy before
applying 0294. Installing triggers takes table locks. As the App owner run
the [read-only grant](../../deploy/production/grant-graph-support.sql)
with psql error stopping enabled after migration, role recreation or
restore. Check inherited permissions if it refuses a broader grant. Confirm
a disposable page visibility change rotates its World token on commit
and leaves it unchanged on rollback. A restored database must pass the
same check. After proving restore fingerprint parity and before serving the
restored authority, rotate the shared Graph generation as the App owner:

```sql
UPDATE workspace.graph_support_generation SET generation=DEFAULT WHERE world_id IS NULL;
```

The shared generation invalidates compact displays held by signed-in browsers.
Clear in-memory graph caches before serving restored data.

To revert, stop Buddy, verify the backup and downgrade to 20261220_0293
with the 0294 migration package before starting the matching previous
image. Only invalidation metadata is removed. Reapplying 0294 issues fresh
tokens for existing Worlds. Coordinate later migrations before reverting.

### Conversation passage receipts

APP 0292 grants the existing runtime role read and append access to
`agent.passage_receipt`. Verify the database, owner and backup before migration.
After migration or role recreation, run the [passage receipt grant](../../deploy/production/grant-passage-receipt.sql)
as the table owner with psql error stopping enabled. Check inherited privileges if
the grant reports broader access. Verify runtime access to the parent turn IDs
and World IDs, the existing World claim check and its backing purge operation.
Keep receipts during rollback. Downgrade refuses to discard a saved change.
Exercise Save and repeated Undo in a disposable World before activating the action.

### Adventure combat receipt permissions

After App migration 0268, verify the target host, database, table owner and
recovery backup. Record the current table grants. Before routing traffic to
any image that uses roster receipts, run the
[receipt grant](../../deploy/production/grant-scene-roster-receipt.sql)
as the App table owner with psql error stopping enabled. The existing runtime
role needs combat schema usage. From 0268 onward, verify that the runtime can
also read the parent encounter and World IDs in `combat.scene_template`, use
the `workspace` schema, execute `workspace.check_world_write(text, boolean)`
and read the World claim in `workspace.purge_operation`. Migration 0262 grants
function execution only if the role already exists. Check these prerequisites
again after a role recreation. Ordinary receipt access is read and append.
World cleanup issues DELETE even for an empty roster. The grant enables row
security so only receipts for the World being retired in the same transaction
as the verified journal update can be removed. Apply it before enabling World
deletion. Use the table owner for backups and reapply the grant after restores
that omit ACLs. If broader write privileges are detected, stop and have the owner
review direct, inherited and PUBLIC grants before retrying. Keep receipts
intact during rollback. Verify preparation and exact retry on a disposable
card through the signed-in app. Check that only one encounter was created
and that reopening the card after reload shows the same roster.

### Image Library deletion permissions

Verify the production host, App database, table owner and current recovery backup.
As the App table owner apply [the media deletion grant](../../deploy/production/grant-media-deletion.sql)
with psql error stopping enabled. Verify the runtime has DELETE on those four tables only
within the scope of the new grant. Preserve Graph and map publication foreign keys.
Check a linked disposable image is refused before confirming removal of an unused test upload.

### First-save allocation permissions

After APP 0244 and role provisioning, verify the intended host, App database,
migration head, recovery evidence and table owner. As that owner apply
[the allocation grant](../../deploy/production/grant-first-save-allocation.sql)
with psql error stopping enabled. Verify the runtime can select and insert,
and cannot update, delete or truncate. Retry a signed-in first save and reload
the page. Running the migration as owner cannot prove runtime access.

### Build image move review permissions

After provisioning the App role and schema, verify the target host, App database,
table owner and recovery posture. As the table owner, apply the idempotent
[image move review grant](../../deploy/production/grant-build-image-move-review.sql)
with psql error stopping enabled. Confirm the runtime can read, insert and update
only revision and payload on this table. Check that identity updates and deletion
remain denied. Verify a saved Build image move reaches Review and reloads before
Apply. A successful test as the schema owner cannot establish runtime access.

### Native Graph operation journal permissions

After the App schema and `dmb_app_runtime` role are provisioned, apply the
reviewed [Graph journal grant](../../deploy/production/grant-native-graph-journal.sql)
as the App table owner against the intended App database. This is idempotent and
grants only the journal's required read, insert, and specific update columns;
it does not grant delete or access to other tables. Verify the host, database,
role and recovery posture before applying it, and test Graph prepare, confirm
and exact-operation recovery afterward. Do not print connection credentials.
**Tooling:** `scripts/application_state_authority.py` (`check` / `fingerprint` / `backup` / `restore` / `verify`)

## Local PostgreSQL topology

| Port | Container | Owner | Durability |
| --- | --- | --- | --- |
| 54329 | `dungeonmind-postgres-dev` | DungeonMind dev | **tmpfs — never durable** |
| 54330 | `dungeonmind-postgres-authority` | DungeonMind durable World authority | named volume |
| 54331 | `dungeonbuddy-app-state` | retained shared PG16 databases | named volume |
| 54332 | `dungeonbuddy-app-state-pg19` | **Buddy APP-STATE authority (this runbook)** | named volume |

Buddy APP-STATE and DungeonMind World are separate authorities. Never point Buddy at a DungeonMind database; the tooling blocks World DSNs as targets.

The APP-STATE Compose file uses the fixed container `dungeonbuddy-app-state-pg19`,
loopback port `54332`, and the external volume named by the required
`DMB_APP_STATE_PG19_VOLUME` variable. Set it only after verifying the exact
authority volume; do not persist it in `.env`. A different Compose project
name still refers to the same container and selected volume, and can cause
orphan cleanup in another project. Use the explicit `-p` in the commands;
ambient `COMPOSE_PROJECT_NAME` can override the file's default. For a restore
rehearsal or isolated parallel dogfood, provision a
[second clean target](#restore-into-a-second-clean-target-recovery-witness)
with a separate DSN. Before any migration or restore, check the host, port,
and database name against the intended target.

## Operating law

1. **No migrate-on-start.** Schema changes are explicit: `uv run python scripts/bootstrap_local_play.py apply` (or `python -m application_state.cli upgrade`) with the target DSN configured. Neither the compose service nor the Buddy API migrates on boot.
2. **Runtime reads exactly the configured DSN.** `DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL` is the only APP-STATE coordinate. There is no fallback database.
3. **Schema-at-head is never READY.** `check` without `--expect-fingerprint` reports **OBSERVED**. READY requires fingerprint parity against a trusted expected fingerprint (`check --expect-fingerprint` or `verify` / `restore`).
4. **Restore verifies dump bytes before replay.** The `.sha256` sidecar (or `--expect-sha256`) must match the dump; a missing or mismatched digest refuses restore. The `.fingerprint.json` sidecar (or `--expect-fingerprint`) is required — restore cannot claim READY without it.
5. **The volume is the destroy line.** Compose does not remove the external volume on `down` or `down -v`. Explicitly removing the selected authority volume destroys it; never remove it as part of ordinary stop/start. Retain the old PG16 volume separately through the verified rollback window.
6. **Local persistence is not remote backup.** External dumps via `backup` are the recovery artifact. Remote hosting/HA is Stage 8 and out of scope.
7. **Backups and fingerprints are local artifacts.** Do not commit dump bytes. Fingerprints contain no secrets; DSNs are always redacted in output.
8. **A named volume is not the durability proof.** Persistence is proven by creating recognizable product state through the product, surviving process and host lifecycle, deliberately destroying storage, and recovering the identical product object from an independently verified backup. Schema-at-head, pytest-green, and seed-after-kill are not that proof. Human witness: `Docs/Reports/REPORT-application-state-durability-drill.md` (Stage 2A, 2026-09-07).

## Bring up the durable authority (first birth)

```bash
# 1. For a genuinely new, empty authority only, first confirm no volume or
# existing authority uses this name, then create its external volume.
# Existing PG16 installations must follow the transition runbook instead.
export DMB_APP_STATE_PG19_VOLUME=dungeonbuddy_app_state_pg19_data
docker volume create "$DMB_APP_STATE_PG19_VOLUME"

# 2. Start the durable substrate
docker compose -p dungeonbuddy-app-state-pg19 -f compose.postgres.app-state.yml up -d --wait

# 3. Point this shell at the durable authority (local dev default credentials)
export DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL=\
postgresql://buddy:buddy-local-dev@127.0.0.1:54332/dungeonbuddy_application_state

# 4. Birth the schema explicitly (no migrate-on-start)
uv run python scripts/bootstrap_local_play.py apply

# 5. Observe: reachable, at head, fingerprint computed — not READY
uv run python scripts/application_state_authority.py check
# OBSERVED. Capture the fingerprint JSON if you will need a later READY check:
uv run python scripts/application_state_authority.py fingerprint --out out/application_state/birth.fingerprint.json
```

The startup command waits for PostgreSQL to accept TCP connections. Before migrating or checking a restore, use the intended DSN to confirm that an authenticated query succeeds.

## PostgreSQL client prerequisites

The local Compose service pins PostgreSQL 19. Use PostgreSQL 19 client tools on
the host that runs the recovery CLI, with PostgreSQL 19 on both the backup
source and the restore target. Verify the clients before starting a recovery.

```bash
pg_dump --version
pg_restore --version
```

Both commands should report major version 19. Install the PostgreSQL 19 client
tools and adjust PATH if either command is missing or resolves to another major.
The CLI checks that the required executable exists. This procedure covers
same-major recovery. Qualify cross-major restores independently before using
them for APP-STATE.

## Client deadlines and cancellation

Pass `--timeout-seconds N` to `backup` or `restore` to limit the PostgreSQL
client subprocess. The default leaves the client deadline unset. The option
does not time database inspection or fingerprinting. Ctrl-C during the client
call reports an interruption. After a timeout or interruption, use a fresh
backup output path or discard and recreate the disposable restore target
before retrying. Restore replays in one transaction. A timeout may occur
after the database commits but before the client reports success.

## Conversation erasure and retained backups

Permanent deletion removes the chat from live App state, including its messages,
drafts, conversation-owned proposals, and traces. Private prompt and diagnostic
files are registered to their conversation before creation and removed through
a retryable queue. Expired guest sessions use the same queue. Files written before
owner registration shipped can be traced to a chat when their saved diagnostic
references still exist. Older files with neither an owner nor a saved reference
require separate recovery inventory. Independently committed World work
remains available through its own surface.
Historical import and command receipts retain identifiers and verification
metadata for as long as the App state is retained.

Pre-deletion recovery copies can still contain the old chat or its diagnostics.
The operator retains and expires these copies under the deployment's backup
policy. Buddy does not apply an automatic expiry to operator-managed backups.
Before opening a recovered environment to users, account for erasures that
occurred after the backup by reconciling later deletion receipts when available.
An older backup alone cannot tell which conversations were subsequently erased.

## Routine backup

Choose a fresh dump path in an existing directory on a filesystem that supports
hard links. Backup stages all three files and publishes the dump after its
sidecars. If a process is killed during publication, use a fresh path for the
retry and inspect any leftover files before removing them.

```bash
uv run python scripts/application_state_authority.py backup \
  --source-dsn "$DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL" \
  --out out/application_state/authority-backup-$(date -u +%Y%m%dT%H%M%SZ).dump
```

Produces the custom-format dump plus `.sha256` and `.fingerprint.json` sidecars. The command fingerprints the same PostgreSQL snapshot that `pg_dump` imports and checks the source again after the dump; if the source changed mid-backup it fails — recapture, never claim a stale dump is current authority. Restore will refuse the dump if either sidecar is missing or the dump bytes no longer match the SHA-256 sidecar.

## Restore into a second clean target (recovery witness)

```bash
# 1. Create a clean target database on the durable server
PGPASSWORD=buddy-local-dev psql -h 127.0.0.1 -p 54332 -U buddy -d postgres \
  -c 'CREATE DATABASE dungeonbuddy_application_state_witness'

# 2. Restore: SHA-256 sidecar is verified before replay; fingerprint sidecar is the READY bar
uv run python scripts/application_state_authority.py restore \
  --target-dsn postgresql://buddy:buddy-local-dev@127.0.0.1:54332/dungeonbuddy_application_state_witness \
  --backup out/application_state/<dump>.dump \
  --expect-fingerprint out/application_state/<dump>.dump.fingerprint.json
# READY exit 0 only when dump digest matches and restored fingerprint matches expected;
# NOT_READY exit 2 with per-domain mismatches; missing/mismatched SHA-256 refuses restore

# 3. Drop the witness only after the proof is recorded
PGPASSWORD=buddy-local-dev psql -h 127.0.0.1 -p 54332 -U buddy -d postgres \
  -c 'DROP DATABASE dungeonbuddy_application_state_witness'
```

Restore refuses a target that already contains APP-STATE schemas — destructive restore over a live authority is not a supported operation. To re-birth intentionally, drop the database explicitly first (an operator decision, never a tool default).

## Container replacement survival

```bash
# Record the live fingerprint before recreate, then require it after:
# Set DMB_APP_STATE_PG19_VOLUME in this shell to the exact authority volume
# from the release record after checking its identity; do not guess the name.
uv run python scripts/application_state_authority.py fingerprint \
  --out out/application_state/pre-recreate.fingerprint.json
docker compose -p dungeonbuddy-app-state-pg19 -f compose.postgres.app-state.yml up -d --force-recreate
uv run python scripts/application_state_authority.py check \
  --expect-fingerprint out/application_state/pre-recreate.fingerprint.json
# READY only if the live fingerprint still matches; OBSERVED check is not enough
```

## Switching the runtime to the durable authority

Set `DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL` in `.env` to the durable coordinates and restart the Buddy API. The preflight (`scripts/bootstrap_local_play.py check`) reports redacted coordinates and fails closed if the authority is unreachable or behind head. After a switch, run `check --expect-fingerprint` against the pre-switch fingerprint JSON — a bare `check` is OBSERVED only.

## Failure modes and responses

| Symptom | Meaning | Response |
| --- | --- | --- |
| `check` exits 0, OBSERVED | reachable and at head; not a READY claim | capture `--expect-fingerprint` before treating it as recovered |
| `check` exits 2, unreachable | authority container down or wrong DSN | start the compose service; verify coordinates |
| `check` exits 2, behind head | schema not migrated | explicit `apply` with the target DSN configured |
| Restore replay fails or is interrupted | target state needs verification | discard and recreate the disposable target before retrying |
| `check` / `restore` exits 2, NOT_READY | live fingerprint does not match expected | investigate per-domain mismatches and recreate the disposable target before retrying |
| `restore` refuses SHA-256 mismatch / missing sidecar | dump bytes are unverified or tampered | recapture; never restore an unverified dump |
| `restore` refuses non-empty target | target already holds APP-STATE | use a second clean target; destructive restore is out of scope |
| `backup` reports source changed | writes during dump | recapture; never claim a stale dump |
| external volume explicitly deleted | authority destroyed | restore the newest external backup into a re-born empty database, then `check --expect-fingerprint` |

## History

- **2026-09-07:** the previous APP-STATE database lived on the tmpfs dev server (54329) and was destroyed by an ordinary container stop before any backup existed. This runbook and the durable substrate are the corrective authority. Repopulation of C1/C2 content through supported product seams is the Stage 2B successor.

## Historical adoption commands

Run these commands from the Buddy repository root with the repository's
Python environment. For database-backed adoption, confirm that the configured
application-state database is the intended recovery target.

- Preview World catalog metadata adoption using an explicit export and its
  expected SHA-256. Add `--apply` after reviewing the preview.

  ```sh
  uv run python -m scripts.adopt_world_catalog \
    --input "$WORLD_CATALOG_JSON" --expected-sha256 "$WORLD_CATALOG_SHA256"
  ```

- Preview source input metadata adoption from an explicit registry export.
  Artifact bodies must already exist in application state with the exact
  artifact and digest binding. Add `--apply` after reviewing the preview.

  ```sh
  uv run python -m scripts.adopt_source_input_descriptors \
    --registry-json "$SOURCE_INPUTS_JSON"
  ```

- Adopt a single historical connected-page operation under the selected data
  root. This command applies immediately. Use a disposable copy for rehearsal.
  It adopts the operation record without creating pages or publishing Graph
  changes.

  ```sh
  uv run python -m scripts.adopt_connected_page_operation \
    --root "$BUDDY_DATA_ROOT" "$CONNECTED_PAGE_OPERATION"
  ```
