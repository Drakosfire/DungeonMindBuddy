# Source ingestion and evidence: contributor map

Buddy turns source material into reviewable work for a World. The exact entry
point and available actions depend on the source and surface; this map is not
an assertion that every path is complete or deployed. Start with the
[source-to-World interaction contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md)
for the accepted ownership and confirmation boundary, then inspect the owning
route and tests for the path being changed.

## Follow the boundary

1. **Select and preserve source.** Buddy manages source interaction and
   producer inputs. Its [source artifact service](../../apps/live_control_server/services/source_artifact_registry.py)
   uses the [application-state source service](../../src/application_state/source/service.py)
   to persist immutable Markdown revisions with content digests. A stored
   producer input is not DungeonMind source admission or a published World fact.
2. **Extract and review.** Source-specific workflows create material for
   review. For example, [recap routes](../../apps/live_control_server/routes/recap_ingest.py)
   and [Worldbuilding execution](../../apps/live_control_server/services/worldbuilding_ge_execution.py)
   are different implementation entry points. Read the relevant current code
   rather than assuming a historical diagram describes both paths. Extraction
   output and evidence need review; an extracted candidate is not automatically
   durable World truth.
3. **Admit and publish through the owning boundary.** DungeonMind owns source
   identity and provenance admission, World revisions and governed publication.
   Buddy provides the product interaction; WorldKeeper coordinates supported
   semantic changes. See the interaction contract for the specific boundary and
   its implementation limits. Source grounding alone does not establish an
   explicit source-occurrence or mention link.
4. **Inspect what actually happened.** Publication and coverage are distinct
   from extraction. The [publication coverage service](../../apps/live_control_server/services/worldbuilding_publication_coverage.py)
   and its [tests](../../tests/test_worldbuilding_publication_coverage.py) are
   starting points for that path, not proof of an end-to-end deployment.

For storage and recovery across application state, DungeonMind and file-backed
artifacts, use the [local World storage guide](GUIDE-local-world-storage.md)
and its linked recovery runbooks. Do not replace missing source artifacts or
reingest as a substitute for a verified restore.

## Build recap settings

The [Build campaign endpoint](../../apps/live_control_server/routes/workspace_documents.py)
lists campaigns for the authorized active page’s World. Core stores a canonical ID,
World and timestamp. Build spaces out separators for display and includes the
exact ID when labels collide. A saved reference such as `2` requires an exact
match or an explicit replacement. A failed listing cannot enable creation.

Applying details writes the existing campaign and positive session pair with
the expected page revision and a binding fingerprint. The server checks World
ownership in hosted mode, verifies membership or explicit registration, and
checks the binding under the page update lock. The automatic reader verifies
membership again. Legacy pages may schedule processing on metadata changes.
A listing or a selected option alone never authorizes extraction.

**Use an external group** retains the manual extraction path for outside
recaps, including supplemental session evidence and recovery by request ID.
It groups material for review without registering a campaign or updating
the page’s classification. See [the R0 comparison](../Reports/REPORT-build-ingestion-r0.md)
and the [toolbar tests](../../apps/live-control-ui/src/buildSurface/BuildIngestToolbar.test.tsx).

## Where to verify a change

