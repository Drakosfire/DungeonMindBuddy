# World deletion and shared object management

Completed 2026-12-20 · Desktop first · Buddy lifecycle owner

Open World Library from any surface, search for a group of Worlds, select
all matches or individual rows, review the combined impact once and delete
permanently. Keep unrelated Worlds usable. A failed item must be recoverable
without repeating completed work. Never route World removal through Trash.

## Release checkpoint · WorldGraph 0029 and APP 0289

**Whole-World deletion is enabled in production.** Open World library,
filter by name, select Worlds and choose **Review deletion**. Review
the names and contents before confirming permanent deletion. The delivery record below is chronological. Earlier
open items may have been resolved by later entries.

* D1–D3 shipped through #7830 and #7848. D6 shared selection and conversation
  recovery shipped through #7841. [#8043](https://github.com/Drakosfire/DungeonMindBuddy/pull/8043)
  merged shared handling of confirmed outcomes. Both Libraries keep unresolved
  selections. The signed-in World Library kept both after a stale review.
* D4–D5 passed isolated browser checks with dedicated test logins and simulated
  sign-in. [#8038](https://github.com/Drakosfire/DungeonMindBuddy/pull/8038)
  covers mixed active and unused Worlds, recovery of only the interrupted
  item, exit to Home and preservation of another tab's surviving selection.
* D7 · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50666981505)
  passed readiness and authentication checks. Signed-in verification
  covered search, Select all matching, hidden counts and Cancel. Two
  browser previews of a two-World batch took 784 and 1,075 ms measured
  from automation click to visible confirmation. Cancel kept both selected.
  After a test Page was added, the old review returned 409. Fresh review
  showed two Worlds and one Page. Confirmation returned in 1,185 ms with
  two verified native receipts and local cleanup pending.

### Production closeout · 2026-12-20

[The roster grant correction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8136)
resolved the permission failure even an empty roster encountered. The
restricted policy passed ordinary access, same-World and unrelated-World
PostgreSQL tests and a clean PG19 restore without production roles.

**Check pending deletions** completed both original operations in 671 ms
from browser automation click to visible result. Ten deletion endpoint
requests across the exercise included previews, cancellation and recovery
checks, with nine HTTP 200 responses and one stale review. Only two native
decisions committed. The mixed one-item retry remains covered by #8038.
Timings are single observations including browser automation overhead.

Both rows showed Deleted. Done returned the active tab Home. After reload,
search returned no matches. The signed-in Library listed 36 surviving
entries. Across the managed catalog, all 139 other Worlds remained by count.
Exact-ID checks found no test World, binding, Page, revision, working copy,
graph head or native revision. Both cleanup receipts remain for recovery.

An already open Build tab kept its displayed draft until reload, when the
old URL showed World selection unavailable. Peer Home and Library refresh
without forcing editors to discard unsaved work.

### Merged providers

All nine [provider PRs](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7891334709)
landed in order. The Core and WorldKeeper merge trees match the reviewed heads.

| Repository | Merged PRs | Final revision |
| --- | --- | --- |
| DungeonOverMind | #158, #159 | [6c343845](https://github.com/Drakosfire/DungeonOverMind/commit/6c343845cb933d6921dea7ece98642870c016400) |
| DungeonMind | #341, #345–348 | [a27f6e7b](https://github.com/Drakosfire/DungeonMind/commit/a27f6e7bec4b48e9445cfa44354b909d0c5e5e90) |
| WorldKeeper | #25, #26 | [20d82c31](https://github.com/Drakosfire/WorldKeeper/commit/20d82c31f0ad099153102b12515796897b27c392) |

