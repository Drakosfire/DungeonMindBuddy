# Shared hybrid seed integration

ACTIVE under the shared hybrid retrieval goal. Serial serving slice from
`ebf542fa23a71a537d7c3b8b45fba56302669722` on
`codex/conversation-image-8ab-base`. The isolated branch is
`codex/serving-shared-hybrid-seeds`. Reuse the ranking component at
`99784822ee9a`. #5241 stays parked. #5247 is separate retained evidence.

The first commit owns the portable ranking modules, the serving seed index,
its focused source-owner test, and this handoff. It produces exact source
windows and section identities from a verified Core capture, with one
highest-ranked window per selected section. It does not authorize source
reads. The next commits must wire Build, Plan, and Play into the same
post-intent seed preparation boundary, preserving exact App and provider
bindings and preventing Graph reads before the seed-aware decision. Narrow
the affected files in this handoff before editing each runtime owner.
Coordinate with the active Build recovery lanes before changing their files.
Keep the draft unqualified until actual route evidence exists on all three
surfaces. No production activation follows from this first commit.

The next serial step owns `native_hybrid_seeds.py`, `native_corpus.py`,
`native_plan_graph_need.py`, and their two
focused wire and seed tests. The retained request can express exact ranked
passages, with source addresses kept on the host and local aliases sent to
Jev. The producer rejects this shape until a settled pre-Graph source grant
can bind it. Qualify the SDK wire, historical bytes, and refusal at the
producer before wiring source authority in this same PR. The reviewed files
in #5243, #5245, #5247, and #5249 do not overlap this step.

The next serial change adds pre-Graph source authorization and settlement to
the existing Plan claim owner. It owns `native_corpus.py`,
`native_plan_graph_need.py`, `native_plan_graph_producer.py`,
`native_execution.py`, the Plan transition in `service.py`, `plan_graph_need_dispatch.py`, the Plan
source preparation closure in `agent_turn_service.py`, and focused tests. #5241 touches shared files but is parked. #5008 is the older reader
draft on a different serving parent. Its Plan intent lane already reached
this parent through #5232 and #5238. The active recovery drafts do not own
these transitions.

The next serial change connects ordinary Plan to the shared runtime via
`plan_jev_harness.py`, `plan_graph_need_dispatch.py`,
`native_hybrid_seeds.py`, `agent_turn_trace.py`, the portable ranker timing, and focused tests.
The two pinned local model paths opt the isolated candidate into hybrid mode.
Source captures are refreshed under the claim for every new ranking. Keep
one warm index per worker, keyed by the exact authority and source members.
The first route proof stops at Jev dispatch and measures capture and index
startup separately from ranking. Build, Play, and downstream evidence
admission remain independent steps in this same draft.

The next serial change retains selected source membership with the ranked
windows and reopens those windows through the existing Core member reader.
It owns the ranked passage verification in `native_corpus.py`, the Plan
source settlement codec and producer, `native_corpus_source.py`, and
focused tests. This keeps the ranking window exact at the source boundary
without changing the overlapping #5247 source offer implementation.

The next serial change binds Jev's evidence choices to the already ranked
windows in its existing Graph decision. It owns the Plan decision codec,
producer, and focused tests. Unseeded requests retain their exact wire. This
step preserves #5247's separate navigator changes. Selection projection into
writer evidence and exact delivered citation acceptance follow.

The next serial slice projects kept ranked windows into the existing Plan
prose writer and native body citation path. It owns the bounded evidence
projection in `native_corpus.py` and `native_writer.py`, the Plan seed checkpoint
and producer, the generic append guard in `service.py`, and focused tests. It depends on the retained seed membership and SDK
choice commits in this draft. The existing writer, citation schema, and
Core source reader keep their authority. Whole documents stay out of the
writer and skipped windows cannot acquire citations.

The Play slice first owns `native_context.py`, `native_play_pending.py`,
the Play query join in `native_execution.py`, its generic-append guard in
`service.py`, and focused execution tests. Play currently acquires its
catalog before intent. Preserve the existing opening action menu and add
an exact pending query so post-intent ranking can precede Graph acquisition.
The reader must reject early or substituted settlements and retain source-free
Play completion. The legacy Play path remains readable. This depends on the
shared source integration above and does not activate a producer by itself.

