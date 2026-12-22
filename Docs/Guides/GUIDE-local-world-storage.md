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

### Private PDF preview

After hosted authorization, the trusted host can call
[preview_pdf_purge](../../apps/live_control_server/integrations/dungeonmind/pdf_purge_preview.py)
with verified host publication and shared storage counts. Never take those
counts from the browser or assume absent evidence means zero. The preview
reads the bound native head under the Buddy guard and asks the provider to
verify the selected revision and digest. A stale digest requires a fresh
selection. A blocked preview has no native confirmation payload.

Keep the native payload private. Preview writes no journal and grants no
authority to commit. Recheck all counts, identity and versions before a
durable claim. Production access remains disabled pending the coordinated
release and evidence for all host dependencies.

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

After verifying the exclusive World binding, construct one
`pdf_statblock_review.LockedPdfInventory` with the READ COMMITTED connection,
managed World ID and optional exact source revision. Construction takes the
exclusive review lock. Pass this same scope to `locked_review_inventory` and
the three readers below. Keep the transaction open through journal insertion.
Discard the scope on commit or rollback. Acquire a fresh scope at confirmation. Never hold it while the user considers the preview. Match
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

### World library impact

Use `world_library_impacts` after hosted authentication and access filtering.
Pass distinct exact IDs. A single unlocked statement checks ownership,
admission, active or provisioning binding exclusivity and guest dependencies and counts
retained content for all eligible Worlds. Treat every omitted ID as
unavailable. Never turn an omission into a zero count or a deletion success.
Only the separate locked guard may precede a native operation.
Versions include all three work kinds. Archived conversations count too.
Campaign-only work has no World owner and is outside these counts.
This display summary excludes native graph objects, files, and indirect
dependencies. Never use equal counts as a confirmation token or as proof
that a World is empty. Recheck exact identities and versions at commit.

### Hosted creation after permanent removal

APP 0260 allows a detached creation receipt. Retain the owner-scoped request
key and fingerprint so a delayed Create cannot allocate another World.
Read the receipt even if no admission remains. Reject a detached, mismatched
or revoked receipt before allocating a new ID. Revocation still consumes
quota. Only removal frees the name and admission slot for a fresh key.

Keep the restrictive admission foreign key. Only verified final cleanup
may clear the receipt's World reference, in the same transaction that
removes the admission and catalog row. Serialize against Create using the
managed World table lock. No ordinary writer should detach the receipt.
The migration does not detach existing rows or activate a deletion route.

### Private World content check

Call `world_content_stamp(conn, binding)` from
[the APP inventory](../../src/application_state/world_catalog/purge_content.py)
inside the active owner guard. Each call reads one PostgreSQL snapshot.
It hashes complete rows in the database, including indirect drafts and
saved editions. Keep the result private. Any difference between review
and the check under writer exclusion requires a new confirmation. A type
change or restore can also require a new preview.

APP 0261 grants only EXECUTE on the private conversation digest to the
existing runtime role. The function checks owner, World and active native
space. The host must still authorize the caller. After a restore without
privileges, reapply the migration's PUBLIC revocation and runtime EXECUTE
grant under the database owner before enabling review. Confirm the runtime
can compute the stamp without granting raw reads on private tables.
The function refuses to run with PUBLIC execution enabled.

The digest is one input to consent. It does not fence writes, resolve
foreign references, verify file bytes or determine native state. Preserve
the journal, allocation keys and policy records. Check grants, guest
copies, media sharing, index reservations and ingestion payloads separately.
Never derive removal SQL from the inventory query.

The same snapshot rejects cross-World cascades from ingest work to source
objects or revisions, and from conversation claims or transitions to earlier
turns. An unscoped parent also conflicts with a World-scoped child. Keep
these checks under the write fence during final validation. They do not
resolve non-cascading references or permit deleting another World's rows.

### APP 0262 saved work fence

Call `lock_world_confirmation` in the existing READ COMMITTED owner
transaction **before** taking the final stamp. Recheck the stamp in a new
statement, then insert the exact World journal record and commit. The
insert trigger also takes the exclusive transaction lock. The trigger
alone cannot exclude changes between preview and claim. A busy World
requires a fresh review. Never wait with an open transaction for a click.

Object, revision, connected Page, working copy, presentation, metadata
and layout profile writes take a shared transaction lock for their World.
They reject a concurrent claim, a committed World operation and a retired
World ID. Other Worlds, campaign-only records and PDF-specific claims
remain independent. This fence does not cover other domains.

Once native receipt verification has committed, the final cleanup
transaction may set cleaned_at before deleting those rows. Only its own
transaction ID allows DELETE. Roll back the whole transaction on any
failure, including incomplete cleanup. A durable cleaned_at without
completed cleanup would strand data. Never set it in an earlier transaction.

### World saved-work cleanup

Use [remove_saved_work](../../src/application_state/world_catalog/purge_saved_work.py)
only inside the reauthorized owner's final transaction after the coordinator
verifies native receipt recovery and excludes outstanding writers. Remove
Play, encounter and conversation links first. A matching operation, owner,
binding, catalog revision and same-transaction cleanup marker are required.
Abort the outer transaction on every error. Never commit a partial phase.

The cleanup locks documents and revisions before rechecking cascading
ingestion links. It removes layouts, drafts, metadata and connected Page
records by World. A single statement removes heads and revision histories
together, preserving the update fence. Retain first-save allocation IDs.
Ordinary Page removal emits deleted support records. Whole-World cleanup
uses the transaction boundary below. This helper alone cannot mark
a World complete, remove native or shared data, or enable a browser action.

### APP 0264 document support retirement

A World claim stops polling and completion of individual document support
jobs. Already dispatched jobs recheck after taking the catalog lock.
A write trigger also serializes support changes with the World claim.
A verified terminal World transaction suppresses redundant Page withdrawal
inserts. Ordinary Page deletion and PDF-only operations still reconcile.

At commit, the deferred trigger rejects remaining documents, revisions,
connected Page operations or revision processing work. It clears that
World's support rows in the same transaction without granting the worker
general DELETE access. On failure both the queue and journal roll back.
This assumes native space removal has already been verified. Keep the
other domains and external storage under their independent cleanup checks.

### Native deletion reader deployment

Pin Buddy and WorldKeeper to the same DungeonMind revision. The merged
[WorldKeeper adapter](https://github.com/Drakosfire/WorldKeeper/pull/26)
declares the [Core dependency](https://github.com/Drakosfire/DungeonMind/pull/348)
directly. Resolve the lockfile without overriding its package metadata.
[DungeonOverMind #119](https://github.com/Drakosfire/DungeonOverMind/issues/119)
tracks production approval.
Never serve native migration 0026 alone. Its guard can prevent ordinary
World creation and publication. Require the coordinated atomic upgrade
through 0029, including guard ownership, identity claims and decisions.
Verify protected backups, restore, scoped privileges and reader compatibility
before requesting separate reader approval. Keep deletion off until the
[activation checks](../Runbooks/RUNBOOK-worldgraph-restore-rehearsal.md)
and production release approvals clear.
