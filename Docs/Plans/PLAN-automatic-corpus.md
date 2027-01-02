# Automatic corpus ingestion

[Roadmap and release gates](../Roadmaps/ROADMAP-graph-writing.md) · Begin after
[G6](PLAN-shared-graph-writing.md#conversation). Each PR follows the previous
merge. Use the [existing ingestion services](../Guides/GUIDE-source-ingestion-and-evidence.md)
and shared writer. No new service or general review queue.

## Saved documents

### C1 — Schedule durable revision work

On successful save, persist recoverable work using the existing revision and
run stores. Reconcile missed scheduling after restart. Key work by World,
source, immutable revision, context digest and reader version. Include tag-only
changes. Reuse content extraction by digest within authorized scope, keeping
distinct citations. Prove crash recovery, repeated saves and out-of-order
completion. Never let an older job overwrite the current revision.

The authored page commit schedules work in the same App State transaction as
the current revision change. Document context tags live in the saved Markdown
and share that boundary. Each record keeps the owning World, document,
immutable revision, campaign context, content digest and reader version.
Startup reconciles missing records for current saved documents. Guest
playground documents are excluded. Reconciliation registers work only and
does not invoke a reader or change Graph.

Consumers prepare results outside the write transaction. To apply an App
State result, lock the document and verify the exact current work identity
before recording completion in the same transaction. An old or completed
job cannot apply again. Later readers can reuse authorized extraction by
content digest while keeping citation provenance on each revision. A remote
Graph publisher needs its own verified revision fence before publication.

### C2 — Project authored tags automatically

Use [authored references](../../apps/live_control_server/services/build_authored_references.py)
to attach exact source occurrences to visible existing identities. Amend the
contract for automatic association. Expose the current revision from object
details. A tag means related context only. It establishes neither a semantic
edge nor World canon. Filter by current revision and access on every read.
Test zero model calls, tag removal, private pages, deleted targets and refresh.

### C3 — Reconcile changed support

Track which revision supports each contribution. Supersede withdrawn support
without deleting independent assertions or user edits. Preserve historical
receipts under their access rules. Test two sources supporting one claim,
deletion, visibility reduction and an interrupted retry. Prove the same current
result in Graph and conversation. Block automatic fact publication until the
durable owner can express this safely.

**C3 delivery order**

1. **Support semantics in DungeonMind.** The installed reader requires every
   evidence reference on an assertion to pass admission. Exact-source
   withdrawal already invalidates citations at the same Graph pin, but can
   also hide an assertion that still has another source. Represent independent
   document supports explicitly and preserve jointly required evidence. Verify
   that removing one alternative keeps the assertion visible with only usable
   citations, removing the last alternative withdraws a document-only
   assertion, and independently asserted manual content remains admitted.
2. **Document lifecycle in Buddy.** The durable input can be built alongside
   Core's support semantics. Coalesce changes to committed revision, status,
   and visibility by document and retain a deletion marker. Leave C1's
   active-saved-input queue available for extraction. Fence each App State
   completion to its observed generation. The consumer must also bind the
   native publication identity and handle its retries at the Core boundary.
   Preserve historical receipts under their access rules.
3. **Graph and Buddy verification.** Use the shared admission result in both
   surfaces, including cached reads and fresh chat retrieval. Check the
   multi-source, last-source, manual-edit, and visibility cases. After
   independent review, merge in dependency order, deploy the compatible
   revisions, and verify signed in using a disposable World.

Native source admission already stores the Build document origin. Use the
exact World, document identity, and saved revision to bind reconciliation.
Reuse the native authority's idempotent withdrawal for an exact admission.
Visibility changes need a current access decision because permanent source
withdrawal cannot represent later restoration of access. Apply access
reductions on reads even if reconciliation is pending. Check the Graph head and
source epoch fences before enabling the worker. Automatic extraction and fact
publication follow in later slices.

## Text and recaps

### C4 — Run the existing text reader automatically

Start with verified UTF-8 Markdown imports containing no tags. Schedule the
[existing extraction path](../../apps/live_control_server/services/build_worldbuilding_launch.py)
with a host-selected supported profile. Keep exact spans, model and reader
versions, usage and cost. Compare outputs without live graph mutation in this
PR. Test malformed input, provider failure, unchanged replay and saved-source
availability during retries. Leave PDF region tools intact.

### C5 — Publish supported facts and relationships

Extend the writer with evidence-backed fact addition and the contract with
automatic publication rules. Resolve explicit IDs first, then corroborated
identities within authorized scope. Names alone cannot bridge campaigns.
New identities require a supported name, kind and evidence. Publish independent
valid groups atomically per group. Keep ambiguous mentions searchable and retry
on new evidence without prompting. Recheck head, source access and revision
before commit. Reuse [publication checks](../../apps/live_control_server/services/worldbuilding_graph_publication.py).

Prove a plain import enriches a tagged identity, a bad endpoint blocks only its
dependent group, and an edit withdraws only that source's support. Test wrong
direction, unsupported predicates, same-name collisions, contradictory claims
and a campaign fact about a World object. Record disposition per candidate.
Enable the same reader for eligible authored prose without reinterpreting tags.

### C6 — Adapt recaps to the same publisher

Retain session order, campaign evidence, recap name guards and distinctions
between played events, plans and speculation. Keep chronology separate from
semantic links. Replay retained examples read-only and test unseen sessions.
Trace explicit proposed edges through resolution, publication and display.
Participant hints alone cannot justify edges. Verify cross-session reuse,
cross-campaign separation and no unnamed creation. Preserve old receipt recovery.

Deliver C6 in two serial PRs from main. Merge the source-binding PR before
branching for the publisher PR.

1. Save the recap's verified campaign and session alongside the document so
   users set them once. Keep a saved recap out of the generic lore reader.
   Reuse the verified campaign route and keep supplemental session evidence
   separate from recap text. A draft can be classified before its first
   content save. Keep already-published lore revisions in their original lane
   until support reconciliation lands. Verify signed-in save and reload,
   historical document handling, and denial of a mismatched World or campaign.
2. Schedule the existing recap reader using the saved binding. Publish eligible
   groups through the shared writer with separate chronology and semantic
   links. Reconcile prior lore support if an already-published document is
   classified as a recap, while keeping the original receipts recoverable.
   Prove exact citations and distinct treatment of observed events,
   plans, and speculation. Preserve recovery for already committed review
   receipts, and leave pending historical reviews untouched. Verify a new
   recap in signed-in Buddy without a separate Extract or review action.

The existing Build recap launch freezes campaign and session in its extraction
request. The document itself does not currently retain that binding. The
generic Markdown publisher validates a managed-World document artifact, while
the recap artifact names a native World and carries its own campaign and session
binding. Adapt that boundary explicitly before reusing publication. Keep
assertion admission tied to the saved document revision so later edits use the
same support withdrawal path as Markdown.

#### Disposable hosted recap fixture

Use an owner-accessible test World with two registered campaigns. Within that
World, set the campaign and session on each empty Build recap page before
saving its prose. Use the following original text on three separate pages.
If Build reports a campaign is missing, the World owner can create it from
the recap settings. Saving an existing campaign and session uses the ordinary
save action.

| Campaign and session | Page | Recap prose |
| --- | --- | --- |
| First campaign, session 1 | `[TEST] Harrow Gate ledger` | Rowan Testvale, the courier who carries the blue ledger, arrived at Harrow Gate. Rowan delivered the blue ledger to Captain Nera Voss at Harrow Gate. After the delivery, Nera raised the gate. The party planned to visit Frost Quay next week. Nera suspected that the ledger was cursed. |
| First campaign, session 2 | `[TEST] Harrow Gate return` | Rowan Testvale, the same courier who delivered the blue ledger to Nera Voss last session, returned to Harrow Gate. Rowan handed Nera a sealed letter at Harrow Gate. After the handover, Nera rang the watch bell. |
| Second campaign, session 1 | `[TEST] Copper Fen namesake` | Rowan Testvale is a lighthouse keeper at Copper Fen. Rowan lit the beacon at Copper Fen. After the beacon was lit, a fishing boat entered the harbor. |

Use the normal Save action and let ingestion settle. Reload Graph and open
the recap citations for both deliveries. Compare the object IDs from the
first campaign's two sessions and the second campaign. Verify the two
deliveries share one courier, the lighthouse keeper is separate, and the
campaign sources resolve to the saved revisions. Check the played order of
each explicit event pair. The Frost Quay visit remains a plan, and the curse
remains Nera's suspicion. In a fresh signed-in chat, ask what Rowan did in
each campaign and open the cited evidence. Reopen the saved recap pages and
check that the same Graph records and receipts remain. Use the focused
post-commit retry check to verify recovery without duplicate writes.
The owner-authorized automatic reader status reports grouped publication
decisions for the exact saved recap run. Use them to trace an edge or identity
that did not appear in Graph without preparing or changing the run.

## Images and maps

### C7 — Admit visual assets and explicit depictions

Reuse [media storage](../../src/application_state/media.py) for imported and
generated originals. Link authorized asset revisions to explicitly selected
objects. Placement alone implies no depiction. Verify reuse, replacement,
private assets and removal without duplicate bytes or model calls.

### C8 — Extract visual evidence

Add a versioned image reader for visible text and bounded observations with
pixel regions. Cache per authorized asset revision. Distinguish visible labels
from inferred identities. Test illegible text, repeated placement, an unrelated
portrait and reader failure. Keep the original usable even if analysis fails.

### C9 — Make map regions addressable

Add coordinates relative to an immutable image revision and link supported
labels to places through C5. Open the cited region from Graph. Verify zoom,
ambiguous labels and replacement with different dimensions. Never transfer
coordinates blindly or infer political borders from proximity. Defer layers,
a map editor and speculative spatial reasoning.

## Retirement

### C10 — Remove one redundant workflow per PR

Start with routine text profile selection and Extract controls once parity is verified.
Then retire redundant review entry points and duplicate compilers separately
where replacement coverage exists. Inventory pending operations first. Prove
old committed receipts remain recoverable, saved evidence opens and there is
no second publisher. Keep specialized workflows with unmatched capabilities.
On regression pause new jobs for the affected reader, retain saved sources
and resume idempotently after forward repair. Never bulk-approve old drafts.

### C5 implementation checkpoint — document topology

The document compiler in
[corpus_topology.py](../../apps/live_control_server/integrations/worldkeeper/corpus_topology.py)
accepts admitted findings with bound evidence for one immutable source. Role
occurrences have distinct scoped locators. Equal labels never authorize a merge.
Directed associations preserve roles or reference proposals with claim metadata.
The original claim qualifiers still govern interpretation. See
[test_corpus_topology.py](../../tests/test_corpus_topology.py) for transaction and
snapshot readback checks. The existing worker still uses per-finding publication.
Record-backed preparation, revision recovery, reviewed identity decisions and
replacement qualification remain open before activation.

Evidence-limited compilation partitions admitted claims deterministically by
source-local ID and the union of cited aliases. Each batch binds all of its
own evidence. Cross-batch proposals follow the object batches and require
both exact object results for the same revision and scope. A cycle does not
require speculative lookups. The cyclic snapshot test serializes the receipts
between commits and reopens the resulting directed links.

### C5 worker integration — topology-v1

New automatic plans pin topology-v1 and exact candidate keys. Existing
unversioned assessments drain through their original per-finding path. An
unsupported World predicate profile stops new plans before extraction.
The worker uses the existing saved revision fence, ordered evidence registration
and recoverable candidate journal. It reconstructs proposal endpoints only
from the current work, run and World binding's published object receipts.
A missing receipt fails closed. No deployment or migration is implied.

The reserved worker cases in tests/test_automatic_record_document.py use a
disposable record store. They exercise an unsupported profile, single-claim
recovery and a forced one-span cycle. The latter reads back both directed
proposals and the names at both about endpoints after a lost commit response.
Ordinary role occurrences are still unresolved and are not canonical identities.

An individual claim above the evidence limit is isolated with its local ID.
Unsupported endpoint links and duplicate link positions receive separate
journal dispositions. Keep the response record intact, including proposed
links, and publish the remaining valid claims and bindings.

Keep corpus role names visible in scoped assertion readback but exclude them
from ordinary automatic identity candidates. Identical labels on an existing
character and a statement occurrence do not make two characters. Check both
the same-name collision test and the reserved worker record readback.

New reservations on an incompatible record profile return HTTP 409 before
queuing. Use the existing World profile transition to enable relationships.
Existing reservations keep their pinned reader and unversioned assessments
drain through their original layout. The worker rechecks the profile before
starting a new plan. Placeholder reference names retain their original
record and indexes without creating named objects. Recap roles can express
an unknown participant and remain scoped occurrences.


### C5 identity decision replay

The pure reducer in src/graph_memory/extraction/corpus_reader/identity.py
accepts current role occurrences and authorized decisions. Bind each occurrence
to World, campaign, document, local claim ID, role, field index, original
surface and immutable evidence fingerprint. A replacement explicitly names its
parents. Concurrent disagreement stays unresolved and a withdrawal removes
only that assignment. Stale decisions cannot bind a changed record. Test
permutations, history forks and withdrawal in tests/test_corpus_identity.py.
This reducer does not authorize actions or persist World changes. The caller
must supply authorized decisions and independently verified occurrence data.

### Scoped role decision history

Migration 0306 adds the internal ingest.role_decision journal. The caller must
authorize the whole World and provide current evidence-bound occurrences before
calling application_state.ingest.role_decisions.replay. The active binding is
locked for the transaction. This whole-World operation belongs in a batch,
never in an entity loop. It does not grant read access or publish graph edges.

Corrections and withdrawals append decisions naming the superseded parents.
Competing incompatible heads defer assignment. A changed fingerprint, campaign
or native binding cannot inherit a decision. Replaying an existing identifier
is idempotent only for identical contents. Preserve the journal during rollback.
Older builds can ignore the additive table. Recover schema changes forward.

Run tests/test_role_decisions.py in the owned App PostgreSQL fixture.

### Active role graph

For a single authorized snapshot, role_graph.project joins native claim and
role object IDs with replayed assignments on the complete occurrence including
its evidence fingerprint. The caller validates native evidence and scope before
projection. Rebuild the indexes on each snapshot change. Never persist this
derived index as an independent source of truth. A withdrawal removes the
identity traversal while retaining the original claim, evidence and role.
Tests in tests/test_role_graph.py cover both directions and stale endpoints.

### Current role endpoints from worker receipts

The ordinary corpus worker retains corpus_roles_v1 in its existing candidate
assessment before the remote write. A retry can bind the same prepared operation
IDs to the returned objects without reconstructing extraction. No additional
model request or separate repair task is needed. Only completed work matching
the current processing input and native binding supplies roles. A changed or
missing cited page invalidates the affected claim's entire role set.

application_state.ingest.role_publication.current_graph is an internal
whole-World projection for authorized callers. It reads completed publication
receipts, not an independent read of current Core visibility. Do not use it
to grant access, infer native retirement or serve user queries directly.
Journals without the manifest are not eligible. A reviewed decision must
reference the exact supplied occurrence. Saved research labels alone do not
authorize importing old decisions.

Tests cover lost replies, split cyclic proposals, current native endpoints,
changed earlier evidence, and a second ordinary publication with the same
name and local ID. Run tests/test_corpus_topology.py and
tests/test_automatic_record_document.py::test_reserved_corpus_worker.

### Scope per admitted claim

The partitioner uses the current page and storage owners of already authorized
evidence. It cannot select additional pages. A World statement citing a campaign
page takes that narrower scope. Incompatible campaigns stop publication.
Different-scope proposals retain their raw positions and receive explicit holds.
Receipt projection verifies scope against current page owners. The ordinary
reader still needs an authorized history selection for worldbuilding pages.
Run tests/test_corpus_scope.py and the reserved worker PostgreSQL tests.

### Reviewed participants within a compound role

RoleKey now accepts half-open Unicode code-point offsets in the exact original
role. The default zero pair still denotes the whole role. Structural separators
provide reviewable spans only. Assignment requires a current decision for that
span. The native endpoint, evidence and any whole-group decision remain intact.
Read a member's identity through its assignment and its source through the
endpoint. A change to the source proof or withdrawal removes the affected
identity traversal. Membership does not distribute a collective assertion to
each participant. Run tests/test_role_graph.py and tests/test_role_decisions.py.

### Mention candidates

The worker retains extracted text or proposition in the prepared role
manifest. A mention decision must match a current claim fingerprint and
an exact half-open Unicode span of that field or of a named role. A type
reference can coexist with an instance reference on the same text. A
conflicting identification within one channel defers resolution.

Use RoleGraph.mentions and mentioned_by for mention candidates only.
These indexes never confer participation, ownership or independent evidence
for a relationship. They are separate from identities. They require supplied
decisions. This change does not match new names automatically. Earlier
receipts lacking text cannot authorize text spans on their own. Reconstruct
from verified records before migrating them.

Tests in test_role_graph, test_role_decisions and the reserved corpus worker
cover stale text, withdrawal, duplicate evidence, type versus instance,
conflicts, source revision changes and lost-response recovery.

### Prepublication recap corrections

An authorized internal importer may preseed a publication assessment at
corpus_worker.review_key(operation_id, binding_version) before starting
the reserved worker. Map admitted local IDs to the exact original, proof
from editorial.proof, wording changes, review identifier and reason.
The worker never reads reviews from model output. Only text and predicate
may change. Rerun admission and retain the same arguments, evidence and
qualifications. The original stays in the assessment. The active summary
includes the review reference and digests. The expected plan pins the
review set for retries, including an empty review set.

Changing a review after publication requires a separate supersession
workflow. This hook does not replace an already committed record, provide
a reviewer UI, or grant permission to edit any World. Existing publication
plans without a review pin continue under their original rules.

Tests in test_corpus_editorial.py verify original retention, schema checks,
stale revisions and protected fields. Run the reserved corpus worker database
tests for ordinary crash recovery.

### Reviewed World references

A campaign assignment can cite an exact World role decision with the same
reviewed anchor using world_decision. Corrections supersede prior local
decisions. A withdrawal, stale proof or conflict removes the reference.
A role can retain a local identity after its World counterpart is withdrawn.
RoleGraph.related_roles exposes one campaign plus the World within an
already authorized snapshot. Never union two campaign views or return the
whole internal graph to clients. Names and matching anchor IDs alone cannot
create a reference. No authority or visibility labels change.
Tests in test_role_graph cover homonyms, forks, withdrawals and foreign
campaign exclusion. The decision journal persists the optional reference
in its existing payload. Old rows default to no reference.

### Contextual subjects

An explicitly reviewed subject can be grounded in an exact substring of a
current field using subject:actor, subject:target, subject:reporter,
subject:audience, subject:about or subject:text. Use RoleGraph.subjects and
subjects_by_identity to traverse these decisions. A subject is distinct
from both a lexical mention and a participant. The original role occurrence
stays intact. Withdrawal or a stale fingerprint disables the traversal.
See test_contextual_subject_does_not_become_actor_or_mention.

### Earlier Worldbuilding sources

The reserved corpus worker selects active, ready, committed earlier pages of
an admitted reference class in the same World. Page creation time and UUID
break ties, independently of worker completion. A World page cannot receive
campaign-only history. Campaign pages can use World material and their own
campaign. Explicit processing intent must match the subject, current revision
and binding. This uses the same visibility and readiness policy as recap
selection, with no recap inputs or working copies.

Keep whole recent pages within the reader's 32 KiB earlier-section budget.
Compact W aliases are local to a request. Resolve them through the stored
source manifest. A retry reopens only that selection and rejects changed
pins. Existing manifests with empty history remain empty. The SQL query
currently reads all eligible earlier Markdown before packing the prompt.
The budget limits provider history, not database bytes or recap length.

Tests in test_corpus_reader and test_reserved_corpus_worker cover whole
sections, UTF-8 size, alias compaction, campaign and request exclusion,
actual prompt content, two-source evidence and restart.

### C5 · Source withdrawal across restored text

A committed body change advances the existing source revision floor before
the ingest trigger takes its snapshot. Reverting text before cleanup must
keep old claims and roles hidden. The reserved worker test checks the
journal and native predicates, earlier evidence withdrawal, cleanup and
fresh publication. Unchanged saves and visibility alone leave the cutoff
alone. This covers future saves only. Existing stale data needs separate
verification. Local worker and support suites passed 45 tests, with the
runtime role test skipped because the fixture lacks that role.

### C5 · Retain reviewed links across visibility changes

On cb759c328c9f a visibility-only change on a cited earlier page dropped
all roles and decisions for the later claim while native predicates remained.
The trusted journal now checks the body hash and revision interval. Legacy
pages with divergent bodies and no cutoff require exact pins. This fallback
can suppress valid older links after metadata edits and applies only to
the journal. Rebuild legacy native evidence before cutover.

17 focused tests passed, including visibility changes in both directions,
earlier-body restoration, a missing legacy cutoff, scope, topology and
role decisions. A local non-login role passed the visibility trigger test.
That test does not prove runtime grants for the cutoff column. Verify
UPDATE on content.page_metadata.recap_source_revision_floor before release.

### C5 · Project reviewed relationships

relations.project_relations adds directional, claim-backed indexes over
an authorized RoleGraph snapshot. Context, entity membership, title,
instance and part relations keep separate predicates. A whole-of-actor
link requires its live parts proof. No relationship implies an identity
merge. The private 105-proof export replayed in both orders and each
individual withdrawal removed its proof. Storage follows separately.

### C5 · Persist relationship reviews

Migration 0307 creates ingest.relation_review. Use the internal
relation_reviews.current_snapshot with an authorized whole-world binding.
The transaction locks that binding, reads role proofs and appends supported
reviews or reasoned withdrawals. A correction uses a fresh identifier.
Withdrawals are terminal for the original identifier. Stale support stays
inspectable in held. Never expose the trusted snapshot as an access check.

27 focused tests passed including the ordinary worker, rollback across both
journals, reconnect, withdrawal and source invalidation. The private archived
export test separately verified 105 proofs on reconnect, then 103 after
withdrawing a part relation and its dependent whole. Fresh import still
requires rebinding verified native receipts. No existing reader retired.
Recovery is forward only. Preserve both journals across restore.

### C5 · Restore completed evidence without processing authority

A fresh reversed replay with new document IDs matched the archived panel
until restoring Session 32 left all 21 claims hidden. The readiness view
correctly withholds dispatch after an object revision changes. For reads
of completed receipts only, reconstruct the prior authorized work key
when the current target, binding and source revision still match. Respect
archive, purge and rebind fences. Never use this query for dispatch.
12 worker, journal and readiness cases passed. Verify runtime SELECT on
readiness metadata and purge state before release.

### C5 · Place observed events on an admitted timeline

Reuse CandidateReader.timeline at the prepared head. Append a placement
in the same change only for a unique declared campaign match. Reuse event
evidence, session, standing and visibility. Never create a timeline or
place reports, hypotheses or proposals. Existing publications require
separate migration. The native tests cover matching, foreign and missing
timelines and retry. The isolated rehearsal verified 912 placements on
two fixture campaigns with unchanged claim topology. Character pages
and inventory still require compatibility work.

### C5 · Reviewed event groups

event_groups joins same-binding reviewed whole actor and target occurrences
to admitted event classifications, role names and directed edges using
campaign and evidence IDs. A group is a navigation aid only. It cannot
establish PC identity, transfer inventory or authorize a record. No
anchor strings are exposed. The caller must supply the authorized event
catalogue and role names from the same snapshot. Chronology API and UI
wiring remain pending. The private replay matched 64 multi-event identity
groups across 784 events, including non-character subjects.

### Shared role spelling

RoleGraph.surfaces groups complete role fields by world, exact campaign
(including World as a separate scope) and exact spelling. Every entry
retains the original Endpoint and evidence. Matching entries can have
conflicting reviewed identities. Never use membership as an assignment.
The projection is rebuilt from authorized endpoints and needs no migration.
See tests/test_role_graph.py for scope, withdrawal and source removal.

### Receipt parity for relationship reviews

Use rebind_reviews only on trusted publication endpoints after independent
native verification. It requires the same managed world, saved document
IDs, claim fingerprints, roles, scopes and evidence counts throughout.
It maps external proofs and claim sources while preserving entity anchors.
A different document ID requires separate source verification. This is a
role projection check. It cannot validate a missing role-free claim or
replace a complete native comparison. See tests/test_corpus_rebinding.py.

### Transactional review transfer

In a trusted maintenance session with all writers stopped, capture_reviews
reads the active binding before switching. Keep its return value in process.
After independent native verification and publication of the identical
saved inputs on a newer binding, restore_reviews checks the source journal
again and accepts only an empty or identical target history. It writes
decisions, relationships and withdrawals in one transaction. A changed
journal, stale occurrence or unsupported proof aborts the transfer.
Keep both stores backed up. These internal calls do not switch bindings,
authorize access, carry role-free claims, or validate native publication
outside the App receipts. Use tests/test_review_transfer.py to exercise
rollback after the last write, supersession, withdrawal and retry.

### Player history comparison during a graph switch

With writers stopped and the managed World authorized, capture_players
takes a private fingerprint of the active binding's sheet sources, revisions,
save requests, character drafts, decisions and inventory observations.
Repeat against the active replacement and call require_player_parity with
independently verified stable PC IDs before reopening access. Do not use
sheet names to establish continuity. Keep connection settings (particularly
time zone and bytea formatting) fixed. Treat mismatch as a release blocker.
The check compares private storage only. Explicitly verify graph-backed
inventory witnesses and PC roster behavior separately. No data is copied.
The comparison is an internal maintenance function, not an automatic check
on ordinary binding changes. See tests/test_ingest_player_parity.py.

### Dependent evidence recovery

PR #10409 shares publication receipt checks between current role projection
and an internal, read-only list of unsupported claims. The isolated revision
test found that editing one earlier page withdrew support from later claims
while startup reconciliation kept the citing pages' existing work keys.
Next, verify recovery on a changed-source database fixture. Reuse the existing
revision and processing authorization boundaries. A stale dependency alone
does not authorize another extraction. Check restoration, withdrawal, scope
changes and retries before release.

### Proposal evidence on new writes

After #10409, a dependent claim may be withheld even while the claim
referring to it remains supported. New topology-v2 jobs require the
union of both endpoint evidence sets on each directed proposal. The
individual claim and role facts keep their own evidence. Cross-batch
proposals use an exact pair of saved object receipts and register both
claims' spans under the same source fence. If the pair exceeds the span
limit, hold that proposal at its original link index and retain each
individually eligible claim. Existing topology-v1 plans resume with their
original partition and source evidence. This does not backfill older
links or schedule another extraction. Test with test_corpus_topology.py
and the reserved corpus worker cycle case.

### Reuse after a formatting edit

An explicitly reserved new revision can reuse answers from the last finished
work for the same World, document, reader, subject, binding, campaign and
session. The ordered source identities, owners and text must match after
normalizing CRLF and trailing newlines. Each provider request must match
exactly. Receipts without a reuse digest remain ineligible. A miss uses the
already authorized read path and ends reuse for that operation. An interrupted
attempt still requires its own durable receipts.

The new journal records the originating work ID on each reused response.
The reader rebuilds passage offsets and admission against the current sources.
Publication still needs fresh citations and current authority. Editorial
decisions and graph identities do not transfer by text similarity. See
test_reserved_corpus_worker for formatting, content and subject changes.
No automatic reprocessing of unchanged dependent documents is implied.

### Preserve a published document across title changes

When the signed-in owner processes a metadata revision of the same immutable
document, match the last ready target including binding, campaign, session,
reader, authority and revision floor. Check current evidence before recording
the request. A new request with missing support must fail without disturbing
the old publication. Retrying a recorded request keeps its existing outcome.

A matching metadata request gets a finished operation atomically with the new
work key. Its run ID points directly to the original publication. Both Build
receipts and the role graph use that original work for publication results.
This preserves reviewed occurrences and avoids creating duplicate native
objects. No model request, copied evidence or second graph write is needed.
After such acknowledgements, recovery requires an alias-aware reader.
Do not roll back to a reader that assumes every finished corpus operation
owns its own publication rows.

Test with the reserved worker title_refresh and dependent_refresh cases.
Restoring original bytes after a content edit is different. The new immutable
revision needs fresh evidence even when an identical model answer is reusable.
Recovery of unsupported dependent claims still requires a separate decision.

### Compare completed corpus inputs

The internal compare_completed scan takes a verified binding and subject and
reads that owner's current finished corpus jobs in one read-only snapshot.
It resolves metadata acknowledgements to their original work. Rebuild input
selection considers all eligible earlier pages, including pages skipped by
the original history budget. Retries still reopen their pinned selection.

Compare both the normalized reuse scope and each exact request. Recaps replay
the archived questions response to construct the second request. Missing
archives are unknown. Old receipts without a scope cannot establish reuse
authority. Results describe extraction inputs only. Even matching inputs
require separate evidence, revision and authorization checks before writing.
This scan neither schedules inference nor replaces any graph state.

### Imported reference order

A trusted import can install one reference selection per original completed
reference job with application_state.ingest.reference_catalog.install.
Before installing, verify the private source packet and the signed-in owner,
quiesce processing, and back up the App database. Pass the verified binding
token, subject, worker profile, and a list in logical arrival order. Each
entry contains the document UUID string, original work ID, and an ordered
list of earlier document UUID strings. Include empty selections explicitly.
Use a transaction and verify readback before committing. An identical replay
is idempotent. Never derive membership from titles or model output.

The receipt records only IDs and resides with the original work. It does
not declare a page readable. New work for an imported page uses the same
list across content revisions, filtering it by current authorization, ready
revision, campaign and binding. Missing pages leave gaps. The ordinary budget
still applies to longer edits. Noncatalog targets in that processing scope
use creation order with matching processing intent required. Other scopes
keep their existing behavior. Recaps are unaffected. Installation does not
rewrite existing operation manifests or initiate new work. A retry can only
narrow to its pinned list and must pass the existing exact manifest check.

After installation use a catalog-aware successor for recovery. An older
worker ignores this journal key and may select unrelated pages. Restore the
pre-install backup only before any subsequent writes and under a write fence.

### Partial withdrawal compiler

The isolated corpus_repair planner takes complete authorized before/after
reader results for the same active revision, exact prior claim receipts and
verified withdrawn claim IDs. It retains unchanged survivors and their role
objects. It creates replacement claims with full admitted metadata and emits
links across the boundary separately with evidence from both endpoints.
A changed survivor, ambiguous receipt or publication hold stops compilation.

The native comparison starts after withdrawal with one surviving object and
its role, then compares the repaired cycle with a clean build. This tests
planning and native writes only. The worker must still verify liveness and
source authority, persist repair generations and recover interrupted writes
before automatic repair can be enabled.

Uncited sources still present in the edited window cannot justify withdrawal.
Renumbering the active reference requires separate supersession.

The reserved-worker repair case uses disposable App and Core databases. It
replays the journal before editing an earlier page, checks withdrawal, and
uses a synthetic updated reader response. For each repair batch it uses the
ordinary worker source fence and verifies native receipt lookup before and
after commit. This does not update the App publication journal for the repair
or expose repaired roles through the App snapshot. Automatic scheduling and
recovery of the whole publication remain separate work.

### Repair journal and App projection

The repair path reuses ordinary topology batches, the saved-page fence and
native commit authority. The worker must own the repair exclusively, verify
the authorized scoped results and native withdrawals before dispatch, and
provide a current authority callback. Persist prepared packets before dispatch
and retry the same plan to recover lost replies. Only a completed batch set
produces the immutable receipt accepted by finish_repair.

Under the binding lock, finish_repair verifies current gaps and retained IDs,
checks the merged receipt against saved source pins and appends a complete
replacement snapshot for that publication origin. The latest snapshot supplies
role and gap reads. Original receipts remain available for audit. This is an
internal path. Automatic reservation, stale packet replanning, and loading
authorized prior results after an edit are still outstanding. The integration
test loads the old response before the source edit and supplies a synthetic
replacement. It does not demonstrate corpus-wide rebuild equivalence.

### Post-edit comparison receipts

Each new topology-v2 object manifest now includes a comparison digest per
claim. The digest covers the admitted finding, editorial data, ordered
citations, scoped source pins and passage offsets and text. The receipt
keeps the digest and pins without copying the source text. It does not
replace the original extraction or grant authority to see an earlier page.

After an edit, plan_from_snapshot checks the completed original publication
and reads the current generation of manifests and receipts. It refuses
partial or mixed-scope work, missing fingerprints, changed survivors and
unexpected withdrawals. The two-edit database test now plans each repair
after the edit without retaining a previous reader response. Native
withdrawal checks and exclusive work ownership remain caller obligations.
Pre-existing imports require verified backfill before using this path.

### Background repair scan

The Markdown reader checks for gaps after each ordinary queue drain. The
scan requires both DMB_CORPUS_READER=v1.1 and DMB_CORPUS_REPAIR_WORLD set
to the single authorized World ID. Leave the latter unset to disable it.
Enabling it can incur new model charges for refreshed documents. Existing
requests and processing receipts remain unchanged.

The scan takes the same document lease as ordinary work. It rechecks the
original subject, binding, current source window, publication completeness
and native claim visibility before requesting a refreshed extraction.
The dispatch marker precedes each provider call. Unknown outcomes need
manual reconciliation and are never retried for that same input. Saved
answers can resume interrupted publication without a new call. Removing
the setting stops subsequent scans after restart and retains the journal.

The scan handles withdrawn support on an otherwise unchanged original
publication. It defers metadata aliases, missing comparison receipts,
scope changes, changed surviving claims, admission holds and ambiguous
outcomes. It does not find new connections to uncited sources or process a
new target revision. A deferred repair may require human review.

The production Compose example passes the repair World setting through
with an empty default. The scheduler defers prior editorial reviews.
Before the first native write, a durable marker binds the complete set
of prior claim IDs to the source window and withdrawal set. If the inputs
change during recovery, reconcile the pending generation before continuing.

### Verified comparisons for topology-v1 imports

Legacy repair requires a separate immutable assessment under legacy_key.
A trusted offline importer must match the original work, run, binding,
claim locators, complete admitted records, source ranges, fingerprints and
durable IDs before adding this assessment. Store scope as [work ID, run,
binding version, native World] and legacy_comparisons_v1 keyed by original
claim locator. Each value contains object (durable ID), fingerprint (the
original manifest hash), comparison (the recomputed comparison_v1) and
targets (all admitted outbound proposal target durable IDs). Never edit
the original published rows. This supplement does not change link evidence.

If a surviving source still points to a withdrawn target, automatic repair
stops before inference. The scheduler also checks for a surviving native
relationship to a retired endpoint. Unreviewed original holds continue to
block automatic processing. The database cases legacy_safe and legacy_repair
exercise opposite directions of dependency, with missing and mismatched
receipts covered before the edit.

### Occurrence-specific World evidence

An authorized reviewer may set both world_decision and world_anchor to
cite a single active World witness while preserving the campaign anchor.
Use RoleGraph.world_role_pairs(campaign=...) in an authorized snapshot.
Each pair identifies just the reviewed campaign role and its World witness.
Neither identity expands through these pairs. Supersede the local decision
without both fields to unlink it. Existing world_decision-only reviews
retain the same-anchor identity-wide behavior. Deploy compatible readers
before writing the new field and restore the prior journal before reverting
to older readers. See tests/test_role_graph.py.

### Reviewed locations across documents

Use located_in for a reviewer-confirmed placement. Supply the named entity
as source and the place as target. The primary witness must reference the
source and one external witness from another document must reference the
place in the same scope. The reviewer checks the passages and records why
they establish the placement. A mention alone never authorizes an edge.
Either stale proof or loss of either endpoint holds the review. Withdrawal
removes it from both indexes. No ownership, adjacency or participation
follows. Deploy the relation reader before appending reviews. Older readers
cannot decode this journal even after withdrawal. Use a compatible image
for rollback. See tests/test_corpus_relations.py.

### Shared-passage continuity

The internal corpus_reader.continuity projection takes one authorized active
role graph, its current passage texts keyed by native evidence ID, and recap
scope and session numbers. It derives a reversible index from an unresolved
whole role to an earlier reviewed role in the same campaign, or between two
World references. Inspect the exact supporting role and passage for every
match. Recompute from scratch on scope, evidence or decision changes.

This identifies a shared reference for navigation. It does not authorize
reads, change assignments, resolve ambiguous names conclusively, transfer
properties between statements or establish the truth of a comparison.
Only supply passages after checking revision and visibility. The projection
is not connected to a client or the write journal. See tests/test_corpus_continuity.py.

### Qualified paths for Graph

Use corpus_reader.paths.paths with an already admitted catalogue and role
snapshot for the same authorized World, binding and revision. Pass the
managed World ID as world. The caller still fences the read and must enforce
access. This function has no database or model calls.

A participant needs an admitted summary, occurrence name and directed edge
with the same scope, evidence, mode and basis. The original argument surface
and role index must agree. Group only visible reviewed role IDs. Never send
the journal's internal anchor or a suppressed role ID. A shared passage
remains a separate pair of role IDs. Keep predicate, standing, modality and
uncertainty with each claim, including historical links. An event target can
be an argument of a longer phrase. Rendering the entire predicate matters.
A reference category describes a statement and cannot type all its subjects.

The owner-only POST /api/live/native-graph-explorer/paths reads these paths
at the current revision. Supply managed_world_id, native_world_id,
binding_version and revision_id from the displayed graph. A stale binding
or revision requires refresh. The reply is private, cannot be cached and
contains no journal labels. This first API reads reviewed roles only. Empty
results mean no matching supported roles at the supplied scope. Keep the
raw graph available on empty and error responses. The graph display cache
and conversation retrieval have no dependency on this endpoint.

### Direct session reads

POST /api/live/native-graph-explorer/sessions accepts only managed_world_id for a GM owner.
The server resolves the active binding and current record revision. Missing support,
changed authority or an ambiguous visible label prevents a successful read.
The dmb_native_sessions_v1 response includes a world scope pin and labels for the
returned claim IDs and their role occurrences. Labels use the admitted statement
and occurrence wording. The response is read-only and incomplete as a world graph.
Check the returned pin again before showing evidence. The existing /paths contract
continues to require a browser graph pin. Neither route changes stored relationships.