Choose tests for the actual boundary and source path; examples include
[source-body durability](../../tests/test_worldbuilding_source_body_durability.py),
[source catalog admission](../../tests/test_worldbuilding_source_catalog_admission.py),
[source section handling](../../tests/test_worldbuilding_source_sections.py),
and the publication coverage tests above. These are navigation leads, not an
exhaustive suite or a substitute for the exact-source verification required by
[AGENTS.md](../../AGENTS.md#review-and-verification). Follow database isolation
and provider-use constraints in the assignment and repository policy.

## Evidence and history

The [accepted ingestion working baseline and retrieval history](../Reports/REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md)
records the owner's C1 sessions 1–10 decision, known defects, sanitized receipt,
and limits on reproducibility. It also links the retained retrieval experiments
and explains why routing, answer quality, and publication are different claims.
That dated baseline is evidence for its stated scope, not a current release or
universal model-quality guarantee. The [lab guide](../../evals/README.md)
routes to further experiments and their inputs.

Earlier ingestion designs are useful context, but check their status and date
before relying on a statement about “today.” Current code, the applicable
contract and fresh evidence govern the particular path being changed.

## Resolving descriptors on an existing revision

After authorizing the World and revision, use the [native descriptor helper](../../apps/live_control_server/integrations/dungeonmind/native_registry_source.py)
to resolve the domain and semantic profile by their stored digests.
For record-backed Worlds the helper reads only publication metadata.
A later edit leaves an older retained pin usable. A retired or missing
revision fails closed. Fact admission and write authorization still run
separately. A source context that requests the full graph can still
require an export.

## Checking a new Graph Add

For a World already known to use records, first check the scoped App
journal for the operation ID. An earlier attempt may have moved the head.
For a new standalone person or location, [inspect the record head](../../apps/live_control_server/services/native_graph_record_admission.py)
at the requested revision. Buddy checks GM access and World binding before,
during and after the metadata read, resolves the exact descriptor digests,
and checks the selected object kind. This step reads no graph projection.

The result is a precondition for reservation. It grants no authority to
publish or to display facts. Repeat authorization at each subsequent
transaction.

### Checking a resolved name

After checking for a previous operation, the conversation service can
check a standalone Add with a resolved name and object kind. Core identifies
the current storage format on a read-only connection. For a record-backed
World, Buddy requests only an admitted match for the name at that revision.
The revision, source epoch and descriptors must agree across both reads.
A visible match stops the Add. Otherwise Buddy offers the requested kind
if the World supports it. This decision does not reserve or save anything.

For a free-text Connect or a request that needs family-name clues, Buddy
asks Core for every admitted alias sharing a word or punctuation mark
with the message. A ranked subset could hide a second match. In a record
World, Core reads the names, their subjects’ classifications and summaries
for namesakes in one database snapshot. Buddy checks the head and source
epoch again before returning results and checks access and binding on exit.
A repeated hint still requires a visible fixed endpoint because withdrawal
can change visibility at the same revision. A failed read stops the request.
Snapshot Worlds keep their existing predicate lookup.

### Checking a dependent link

For a new standalone link, `inspect_record_link` asks Core for the
requested endpoints and the admitted links between them. Both reads
must agree on the World, revision, descriptors, schema and source epoch.
A hidden endpoint has the same outcome as an unknown one. Compare the
displayed predicate in the requested direction, using the same label as
the full Graph catalogue. The result reports whether that link already
exists. It cannot confirm a pending save or authorize a new one.

## Preparing an Add or Connect on records

The internal [preparation service](../../apps/live_control_server/services/native_graph_record_prepare.py)
runs inside the actor and World's locked App journal transaction. Call it
only on a registered record World for a standalone creation, a directed
link, a single creation with a relationship or an exact retry before review. Route existing reviews and terminal
rows to operation lookup. After checking the operation ID, Buddy chooses
the writer for the authorized World. A selection failure stops the request.
Existing snapshot reviews keep their original codec.

For a new request, Buddy checks the expected revision and object kind
or both visible endpoints before reserving anything. A duplicate link
returns `already_exists` without a reservation. If the link appears
during an interrupted preparation, the original operation is stale.
Recheck both endpoints on recovery, even when the original source
advanced the head. After WorldKeeper prepares the change, recheck
visibility and duplicates at the exact source revision before saving
the review. An endpoint can lose its last visible source without a
revision change. Recheck visibility before showing the endpoint IDs
again on a saved review. The managed service uses this path for standalone
Add and Connect.

For a single combined creation, the internal service validates the new
object kind and checks the existing endpoint before reservation and again
at the source revision. Only that endpoint and the new evidence may be
requested by WorldKeeper. The direction is part of the saved request.
When conversation binds a second relationship, Buddy checks both
existing targets before reservation and at the source revision. The
first WorldKeeper review still requests only the first target.

Buddy saves the request and any worker recovery pointer together, then
checkpoints the uncertain outcome before source dispatch. On retry,
Buddy looks up the original source before dispatch. If it is absent,
only the original parent permits dispatch of that exact command.

WorldKeeper may request only the evidence bound to that source and,
for a link, the two selected endpoint IDs. The review must name the
verified source revision as parent and match the submitted operations.
Buddy checks the journal readback before returning a review. Preparation
only publishes evidence. Confirmation and verified readback are separate.

### Binding a second instruction during source recovery

The internal record source builder can reconstruct a chained request.
It validates the deterministic follow-up operation ID, target and label.
The first source includes an opaque reference to the exact canonical
journal request. This binds the second instruction without representing
the second relationship as a saved fact. The source admission ID stays
stable across retries. A different target or predicate changes the source
command and cannot reuse the original admission. Single requests retain
their original source format.

The second instruction starts only after Buddy reopens the original
source and verifies both saved IDs and their current visibility. The
verified child revision is the expected parent of the separate Connect.
An intervening edit can leave just the first pair saved. Keep that
receipt and report the remaining connection separately. A retry checks
the original operation IDs without resolving names again. Access denial
or a changed binding after dispatch can leave a committed second link.
Keep the outcome uncertain until the same operation can be verified.

## Confirming a record-backed Add or Connect

The [confirmation service](../../apps/live_control_server/services/native_graph_record_commit.py)
reopens the source and exact reviewed change and checks the compiled
contribution inside Core transactions. A read can reconcile a lost reply.
Only confirmation can dispatch. A stale parent rejects the change. If
verification is unavailable, retain the same operation ID.

The App journal checkpoints the verified commit before constructing the
canvas. Failure to render does not erase the save. The existing managed
Graph endpoints return the current canvas. Buddy includes the created ID
only if Core admits the exact saved object both at its child and at the
canvas revision and the ID occurs on the canvas. A committed response can
therefore omit the ID. The public record writer also accepts links between
existing objects. Database activation constraints remain in place.

### Confirming a creation with one relationship

WorldKeeper submits the exact prepared intent. Under the publication
locks Core checks the existing endpoint again, verifies the new object
and its direct facts, and checks the relationship direction and predicate.
A refusal leaves the already admitted evidence in history. The creation
and relationship publish in one subsequent revision or neither publishes.

Confirmation and operation lookup verify the original child and current
visibility together. Buddy returns both result IDs only when the directed
edge and endpoints appear on both canvases and the original canvas is
complete. If the result cannot be identified, the verified commit stands.
A retry uses the original operation ID. Conversation can use the smaller
receipt described below.

### Internal connection confirmation

For an already prepared Connect, call `resolve_link` with the scoped
operation inside the journal lock. A lookup can reconcile a lost reply.
Only an explicit confirmation can send the reviewed link. The journal
checkpoints uncertainty first. Core checks both endpoints and the exact
direction and displayed predicate of existing links under the publication
locks. A refusal at that point returns `connection_changed`. Access or
verification failures alone cannot establish a rejection.

Buddy verifies the exact committed assertion against the reviewed source,
target and native predicate. It returns an assertion ID only when Core
admits that edge at the original child and current head. The conversation
receipt below adds the names admitted at the original child.

For public Connect, use the managed service.
A duplicate response includes the current canvas only after checking the
edge and requested revision again. On confirmation and replay, return the
assertion ID and original labels only when the edge is admitted at both
revisions and present in both canvases. A later rename changes the current
canvas while the receipt retains the wording at the verified child. A
hidden or withdrawn link has no label or assertion ID in the receipt.

### Undo of a record connection

Under the operation lock, match the requested source object, committed
operation and assertion ID. The service checks the original change and
current binding before requesting withdrawal. Core verifies an unchanged
edge, a dedicated single-span source and exclusive support at the current
head and source epoch. A changed link or shared source prevents withdrawal.
A final authorization failure inside the transaction rolls back the change.

Buddy accepts the result only after independent historical verification
returns the same commit and withdrawal epoch. If the reply is lost, retry
Undo with the original identifiers. A verified prior withdrawal returns
its original epoch without another write. A missing source alone cannot
confirm Undo. The operation journal keeps the original committed change.

### Conversation receipts

For a standalone Add, conversation requests a receipt during confirmation,
replay and recovery. Core verifies the exact saved child and the currently
visible object in one read transaction. Buddy takes the name only from
the admitted assertion identified by the committed name binding. It must
match the reviewed name and belong to the created object. If the object
is hidden the reply withholds its name and ID.

For Connect, use the same operation ID to confirm or reopen the saved
relationship. Core checks the directed edge at the original child and
current head and selects the two endpoint names at the child under
current source access. Missing or conflicting names use the same labels
as the graph. The receipt retains the source object and assertion ID for
Undo. A hidden or withdrawn edge returns no names or IDs. A duplicate
found during preparation requires no journal entry or canvas.

For a single creation with a relationship, Core admits both parts and
the current names of the two endpoints in one read snapshot. Buddy
displays the names in the verified direction. Missing and competing
names use the same placeholders as the current canvas. The saved node ID
always identifies the new object, including when it is the target. If the
creation or edge is hidden, the conversation shows neither result ID.
Preparation, confirmation and recovery reuse the same operation ID.
Each step of a chained creation uses its own verified receipt.

The internal receipt carries no canvas. The managed HTTP endpoints keep
their usual graph responses. Clients cannot select this internal response
by adding a field to the HTTP request.

### Recovery after source withdrawal

An empty active source read cannot establish a save or a withdrawal.
Buddy compares the journal receipt, requested operation and sealed review,
then asks WorldKeeper to verify the historical change through Core. This
read cannot dispatch. A verified commit can repair an interrupted journal.
The reply withholds the original object name and ID. The public Graph
response still carries its current authorized canvas.

An operation interrupted during confirmation stays unresolved if the
historical proof is absent. A withdrawal verified before confirmation
prevents dispatch. A missing source, corrupt proof or conflict with a
saved receipt fails verification. Ordinary reads and new writes still
require active evidence.

## Reopening Graph reviews

The [record review codec](../../apps/live_control_server/integrations/worldkeeper/record_graph_review.py)
handles Graph operations prepared directly on their single authored source.
The host must recheck the actor and World binding, derive the publication
ID from that scope, reconcile the original source with Core, and rebuild
the intent from the journal request and pinned descriptors. Supply those
independent values to the decoder. It checks the full source and parent
proofs, evidence binding and requested operations, then returns a prepared
WorldKeeper change. Only verified commit readback establishes a save.

Signed snapshot packets keep their original format. A missing record dependency or a damaged
review cannot trigger a new publication. Keep the operation ID for recovery.
The [codec tests](../../tests/test_native_graph_record_review.py) exercise
the record path when the installed WorldKeeper exposes record proofs.

### Recovering the original source request

[Graph record recovery](../../apps/live_control_server/services/native_graph_record_recovery.py)
uses the reservation's creation time in UTC for the first source command
and every retry, even when the database session changes time zones.
Updating the journal or restarting the worker must reproduce the same
command. An operation ID alone cannot establish that the bytes match.

Use this adapter only for a World known to use record storage. Load the
original actor's row with the App store, resolve the pinned descriptors
and schema, and supply the transaction authorization check. Reopening a
review verifies the binding before and after Core readback. A missing
receipt cannot authorize a replacement. Reconcile the original operation
with WorldKeeper before reporting a save.

After a dispatch interruption, pass the original `unknown` row to
`reconcile_record_commit` with separate source and change authorization
checks. This reads the reviewed publication without dispatching it or
updating the journal. A missing result may race a save in progress. Keep
the operation unresolved and retain its ID. For a `committed` row the
verified result must match the canonical journal entry exactly. Recheck
current visibility separately before displaying any recovered facts.

The adapter accepts ordinary create, connect and create-and-connect
requests. Internally chained requests and the shipping snapshot route
retain their existing recovery path.

### Verifying a reviewed statement with older evidence

A statement can cite one span of an earlier admission. The
[statement review verifier](../../apps/live_control_server/integrations/worldkeeper/record_statement_review.py)
checks the separately pinned parent, the exact source publication, the
selected evidence and the operations derived from the validated statement.
The ordinary Graph verifier still requires a single binding on the source
child itself.

The caller must first authenticate the review, validate the statement
payload and admit its passage at the reviewed parent. Restoring a packet
does not grant access or prove a save. Only WorldKeeper and Core can
authorize the publication and verify its committed result.

## Reopening a statement after record edits

The [statement answer reader](../../apps/live_control_server/services/native_statement_answer_context.py)
uses the admitted subject at the selected revision and verifies the statement
again at its original publication. For a converted publication it checks the
original receipt and result bindings using the conversion proof. Current
source access still controls whether the supporting text can be opened.

Ancestry runs from the selected revision back to the publication. Snapshot
links keep their original `graph_sha256`. A record link has
`record_header_sha256` instead. The original v1 receipt still requires
the original graph digest and parent. Reading intervening links does not
require reconstructing their graphs.

For a statement created on record storage, the reader checks the v2
receipt against the original child header, parent and ordered results.
It checks the statement entity against the exact creation operation.
It admits the evidence at the selected revision and again at publication,
checks the source identity, span and quoted bytes, and rechecks the source
epoch before returning support. Another span from the same source cannot
substitute for the reviewed passage. An unavailable or withdrawn source
cannot supply a quote, even when the statement itself is historical.

## Reviewing a saved proposal after another edit

The [proposal service](../../apps/live_control_server/services/source_statement_proposals.py)
reopens the extraction revision under the current reader's authority. It
reconstructs the original domain and profile references, including their
schema versions, from that admitted revision. The proposal still needs the
authorized name catalog. Reopening it does not require a second snapshot
for those references.

A review uses the same verified extraction and checks the path back from
the proposed parent using publication headers on record storage. A valid
path proves descent only. Statement preparation still checks the current
parent, the selected evidence and the exact change. Buddy checks access
and the World binding again before saving a new decision. Replaying the
same decision reopens the original evidence and returns the stored packet
without a new generation or publication. A changed intent or unavailable
source prevents replay.

These read checks do not enable preparation or publication of new
record-backed statements.

### Sources admitted after conversion

Start with the selected evidence at the requested World revision. Buddy
uses that admitted text to check the exact source receipt at the current
source epoch. The same text under a different admission is insufficient.
A record receipt remains in its native format. An original snapshot
admission still goes through its own publication verifier.

The proposal reader opens the other spans in one batch and checks each
against the ordered receipt bindings. A hidden or mismatched span blocks
the proposal before generation. Withdrawal also blocks later retrieval
and replay. These checks establish source correspondence only and do
not grant permission to publish a statement.

## Inspect saved document coverage

Use the read-only source inspection operation `POST /api/live/native-source-inspection/coverage`
with the same World scope as the source catalog. Hosted World owners and local
GM operators can inspect the result. Keep it private. The response contains
identifiers and digests, excluding source prose. It does not start processing.

`dmb_document_coverage_v1` compares active authored Pages from one App snapshot
with a pinned Core catalog. Each document lists zero-based indices into
`catalog.sources` for current and historical origins. For a published recap
the immutable Build source binding connects the Page revision to the source artifact
and exact source revision through its digest, campaign, session and World
binding. An unlinked source may be independent of the Page library. A missing
verified link alone cannot establish that the source does not exist.
Concurrent saves or publication can move the two snapshots apart.

Passage counts describe proper ranges within the Core byte bound. Covered
bytes count overlapping windows once. Uncovered bytes exclude an explicitly
declared substantive prefix and may include whitespace. Publisher declarations,
catalog completeness, and observed query results are separate measurements.
Always verify query selection, authorization and citation reopening separately.

### Reviewing evidence after an earlier page changes

The internal `ingest.role_publication.evidence_gaps` read reports affected
durable claim IDs and unsupported page IDs on current completed corpus
receipts. Use it only inside an authorized whole-World operation at the
verified native binding. A missing pin can mean a permission change.
Never expose the report to clients or use it to authorize a read or rerun.
The same check filters role endpoints. Multiple roles on a claim produce
one gap. Pages without current receipts require separate lifecycle checks.
This read does not schedule extraction or alter publication history.

### Reviewing recurring recap roles

The internal whole-World role projection exposes `review_candidates` by
role object ID. A suggestion requires the same whole label in two distinct
earlier reviewed sessions of that campaign, one agreed anchor and at least
one prior role whose entire evidence set is a strict subset of the new
role's evidence. The label filter currently covers capitalized ASCII words
with a first word of at least three characters. This deliberately misses
other scripts, short names and descriptive phrases. It never drops roles.
A shared citation can contain several people. Neither a citation nor a
label establishes that two people are the same.

Look up the supporting and cited role IDs in the same snapshot. Conflicts,
withdrawals and competing anchors suppress suggestions from that session
onward. An earlier suggestion never supports another. The index is rebuilt
from current evidence and reviews, without writing decisions. It cannot
change related roles, establish World references or grant access. Use the
existing reviewed decision path for confirmation. Never send these internal
indexes directly to clients. For offline projection pass the same document
to (campaign, session) mapping via `recaps`. Omission yields no suggestions.

## Narrative reading groups

[The recap constructor](../../src/graph_memory/extraction/corpus_reader/narrative.py)
organizes an already authorized single-document collection of event records.
The caller supplies stable claim IDs and numeric extraction positions. Reference
statements and historical links retain their own evidence outside the action
sequence. Recompute on every change to admitted membership. A group key covers
its ordered claim IDs. Scope any persisted customization to its owner, world
and source, and revalidate the underlying evidence separately.

These are provisional reading aids. Activity tags, action cues and highlights
are lexical approximations. Always show original statements, qualifications and
evidence. Neither a shared scene nor an attack cue establishes identity,
allegiance, injury, custody or a change to World state. Preserve the distinction
between source passage order and the extracted sequence.

The owner-only paths response adds a narrative projection from the same admitted
index before the final epoch and authorization checks. Historical links point
to events citing the same proof in this document or an earlier session of the
same campaign. They identify passages to inspect, without assigning identities
or inferring causality. Missing pins and duplicate positions leave records in
the original claim list and increment the unplaced count. Source lines and
extraction indices are independent. The response never includes passage bodies.

On a managed World with an owner paths reader, Sessions and Chronology open
the same companion view. Browse one session at a time. Use Source to compare
the order of opening passages with extracted sequence. Name search matches
text as well as roles. Following a role uses only the reviewed group or that
one local occurrence. Earlier evidence opens a passage witness. Inspect claim
returns to the existing World selection and evidence controls. The graph
itself remains available behind the dialog.

Scene corrections follow the managed graph layout scope in this browser.
After the owner read succeeds, apply the account, World, campaign, session
and source-specific history to exact group keys. Edit scene supports rename,
activity correction and split. Merge is available in unfiltered extracted
order only. Undo removes the last operation. A stale group or changed
adjacency holds an edit instead of applying it to different records. Clearing
browser storage clears these view preferences. They are not synced to other
devices or used in retrieval. Only enter labels suitable for this browser.
