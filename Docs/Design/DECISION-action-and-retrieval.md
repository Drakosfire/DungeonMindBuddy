# One retrieval execution owner

**Shared owner for Build and Adventure.** One attempt owns one admitted Turn from claim through writer admission. Build and Adventure supply current work, permissions, destination capabilities and presentation to that attempt. The shared owner schedules the opening decisions, retrieval rounds and persistence sequence. The archived roadmap preserves the release regression gates. The production proof records the removed paths, exact evidence, capped passage reuse and timing limits from the deployed release. [Roadmap](../Roadmaps/archive/ROADMAP-shared-retrieval.md) · [Production proof](../Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof)

This decision supersedes earlier retrieval sequencing in handoffs and drafts. Keep the [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog), [context compilation policy](DECISION-agent-context-compilation.md), [regression audit](../Reports/REPORT-retrieval-rebuilds.md) and [prior implementation record](https://github.com/Drakosfire/DungeonMindBuddy/blob/020b72f1a00ad69a3981728db14cdf189e844bec/Docs/Design/DECISION-action-and-retrieval.md) for their respective contracts and evidence.

## World-first execution design

**Delivered after A8.** Keep the shared scheduler and make its decisions
independent of whether the editor has a saved object. The [delivery sequence
and measurements](../Roadmaps/archive/ROADMAP-shared-retrieval.md#world-first-retrieval-and-execution)
record the delivered change and measured results. The original release proved the saved routes.

```mermaid
flowchart TD
    A[Build or Adventure Send] --> B[Bind World, actor, conversation and applicable work]
    B --> C{What does this turn need?}
    C -->|Existing context suffices| G[Compose answer]
    C -->|Missing evidence| D[Prepare authorized scope once]
    D --> E[Acquire selected Graph and source reads in batches]
    E -->|Specific unresolved gap within budget| E
    E --> F[Select exact supporting passages and bind citations]
    F -->|Discussion| G
    C -->|Deliberate operation| H[Existing action owner checks target and authority]
    C -->|Blocking ambiguity| I[Clarify the missing decision]
    H -->|Evidence needed| D
    H -->|Ready and permitted| J[Apply once and return receipt]
    H -->|Unavailable| K[Explain the supported next step]
    F -->|Return support to requesting operation| H
```

### One attempt, separate capabilities

1. **Bind only relevant work.** Authorize the World and bind the conversation
   and request identity. Preserve origin for delivery and recovery. An ordinary
   World question carries no primary work. Do not serialize the editor, request
   its snapshot, create a document or prepare placement. Explicit draft text,
   a saved revision and a playable scene have different authority. Run keeps
   its edition, audience, scene and historical limits. Never create a fake
   saved object to enter an optimized path.
2. **Decide once.** Use the existing action owner and admitted dialogue.
   Known controls keep their direct routes. Decide whether new evidence is
   needed before preparing catalogs or expanding the Graph. A known source
   still needs fresh authorization. Do not add a classifier call to every
   message. Measure the existing decision before moving it earlier.
3. **Share the loop.** Extend [native retrieval runtime](../../apps/live_control_server/services/native_retrieval_runtime.py)
   where the paths diverge. Keep surface adapters responsible for capability
   and scope. The scheduler owns selection, ordered batches, acknowledgement,
   gaps and stop conditions. Deduplicate by authorized source, revision and
   range within an attempt. Retain distinct access decisions. Close a complete
   batch without another finish vote. A partial read can justify more work.
4. **Bind once at the writer boundary.** Trace [writer assembly](../../apps/live_control_server/services/plan_jev_writer.py),
   [evidence projection](../../src/application_state/agent_conversation/native_writer.py)
   and [passage selection](../../src/application_state/agent_conversation/native_corpus.py)
   together. Today Plan prose and eligible pending Build requests can narrow
   reads while World discussion can forward them intact. Replace those
   divergent decisions with one passage rule. Use the same selected support
   for rendering, admission, citation reopening and recovery. Keep host IDs
   outside model input. Preserve exact source identity, revision, digest,
   boundaries and provenance for later turns. Recheck editability at use.
5. **Keep action and evidence authority separate.** A source can support
   research without being an editable destination. Return support to the
   original request owner. A research result cannot initiate a mutation.
   Save, Graph writes and session transitions keep their own receipts.

### Catalog and evidence boundaries

Follow the [action naming contract](DESIGN-jev-first-pi.md#model-facing-action-names).
Use catalog search when titles and statblock names suffice. The Jev Action
labels are `find` and `list`. The typed resolver under evaluation is
`search_corpus_catalog`.
“How many document titles contain Thrinn?” is a catalog question. “What did
Thrinn do?” needs evidence. “Which enemies did I prepare for the Old Bath
House?” needs the saved encounter roster even when every enemy has a named
statblock. A catalog match establishes existence only. Treat empty and
unavailable catalogs separately.

### Passage precision

A broad read can locate a fact. For a specific claim forward the smallest
coherent supporting passage, including needed qualifiers. Preserve multiple
passages for claims spanning sources. A request about an entire document
may justify broader context. Record why and keep individual claims traceable.
If support is insufficient, report the gap. Do not silently substitute the
whole source. Apply existing recap limits to direct and Graph evidence together.

Count acquired reads, material sent to the writer and final cited spans
separately. Compare the exact selected bytes with the reopened revision.
For each arm report the fraction of reviewed options that support the question,
with numerator, denominator and unjudged count. Use the same adjudication
rule and sampling frame before and after. Review every whole-document case.
Report overlapping or duplicated bytes and unrelated context separately,
including related-page Markdown. A missing gold match alone cannot establish
irrelevance. Gold coverage measures required witnesses, not precision.

### Execution efficiency and durability

Trace Send through first decision, acquisition rounds, writer admission and
visible prose. Separate client work, provider time and host work. Count repeated
history reads, full Turn decodes, serialization bytes, authority lookups,
event appends and database commits. Correlate with event count and payload size.
Do not sum overlapping timers. Compare a direct answer, a targeted lookup and
a long multi-source turn before changing persistence.

Reuse the validated in-memory attempt only while actor, authority, source
pins, claim and checkpoint still match. Append new events without rebuilding
the old prefix where proven safe. Group writes only when no external effect
or recovery decision separates them. Preserve authorization before dispatch,
durable acknowledgement, effect identity and terminal receipts. On interruption
resume from the verified checkpoint. Reject stale work or revoked access.
Test disconnects on both sides of each changed boundary. A retry must neither
repeat a committed effect nor silently discard admitted evidence.

### Mirathorn action control

Start on an empty Build page. Research the founding airship, temple and crystal.
Distinguish recorded lore from the proposed connection. Direct Buddy to correct the
original founding account with the gnomish rebel crew revision. Require it
to locate the founding passage in *The City of Mirathorn* independently
of the empty editor. With authority and a unique target, check one save,
the verified difference and Undo through [ACT](../../evals/plan-authoring-benchmark.md#act-show-and-undo).
Without an authorized target, require an honest explanation and zero writes.
Repeat with an Adventure document open. Keep voluntary [offer acceptance](../../evals/plan-authoring-benchmark.md#do-it)
as a separate regression.

## Graph reader map

Trace from the person’s action to the authority that admits the read. **Fresh** means a new request against current access, which may explicitly pin a revision. **Historical** means a saved Turn, action, citation, or trace determines the selection. A historical pin still requires the access check for that reader.

| Action and lifetime | Entry → reader | Authority and scope | Owning evidence |
| --- | --- | --- | --- |
| World discussion from Build or the Adventure document, fresh | World question → World intent → shared retrieval driver → selected Graph or source reads. | Check actor and World, retain origin, and require no saved target. An explicitly supplied working excerpt does not authorize source edits. |
| Build with a page, fresh | Ordinary Send → Build Jev harness → PlanJevDriver → shared retrieval loop → selected page, Graph, or corpus reader. | App claims the exact Turn and page revision. Anchored work can finish before Graph preparation. Source-required work admits each selected batch before reading. | [Build Sends](../../tests/test_surface_native_build_ordinary.py), [anchored controls](../../tests/test_shared_anchored_turn.py) |
| Adventure with a document, fresh | Plan Jev harness → same driver. Subject search nominates nodes. A later selected object or passage read can admit evidence. | Bound Plan work, current decision and frozen World. Subject navigation drops attributes, relationships and source anchors. The decision or explicit finish closes the batch. | [Plan driver](../../tests/test_plan_jev_driver.py), [assertion reads](../../tests/test_native_plan_assertions.py) |
| Adventure during play, fresh | Play Jev harness → same driver → selected Graph or source reader. | Active scene and audience govern admissibility. Retained scene context can answer directly. New acquisition requires an admitted operation. | [Run acquisition](../../tests/test_native_play_source_acquisition.py), [anchored controls](../../tests/test_shared_anchored_turn.py) |
| Broker graph expansion, fresh | Parent broker resolves targets; subject-only search, shared search with source pins, or the direct Core retrieval adapter executes according to the admitted execution and configured World. Object, neighborhood, support and reviewed observation selection have separate dispatch entries. | Parent supplies World, campaign, revision and access. Search accepts eight distinct explicit seeds. Object and support require one target; neighborhood requires one to eight and depth one or two. The direct adapter translates response bounds into Core object, relationship, assertion and anchor limits. | [Broker dispatcher](../../apps/live_control_server/services/agent_turn_service.py), [Core adapter](../../apps/live_control_server/integrations/dungeonmind/world_graph_reads.py), [seed tests](../../tests/test_graph_search_seed_resolution.py) |
| Direct search, fresh | World retrieval POST search → shared_search → Core SearchReadService, then entity projection. | Local GM and pinned World binding. Search checks distinct seeds before Graph I/O, queries up to 20 Core hits, batches complete admission separately from subject-only projection, and returns up to maxNodes (default 8, maximum 12). Absent seeds are reported. | [HTTP contract and missing-seed case](../../tests/test_native_graph_inspection.py), [request bounds](../../src/graph_memory/retrieval/models.py) |
| Direct object, neighborhood, and evidence, fresh | POST object → shared_exact_object → complete entity and subject projection. POST neighborhood → bounded Core traversal. POST evidence → entity or assertion evidence according to target kind. | GM and pinned binding. Object reads one selected node. Neighborhood uses explicit seeds and depth. Response controls bound relationships, attributes and anchors; evidence has its own anchor limit. | [Direct routes](../../apps/live_control_server/routes/world_graph_retrieval.py), [selected reads and truncation](../../tests/test_native_graph_inspection.py), [neighborhood bounds](../../tests/test_vnext_neighborhood_bounds.py) |
| World viewer, Explorer and inspection, fresh or explicitly pinned | Managed graph UI → Explorer graph → Core entity listing → direct presentation projection of admitted records. Inspector catalog, chronology, entity, neighborhood, assertion, evidence and related-recap requests use the selected inspection reader. The complete-object viewer has both a native endpoint and a World retrieval entry. | Managed World access, role, binding version and revision. Catalog and chronology enumerate admitted records. Single-entity inspection admits a subject or incoming relationship endpoint with one exact complete lookup. Source opening selects a specific admitted support; it does not prefetch all bodies. | [Managed UI API](../../apps/live-control-ui/src/nativeGraphDemo/managedNativeGraphApi.ts), [Explorer tests](../../tests/test_native_graph_explorer.py), [inspection tests](../../tests/test_native_graph_inspection.py) |
| Authoring identity selectors and saved references, fresh | Authoring-identities inspection → list_entities_with_aliases → admitted subject assertions → selectable identities. Related-recap and statblock support reads select evidence for the referenced assertion or object. | Scoped World and revision. Identity listing requires complete admission. Unresolved identities are marked unselectable. PDF support is constrained to the selected regions and source epoch. | [Inspection reader](../../apps/live_control_server/services/native_graph_inspection.py), [scene reference action and checks](../../evals/plan-authoring-benchmark.md#action-catalog) |
| Reopen an object anchor or a chat citation, historical | Object viewer → source-anchor/read → open_neighborhood_anchor. Chat citation → exact Turn route for assertion source, source clause, body excerpt, saved section or related page. Body reopen resolves the completion’s citation index and pinned source extent. | Current World access plus stored binding and source identity; historical citations cannot substitute a new selection. Carried body citations resolve the original Turn through the authorized history. Retired public recap-context routes return 410. | [Citation routes](../../apps/live_control_server/routes/agent.py), [body reader](../../apps/live_control_server/services/agent_native_source_sections.py), [citation tests](../../tests/test_native_source_citation_open.py), [retired route tests](../../tests/test_world_graph_retrieval_contract.py) |
| Reopen a saved answer, inspect its trace, or recover an interrupted claim, historical | Saved action/Turn graph-evidence, historical source passage and replay-assertion routes read the retained execution or trace. App recovery reopens the committed checkpoint or fully decodes the durable Turn. | Exact World and Turn/action, trace and sequence where required. Pending claim guards check access, revision, pointer and expiry. A grant without a committed observation cannot serve as acquired evidence. | [Historical routes](../../apps/live_control_server/routes/agent.py), [App checkpoint owner](../../src/application_state/agent_conversation/service.py), [evidence bundle tests](../../tests/test_graph_evidence_bundle.py), [interruption receipt](../Reports/REPORT-retrieval-rebuilds.md#ordinary-production-sends) |

The Wave 3 roadmap records the production Explorer projection check, signed-in Sends in Build and in Adventure before and during play, and verification that both owned test conversations were erased. [Production Send and cleanup receipt](../Roadmaps/ROADMAP-graph-retrieval-cleanup.md#signed-in-send-and-cleanup-receipt)

The [integrated cohort receipt](../Roadmaps/ROADMAP-graph-retrieval-cleanup.md#integrated-qualification-result) records the qualification run after direct Explorer projection landed. The required evidence gate remains open.

The managed-projection endpoint checks Explorer access on entry and on the returned managed World. Its older projection and recap-projection endpoints return 410. Guest index Graph reads enter through a session-bound service with its own cookie-scoped World and 16 KiB request limit. They do not use the conversation scheduler. [Projection routes](../../apps/live_control_server/routes/world_graph_projection.py) · [Guest routes](../../apps/live_control_server/routes/index_graph.py) · [Hosted guest boundary checks](../../tests/test_hosted_index_graph_boundary.py)

Three former frontend entry points have no production callers in the Buddy UI at the search-contract merge. A symbol search found only declarations for getGraphPreviewLatest and getRecapGraphPresentation; getGraphIngestRuns also has test mocks, assertions and a wrapper contract test. [PR #2405](https://github.com/Drakosfire/DungeonMindBuddy/pull/2405) owns those wrapper and test deletions. Its diff does not remove server routes. Explorer, authoring identity reads, citation reopen and saved execution readers above have live or historical responsibilities.

## The ordinary path

| Boundary | Work that earns its place | Stop or skip |
| --- | --- | --- |
| Send and claim | Dispatch promptly. Bind actor, world, conversation, attempt, work revision and current claim. Reuse the admitted typed Turn. | Replay a completed receipt. Reject competing execution. Bound controls go directly to their action owner. |
| Intent | Resolve the request from admitted work, selection and relevant dialogue, including earlier references. Decide whether any evidence is missing before exposing acquisition. | Answer anchored questions directly. Clarify only a blocking ambiguity. An unavailable capability gets a supported handoff. |
| Destination | Resolve placement only for an intended edit. Validate the chosen target and revision before effect. | Discussion and research bypass authoring review and placement. Drafting grants no permission to apply or publish. |
| Evidence | For a concrete gap, prepare the narrowest authorized scope once. Directly read a known eligible target. Use Jev for choices that require judgment. | No speculative catalog, Graph or source work on an anchor. No obligatory second vote. Honor an explicit request for a different or current source. |
| Continue | Apply the selected batch, update the admitted evidence and evaluate sufficiency. | Continue only for a named gap with a new eligible move inside budget. Stop on sufficiency, no progress or exhaustion. Expose material gaps. |
| Fulfill | Compile once from verified observations. Bind the actual writer request, stream, settle and reopen the saved reply. | Never cite navigation hints or unobserved grants. Confirming a reviewed page requires zero Jev, writer and fresh acquisition calls. |

## Evidence selection, acquisition and recovery

Buddy owns the loop. MIND owns source authority and published Graph projections. Share preparation, ranking, navigation and budgets across surfaces. Keep public Rules and World permissions distinct. Reuse immutable projection data only under matching authority, audience, revision, digest and policy. Recheck access at use. Retained conversation evidence can answer discussion. Source claims require an admitted, reopenable reference.

### Saved document search through Core

Target architecture for [Agent Intelligence](../Roadmaps/ROADMAP-agent-intelligence.md#core-search-for-every-saved-document). This supersedes direct App page search for fresh factual answers. Migration remains open.

Buddy owns editing, commit identity, user intent, tool orchestration and presentation. Every committed revision must become searchable through Core without Graph extraction or approval. Bind World, stable document identity, exact revision, digest, access policy and typed metadata. A Graph processing receipt or a single whole-body reference does not prove passage readiness. Preserve recap campaign and session authority through domain annotations. Keep processing independent and avoid duplicate sources.

For saved knowledge, use Core for catalog searches, scope, discovery and authorized passage opening. Core ranks authorized passage matches across batches by distinct terms, breaking ties by source frequency. Buddy applies navigation scope and transfer constraints, and chooses the next operation. All adapters must supply the same evidence checks before any model sees prose, including follow-ups, review and writing. Keep provenance, qualifiers, byte ranges and cumulative coverage. Recheck access and revision on use. A missing, pending or stale index must remain visible as incomplete coverage. Never substitute old text, a local scan or the whole source. Distinguish this from a verified miss.

This does not move drafts, explicit selections, conversational history, document pickers or edit targeting into Core. Use direct product context only for the authorized operation. A factual question about a saved page still uses Core when that page is open. Reopening an earlier citation verifies its original source under current access and cannot authorize a fresh lookup.

### Retrieve passages, never whole recaps

Apply this rule equally to saved World pages and indexed sources. A verified
recap can establish participation and events explicitly recorded in a passage.
Its designation alone grants no additional text. A matching title or generic
word overlap is navigation evidence only. Preserve qualifications and corrections
with the selected passage. If the evidence is insufficient, state the gap.

For a direct recap lookup, use Core term search across all admitted passage
references before opening text. An older recap with only support references
needs a substantive extent for those reads. A miss on published passages
never authorizes a second search of older support text. A Core batch size
limits a single request, not the number of references searched.

Remember Action v2 supplies `overview_sessions` only on `read_source`. Use
an empty array for topical questions. For a general refresher, name only
explicitly requested session numbers. This field grants no source access.
The offered, selected recap and its verified campaign and session still
govern each read. Replay binds the field to the recorded schema.

After a complete zero-match search of that recap's published passages,
an overview can nominate one substantial passage from the same revision
outside planning sections. Prefer the longest eligible span, then the
earliest. Keep the original transfer budget, Core proof and citation path.
A partial scan, unknown scope, or exhausted budget cannot trigger expansion.
This sample cannot establish that the entire session was covered.

Deploy the reader before accepting v2 records. After new records exist,
retain the v2 reader during forward recovery.

Check the actual provider bodies for discovery, review, writing and any repeated
rounds. Splitting the entire source into individually numbered passages and
forwarding every passage still transfers the entire source. Include unrelated
recaps in the test World and verify their contents stay out of the request.
Measure bytes, tokens, latency and cost alongside answer quality.

A named recap establishes scope. Offer, open and forward exact passages only. For each artifact, revision and digest, charge the union of substantive byte intervals across all rounds, direct passages and Graph support against the smaller of 4,096 bytes and 80% of substantive content. Keep the independent physical transfer and packet limits. Overlap counts once for coverage. Adjacent ranges cannot evade the cap. Preserve section boundaries, played versus planned scope and exact byte reopens.

An admitted Graph assertion can reuse bytes wholly contained in one verified lexical passage already charged in the same attempt. Core still checks current access, the stored-body digest, the target slice proof and result limits. Count the reused span as evidence and charge only additional physical transfers. Historical reopening uses the durable citation and its own current proof.

Keep ordinary offers when an Event result truncates. Admit only individually verified rows. Omitted rows remain unexplored. Truncation alone earns no extra call. Invalid or unavailable reads supply no evidence.

<a id="bind-the-lexical-source-owner-once-per-app-transaction"></a>
<a id="reuse-the-locked-owner-for-selected-graph-observation"></a>
<a id="carry-the-committed-direct-source-grant-into-observation"></a>
<a id="index-acquired-extents-once-for-a-source-offer"></a>

### Locked selected-source batch closure

Group compatible reads from one decision under one locked admission. Commit grants before I/O. Release the lock, reuse the prepared catalog and bulk reads, then settle exact ordered outcomes together. Split only for authority, dependency, bounded work or recovery requirements. Preserve verified partial results and explicit failures. Derive display progress from these facts, including on reload.

<a id="carry-the-final-writer-selection-into-locked-app-admission"></a>

## Keep durable append work proportional to the new events

Carry the committed prefix in memory. Under lock verify current claim, expiry, revision, pointer and applicable permissions. Validate the delta, publish it to memory only after commit and discard stale state on conflict. Ordinary appends require no full Turn reload, deep copy, JSON round trip or rehash of the entire prefix. Trace snapshots consult execution only for references requiring proof.

Persist acceptance and ownership, provider authorization before dispatch, observed outcomes, evidence grants and results, and final reply or effect receipts at their recovery boundaries. Coalesce compatible facts. Renew a lease only as needed. After interruption reconstruct from committed facts, reconcile uncertain dispatch or mutation before repeating any effect, and resume only outstanding eligible work. Explicit question retry creates a new attempt. Preserve saved user data.

## Trace the whole turn from Send to visible reply

Keep correlated marks for browser Send, POST, acceptance, claim, each Jev wire and response, batch I/O and settlement, verified writer-ready, local transport, first visible fragment, save and reopen. Attribute waits and overlapping intervals once. Report missing spans and clock uncertainty. Instrumentation adds no provider calls, storage reads or durable writes. Keep Gold local.

### Ordinary Page passage publication

`saved_page_passages.publish_page_passages` reconciles one authorized, committed
ordinary Page. The initial whole-body receipt remains the immutable identity
used by existing editing and processing tools. Register proper UTF-8 ranges
on that admission through Core record extensions and verify each interval.
Reuse the existing paragraph geometry and support intervals. The saved revision
fence covers the extension writes, including rechecking source ownership on
a reserved World. No semantic extraction or Graph activation is required.
Recaps retain their dedicated publisher and campaign/session annotations.

Publication completeness describes byte coverage only. A scalar with no
proper text range remains incomplete. A complete set of intervals does
not imply that a term lookup examined them all or that a writer may read them
all. Check search completeness separately and retain cumulative transfer
limits. This entry point alone does not schedule work on save or migrate
old Worlds.

### Find and List saved Page titles

For a GM lookup, pin the existing Core revision. Join authorized Core source
metadata to current App titles by verified producer, revision, classification
and digest. Count each Page once even when it has multiple admissions. Matching
uses titles alone. The catalog query never reads passage text.

Report unavailable Page inventory when current membership is missing or Core data
is incomplete. An authorized empty World can report zero before its first source
admission. A statblock-only request skips Page work. A mixed request preserves
independently available statblock results.

Send uses the published index. The server starts the Page search worker when
both App and Core are configured. It sweeps committed work on startup and
between retries, independently of document processing and source withdrawal.
Each sweep stops at its starting generation. Concurrent saves remain eligible
for the next sweep. Shutdown signals the worker and waits for it to exit.
Check actual current Core passage coverage before admitting a World for rollout.
An empty work queue alone cannot prove coverage.

### Published passage citation compatibility

The reader accepts a proper Core span of a worldbuilding Page as
`dmb_native_published_page_catalog_v1` with
`native_published_page_passage_v1`. Retain the original artifact, revision,
content digest, span, byte offsets and slice digest through reopening.
A Page carries no recap session or planning claim. Published recaps keep
their original selector, authority and digest. Both use passage-relative
lines. Deploy compatible readers before producing these records.

### Recap authorship before Graph publication

Conversation uses the managed World source identity to list and verify existing
Core campaigns. Creation, editing and Undo recheck campaign membership and lock
the matching App World binding. A reserved source space requires the exact
provisioning ID. A display token alone never grants access. Graph operations
still require their own verified active binding. Saving a recap neither
initializes a Graph nor registers a new campaign.

### Graph support before passage discovery

A Graph statement or assertion can be the first read of a Worldbuilding
page. Count the full Core support span against the same per-revision
coverage allowance even when the displayed clause is shorter. Recaps
continue to use their declared substantive extent. Each later read needs
its own current authorization and proof. Core may reuse already charged
bytes from this attempt only after checking the new grant, source,
revision, digest and range. On reclaim, restore coverage from recorded
reads and Core proof metadata without carrying over cached prose.

### Direct source extent

A direct selection can bind a passage-only extent into the source handle.
The host derives the grant from the acknowledged selection. A marked grant
admits a verified published passage or an unavailable result. Reject a full
body even at an identical revision, including on replay. Unmarked historical
grants retain their original identity and replay rules. Deploy compatible
readers before offering marked handles and recover forward after new writes.

Fresh direct recap offers use the passage-only handle. Resolve an older handle
only for an already acknowledged selection against the original source identity.
Never offer both handles, or offer the same source again after a historical
grant. Both versions read through the same bounded Core recap path. After a
marked grant is saved, recovery requires the reader introduced in #9995.

### Direct registered Page selection

A fresh direct choice for an ordinary registered Build page authorizes only Core
passages. Check the current revision and digest at offer and again at acquisition.
An absent range, stale selection or missing attempt budget returns no passage.
Grouped World note reads cannot open registered pages. Preserve ordinary search
words such as “session” and “recap” on pages without a session number. Charge
selected bytes against the same attempt allowance as Graph support.
Recover an old handle only against the corresponding still-eligible passage offer. Never add the old handle to a fresh ballot.

Release together with Core terminal-range coverage and the separate keyword
search conversion. Direct selection alone does not cover broad discovery.

### Registered Page keyword search

Partition admitted identities before any ordinary body acquisition. Registered
Pages supply current complete Core spans to the same search and transfer
allowance as recaps. Stale and unavailable pages provide no text. Restrict
event ranking to eligible event sources. This change does not remove the
non-registry reader or trigger reconciliation at question time.

### First factual question after a save

For an authorized fresh World source request, reconcile pending document
search work for that World before taking the Core snapshot. Leave pinned
reads and retries on their requested revision. A denied request cannot
advance publication. A deferred save remains pending and cannot turn a
superseded Page into current evidence. Discussion without a source request
does not start this sweep.

### Fresh World discovery

New World source settlements leave the App page list empty. Page choices and
keyword results come from authorized Core passages. Session and statblock
catalogs retain their own scopes. The saved App citation reader can still open
an existing citation. Removing the fresh offer does not erase a saved record.

### Evidence review after a World document read

Derive review inputs from the same selected Core passage supports used by the
writer. Keep recap scope, session and campaign grouping. A page pointer, search
hit or historical App document body grants no new evidence to a review.
Saved citations remain available through their own readers.

Ordinary keyword search admits only authorized Core support ranges, including for sources outside the saved page registry. Missing coverage stays unavailable. A full document is never a substitute for a missing passage. Historical full-body fixtures are explicit and separate from fresh search.

Direct selection of an ordinary source authorizes a matching Core passage. Single and grouped reads share the attempt allowance and reuse already captured passages. No match supplies no evidence. Explicit user-selected document operations retain their own access contracts.

Drain outstanding direct selections before activation. A cold pending unmarked ordinary selection has no new grant. Saved citations remain readable. Graph passages reused by later direct selections must still pass current Core authorization and byte verification.

For fresh Adventure discussion and writing, authorize the World, reconcile outstanding saves before selecting the Core revision, then offer Core passages. The App catalog cannot supply page pointers. A connected-page review may identify an explicit edit origin. Retry and pinned reads retain their original boundary.

General Build questions must never enumerate App pages. An unavailable Core head leaves the page catalog empty. A deferred read must check World ownership again before publishing and before selecting the Core revision.

### Current-page Build questions

Resolve the saved document ID, registry revision, content hash and visibility
to one authorized Core producer. Restrict search and subsequent evidence to
its passages. If the producer is unavailable, keep the restriction. Never
broaden a current-page question to the World or fetch the App body as fallback.
Explicit draft and editing operations keep their own access paths.

### World conversation on a saved Build page

The existing saved-work choices bind to Core for new Build questions. Page-only
requests resolve the authorized current producer before keyword lookup. They
offer no Graph, rules, attached-document or other World sources. A comparison
can use other authorized sources. Only the exact saved producer receives the
current-page label in the choice list and in the writer's evidence. Validate
that label again against the retained execution when reopening a request.

Stored choices retain their original meaning. Deploy the matching reader and
writer together. After new writes, use forward recovery with a reader that
understands the focus and comparison fields.

## Graph discovery performance contract

Keep each ordered group of entity keys in one authorized Core claim read.
A later group can depend on results from an earlier one. Never perform
individual object display reads to assemble a group. Pass the same bounded
fact cache to record search and claim reads. Reuse a digest only for the
identical immutable assertion on the same revision. Verify endpoint and
evidence dependencies, audience, binding and release authority on every
request. A cache hit proves nothing about current access.

Reader, cache and storage changes must retain the ordinary query path and
pass [the populated Graph guard](../Reports/REPORT-record-graph-discovery.md#regression-guard)
before release. Equal answers alone cannot justify retiring the faster reader.
CI checks grouped work and reuse without a private fixture. Measure the
private corpus separately from model calls and end-to-end chat delivery.