[Buddy #6844](https://github.com/Drakosfire/DungeonMindBuddy/pull/6844)
pins both merged providers without a metadata override. The final pair
passed 19 isolated PostgreSQL cases and two Chromium runs with simulated
sign-in. Both runs recovered only the unfinished World. Local handler
times were 49–51 ms for preview, 197–230 ms for confirmation and 59–60 ms
for recovery. These measurements exclude network and rendering.

### Production decision

Follow the [operator runbook](../Runbooks/RUNBOOK-worldgraph-restore-rehearsal.md#hosted-registration-release-held)
and [release decision](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7661390099).
The [production upgrade](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7892213155)
through 0029 passed backup, isolated restore, restricted login and serving
reader checks.
[Buddy #8124](https://github.com/Drakosfire/DungeonMindBuddy/pull/8124#issuecomment-7892689052)
released the paired readers after approval. The
[APP deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50666203038/attempts/2)
migrated 0257 through 0289. Both isolated restores passed, including
protected record parity and forward recovery reads. Buddy verified the
two dedicated logins against production. The operator then received
separate activation approval. PDF recovery in #6845 remains independent.

## D1 · Audit

* [WorldLibrary](../../apps/live-control-ui/src/workspaceLifecycle/WorldLibrary.tsx)
  already filters loaded World names and mounts folder contents on demand.
  Preserve focus return, item-specific effects and inventory notifications.
  Individual Page, Adventure, session and statblock actions have different
  authority. None removes the World. Avoid opening each World to count children.
* [ConversationLibrary](../../apps/live-control-ui/src/agentInteraction/ConversationLibrary.tsx)
  separates transcript focus from checked IDs, searches loaded titles and
  reports hidden selections. Keep those semantics. During production cleanup
  the first of three commits succeeded with an unconfirmed response. The
  missing row then counted as hidden and retry did not settle the batch.
  Reload and a verified two-item retry succeeded. Test this exact sequence.
  Never infer deletion from local absence or a filtered page.
* [APP guard](../../src/application_state/world_catalog/purge.py) checks
  ownership, active native binding, aliases, guest records and grants.
  [#7813](https://github.com/Drakosfire/DungeonMindBuddy/pull/7813)
  counts eight categories for one World in one snapshot. Five PG16 checks
  passed. Counts omit graph and files and cannot establish exact consent.
  In the initial aggregate inspection 128 bindings were active and 10
  provisioning. Both need a supported removal path. A provisioning label
  alone cannot prove native storage is empty.
* [Journal and dependencies](../Guides/GUIDE-local-world-storage.md)
  cover only part of writer exclusion. Inventory all direct and indirect
  references including shared media, source revisions, cached transcripts,
  published copies, guest access and pending edits. Classify each as owned,
  shared, protected or outside scope. Block unknown dependencies.
* [Provider coordination](https://github.com/Drakosfire/DungeonOverMind/issues/119)
  holds the paired readers in #6844. Check #6845 recovery and the PDF stack
  before extending them. Core #341 corrects privileges and #342 tracks
  unresolved claims. Never install 0026 alone. Restore evidence, isolated
  migration tests, reader approval and deletion activation are separate.

## Delivery and acceptance

Each stage can span independently reviewed PRs. D2 follows D1, D3 follows
D2. D4 can run alongside D2–D3. D5 joins D3 and D4. D6 reuses D2 and D5.
D7 closes after both surfaces ship. Keep the existing single-item workflows
available until their replacements pass the corresponding checks.

| Stage | Outcome | Evidence required |
| --- | --- | --- |
| D2 | Shared filter, selection and toolbar. Document placement and adapter boundaries in the [design guide](../Guides/GUIDE-buddy-design-patterns.md) and [architecture](../Design/ARCHITECTURE-surface-interaction-layer.md). | Stable IDs, duplicate names, scope reset, keyboard focus, hidden counts, refresh and disabled states. |
| D3 | World checkboxes independent of open and expand. Select all matching, clear, and review hidden rows. | Complete catalog versus paginated data, zero matches, lazy folders, no reads per checkbox. |
| D4 | Exact server preview, authenticated confirmation, durable per-World operation, native receipt and recoverable local cleanup. | Restore isolated backup, verify roles, exercise active and provisioning Worlds, grant loss, stale revisions, concurrent writes, shared objects, lost response and restart. Preserve unrelated data. |
| D5 | One confirmation names selected Worlds, retained dependencies and totals. Show individual outcomes and retry only unresolved operations. | Freeze targets at review, reauthorize each, handle partial success and interrupted replies. Keep independent Worlds moving. No lock during user review. |
| D6 | Move existing library and conversation actions onto the shared controls and outcome model. | Preserve conversation pointer ordering, restore and archive, item-specific confirmation, focus recovery and the D1 retry case. Remove duplicate state. |
| D7 | Release and verify signed-in production on disposable fixtures only. | Record release, before/after requests and elapsed times, catalog size, search, mixed selection, cancel, active World exit, reload, cross-surface invalidation and absence by ID. Check unrelated fixture survival and clean up owned data. |

## Cost and safety checks

Filter local metadata once per query. Label loaded-only selection honestly.
Batch server inventory by authorized IDs. Measure query count, lock duration,
render time and network calls as selection grows. Keep independent work
bounded. Serialize operations sharing a pointer or storage authority.
Use immutable operation IDs across retries. Reconcile from durable receipts
before redispatch. Never publish private titles, IDs, backups or credentials.

## Delivery record

D1 merged in #7825. D2 (#7826) and D3 (#7829) reached production via
[serving PR #7830](https://github.com/Drakosfire/DungeonMindBuddy/pull/7830)
and [run 50527656857](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50527656857).
The UI-only release retained the live schema. Sixty focused tests, the UI
type check and CI passed. On signed-in desktop 35 Worlds were available.
Search selected 21 matches. Narrowing to one reported 20 hidden. Deselect
matching kept those 20. Clear, Space, selection review, no-result disablement
and focus return worked. The gold search outline, count and checked state
were distinct on the dark drawer. No whole-World delete action ships here.

D4 starts with the [isolated restore](../Runbooks/RUNBOOK-worldgraph-restore-rehearsal.md).
Track batch inventory, exact identity and dependency checks, writer exclusion,
provider receipt recovery and local cleanup separately. Keep D5 execution
behind those checks. See the D6 interruption recovery record below.

The D4 hosted inventory uses the batch read from #7837. On explicit
selection review, send up to 64 distinct IDs per POST to
`/api/live/world-containers/inventory` in `world_ids` within the 4096-byte
collection limit. The response maps eligible IDs to eight APP counts.
A missing entry means unavailable. A failed request leaves its entire
group unresolved. Neither result establishes consent or native impact.
The request never accepts a subject. Hosted access and database ownership
are checked on each read. No guest or anonymous inventory path is enabled.

Opening the selected count in signed-in World Library reads the inventory
from #7842. Closing the disclosure cancels the read. Changing selection
discards old counts. Search alone preserves the review, including hidden
targets. Open it again to refresh unavailable counts. A successful zero
covers only the named APP categories. Graph and files remain outside it.

[Release #7845](https://github.com/Drakosfire/DungeonMindBuddy/pull/7845)
served the inventory in [run 50531169679](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50531169679).
Signed-in review of 21 matching test Worlds returned 19 summaries and two
unavailable results. Both were provisioning. Narrowing to one retained
20 hidden selections. The dark drawer showed readable wrapped counts,
gold focus and selection, and no horizontal overflow. Clear preserved
the active World. Include provisioning in the APP read only. A reserved
native identity does not prove absence of data or authorize a purge.

### D4 cleanup audit at APP 0260

On disposable PostgreSQL 16, the application schemas have 115 base tables.
61 have a direct `world_id`. Three additional hits are ingest views.
54 tables lack that column. Nine foreign keys reference
`workspace.managed_world`, with only the guest owner generation cascading.
Dropping the catalog row alone would leave work behind.

Recheck the boundaries below at each schema change. Table discovery is
diagnostic only. Never generate deletion statements from column names.

| Boundary | Required treatment |
| --- | --- |
| Catalog and access | Recheck exact subject, binding, native aliases, grants, guest releases, pointers and publication receipts. Protect shared content. Serialize final cleanup with Create. [#7846](https://github.com/Drakosfire/DungeonMindBuddy/pull/7846) permits detaching the creation key before removing admission. Three disposable tests covered delayed replay, revocation, name reuse and quota. APP 0260 has not shipped with inventory. |
| Journal and retries | Preserve the private purge operation and the detached key. Preserve first-save UUID allocations so a late save cannot recreate a document. Leave policy, attempt history, migration state and unrelated sessions alone. |
| Graph and files | Explorer operations use managed and native IDs. Resolve index bindings and in-flight operations separately. Identify media by actual references, never by account alone. Protect shared bytes and publications. Finish queued evidence erasure even after the conversation row disappears. |
| Work and ingestion | Include archived work, revisions, drafts, page presentation, writer profiles and layout metadata. Trace ingestion runs, payloads, candidates and assessments to the source and document. Recheck support work queued by work-object deletion before recording completion. |
| Agent and play | Follow conversation and turn children, recovery records, executions, Play manifests and edits. Command resolution, retries, recovery and execution events have mutation triggers. Play rejects even a zero-row DELETE on prepared receipts. Design narrowly authorized removal with ordinary immutability preserved. Never disable triggers globally. |
| Combat and players | Link template versions and roster receipts through their owning objects. Resolve character and sheet copies, portraits, revisions and mechanics associations by exact scope. Protect records with unresolved or shared ownership. |

Before dispatch, prove these dependencies have not changed and exclude
ordinary writers. After native receipt verification, complete local work
and verify file erasure before marking the operation clean. A provisioning
reservation needs a serialized native decision even if it has no head.
[Core #342](https://github.com/Drakosfire/DungeonMind/issues/342) tracks
terminal proof when a confirmed operation cannot finish. Keep native
activation held under [OverMind #119](https://github.com/Drakosfire/DungeonOverMind/issues/119).

### D6 interruption recovery

[#7840](https://github.com/Drakosfire/DungeonMindBuddy/pull/7840) shipped
via [#7841](https://github.com/Drakosfire/DungeonMindBuddy/pull/7841).
One automatic replay uses the same command and pointer after transport
loss or 502/504. A subsequent denial or missing row leaves the command
unconfirmed. Focused tests covered those faults and PG receipt replay.
Signed-in production verification covered selection, hidden-row protection
and clearing. No production fault injection was performed.

### Provisioning follow-up

[Serving #7848](https://github.com/Drakosfire/DungeonMindBuddy/pull/7848)
passed nine focused PG checks on the serving schema and activated in
[run 50532082696](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50532082696).
After reload, signed-in review returned 21 of 21 summaries with no
horizontal overflow. One provisioning World already held saved work.
Clearing kept the current World. This verifies the read path only.

### D4 saved work and background jobs

Merged on main, awaiting production activation. #7850 fingerprints direct
and indirect content. #7851 rejects cross-World cascades. #7853 serializes
claims with saved work writes. #7855 removes saved work only in the final
transaction after a durable native receipt. #7857 retires support work at
commit and excludes pending Worlds from support callbacks.

APP 0265 filters claimed Worlds from the shared current document input and
guards queue mutations, including late completion. PDF-only requests leave
Page processing available. #7861 guards the four dependent processing and
publication journals. APP 0267 covers private statement proposals, which
have no document foreign key. A rollback restores proposals and saved work
together. These local guards do not cancel native work already dispatched.
Keep the provider and production holds above.

### D4 Adventure and Combat

#7864 guards session and encounter writes, including history through both
session and edition owners. APP 0269 keeps physical rolls immutable except
for deletion in the verified World cleanup transaction. Preview and final
cleanup reject cross-World pins. The final transaction briefly excludes
writes to session tables with non-FK pins and fails immediately on contention.
Retry local cleanup with the durable receipt. Never redispatch native removal.

### D4 conversation activity

#7867 protects conversation writes and evidence creation through the file
write transaction. #7869 restored forward rehearsal coverage. APP 0271
rejects a World claim under the exclusive lock while a reply or save is
in progress. A rejected claim leaves the writer free to finish. Refresh
the preview before retrying. Keep the admission check aligned with
`agent.erase_trashed_conversation` and cover new blockers in both paths.

#7873 retires conversation records and transfers outstanding file work to
the exact World operation at commit. A database cleanup marker alone does
not establish file removal. After commit, call
`finish_world_conversation_erasure` with the authenticated owner, World
and original operation. Report completion only after an empty queue.
On failure or lock contention, retry the same operation. A missing file
is safe to acknowledge after unlink interrupted a previous attempt.

### D4 private player records

APP 0274 protects character readings, decisions, sheet revisions, local PDF
copies and save reservations. Local copies follow their managed World across
binding changes. A draft owned by another principal blocks preview and claim.
The final transaction checks the active native binding before removing these
records. Identical uploads in a different World retain their own bytes.

### D4 mechanics and statblocks

APP 0275 retires World-local associations, PDF review drafts and revision
cancellations. Existing identifier-only statblock deletion receipts continue
to reject stale writes. New association links must stay inside their World.
Pending saves and individual deletions block a World claim. The individual
deletion path checks the World lock before persisting a draft fence.

Provider integration remains open. Gather the exact on-disk draft versions,
acceptance records, canonical revision tips and shared references before
consent. Preserve the existing operation journal and portrait until verified
provider removal. Replace their temporary admission blocker with durable
per-target recovery before activating World deletion.

### D4 · Extraction review

Bind extraction runs and component bytes to the source artifact in the
reviewed World. Reject conflicting domain, campaign or session and incoming
or outgoing supersession across ownership boundaries, including standalone
runs. The focused stamp checks cover equal-size edits and unrelated bytes.
Writer exclusion and receipt-bound removal remain required before activation.

### D4 · Source retirement (APP 0276)

Preview, claim and cleanup share the extraction ownership check. Source
and run locks serialize parent changes with indirect writes. The verified
terminal transaction deletes component payloads, runs, source revisions
and artifacts. Retain only a private SHA-256 of retired source IDs so
late jobs cannot recreate standalone runs under those IDs. Unrelated
standalone runs and identical bytes under other IDs remain writable.
This covers APP rows only. File and native cleanup remain separate gates.

### D4 · Hosted image review

Use the exact hosted World media owner key. Include image identity,
provenance, storage bytes and receipts, map originals and visual readings
in the review stamp. A foreign graph depiction or map publication pointing
at these assets blocks review, as does missing or unresolved storage.
Account images and identical uploads under other owners stay outside
the removal set. Still required before activation are writer exclusion,
document and session reference checks, and recoverable provider removal
using the original Cloudflare account and asset-specific object receipt.

### D4 · Image links and individual removal

The existing link guard checks the hosted asset's World in the caller's
write transaction. Individual deletion holds a shared World session lock
on its dedicated connection through public copy removal. Claims fail fast
during either action. Once claimed, both actions stop before adding a link
or contacting storage. Direct media writes and background workers still
need database protection before activation.

### D4 · Media writers (APP 0277)

Check the image owner and the linking World for direct media writes.
Claims wait for resolution of uploads, unknown storage and active visual
leases by rejecting the attempt before native deletion. Expired leases
can be retired. Skip claimed Worlds during visual queue maintenance and
dispatch. Serialize native map publication through its final APP write.
The provider receipt and local cleanup path remain separate delivery work.

### D4 · Foreign image references

For Worlds with hosted images, review foreign Build preparations, variant
and statblock portraits, saved revisions, working copies and Adventure
editions before consent and under the confirmation lock. Stream Markdown
candidates once for the set and parse them as the writer does, including
reference destinations, escapes and entities. Keep private titles and
content out of the blocker. Repeat the check before provider removal.

### D4 · Image acknowledgements (APP 0278)

After the native receipt, a trusted provider adapter may record the exact
hosted image's removal against the owning operation and original storage
receipt. Keep the private original and acknowledgement until the final
local transaction. A rollback preserves both. Reject mismatched receipts,
missing acknowledgements, unfinished uploads and residual images. Remove
local depiction and map links without deleting account-owned assets.
Provider dispatch and lost-response recovery remain to be connected.

### D4 · Public image recovery

After native receipt verification and before setting the local cleanup
marker, call `erase_world_images` with the authenticated owner and original
operation. False means retry that operation. A per-World session lock
excludes duplicate drains. Reauthorize on each image, release shared
catalog locks before network I/O, verify the provider object and commit
each acknowledgement separately. A failed object does not starve later
objects. Recovery checks for the exact provider missing-object response
after a lost acknowledgement. The disposable integration checks use
PostgreSQL and a simulated Cloudflare transport. Coordinator wiring and
live verification remain open.

### D4 · Explorer dispatch checkpoint

Both source preparation and graph publication persist an unknown outcome
before dispatch. Require that write to affect the exact journal row.
A missing operation after a prior read stops dispatch. The disposable
PostgreSQL check retires the observed row on a second connection.

### D4 · Explorer operations (APP 0279)

An unknown Explorer operation against either the managed World or the
native graph blocks preview and claim. Source and publication dispatch
both checkpoint that state first. Serialize competing writes on the
managed and native IDs and reject late dispatch. Retire the selected
managed World's journal, including older bindings, only during verified
local cleanup. Never follow the native ID into another World's journal.
An unresolved operation needs exact recovery before the next review.

### D4 · Guest graph boundaries (APP 0280)

Index Graph credentials, reservations and operations belong to a guest
session. Its managed identity is derived from the session UUID and owned
by the guest session principal. A hosted owner cannot remove those rows.
Block claims for the guest identity, copied space or pinned source space,
including interrupted bootstrap and retained expired sessions. Exclude
new guest bindings to a claimed native graph. The runtime only needs an
owner-bound conflict answer. Restore the PUBLIC execute revocation on
`workspace.guest_graph_blocked(text,text,text)` alongside the private
conversation stamp when recovering a snapshot without ACLs.

### D4 · Catalog writes (APP 0281)

Keep ownership, grants, native bindings and guest publication identities
stable through recovery, including indirect database writes. Protect
native aliases with the same whitespace rules used at review. An explicit
hosted admission revocation still works and denies subsequent owner checks.
Creation receipts retain their original key and fingerprint. Final cleanup
may detach the World ID while removing admission in the same transaction.

### D4 · Active catalog removal (APP 0282)

After native proof and public image acknowledgements, pass the original
binding, operation ID and verified receipt to `finish_active_world_cleanup`.
It rechecks current owner, admission, revision, native identity and
dependencies, then retires saved work and the catalog in one transaction.
A concurrent Create returns a retryable conflict. A lost commit response
can be replayed against the original journal even after catalog removal.
A detached Create key no longer admits the World or consumes quota.
After commit, drain conversation file erasure before reporting success.
The coordinator, independent file stores, provisioning path, cache
invalidation and production activation remain open.

Runtime privilege check · The production role can read and insert admissions
but has no UPDATE column for a direct row lock. APP 0282 locks the admission
and policy through an owner-scoped function. The isolated role test denies
direct catalog deletes and admission locks, then completes removal and
checks the retained key. Confirm grants again at activation.

### D4 · First graph publication

Both first-publication paths hold shared managed and native session locks
through dispatch and activation. Recheck committed World claims after
acquiring both locks. A pending or completed deletion stops publication,
including a replay. The disposable APP and native tests exercise concurrent
claims in both identity namespaces and unrelated work. A process loss can
still leave a partially initialized space. The native authority must
resolve the reservation before any provisioning cleanup is allowed.

D4 · Buddy can now lock an unfinished World's catalog reservation for
review. The review checks the owner, admission, sharing and guest releases
and returns the provisioning ID and reserved native ID together with both
catalog and binding versions. Active cleanup still rejects that reservation.
Content verification and native resolution remain outstanding.

D4 · APP 0283 extends private conversation and guest graph checks to
owner-bound reservations. The content digest checks identity, status,
catalog revision, binding version and reservation in the same query.
First publication invalidates the old review even if the native ID stays
the same. Only active bindings can take the confirmation lock. Native
resolution, rollout and production verification remain open.

D4 · Statblock draft writes now hold shared World admission through
file and index publication, including stable retries and archiving.
With APP storage configured, both campaign and World drafts check
the World claim and individual statblock receipt in one query. The
draft store lock precedes admission. A competing confirmation must
retry. File inventory and provider cleanup still need integration.

D4 · Statblock review scans the shared draft directory once per batch
under the draft lock. It retains file hashes, versions, index membership
and archive state for selected Worlds. An unselected draft can still
establish a conflicting claim. Ambiguous storage stops the scan. A
duplicate claim, pending deletion or unverified saved origin blocks
the affected Worlds. Repeat the inventory under exclusive admission
before confirming. Acceptance, generation and canonical history need
separate checks after releasing the draft lock.

D4 · New acceptance, candidate generation and revision jobs use the
same World admission as draft writes until the job record is on disk.
PDF acceptance shares that transaction with the source check. Generation
recovery requires the original journal entry so a late retry cannot recreate
a removed job. Existing unresolved jobs still require inventory and
resolution before deleting a World.

D4 · World statblock review now includes acceptance, revision and
generation records for each selected draft, including compacted generation
receipts. Each journal is read under its own lock after the draft scan.
Unsettled jobs or unverifiable files block the affected World. Recheck
file hashes under exclusive World admission before dispatch. Detached
journals without draft files, candidate caches and provider history
remain separate cleanup work.

D4 · Candidate generation, revision and replay now recheck the committed
draft and hold shared World admission through cache publication. A direct
provider read can refill a missing file only while a current draft lists
that candidate. Mismatched provider IDs cannot populate the cache.
Shared file ownership still needs review before erasure.

D4 · Candidate review combines direct draft references, source lineage,
acceptance and generation or revision history. Only direct references or
provider jobs can nominate cache files. Other references protect them,
including unindexed drafts and journals left after a draft disappeared.
Check other histories once per batch when a cache file exists. Validate
the request receipt and hash the same bytes. A missing disposable cache
is acceptable. Shared or uncertain files block removal. The cleanup
coordinator still needs to exclude concurrent new references and
recheck ownership before erasure.

D4 · Local statblock erasure for drafts without saved provider mechanics
uses the immutable owner preview’s statblock_files manifest. The coordinator
must capture it at confirmation and supply the verified native receipt
before APP retirement. Reauthorize the binding and recheck current hashes
under the draft store lock. Take journal locks without waiting to avoid
inverting the acceptance lock order. Remove candidate files and settled
jobs first, replace the shared index once, then unlink drafts. A retry
checks that earlier files are absent and remaining files match. Keep
lock files in place. Saved mechanics still require provider integration.

First review creates a stable identity in
`out/threat_drafts/world-store-id.json` under the draft lock. Back up
and restore it with the draft files. A missing or different identity
prevents treating an empty replacement volume as completed cleanup.

D4 · Saved statblock planning uses the acceptance proof captured during
draft review and the same revision chain checks as individual deletion.
One metadata query per World covers revision history, portrait ownership,
competing deletion receipts and external associations. It also runs when
there are no saved drafts, so detached records cannot be missed. Draft
lineage and competing acceptance journals protect referenced mechanics.
The plan contains exact provider revision targets only. Dispatch,
provider acknowledgement and terminal cleanup remain gated.

D4 · New creature associations take a shared statblock lock and reject
pending or completed deletion receipts across Worlds. Existing request
replays remain read-only. World confirmation must acquire exclusive locks
in statblock order before rechecking external associations and reserving
provider targets.

D4 · At confirmation, hold locked_statblock_review outside the World
claim transaction through commit. confirm_world_statblocks takes exclusive
transaction locks without waiting, rereads saved history and external links
and compares the complete reviewed lineage before returning exact targets.
A conflict aborts the transaction. The coordinator must still persist those
targets atomically with the World claim before releasing the locks.

APP0284 · Serialize confirmed targets with world_statblock_manifest into
owner_preview.statblock_targets. The journal insert reserves their IDs in
mechanics_revision.purge in the same transaction. A failed insert leaves
neither reservations nor a World operation. The runtime role cannot set
world_operation_id directly. Individual deletion cannot replay a World
reservation. Until provider acknowledgements and retirement are wired,
pending reservations block terminal cleanup. Preview still blocks
unresolved provider history. Do not activate this migration independently.

APP0285 · After verifying native deletion, call erase_world_provider_statblocks
with the original receipt. It checks current ownership, exact reservations and
the saved file manifest before dispatch. A per-World session lock excludes
competing workers without keeping a database transaction open across HTTP.
Only an empty provider 204 earns an acknowledgement. Retry the original
operation after interruption or a false result. Confirmed IDs are skipped.
Provider success leaves the APP and draft fences intact until local retirement.

APP0286 · Run erase_world_statblock_files after all reserved provider
revisions are acknowledged. On retry, only the originally indexed,
provider-confirmed draft IDs may be absent from the index while their files
remain. Check the remaining file hashes before unlinking. Record file
removal after verifying absence. The terminal World transaction completes
those reservations, removes exact revision payloads and portrait copies,
and rolls them back together on failure. Retain identifier-only receipts.
The provider-aware preview and end-to-end coordinator remain pending.

D4 · review_local_world combines active owner binding, APP content stamp,
verified provider lineage and draft files. Keep the review server-side.
Inside confirm_local_world, insert the operation with the yielded local
evidence on the same connection. Any changed binding, revision, content
stamp or file manifest requires another review. Unreviewed and provisioning
callers retain the existing mechanics blocker. Native proof and other
external inventories still belong to the coordinator.

D4 · After independent native receipt verification, finish_local_world
recovers the original active binding from the operation. Skip providers
with no pending targets. Attempt unresolved statblocks and images before
removing local draft files and committing APP retirement. A false result
requires retry of that same operation. After catalog removal, check the
terminal receipt and drain only its pending conversation files. An
interrupted response can be retried without repeating the provider or
file deletion. This coordinator is internal and awaits native integration.

D4 · World consent journal. Bind the canonical digest of local_inventory
to the native request. claim_world_purge takes trusted, validated JSON
previews from the host adapter and the authenticated owner's confirmation.
It repeats the local checks and atomically reserves the reviewed targets.
For World operations the held recovery adapter must call worldkeeper_preview
with the journal owner_preview and request inventory_sha256 before strict
WorldKeeper validation. Other targets retain their existing wire shape.
The provider adapter, native dispatch and activation remain gated.

D5 · Reconcile a frozen selection by authenticated owner and exact
World/operation pairs with world_purge_statuses. A missing receipt requires
native readback even when the first acknowledgement was pinned. Never
infer permission to redispatch from a missing row. Foreign, mismatched
and inconsistent rows remain unavailable. A removed catalog entry with
queued conversation evidence still needs file cleanup. This snapshot
guides retries only. The execution path must verify native proof and
reauthorize the operation independently.

D5 · recover_world_batch freezes owner-scoped operation pairs. Up to three
readback workers use the trusted receipt-only adapter. Read the journal
again even after a timeout because the verified receipt may have committed.
Resume local work serially across the shared catalog and draft index.
After catalog retirement, drain only the operation’s conversation evidence.
Report the resulting durable states in selection order. Never use recovery
to issue a new native deletion. The live adapter remains on hold.

D5 · First submission uses batch_confirmation over the ordered, eligible
server-side World previews. Never reconstruct trusted previews from browser
input. confirm_world_batch snapshots those previews, checks aggregate
consent before any writes and serializes fresh local claims. Only the
caller that successfully committed a new claim can invoke the trusted
native dispatch adapter. Reconcile every outcome from the journal.
An uncertain claim commit with no native receipt still needs the upstream
terminal cancellation proof. Never authorize a second delete from silence.
Production adapter wiring and the confirmation UI remain outstanding.

D5 · batch_summary projects eligible server previews into ordered World
IDs, names, operation IDs, affected totals by category and per-World
protected counts. Never sum protected references across Worlds. Read
names and local counts in the same statement as the content stamp.
Include displayed names and counts in the aggregate confirmation and
compare them again at claim time. Omit paths, titles of child records,
raw provider previews and individual confirmation strings. Missing or
unsafe counts prevent rendering a deletion summary.

D5 · preview_world_batch intersects ordered selection with current hosted
access candidates before scanning draft storage once. Reauthorize each
active binding in its own transaction, then release locks before native
preview. Check each provider response against its operation and inventory.
Return only the display projection and unavailable IDs. No confirmation
is available when all targets are blocked. Keep eligible evidence on the
host and repeat file and ownership checks at confirmation.

D5 · Hosted POST /api/live/world-containers/deletion accepts up to 64
distinct World IDs under a 16 KiB request limit. The hosted session and
write-origin boundary applies to all three actions. Preview returns the
eligible display summary and unavailable IDs. Confirm sends only the
eligible IDs, matching operation IDs in order and aggregate confirmation.
Reconstruct the reviewed state from trusted providers. Reject any drift
before dispatch. After a lost reply use recover with those same pairs.
A revoked admission cannot resume active removal. Terminal evidence may
still drain for the original owner after dynamic admission disappears.

No provider is installed by default. Keep the route disabled until native
integration, cancellation, provisioning and production gates are met.

D5 · The browser transport admits only exact hosted deletion packets.
Validate the ordered partition, operation IDs, counts and totals before
offering consent. Submit each reviewed batch once. A changed review needs
fresh consent. Treat ambiguous results as unknown and recover with the
original pairs. The client alone enables no deletion controls.

D5 · The hosted owner listing advertises deletion_available only when
the application has installed the World deletion provider. The Library
uses that response to show Review deletion. No provider is installed by
this change. An owner can confirm a reviewed set once. Requests run in
groups of up to 64, each with a fresh server comparison against its own
frozen preview. Changed groups require review again. No cross-group
transaction is implied. Only reviewed groups whose operation pairs were
written to owner-scoped tab storage can start. If the tab reloads, check
the remaining pairs. Never automatically submit an unstarted group.
The tab record is a lookup aid. Durable truth remains in the server
journal. Closing the tab loses this aid and server-side discovery still
needs qualification before activation.

Local Chromium, production bundle, synthetic intercepted endpoints. At
1360 and 375 CSS pixels, the dark drawer showed two eligible Worlds,
individual retained counts and one excluded World. A narrower search
kept hidden rows in review. The red permanent action and outlined Cancel
remained distinct and readable. The simulated partial result survived
reload. Recovery sent only the unfinished original pair. The excluded
World remained available. Production, active exit and cache checks remain.

D5 · If confirmation never reaches Buddy, a missing journal row is
ambiguous. On explicit recovery lock the admitted owner's World as for
first confirmation. Recheck the journal. In the absence of a conflicting
claim, APP0287 records the exact World and operation IDs in
workspace.expired_world_review. Return not_started only after commit.
A delayed confirmation checks that record under the same lock and cannot
claim the expired operation. No browser-supplied revision is trusted.
This leaves other reviews intact. A new confirmation requires a fresh
preview. Deleting the World retires its expired pairs by cascade.
Busy, inaccessible or conflicting Worlds remain pending. This path cannot
cancel a native claim or replace terminal native proof. Runtime needs
SELECT and INSERT only on the new table. Verify grants before activation.

D5 · On complete or finish_files the World is out of the catalog.
Clear the owner's matching Continue destination and the removed World's
last Build article before inventory notifications. Refresh open World
selectors once per group. Done leaves a removed active World for Home,
including recovery when its URL remains but its lookup now fails.

Local Chromium with a production bundle and intercepted fixtures opened
signed-in Home with a World selected. After removing the current World,
Done replaced its URL with Home and reload showed no stale Continue link.
With an excluded World selected, the same workflow kept its URL and
Continue link after reload. The recovery control still resolved only the
unfinished operation. 115 focused navigation and Library tests passed.
This evidence covers navigation pointers in this browser. It does not
establish cleanup of draft recovery records or other tabs.

D5 · The Library discovers unfinished World operations when hosted deletion
is available. POST pending takes no IDs or subject. One owner-scoped journal
query finds admitted live claims and outstanding file cleanup for the
original owner after catalog removal. Discovery never runs recovery or
returns consent. Verify the response subject before using the exact pairs.
Keep the tab's unacknowledged pairs when the server has no claim. A durable
claim supersedes a competing local request for the same World. Store only
the merged IDs and check up to 64 pairs per explicit recovery request.
Keep browsing available after discovery failure and offer Retry check.

On isolated PostgreSQL, discovery omitted foreign, revoked, unrelated PDF
and completed records, retained post-catalog cleanup, and issued no writes.
In local Chromium with intercepted endpoints, a fresh tab found the one
unfinished operation after the original tab closed. The dark drawer showed
the catalog name and ID, with distinct Cancel and Check pending deletions
controls. Only the latter submitted recovery. The unrelated World remained
selectable. Live qualification still requires the production provider.

D4 · Isolated active World preview. The native adapter reopens the exact
owned binding, excludes conflicting claims and expired operations and
reads the existing head. Never initialize an absent graph for deletion.
Bind the APP inventory digest and operation to the native request. Project
the eligible WorldKeeper preview through the same batch contract used by
the Library. The adapter is not registered on the server.

Qualified against Core 2c2a106f (0027), WorldKeeper baed3dc1, PostgreSQL 16
with vector 0.8.6 and a separate disposable APP database. The paired native
test uses the existing native_core_dsn fixture and requires those readers,
the matching Core migration root and disposable guard role. The ordinary
pins can collect the test but cannot execute the adapter. Verified foreign
owner rejection, no creation on missing space, stable review with no claim,
PDF bytes and record count, consent change on upload and expired operation
exclusion. No native commit, production migration or pin changes here.

D4 · First dispatch is private to the successful claim path. The adapter
reads the immutable APP intent and nested WorldKeeper preview, verifies
the local inventory digest, and rechecks the owner binding and pending
claim under lock through native confirmation. Release the locks before
pinning the acknowledgement. Store only an independently read receipt
matching that pin. A reconnect needs receipt-only readback. #6845 should
use worldkeeper_preview for World targets and share store_verified_receipt.

On the paired isolated databases, confirmed removal deleted the target
World, its native PDF and its APP catalog entry. An unrelated owner kept
the same native head and identical PDF bytes. Both ordinary dispatch and
a dropped native commit reply completed with one native confirmation,
including replay of the batch. A PDF added after claim prevented native
removal and left the APP World and pending journal intact. That case
still needs the native cancellation decision in Core #342. No provider
registration, production pin change or live migration.

### D5 / D7 · Isolated Library recovery, 2026-12-19

Playwright drove the built Home and World Library with a synthetic session.
A temporary bridge passed lookup, catalog and deletion requests through
the hosted FastAPI test client to real APP and native databases using the
paired versions above, Buddy server 5b5b7205f46 and a local adaptation of
#6845 for nested World previews. This bypassed production authentication
and transport. Only the test app registered the provider.

* Create three disposable owner Worlds with one native PDF each. Select two,
  filter one out of view and review. Both names and the combined impact
  (two sources, 858 bytes) appeared above one permanent confirmation. The
  current World warning and action labels remained visible at 1360×900 and
  375×725 in the dark theme.
* Interrupt native receipt reads on the second dispatch. The first completed,
  the second showed Graph receipt pending. Restore reads, close the original
  tab and open the Library in a fresh tab. Only the second request appeared
  for recovery. The browser submitted its original operation ID. Exactly two
  dispatches occurred overall. Only the third World remained in APP and its
  native head was unchanged.
* Starting in the first World returned to Home without a World parameter.
  Starting in the third preserved its URL and Continue link. In that run
  the test client took 75 ms for preview, 204 ms for confirmation and 53 ms
  for recovery. These are individual local samples.

Still required before claiming live success are released readers and recovery,
the native cancellation decision, production registration after the release
gates, and signed-in verification with new disposable Worlds.

D5 · After complete or finish_files the Library retires account-scoped
World question and discussion recovery keys in this browser, including
retained copies. Use the delivery writers' key builders and one key
snapshot per group. Storage failure must leave catalog refresh and exit
usable. In the paired Chromium fixture, the completed request disappeared
while the interrupted one remained until fresh-tab recovery. A different
account and the excluded World kept their keys. 172 focused tests passed,
including catalog refresh and exit from the result panel on storage denial.
This does not retire unscoped drafts, session copies or live writers in
other tabs. No production registration.

D5 · On confirmed catalog removal, notify open Library and picker tabs
with a refresh signal only. Each reads its own catalog. The Library
rechecks pending operations, preserves listed selections and defers
updates during review. Keep passive discoveries in memory until the
owner checks the previous deletion. Opening or canceling that review
must not convert a peer's operation into an unacknowledged tab request.
Retain genuinely unresolved local submissions even on an empty discovery.
Browsers without BroadcastChannel still refresh local pickers and read
the catalog on reopening.

Paired Chromium fixture with a second Library tab recorded three catalog
reads in that tab (open, first removal, recovery). The surviving World
remained checked and current. The dark drawer showed one selected row
and no stale pending action after recovery. The only mutation requests
were the original confirmation and explicit recovery. TypeScript, build
and 180 focused checks passed, including a pre-removal request in flight
and a catalog response during recovery. This covers catalog views only. Active
editors and unsaved draft recovery need separate handling.

D4 · Opening a reserved Graph explicitly or from automatic Markdown
publication now shares the first-publication lock through catalog
activation. The previous path reached the native repository despite a
committed World claim on either ID. A claim now stops initialization
before native access. Concurrent claims on either ID fail while opening,
and an unrelated claim still succeeds. Already active bindings retain
their read-only fast path.

Nine focused route and first-publication checks passed. Seven paired
PostgreSQL checks passed, including initialization, matching active
catalog and native head, then acquisition of both deletion locks. This
covers the empty Graph opening service only. Source admission paths that
initialize independently still need verification. Core 2c2a106f requires
an existing space and revision for deletion. Do not create either to
remove an unused reservation.

D4 · PDF uploads share the APP publication guard with Graph opening
and first publication. Check the upload command against the bound space
before entering the guard. Keep both managed and native IDs locked from
before repository access through empty-space creation, retention and the
final binding check. World removal claims block both new and existing
Graph uploads. This does not enable deletion of individual PDF revisions.

Nineteen focused route and publication checks passed, including competing
claims during initialization and retention. Eight paired PostgreSQL cases
passed, including exact PDF byte readback with an unrelated World claim
present. Separate text source admission still requires review.

D4 · Saved Markdown now checks both World identities before creating
an empty graph and again when publishing text or automatic evidence.
Only first use needs the dedicated initialization session. The existing
saved-page transaction holds shared locks through each later write.
A claim between these steps stops admission with world_removal_pending.
Read-only receipt replay remains available without repeating a write.

Four regression cases failed before this change. Fifteen focused source
checks and nineteen PDF, Graph opening and first publication checks passed.
Nine paired PostgreSQL checks passed, including a claim after initialization
that left the native head unchanged. This protects source writes during
removal. A reservation with no head still needs native retirement proof.

### D5 · Multi-World review latency

Scan draft files once. Run independent APP reviews on up to three shared
workers per process. Finish that phase before issuing concurrent provider
reads on the same pool. Each read uses the requesting context and its own
transaction. Preserve selection order when assembling consent and reporting
unavailable Worlds. Single-item reads stay on the caller. Confirmation
still rebuilds the review before serialized claims and destructive writes.

Local paired PostgreSQL 16, one native PDF and initialized graph per
synthetic active World. Median elapsed milliseconds for preview_world_batch
through display after one warmup and three measured calls at each size.
Reuse operation IDs and verify identical summaries, order and source counts
within each run. Timings exclude browser, HTTP and destructive work.

| Worlds | Serial 9c522a9 | Bounded reads | APP connections | Native connections |
| --- | ---: | ---: | ---: | ---: |
| 1 | 47.3 | 51.1 | 2 | 2 |
| 8 | 362.9 | 147.7 | 16 | 16 |
| 32 | 1420.5 | 544.2 | 64 | 64 |

Connection counts did not change. The single-item sample was slower.
At 32 Worlds the APP inventory phase fell from 827.0 to 311.6 ms. The
remaining provider and display phase fell from 596.5 to 232.5 ms.
22 focused checks passed, including worker cleanup on failure.
The isolated Chromium workflow retained order
through two-World review, one interrupted receipt, fresh-tab recovery
and peer refresh. No production performance claim.

D4 · [Restricted role rehearsal](../Runbooks/RUNBOOK-worldgraph-restore-rehearsal.md#restricted-world-deletion-rehearsal)
on Core 2c2a106f and WorldKeeper baed3dc1 passed 11 focused paired tests.
Removing receipt read access stopped preview before claim. With scoped
grants, the provider recovered a lost commit response without redispatch
and preserved a different owner's identical PDF. Production identity,
effective grants, migrations and activation remain gated.

D5 · Native preview reuses one read-only connection per World. Keep
the head lookup and Core inventory in separate transactions so the
inventory sees intervening commits and rechecks the selected revision.
Twelve paired checks passed, including an upload between reads and
connection closure. Using the same synthetic PG16 method as above,
the medians against ed284894308 were as follows.

| Worlds | Baseline ms | Reuse ms | Native connections before → after |
| --- | ---: | ---: | ---: |
| 1 | 44.1 | 42.4 | 2 → 1 |
| 8 | 139.7 | 130.3 | 16 → 8 |
| 32 | 498.3 | 488.2 | 64 → 32 |

The APP still opens two connections per World. Small timing differences
can reflect local variance. No live release or production timing claim.

D5 · Peer Home tabs retire stale Continue links. A remembered destination
follows storage changes for that account. An explicit Home selection
rechecks the authenticated catalog on peer notification and repeats
admission only if the ID is absent. Abort superseded checks on navigation.
Pending deletion discovery is read-only so the Library can share that
catalog request. Confirmation and recovery still invalidate earlier reads.

In the paired Chromium fixture, both Home tabs lost Continue for the
removed World. New and Load World remained legible and separate at
1360×900 and 375×725. The explicit URL remained in place with the selector
showing Unavailable. A peer drawer retained the surviving selection with
three catalog requests total across opening and two removals. Interrupted
receipt recovery used the original ID. 142 focused tests passed. Editors
still need separate handling to protect unsaved work.

D5 · A 409 world_review_changed response can follow either stale consent
or a duplicate confirmation after a successful commit. Check the original
pairs once through recovery. Only confirmed completion or a fenced
not_started result clears a pair. An unstarted World needs fresh consent.
Keep unresolved pairs on a second conflict or a lost recovery response.

The isolated Chromium fixture delivered the same confirmation twice
after a partial commit and returned the second response to the browser.
The drawer showed Deleted and Graph receipt pending on separate rows
with readable actions at 375×725. The browser sent one confirmation.
A fresh tab recovered only the pending ID. Two native dispatches total
for two selected Worlds. The unrelated World survived. Both new client
cases failed before the fix. 65 UI and 22 focused server tests passed.
This uses the same isolated recovery adapter as the earlier rehearsal.

D4 · Single-World review binds an unused reservation to its exact owner,
catalog version, provisioning ID, local content and file inventory.
The host passes that ID to both the guard and the deletion request.
Core decides absence across native and legacy storage. A graph created
before activation still requires separate proof of initialization.
The active confirmation and batch paths exclude reservations until
the journal, cleanup and recovery support them.

Paired disposable APP and native PG16 qualification with DungeonMind
ce5a9eb2 and WorldKeeper 082332bc passed 13 cases, including a repeated
read-only preview, wrong owner, stale provisioning ID, provider target
round trip and rejection after a graph appeared. No production change.

D4 · APP 0288 checks the owner, managed and native IDs, provisioning ID
and both versions before a reservation claim can freeze publication. The
same binding rule applies to the ten existing cleanup and acknowledgment
functions. Keep the original function owners, grants and search paths.
Once a reservation is journaled, use forward recovery.

49 focused cases passed on disposable PG16. These included rejection of
stale, foreign and mixed-mode claims, rollback followed by successful
catalog removal, preservation of an unrelated World, migration privilege
checks and a publication race. The race deliberately injects a claim
after genesis. Publication stops while Core separately refuses absence.
Storage alone cannot establish native absence. Host confirmation, recovery,
batch eligibility and live rollout remain separate gates.

D4 · After verified native removal, local recovery reconstructs the
original active binding or provisioning reservation from the journal.
Both use space_id. Only the reservation carries provisioning_id and the
corresponding native request uses absent_provisioning_id. Recheck the
reservation before public image removal, statblock cleanup and catalog
retirement. After catalog removal the same journal can finish private
conversation erasure without repeating earlier steps.

46 focused checks passed on disposable stores. Four reservation and
replay cases passed after tightening version comparison, including a
new mismatched manifest check. Simulated image response loss left draft
files intact until retry, deleted each owned copy once and preserved a
different owner's copy. A mismatched reservation preserved files and
catalog. Confirmation and native dispatch still exclude reservations.

D4/D5 · Active Worlds and verified unused reservations now share one
host batch. Recheck the exact provider target, local inventory, version
and reservation before claiming. Expiry and replay use the same World
lock. An initialized graph without catalog activation remains unavailable.

55 focused checks passed on disposable stores. Under the restricted
native role, one aggregate confirmation removed a reservation with an
Adventure and an active World. The unrelated World survived. Both
identity namespaces were retired. Lost acknowledgment and duplicate
submission dispatched each operation once. Expired reviews and a
substituted active target were refused. Reservation statblock tests
covered both provider and database interruption.

A separate joined test with a temporary adaptation of #6845 withheld
receipt readback after commit. The active item completed. Reconnection
read only the unfinished receipt and a second retry did no native work.
Carry absent_provisioning_id in the recovery scope when landing #6845.
No activation until that reader, cancellation, provider pins, grants
and the remaining release gates are qualified.

The disposable Chromium Home workflow used the same adapted receipt
reader with one active and one unused World. Search hid one selection.
The review retained both names and required one confirmation. The active
item completed during the outage. A reopened Library recovered only the
pending operation, preserving the third World and its graph. In the dark
desktop drawer, “Delete · None” for an empty World was misleading. Make
the World itself explicit in a separate presentation change.

D5 · Count each eligible World in the total and identify the World
itself on every deletion row. Show shared counts only when present.
The rebuilt dark Library drawer showed “Delete this World” on the empty
row and retained the populated row’s impact. At 1360×900 and 375×725
the irreversible warning was legible and both footer actions fit on
one line. The same isolated mixed recovery workflow passed, as did 45
Library checks and both TypeScript projects. Production remains gated.

### D4 · Releasing a cancelled World claim

DungeonMind #347 and #348 serialize confirmation and cancellation across
both keys. WorldKeeper #26 independently verifies the durable decision.
The provider drafts remain held under DungeonOverMind #158 and #159.
Ten paired PG16 lost-response checks covered completion and cancellation
for active and reserved Worlds, entities, assertions and PDF revisions.

APP 0289 moves an unacknowledged claim to workspace.world_cancellation.
The operation and purge IDs remain retired after the World becomes
writable. The same transaction releases only untouched statblock
reservations. Any prior acknowledgement, receipt, mismatched binding,
progressed reservation or cleanup reference stops release. Keep this
table in authority fingerprints and backups. Preserve database grants
during restore. Restoring with --no-privileges discards the restrictions
on SECURITY DEFINER functions.

The server must verify the native proof, original consent and exclusive
owner scope before invoking workspace.release_world_claim. The migration
does not grant execution to the ordinary runtime. Grant only to the
designated settlement principal at coordinated cutover. Never infer a
cancellation from missing evidence. Use a new review and IDs after a
verified cancellation. The provider pins, Buddy settlement worker,
restricted grants, restore qualification and live release remain pending.

40 focused PostgreSQL cases covered rollback, concurrent reuse of both replay
keys, role isolation, missing restore privileges, cleanup references,
unused reservations and statblock release.

D4/D5 · World recovery now uses the same journal and owner checks as
first dispatch. Confirmation can only read back a decision. Explicit
recovery can settle an uncommitted claim when configured by the server.
It reads first and never issues a second delete. Verified cancellation
returns the existing not_started outcome, requiring a new review.

47 focused checks passed with Core 980eb67f and WorldKeeper 7747dc00.
An active World completed during a reservation receipt outage. Only the
unfinished item needed recovery. Interrupted cancellation preserved both
active and reserved content. The original confirmation remained unusable.
Use this path for Worlds instead of the provisional #6845 receipt adapter.
Keep the generic PDF recovery dependency separate. Provider releases,
production grants, configuration and live verification remain pending.

D7 · Hosted registration is opt-in. The [operator procedure](../Runbooks/RUNBOOK-worldgraph-restore-rehearsal.md#hosted-registration-release-held)
keeps both dedicated logins on their existing database targets. Two tests
with isolated login configuration and eight startup, transport and recovery
checks passed. A synthetic claim was cancelled and the same World deleted
after fresh consent. Neither production credentials nor activation changed.

D7 · A second Home tab on the removed World closed its Library when
the active lookup changed to Unavailable. Scope the hosted Home drawer
to account, route and requested World. Reorder locally on lookup changes.
Only a catalog refresh should reconcile surviving selections.

The regression failed before the fix. 73 focused navigation and Library
tests and both TypeScript projects passed. In two disposable Chromium
runs with #8034 registration and dedicated test logins, one mixed batch
removed an active and an unused World. An interrupted receipt left one
pending item. A new tab completed that item only. The original active
World exited to Home, an unrelated active World stayed selected, and
the peer Library retained its checked survivor. Its dark desktop drawer
showed a gold check and count, distinct white actions and no stale pending
action. Three peer catalog requests covered opening and two removals.
Local handler samples were 37–42 ms for preview, 167–169 ms for confirmation
and 54–56 ms for recovery. These exclude network and rendering. Hosted
authentication was simulated. Production verification remains pending.

### Bulk deletion performance · APP sessions

A hosted batch of 21 Worlds took 48.42 s from first journal confirmation
to last cleanup timestamp. This excludes review and response delivery.
Reuse idle APP sessions within one deletion request. Start a fresh checked
transaction for every existing step, including the file outbox. Discard
failed sessions. Keep settlement credentials and native access separate.

On disposable PostgreSQL 16 with 21 initialized Worlds and one synthetic
PDF each, the same service calls before and after the change opened 42 → 3
APP connections for preview and 254 → 3 for confirmation including repeated
review and cleanup. All 21 completed. Native connection counts stayed at
21 and 63 respectively. Single local observations were 266 → 156 ms for
preview and 1,910 → 799 ms for confirmation. Hosted workloads vary.

### Bulk deletion performance · ordered confirmation

Overlap the next World claim with the previous native dispatch. A rendezvous
between workers allows one committed claim to wait for dispatch. Keep the
draft store checks serial, the native source epoch writes serial, and the
catalog cleanup after all dispatches. Recover ambiguous results by operation
ID. The same disposable 21-World check completed all 21 in 649 ms including
the fresh review, with three APP connections and 63 native connections.

### Image link review during World deletion

Filter foreign Markdown in PostgreSQL before streaming it to CommonMark.
Keep reference definitions, entities and escaped hyphens eligible. Above
32 assets use the common scheme prefix to bound the number of LIKE scans.
All candidates still pass through the writer's parser on every check.
With one owned asset and 308 unrelated synthetic 10 KB image revisions,
a repeated local link check took 13 ms versus 146 ms before filtering.
This measures the link check alone. Worlds without images skip it.
