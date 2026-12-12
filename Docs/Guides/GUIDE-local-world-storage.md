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

For one native PDF revision, use [locked_pdf_references](../../apps/live_control_server/services/pdf_purge_inventory.py)
after checking hosted access. The guard takes the owner lock before reading
reviews, retained acceptance requests, revision operations and encounter
versions. It counts each referring record once, including historical templates
and session copies. It requires an explicit artifact root. Verify the mount
independently because an empty directory cannot prove recovery completeness.
Reopen the guard at confirmation and hold it through the journal claim.
Zero local counts still require native citation, publication and byte checks.

### Private PDF preview and consent

After hosted authorization, the trusted host can call
[preview_pdf_purge](../../apps/live_control_server/integrations/dungeonmind/pdf_purge_preview.py)
with verified host publication and shared storage counts. Never take those
counts from the browser or assume absent evidence means zero. The preview
reads the bound native head under the Buddy guard and asks the provider to
verify the selected revision and digest. A stale digest requires a fresh
selection. A blocked preview has no native confirmation payload.

Keep the native payload private. Preview writes no journal and grants no
authority to commit. On explicit confirmation, reauthenticate the owner
and hold the independent host dependency checks through `claim_pdf_purge`.
Supply the original operation UUID and echoed confirmation. The claim
recreates the preview under the owner lock and journals only an exact,
eligible match. A changed World head, target, or new dependency requires a
fresh preview. Only a successful insert creates the pending write fence.

A duplicate claim or uncertain result must go through owner-scoped recovery.
The claim never dispatches native deletion. A pending claim blocks new
PDF-backed writes in the World. Keep production access disabled until
native execution, writer exclusion and recovery are verified.

### First PDF dispatch

Use `execute_pdf_purge` for the initial confirmation only. It performs
the claim itself. Do not claim separately before calling it. Hold the host
publication and storage checks across the call. After the claim commits,
the native authority reopens the exclusive owner guard and checks the
exact pending journal row, fresh local dependencies and native preview.
The guard releases its journal lock before WorldKeeper pins the first
acknowledgement and reads the independent receipt.

Use receipt recovery after an interruption and to persist the verified
receipt before cleanup. An acknowledgement alone never releases the fence.
If the guard refused after the claim, keep the operation pending until the
outcome can be resolved. Never infer nonexecution from a missing receipt.
This private path has no hosted route.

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

### PDF review draft dependencies

After verifying the exclusive World binding, obtain
`pdf_statblock_review.locked_review_inventory` in the same READ COMMITTED
transaction that will insert the confirmed journal claim. Recompute at
confirmation. Never hold it while the user considers the preview. Match
the exact revision ID, including unnamed drafts and all pages. Validate
the byte digest separately at the native authority. A missing or malformed
region identity stops deletion. For whole Worlds include every review.
Each resulting pair identifies one review and its current revision.

Ordinary saves share the World review lock and recheck committed claims
in the next statement. A pending operation blocks saves in that World.
Completed World or PDF deletions still prevent delayed extraction from
recreating those references. Other Worlds remain independent. This check
only covers editable reviews. Account separately for accepted mechanics,
publications, saved encounters and agent evidence before enabling deletion.

### Saved PDF mechanics revisions

In the same transaction, call
`mechanics_revisions.service.locked_pdf_operations` for the same World and
optional exact source revision. It streams the World's operations and
validates both request and input digests before trusting provenance.
A removed or damaged reference must stop confirmation. Each pair identifies
one operation and its immutable request digest, even across outcome changes.
Treat matches as retained dependencies, including unresolved and refused
requests that still contain the locators. These are operation counts, not
counts of published statblocks.

Editable definitions can change while source regions stay fixed. Keep the
operation evidence independent of the draft's availability. New PDF append
claims share the draft lock and check durable claims before insert. Replaying
or settling an existing operation preserves its original references.
Manual revisions without PDF provenance skip the PDF lock. This inventory
does not cover initial acceptance, combat snapshots or whole-World write
exclusion. Keep deletion disabled until those boundaries are covered.

For an append, retain the JPEG and request in one transaction after both
statblock and PDF admission checks. A rejected append must leave neither
record. Initial publication also checks the reviewed regions against the
journal before retaining artwork.

### Initial PDF acceptance

Call `statblock_acceptance_reconciliation.locked_pdf_acceptances` with
the verified statblock storage root in the same transaction as draft and
append inventory. The file journal is keyed by draft, so check every
retained claim, including archived drafts. Only matching World and source
references contribute draft ID, operation ID and immutable request digest.
A damaged journal or unexpected file must stop confirmation.

A new PDF claim holds its draft file lock before checking the shared
World review lock and writing the request. Inventory takes the exclusive
World lock first and reads each directory under its file lock. The writer
uses a nonblocking database lock, so a conflicting claim can return before
dispatch. A directory created after enumeration cannot admit a new PDF
claim until the transaction ends. Recovery uses the recorded request and
must remain available. Do not dispatch external calls under these locks.

### Combat PDF dependencies

Use `combat_encounters.repository.locked_pdf_encounters` in the same
transaction as the confirmed claim. Each matching encounter ID and revision
counts once, even if several actors cite the PDF or the current template
also appears in version history. Include session instances and old template
versions omitted by the picker. Verify saved snapshots and the effective
version digest after any statblock redaction. A mismatched World, invalid
snapshot or unresolved source must stop deletion.

The common insert and draft replacement paths check all PDF-backed actors
together before writing. A session materialization copies the source into a
new encounter. The saved session receipt records initialization details and
a template pin. Full saved mechanics in the preview are read-only.
Encounters without PDF sources need no additional database reads.

### Native deletion reader deployment

Keep the DungeonMind and WorldKeeper pins together, including the explicit
DungeonMind source override. These pins are integration candidates. The
reader release is held under [DungeonOverMind #119](https://github.com/Drakosfire/DungeonOverMind/issues/119).
Never deploy native migration `0026_confirmed_deletion` alone. Its insert
guard can prevent ordinary World creation and publication. Require the
approved atomic upgrade through `0027_deletion_guard_owner`, verified
restore evidence, effective runtime privileges and separate reader approval.
Do not grant runtime writers receipt access. The separate PDF-only migration
is superseded. APP 0242 covers Buddy's journal only.
Keep production deletion disabled until all readers are upgraded and the
confirmed workflow, writer exclusion, recovery and cleanup are verified.
