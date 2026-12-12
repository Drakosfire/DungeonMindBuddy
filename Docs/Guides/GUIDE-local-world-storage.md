# Local managed-World storage

A managed World is not a database connection selected by the UI. Buddy uses
its configured application-state and DungeonMind connections and selects a
World within those authorities. The Buddy
[World catalog service](../../src/application_state/world_catalog/service.py)
stores managed World metadata in application state; the
[World container service](../../apps/live_control_server/services/world_container_registry.py)
provides Buddy's metadata and product access policy over that catalog.
DungeonMind owns native World identity, graph revisions, source/provenance
admission and governed publication. See the
[World architecture](../Design/ARCHITECTURE-campaign-supergraph.md) for the
ownership boundary.

Buddy's [producer source input service](../../apps/live_control_server/services/source_artifact_registry.py)
stores immutable producer source inputs through application state; that storage
is not itself DungeonMind provenance admission or graph publication. Some
stored `repo://` artifacts and other referenced source files still depend on
files in the selected artifact or source roots. The
[artifact root configuration](../../apps/live_control_server/config.py) requires
an existing readable directory when explicitly configured, and exact files can
be required for component reads. Do not assume that restoring databases alone
restores every file-backed dependency, or that a checkout-local legacy registry
is the current World catalog.

## World deletion ownership

The [catalog guard](../../src/application_state/world_catalog/purge.py)
takes the authenticated subject after hosted access checks. It locks the
owner and any dynamic admission, checks the active binding against all
aliases including inactive ones, and refuses grants and guest publications.
Short shared table locks prevent new aliases and guest pins during the check.
Readers can continue. A competing writer makes the check fail closed.

Keep the transaction open across one native authority call only. Release it
before showing the confirmation dialog and recheck on submission. This check
alone cannot authorize deletion. The [coordinated contract](https://github.com/Drakosfire/DungeonOverMind/issues/119)
also requires the exact local inventory, durable consent, write protection,
verified native receipt and recoverable cleanup. Production purge remains disabled.

## Backup and recovery

Keep the application-state database, DungeonMind World data, and the file-backed
artifacts and source roots used by the deployment in a consistent, verified
recovery set. Record the selected roots and check the files referenced by the
restored records. Do not substitute placeholders, silently remap a source
identity, or reingest content as a shortcut for recovering the original
artifacts.

Use the [application-state recovery runbook](../Runbooks/RUNBOOK-application-state-authority-recovery.md)
for database backup, restore and explicit legacy metadata adoption. The
[production deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md)
describes verifying the WorldGraph database and associated managed World,
artifact, session and WorldGraph files as a recovery set. For local Play,
follow the [local Play runbook](../Runbooks/RUNBOOK-local-play-dogfood.md)
and use a separate Buddy application-state database.

Tests for the [World catalog and container boundary](../../tests/test_world_container_registry.py)
and [HTTP container behavior](../../tests/test_live_world_containers.py) include
cases where a registered World exists without its source directory. These tests
are focused evidence for that boundary, not a complete restore rehearsal.

### Confirmed deletion journal

APP migration `20261212_0242` adds `workspace.purge_operation` to backup
fingerprints. Use a matching schema and verifier for each backup and restore.
The row has no catalog foreign key because recovery must survive World removal.
Keep its request, both previews and explicit confirmation private. Store only
the contracted wire objects, never source bodies or browser credentials.

Commit the pending row before native confirmation. A second pending operation
cannot claim either the same managed World or the same native space. This
excludes competing purges only. Ordinary writers still need a separate fence.
On interruption, reauthenticate the original owner and recover the same
operation through WorldKeeper. The database checks receipt identity only.
The coordinator must verify the complete proof before recording it in a
separate committed transaction. Keep the claim until local cleanup succeeds
and commits with cleaned_at. Unknown outcomes stay pending. There is no
timeout release or replacement confirmation. No production route is enabled.

Before activation, require a terminal refusal path that proves the original
operation cannot commit, including concurrent retries. A missing receipt,
a timeout or a stale preview alone cannot release the claim. Until that
proof is available, retain the claim for operator reconciliation.

Bind the authenticated actor and original operation UUID to
`world_catalog.purge_journal.pin_receipt_sha256` for every WorldKeeper
adapter. Commit the claim first and release the journal row lock before
calling the adapter. The callback commits the first validated acknowledgement
digest independently and returns it on every retry. A conflicting readback
must stop recovery. Only subsequent independent receipt verification permits
recording the receipt. The digest alone never permits cleanup.

### Native deletion reader deployment

The DungeonMind #340 and WorldKeeper #22 merge commits must be consumed
together, including Buddy's explicit DungeonMind source override. Apply and
verify native migration `0026_confirmed_deletion` before deploying this
reader. The separate PDF-only migration is superseded. APP 0242 covers
Buddy's journal only. See [the coordinated release gates](https://github.com/Drakosfire/DungeonOverMind/issues/119).
Keep production deletion disabled until all readers are upgraded and the
confirmed workflow, writer exclusion, recovery and cleanup are verified.

### Recovering an interrupted native confirmation

The private Buddy integration `purge_recovery.recover_purge` accepts the
host-selected native database, authenticated owner and original operation
UUID. The host must check current access before calling it. Store the native
request and preview as returned, the WorldKeeper preview as its dataclass
JSON, and the exact consent as `{"confirmed_by": subject, "confirmation": echo}`.
Readback uses the immutable journal after World removal. It cannot issue a
new preview or confirmation. A successful result records the independently
verified receipt and leaves cleanup pending. Missing, invalid or conflicting
outcomes keep the claim. There is no browser endpoint in this slice.

The paired disposable rehearsal used APP 0242 and DungeonMind 0026 on
separate PostgreSQL instances. For each of World, entity, assertion and
PDF revision, persist the confirmed preview before native dispatch, simulate
a lost acknowledgement and unavailable first readback, then recover twice
through Buddy against the actual native receipt. Check the original counts,
purge identity and pending cleanup. The rehearsal used fixture admission
and did not exercise ordinary writer exclusion or local cleanup.
