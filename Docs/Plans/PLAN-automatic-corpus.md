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