The following step shares the pre-Graph source transition and runtime
capture across Plan and Play. It owns `native_play_pending.py`, the seed
transition and validation in `native_plan_graph_need.py` and
`native_plan_graph_producer.py`, the capture helper in
`plan_graph_need_dispatch.py`, and focused tests. Play's existing opening
must explicitly seek a source. Ranking settlement remains bound to the
exact source revision; an unsettled grant blocks further acquisition.
A seeded turn refuses Graph acquisition until the seed-aware decision is
wired. The ordinary dispatch step must preserve the distinct Rules and
particular-source paths within Play's existing source-seeking intent.

The next serial slice reuses Plan's Graph decision SDK request, receipt,
and query transition in Play. It owns the Play and Plan pending readers,
the shared execution and retrieval joins, the existing Graph-need producer
and dispatch, the generic append guard, and focused tests. Retire the
draft-only Play Graph start and settlement codecs. Require a settled
ranked receipt and real Jev decision before a Play Graph grant. The
ordinary Play startup and the Rules or exact-source controls are the
next dependency in this same draft.

The next serial slice connects ordinary Play to the shared checkpoint and
Jev decision. It owns the Play startup and driver, actual Play opening and
retrieval request codecs, and their retained validation. A versioned
opening separates corpus evidence from Rules-only work. Existing explicit
source targets keep their direct route. Verify with controlled opening and
Graph decisions before running a real-model route or the cohort.

The next Build slice adds the shared ranked source checkpoint after
acknowledged source-seeking work and saved-page coverage. It owns
`build_pending_ranked_sources.py`, the Build pending reader join and
event union, the pending App access and append owner and its closed
producer allowlist, the shared settlement and capture, and focused Build
checks. #5241 overlaps these files
and stays parked. #5243, #5245, #5247, and #5249 have no paths in this
slice. Native capture and ranking will run outside the App lock.
An admitted ranked checkpoint cannot fall through to eager Graph discovery.

The next Build slice admits the shared seeded Jev wire and lifecycle under
the existing pending claim. It owns `build_pending_ranked_sources.py`, the
Build pending event union and provider validation, the existing pending
append and closed producer list, and the shared decision dispatcher.
Build keeps its role and request accounting. Verify dispatch and exact
SDK result readback before connecting the post-decision Graph handoff.
The scope includes the shared Graph-need authorization type and Build's
existing capacity validation. Plan and Play retain their existing accounting.
The parked #5241 and the active Build recovery drafts remain separate.

The next serial Build change admits a source settlement without a Graph
query only after the shared Jev decision has selected no Graph. Its
scope is the Build ranked producer and settlement, the writer-terminal
predicate and the existing pending Build replay. Verify the selected
passage reaches the writer projection and stale or denied claims cannot
close the decision. The Graph-required handoff is a separate checkpoint
in this PR.

The next serial checkpoint reuses the shared Graph authorization, start
and uncertain-failure records for Build. It owns the ranked Build prefix,
its event union, and the focused claim replay. Use the existing Build
source settlement for the exact pin and query. Verify that a duplicate or
failed start cannot reopen discovery. The ordinary dispatch consumes these
records in the following checkpoint on the same branch.

The ordinary Build checkpoint connects the existing pending source
preparation owner to ranking, the shared Jev dispatch, and the durable
Graph transitions. It edits only `build_pending_source.py` and its
focused replay in addition to this handoff, leaving the Build harness
and recovery PRs alone. Verify real entry-point sequencing, exact
source and citation projection, and that uncertain acquisition stops.

For route qualification, use the shared request capture with the exact
serving source pin and extend its writer-off boundary to saved Build and
Play requests. The slice owns `evals/buddy_benchmark/workflow.py`,
`evals/buddy_benchmark/context_capture.py`, the lab guide and the focused
workflow cases. Keep the shared local transport sink, preserve saved
surface identity, and reject a foreign World or mismatched writer surface.

Verify exact UTF-8 windows, tampered source rejection, stage order, durable
citation authority, and a productive Graph hop. Use Q08 and Q13 to check
seed availability before legacy narrowing. Record the cold index build
separately from warm ranking. Keep primary data untouched, Gold local, and
the writer off during the exact 15-question cohort.
