# Shared retrieval execution roadmap

Use the deployed observability study to justify each removal. Close a measurement gap when it could change the decision for the current slice. The [shared retrieval decision](../Design/DECISION-action-and-retrieval.md) governs behavior. The [Buddy product roadmap](ROADMAP-demo.md) owns product sequencing. Use the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md) for historical evidence and qualified wins.

**Current priority.** Finish the [admitted Turn handoffs](#restore-the-admitted-turn-and-remove-redundant-app-work) and qualify the [prepared slices](#prepared-slices-and-release-order) on the final serving revision. Preserve the [shared acquisition and recap cap](#2-restore-passage-only-retrieval-and-proven-batching) and the [pinned 5.101 s Build cohort](#3-qualify-the-deployed-result). The [owner map](../Design/DECISION-action-and-retrieval.md#current-ownership-across-build-plan-and-play) shows which ordinary paths share an owner and where reloads remain.

## Goal

Make Buddy's shared retrieval path fast across ordinary Build, Plan, and Play, with proof from Send through the saved reply. **Use the deployed trace to justify every step after Send.** A step earns its place by improving the context packet, enforcing a required invariant, or advancing the reply. Show why the user has to wait for it and use the cheapest equivalent implementation.

Start independent slices from freshly fetched `main` and dependent slices from their exact parent PR. Deliver one focused PR at a time. Verify and independently review each runtime slice, then merge, deploy, and check the ordinary signed-in route when release work is authorized. During a release hold, keep prepared changes in draft and the deployed baseline pinned.

## 1. Account for the turn from Send to saved reply

The [step-by-step observability study](../Reports/REPORT-send-to-saved-reply-observability.md) is the first deliverable. Assemble an ordered ledger from the retained signed-in traces and the actual Build, Plan, and Play call paths. Give each step its owner, purpose, start and end boundary, occurrence count, exclusive elapsed time, overlapping work, and evidence link. Include explicit skipped, failed, and unknown stages. Reconcile the ledger to wall time and report clock uncertainty where browser and server measurements join.

The study covers these boundaries:

| Interval | Work to account for |
| --- | --- |
| Send to dispatch | Submit, request assembly, local conversation and draft work, and browser dispatch or visible pre-dispatch failure. |
| Dispatch to first Jev | Server ingress, authentication, App admission and claim, intent input preparation, authorization, and wire dispatch. |
| Every Jev round | Decision purpose, wire dispatch, headers, acknowledgement and response body capture. Account for intent before placement, shared source and Graph preparation, catalog and offer work, exact source reads, settlements, and preparation for the next decision. |
| Every App boundary | Connection or pool wait, locked load and row transfer, decoding and validation, SQL write, acknowledgement, and commit. Include App reads made outside named settlement spans. |
| Writer-ready to saved reply | Verified packet, writer wire dispatch and response, first usable fragment on the server and browser, first observed reply frame, terminal receipt, durable settlement, and saved reply rendered and reopened. |
| Failure or recovery | Last recorded good mark, visible failure or recovery state, and correlation for each later attempt. |

For each unresolved interval, identify the owning call and the smallest measurement that would assign its time. Add missing measurements at one owning boundary per PR. Use the existing trace and allowlisted metadata. Instrumentation adds **zero App reads, Core reads, durable writes, or provider calls**.

**Exit evidence** requires a correlated ordinary signed-in source-required turn and anchored control on each of Build, Plan, and Play, plus one failed or interrupted turn. Retain the traces and deployment receipt. Show where the time went and which spans overlap. Quantify residual clock or measurement uncertainty. Unattributed work on the critical path keeps this objective open, even when every milestone is present.

## 2. Restore passage-only retrieval and proven batching

Preserve the qualified acquisition path. Take a new slice when retained or focused evidence shows duplicated work or a failed release check. Split discovery from acquisition when they have independent owners and verification.

| Order | Decision | Check before advancing |
| --- | --- | --- |
| 1 | **Preserve bounded recap geometry.** [#5319](https://github.com/Drakosfire/DungeonMindBuddy/pull/5319) and [#5320](https://github.com/Drakosfire/DungeonMindBuddy/pull/5320) established exact byte ranges and the frontmatter, heading-free, and played/planned boundaries. | Check representative exact selectors and an ordinary source-required path. Retain the Q04 range where it is eligible and verify exact citation reopening. Anchored controls still skip fresh preparation. |
| 2 | **Preserve passage-only admission and acquisition.** Use bounded discovery and exact reads. Named and authored recap references establish eligible scope for passage selection. | Zero whole-recap offers, reads, or provider inputs in ordinary Build, Plan, and Play, including reassembly across batches. Bound per-recap and packet bytes. Follow Q04 and Q09 through offer, grant, read, and exact writer citation. Record unresolved evidence as partial. [Retained coverage](../Reports/REPORT-retrieval-rebuilds.md#retained-recap-passages-already-exist-for-the-two-historical-misses) |
| 3 | **Qualify the shipped substantive cap.** [#6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161) applies one per-recap budget across source passages and Graph support. [Acceptance cases](#prevent-near-whole-recap-reads) | Replay the known large spans and adjacent ranges. In ordinary turns on all three surfaces, prove that both acquisition families spend the same recap allowance. Preserve required evidence and exact citation reopening. |
| 4 | **Qualify direct-source batching on the serving composition.** Published recap ranges share an ordered Core scope. Held [#6231](https://github.com/Drakosfire/DungeonMindBuddy/pull/6231) and [#6250](https://github.com/Drakosfire/DungeonMindBuddy/pull/6250) reuse the verified scope, bulk body read, and provenance lookup for eligible direct Worldbuilding groups. Other groups can still use ordered per-source reads. | Preserve exact ordered citations and the verified prefix on interruption. Count body-bearing SQL, provenance requests, App SELECTs and commits, and dispatch-to-ready before changing the remaining group boundaries. |
| 5 | **Preserve progress from committed read facts.** Graph and source progress are derived from durable grants and outcomes across Build, Plan, and Play. | Keep zero standalone progress commits. Verify live activity while reads run and saved history after a partial batch and reload. The earlier [#5859](https://github.com/Drakosfire/DungeonMindBuddy/pull/5859#issuecomment-7400404083) append batching was an intermediate step. [Graph rollout](https://github.com/Drakosfire/DungeonMindBuddy/pull/6092#issuecomment-7441527640) · [Source rollout](https://github.com/Drakosfire/DungeonMindBuddy/pull/6095#issuecomment-7441947956) |

### Prevent near-whole recap reads

The pinned isolated Build cohort qualified the shared cap with **2,031
bounded transfers, zero whole-recap reads, and zero cap violations**.
Retain the exact-world proof and the ordinary cross-surface checks for the
final release. [Pinned cohort](../Reports/REPORT-retrieval-rebuilds.md#exact-head-cohort-reached-7272-at-5101-seconds-median)

[The #6161 production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7459896272) pins the Elderwyld publication, exact passage reopening on all three surfaces and their anchored preparation skips. Build and Play also cited a passage that was opened on a second ballot and present in the writer's admitted reads. Plan's source shortcut qualifies the passage route. Repeat these checks on the final revision and establish a cited Plan second hop.

The [#6215 local Plan witness](https://github.com/Drakosfire/DungeonMindBuddy/pull/6215) settles Graph and saved pages on the first ballot. A distinct second ballot grants and opens an exact non-recap section. The writer admits the new observation, the saved reply cites it, and reopening matches the excerpt digest. Fixed responses establish the ordinary route and its evidence boundaries. The signed-in Plan check still needs the final serving revision.

Before the cap port, the `66fc64e9530` writer-off cohort recorded 164
case-source pairs above the substantive coverage limit. Q06 physically opened
two of eight required items. Its first ballot kept the exact request and top
choices, then the host produced different lexical and Graph results. Keep
that comparison and the fixed mixed ballot as regression evidence.
[Earlier Build cohort](../Reports/REPORT-retrieval-rebuilds.md#current-main-lost-evidence-before-writer-packing)

An earlier signed-in Build turn (`bec1d7df-8495-4085-b99d-ad5030a09018`) sent
37 passages from 23 recap revisions. Longmont C1 Session 16 returned 5,674 of
5,954 bytes in one passage. Session 14 returned 7,072 of 7,471 bytes across two
adjacent passages. No result used a full-document selector. The former raw-byte cap
compared transferred bytes with the stored document length, so a range that
skips a small prefix can still cover nearly the entire recap. Adding the
exact ranges behind Graph support brought the turn to 194,374 distinct recap
bytes across 47 revisions. [Current cap](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py)

Use one shared coverage budget per turn and exact recap revision. Count the
union of byte ranges against the substantive recap body, excluding frontmatter
from the coverage denominator. Direct and lexical passages and Graph-backed
support all spend from the same allowance. Enforce both a single-span limit and
a cumulative limit at acquisition, with a separate count of physical transfer
bytes. Keep exact scope and citation checks in place. When a bound excludes
evidence, record partial coverage and keep the highest-value eligible support.
Pin the numeric limits in the implementation PR against the named regression
cases and retained evidence requirements.

Deliver the publication basis first. Calculate the substantive start with the
existing recap parser while exact bytes are already in memory. Seal the byte
start, stored length, and content digest in verified Graph evidence for that
source revision. Passage publication completeness is a separate fact. Prepare
the same extent for existing revisions and check coverage before switching the
reader. Reject an unknown or conflicting basis as partial. The automatic
reader must use the loaded proof metadata and the existing pre-transfer check.
It must add zero Core reads, whole-body hashes, or App writes per turn. Check
whether eligible recovery can cross prior acquisitions and preserve the
allowance at that boundary if it can.

Run the [extent preparation command](../../scripts/prepare_recap_substantive_extents.py)
for the managed World. Review the read-only `--world` receipt, then apply that
exact plan digest with `--apply` on the same source basis. The publisher adds
one context-only proof per missing extent. Existing passage pins and citation
proofs stay at their original versions. Recheck the receipt on the resulting
Graph head and require zero missing extents before enabling the reader. After
an interrupted run, regenerate the plan from the current head to pick up the
remaining sources.

For oversized published sections, use their existing paragraph boundaries and
group adjacent short paragraphs within one third of the source allowance or
1 KiB, whichever is smaller. Leave sections that already fit intact. Preserve
the original byte coordinates, planning boundaries, and 63-passage publication
limit. A retained Q09 section of 2,963 bytes split into four exact passages.
The three required excerpts fit in three passages totaling 2,214 bytes against
the 2,491-byte allowance. Across the retained 48 recaps, replacing the oversized
geometry yields 491 passage candidates. Keeping the old proofs alongside the
new ones gives 500 candidates under Core's 512-candidate nomination ceiling.
This establishes geometry. Ordinary nomination and writer evidence still have
to qualify under the cap.

Use the same preparation command with `--bounded-passages` to add smaller
proofs within existing oversized passages. Core stores their search terms in
the same publication transaction. The dry-run receipt counts the old and new
candidates together. After a full extension batch, replan from the committed
head to find any later missing proofs. Zero missing proofs alone cannot
establish evidence coverage.

An exact registered interval can still be missing from the searchable recap
catalogue when its proof has no `recap_passage` annotation. If the generated
passage ends in line breaks, publish its exact content through the existing
extension owner with a shorter end coordinate, preserving its planning tag
and the original proof. A rerun recognizes the replacement when its planning
classification matches the generated passage.
`unresolved_registered_passages` counts collisions without a free exact
replacement after trimming terminal line breaks. Check the planned catalogue
size against the ordinary search work limits before applying a plan.
[Diagnosed publication omissions](https://github.com/Drakosfire/DungeonMindBuddy/blob/8ffd553d179352b84ae4bde151971a702a6d5c87/Docs/Reports/REPORT-retrieval-rebuilds.md#exact-lexical-replay-locates-thirteen-missing-intervals)

The read-only compatibility check over the 48 retained sources planned 34
distinct replacements, taking the reconstructed catalogue from 464 to 498
passages. Each replacement preserved the parent's indexed terms. All three
known publication gaps had an exact planned passage matching the original
question's terms. Two other collisions remained unresolved. This check
qualifies the ranges for publication. Read back the actual index and run the
ordinary retrieval checks before claiming serving coverage.

Qualify the Session 16 single span, the Session 14 adjacent ranges, and a mixed
source-and-Graph case where either path alone fits and their union exceeds the
limit. Verify exact surviving citations, the existing Q04/Q09 evidence checks,
and the writer-ready packet on ordinary Build, Plan, and Play. Anchored controls
still skip fresh acquisition. Keep the full writer-off cohort gate.

The earlier mixed-ballot ordering draft of [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924)
gained five required items and lost two in three ordinary Build turns.
Retain the fixed Q06 and Q08 contrasts when changing acquisition order.
Verify retention of prior required items alongside new evidence.
[Ordinary comparison and next checks](../Reports/REPORT-retrieval-rebuilds.md#moving-selected-lexical-search-ahead-of-graph-reads)

At the cap port, applying the allowance to the earlier recorded order lost
four items across Q03 and Q09. Keep those fixed-selection contrasts as
regressions. The pinned Build cohort later recovered all registered items,
including Q06's eight. [Fixed range and order replay](../Reports/REPORT-retrieval-rebuilds.md#the-substantive-cap-changes-which-evidence-survives) · [Pinned coverage](#3-qualify-the-deployed-result)

Passage-only acquisition preceded the shared substantive cap. The isolated
Q04/Q09 qualification reached 12/12 evidence items and 722 exact reopens
with the writer off. A later signed-in named recap check exposed direct
ranking's redundant transfers. [#5892](https://github.com/Drakosfire/DungeonMindBuddy/pull/5892)
returned the named quote and its exact citation across all three surfaces
by ranking published terms before opening prose. [#5894](https://github.com/Drakosfire/DungeonMindBuddy/pull/5894)
removed the final Jev ballot for a bounded draft-bound Build discussion.
The live writer request was byte-identical. The fixed check removed nine
commits and 98 SELECT tags before writer-ready. [#5896](https://github.com/Drakosfire/DungeonMindBuddy/pull/5896)
then removed a locked reload, one Turn decode and three SELECT tags from
Build claim. Preserve the measured opening and direct materialization wins
in later changes. Requalify the complete serving candidate.
[Q04/Q09 writer-off qualification](../Reports/REPORT-retrieval-rebuilds.md#forward-bounded-passages-without-a-final-jev-vote) · [Production recovery and timing](../Reports/REPORT-retrieval-rebuilds.md#rank-direct-recap-passages-before-transfer)
[Draft-bound Build comparison](../Reports/REPORT-retrieval-rebuilds.md#forward-bounded-build-passages-with-the-captured-draft)
[Build claim work and skip-preparation control](../Reports/REPORT-retrieval-rebuilds.md#reuse-the-build-claim-readback-for-draft-capture)

[#5898](https://github.com/Drakosfire/DungeonMindBuddy/pull/5898) reused
the exact offer digests after Core admission. The pinned warm fold fell
from 529 to 33 ms without changing the offer catalog. All three live surfaces
reopened support. Keep Core admission and selected reads separate in
critical-path accounting. The Play source smoke still constructed a
204,265-byte writer request for the same named recap question.
[Shared offer qualification and remaining work](../Reports/REPORT-retrieval-rebuilds.md#reuse-immutable-graph-offer-digests-across-surfaces)
[Direct recap evidence](../Reports/REPORT-retrieval-rebuilds.md#direct-choices-open-published-recap-passages) · [Named lexical evidence](../Reports/REPORT-retrieval-rebuilds.md#named-recap-lexical-discovery-uses-published-ranges) · [Selected body owner evidence](../Reports/REPORT-retrieval-rebuilds.md#selected-body-transactions-reuse-the-current-owner)

If an external dependency holds a passage slice, record the exact gate and take the next independent priority. Return to the held slice when it clears. The App work below can proceed independently where it preserves passage scope, evidence coverage and recovery. [Decision and verification boundaries](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps) · [Benchmarks and surviving mechanisms](../Reports/REPORT-retrieval-rebuilds.md#serving-branch-recovery-sweep)

Use the [ordinary retrieval decision table](../Design/DECISION-action-and-retrieval.md#ordinary-retrieval-decision-table) to follow the anchored and source-required routes, find the measured owner of each step, and identify what still needs a matched check. The table links the surviving production wins and the open writer-off cohort and second-hop gates.

Use the completed [locked selected-source batch closure](../Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure) as a comparison example. After restoration, pick subsequent slices by measured foreground wait, frequency and removable complexity. For mechanical changes hold selected work fixed and count reads, scans, validations, SQL statements, writes, commits, acknowledgements, and model calls. Preserve exact packet and citation output. Have an independent Codex subagent challenge both what the slice removes and what it retains. Record the challenge and disposition in the PR.

Delete unearned work. Reuse still-valid proofs and relevant evidence. Batch or overlap necessary work. Use warming, client staging, or background execution when the comparison shows lower user wait and preserves access, freshness, and recovery. Measure misses, invalidation, and contention for background work. Keep anchored turns free of fresh acquisition and keep source preparation shared across all three surfaces. Record the measured win, preserved invariants, and regression check in the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins).

### Restore the admitted Turn and remove redundant App work

**Shipped prerequisite.** [#6080](https://github.com/Drakosfire/DungeonMindBuddy/pull/6080#issuecomment-7440681036) restored the [#5284](https://github.com/Drakosfire/DungeonMindBuddy/pull/5284) deletion in shared App trace append. Q06 retained 13 controller response snapshots without historical source references. Keep zero execution reconstructions for eligible snapshots, exact trace reload, and stale-claim refusal as regression checks. Preserve execution proof where prompts, Graph evidence, authored-reference evidence, or same-Turn retry references depend on the current ledger.

**Shipped state reuse.** [#6090](https://github.com/Drakosfire/DungeonMindBuddy/pull/6090) restored the guarded Build ballot. [#6186](https://github.com/Drakosfire/DungeonMindBuddy/pull/6186#issuecomment-7461074104) and [#6192](https://github.com/Drakosfire/DungeonMindBuddy/pull/6192#issuecomment-7461284890) carried the committed opening through SDK entry, response, intent, and work resolution. [#6195](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949) qualified zero acceptance decodes across ordinary Build, Plan, and Play. Keep those as regression checks.

**Shipped progress.** The earlier isolated Q06 paid **18 commits and 192 ms** in progress scopes. Graph and source progress now derive from grants and outcomes. Keep zero standalone progress commits, live activity during reads, and accurate partial history after reload. [Graph rollout](https://github.com/Drakosfire/DungeonMindBuddy/pull/6092#issuecomment-7441527640) · [Source rollout](https://github.com/Drakosfire/DungeonMindBuddy/pull/6095#issuecomment-7441947956) · [Readback owner](../../src/application_state/agent_conversation/native_replay.py)

1. **Carry the admitted Turn through the remaining Plan and Play Jev appends.** #6195 recorded two full decodes per generic Plan authorization and three at Plan work selection, which took **2.307 s**. The Play saved-scene control decoded twice at each opening write. The held stack removes redundant readbacks and carries the Play opening and later acquisition checkpoints. On the measured ordinary Plan discussion path, [#6230](https://github.com/Drakosfire/DungeonMindBuddy/pull/6230) starts the shared checkpoint at intent authorization. That initial lock still decodes the claimed Turn once. The SDK outcomes, intent observation and Graph-need authorization reuse it. [#6229](https://github.com/Drakosfire/DungeonMindBuddy/pull/6229) extends that proof through the Graph decision and settlement. Keep one private typed prefix per active attempt. Guard current pointer, claim, access, and exact checkpoint, then advance after commit acknowledgement. Require zero routine full reloads after admission at each restored boundary on an uninterrupted Q06-shaped turn. Count copies separately and retain recovery from the committed checkpoint. [Live evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949) · [State ownership](../Design/DECISION-action-and-retrieval.md#keep-the-admitted-prefix-in-memory-between-steps)
2. **Finish same-ballot batching where compatible reads still split.** The earlier Q06 ballot selected **two saved pages, 29 direct sources, and 35 passage handles**. Both pages, 25 direct recap passages, and 19 selected passages opened. Use the shared producers and count remaining duplicate locks, decodes, checks, and commits against exact ordered evidence. Keep grants before I/O and exact pins, access, and per-item outcomes after I/O, including partial failures. [Selected-read dispatcher](../../apps/live_control_server/services/plan_jev_driver.py) · [Retained selection counts](../Reports/evidence/shared-retrieval-held-composition.json)
3. **Remove repeated prefix proofs where they still run.** Reuse the guarded checkpoint and validate new grant events against the admitted prefix. Keep refusal on changed pointer, attempt, revision, access, or expiry. Count whole-Turn hashes, copies, and decodes. [Saved-page and grant owner](../../src/application_state/agent_conversation/service.py) · [Earlier SDK-entry comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/6061#issuecomment-7440048613)

The Q06 counts describe the isolated run. [#6058](https://github.com/Drakosfire/DungeonMindBuddy/pull/6058#issuecomment-7439894309) subsequently removed the duplicate protected response on live Build. Keep the exact response that selection verifies. Use short fixed-response checks with exact request and writer bytes, ordered evidence, citation reopens and the changed failure boundary. The passage and final production gates still apply.

### Prepared slices and release order

These drafts have independent local proofs. Recheck each exact head and current main when the release hold lifts. Land each parent before rebasing and reviewing its child. The lanes can reach main independently, with fixture overlaps resolved during rebase.

**Release rehearsal on fetched main.** The local tree `7e9698d5f719` on
`aeb4414a5098` preserves all 48 held retrieval paths and all 18 paths changed on
main since the old base, verified by exact Git blobs and modes. Thirteen focused
checks passed. They covered the ordinary Build mixed ballot at Q06 scale,
Plan's cited second hop, anchored Build, Plan and Play, capped Graph support,
and interrupted passage settlement. The rehearsal uses the pinned Core fixture,
fixed responses and a local writer. Production acceptance stays open.
[Exact rehearsal and draft heads](../Reports/evidence/shared-retrieval-held-composition.json)

Start with [#6206](https://github.com/Drakosfire/DungeonMindBuddy/pull/6206).
Its exact patch applied to fetched main and the local review head passed nine
checks, including new provenance and Rules substitution rollback cases. Apply
that test follow-up to #6206 when preparing it for merge. Keep the forty-nine
observed drafts in their own review scopes. Git previews succeeded for the 14
main roots on the pinned base and all 35 stack links resolve to their recorded
parent heads. Child PRs need a fresh base and exact-head review when their
parents land. [First-slice and topology evidence](../Reports/evidence/shared-retrieval-held-composition.json)

| Lane and order | Measured work removed | Remaining boundary |
| --- | --- | --- |
| Jev admission and selection [#6206](https://github.com/Drakosfire/DungeonMindBuddy/pull/6206) → [#6209](https://github.com/Drakosfire/DungeonMindBuddy/pull/6209) → [#6211](https://github.com/Drakosfire/DungeonMindBuddy/pull/6211) → [#6212](https://github.com/Drakosfire/DungeonMindBuddy/pull/6212) | Inline authorization and selection each remove one readback decode. The Play acquisition ballot carries its checkpoint through entry, outcome and selection. Plan commits work selection and readonly session admission together. | One initial locked admission remains on inline paths. Session-owned Plan appends keep their zero-decode path. The draft counts overlap at shared boundaries. |
| Continue the same lane with [#6216](https://github.com/Drakosfire/DungeonMindBuddy/pull/6216) → [#6218](https://github.com/Drakosfire/DungeonMindBuddy/pull/6218) | Play opening falls from six to one decodes with zero after authorization. Plan Graph need falls from eight to four, with 28 SELECTs and four commits unchanged. | Play opening adds 34 SELECT tags and five mutation tags. Its source-required overall timing changed direction with run order. Plan Graph need keeps one decode per write and showed similar App scope time. |
| Play preparation continuation [#6244](https://github.com/Drakosfire/DungeonMindBuddy/pull/6244) after #6216 | Carry the existing intent checkpoint through the source and Graph preparation start, settlement, and next Jev authorization. These three App scopes fell **3 → 0** full decodes, **48 → 43** SELECT tags, and **26.5 → 21.4 ms**. | Keep all three commits, exact marker and recovery checks, and the anchored preparation skip. The slice starts after intent. #6245 handles the first intent authorization and #6246 carries the authorized Graph reads. Subsequent body reads and writer admission still load the Turn. In the paired source fixture writer authorization stayed about 646 ms from trace start. |
| Shared Graph reads [#6246](https://github.com/Drakosfire/DungeonMindBuddy/pull/6246) after #6244 | Statement and assertion grants and observations extend the guarded checkpoint. The pinned ordinary Play pair fell **4 → 0** full Turn decodes, **62 → 56** SELECTs, and **36.4 → 27.0 ms** in the four App scopes. Both Jev requests and the 7,277-byte writer packet matched exactly. | Keep the four durable commits and exact Core results. Verify marker replacement refusal, committed-grant recovery, and byte-exact citation reopening. Selected body reads and writer admission keep their existing admission paths. |
| Direct-source groups [#6247](https://github.com/Drakosfire/DungeonMindBuddy/pull/6247) after #6246 | The closed direct grant, detached outcome group and batch conclusion extend the admitted Turn. Play App scopes fell **3 → 0** full decodes, **48 → 43** SELECTs, and **21.55 → 16.00 ms** with the exact Jev and writer packets. | Keep all three commits, the selected order, partial outcomes after Core failure, and the Rules closure check. Later body-passage and writer admission retain their existing paths. |
| Shared writer admission [#6248](https://github.com/Drakosfire/DungeonMindBuddy/pull/6248) after #6247 | Reuse the committed Turn through writer admission. Both ordinary Play fixtures fell **1 → 0** full decodes with byte-identical Jev and writer packets. Each arm used 20 SELECT tags, three mutations, one commit, and zero full Turn copies. | Keep the active pointer, exact checkpoint, and atomic current Rules and writer authorization. The local App span changed **16.34 → 14.49 ms** for the source turn and **13.83 → 16.51 ms** for the saved-scene control. Local trace-to-writer timing also moved in opposite directions. Verify again after rebasing with the [#6242](https://github.com/Drakosfire/DungeonMindBuddy/pull/6242) lifecycle. [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json) |
| Selected lexical discovery and passage reads [#6249](https://github.com/Drakosfire/DungeonMindBuddy/pull/6249) after #6248 | The ordinary Play path carries the checkpoint across search, the next ballot, the exact passage group, closure, and writer admission. The seven affected App scopes fell **7 → 0** full Turn decodes and **116 → 106** SELECTs, with seven commits and no full copies. Three Jev requests, one exact passage, and the 5,806-byte writer packet matched in both orders. | Keep the two grants before I/O, exact capture settlement, closure, current Rules proof, and fallback for a changed view. The measured App scopes saved **12.02 and 16.02 ms**. Whole local timing moved in opposite directions. Keep the partial-capture and no-repost checks. [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json) |
| Terminal passage settlement [#6251](https://github.com/Drakosfire/DungeonMindBuddy/pull/6251) after #6249 | The last verified passage observations and conclusion share one App commit. The matched ordinary Play scopes fell **2 → 1** commits, **29 → 15** SELECTs, and **9.58 → 3.23 ms**. Three Jev requests, one exact passage, and the 5,806-byte writer packet matched. | Keep the grant before Core I/O, the locked Rules gate, and a durable observation prefix after refusal. Build restart checks resumed from both durable boundaries without another retrieval or Jev call. Measured savings are local. [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json) |
| Continue with [#6219](https://github.com/Drakosfire/DungeonMindBuddy/pull/6219) | Plan Graph grant and start share one commit. The fixed pair removed one commit, six SELECTs and three full Turn decodes before Core I/O. | Keep the ordered grant and start, the safe resume from a grant-only prefix, and the refusal to repeat an unresolved start. Settlement after Core I/O keeps its own commit. |
| Continue with [#6220](https://github.com/Drakosfire/DungeonMindBuddy/pull/6220) | Plan Graph settlement removed one full Turn decode while preserving four exact Jev requests, ordered Graph evidence, and the 3,991-byte writer packet. | Keep the locked admission and separate outcome commit. If settlement rolls back, the durable start prevents a second Core query. The fixed pair still shows one locked decode, six SELECTs, and one commit. |
| Continue with [#6221](https://github.com/Drakosfire/DungeonMindBuddy/pull/6221) | Ordinary Plan discussion adopts the acknowledged Graph checkpoint for its page catalog, source discovery, and work selection. Those writes use zero full decodes after the Graph outcome, down from ten. The four exact Jev requests, ordered Graph evidence and 3,991-byte writer packet matched. | One fixed pair measured 1.596 → 1.065 s dispatch to writer-ready. Across the eight commits from Graph outcome to work selection, SELECT tags rose 75 → 136 and full Turn copies rose zero to six. Preserve the moved-pointer refusal and recovery after durable settlement. Measure production latency and remove unnecessary guards or copies only where the current claim and exact checkpoint still prove the admitted prefix. |
| Continue with [#6222](https://github.com/Drakosfire/DungeonMindBuddy/pull/6222) | The matching detached Plan view advances by the committed suffix. The copy count inside measured App commands fell **six to zero** through work selection and **four to zero** afterward. Four exact Jev requests, ordered Graph evidence, and the writer packet matched. | Keep App's private prefix isolated from both stale and current runtime views. SELECTs and commits stayed flat. The local matched pair reached writer-ready in 1.172 → 1.070 s. Inspect the remaining checkpoint SELECTs against the current pointer, exact evidence, and recovery guarantees before removing them. |
| Continue with [#6223](https://github.com/Drakosfire/DungeonMindBuddy/pull/6223) | The shared suffix writer reuses the already locked marker. Ordinary Plan removed **13 SELECTs** through writer authorization, including **seven** from Graph outcome through work selection. Requests, ordered evidence, packet bytes, copies, decodes, and commits matched. | Keep first admission and the exact marker version in the update predicate. Marker replacement must roll back the root and suffix. Exact ordinary Build, Plan, and Play citation checks passed locally. The Plan pair reached writer-ready in 1.182 → 1.061 s. |
| Continue with [#6224](https://github.com/Drakosfire/DungeonMindBuddy/pull/6224) | The suffix writer chooses and acknowledges its timestamp in one UPDATE. Fourteen ordinary Plan appends removed **28 SELECTs**, including **16** from Graph outcome through work selection. Requests, ordered evidence, packet bytes, copies, decodes, and commits matched. | Keep the lease predicate and final storage comparison. BEFORE and AFTER trigger substitutions rolled back locally. Exact citations and recovery checks passed across Build, Plan, and Play. The local Plan pair reached writer-ready in 1.302 → 1.037 s. |
| Continue with [#6227](https://github.com/Drakosfire/DungeonMindBuddy/pull/6227) | Start the existing Plan checkpoint when the Graph grant and start commit. Settlement reuses the prefix. The two App operations took **64.75 → 18.05 ms** on the reviewed fixed pair and saved one full Turn decode. Four exact Jev requests, ordered Graph evidence, and the 3,991-byte writer packet matched. | Keep both commits around Core I/O and refuse a moved conversation, changed checkpoint, or expired claim. SELECTs rose **19 → 25**, mutations **4 → 5**, and full copies stayed at zero. The component improvement held in both orders on the current-main composition. Writer-ready time changed direction with run order, so serving latency remains open. |
| Continue with [#6229](https://github.com/Drakosfire/DungeonMindBuddy/pull/6229) after [#6228](https://github.com/Drakosfire/DungeonMindBuddy/pull/6228) and #6227 | The same checkpoint starts at Graph-need authorization. Graph-need App time fell **228.25 → 29.76 ms**, and decodes fell **4 → 1**. Four exact Jev requests, ordered Graph evidence, and the 3,991-byte writer packet matched. | Through Graph settlement, decodes fell **5 → 1**, SELECTs rose **53 → 79** and mutations **9 → 13**, while six commits and zero full copies held. Unknown Jev outcomes reopen without repost. Live and reclaimed clarification complete through the existing terminal owner. Writer-ready was **1.316 → 1.089 s** in the local fixed pair. Production remains to qualify. |
| Continue with [#6230](https://github.com/Drakosfire/DungeonMindBuddy/pull/6230) | The first intent authorization starts the shared checkpoint. Through Graph-need authorization, five source-required App operations took **230.12 → 37.03 ms** and decodes fell **5 → 1**. The anchored saved-page intent took **222.41 → 80.65 ms** and decodes fell **4 → 1**. Exact Jev requests and writer packets matched with the same offers in both arms. | Source-required SELECTs rose **49 → 73** and saved-page SELECTs rose **34 → 69**. The existing commits and zero full copies held. The saved-page path finishes its checkpoint at the intent observation and skips fresh source and Graph preparation. The local saved-page comparison fixed offer order by title because synthetic document IDs vary across fixtures. Production timing and the remaining initial locked admission still need qualification. |
| Continue with [#6232](https://github.com/Drakosfire/DungeonMindBuddy/pull/6232) | Plan passes its already verified checkpoint to shared writer settlement. The host stops serializing and hashing all 24 prior events in the fixed pair. | Keep the final storage comparison and the marker in the write predicate. The test replaces the marker after the initial guard and verifies refusal. The four Jev inputs, citations and 3,991-byte writer packet matched. |
| Continue with [#6234](https://github.com/Drakosfire/DungeonMindBuddy/pull/6234) → [#6235](https://github.com/Drakosfire/DungeonMindBuddy/pull/6235) | The fresh Plan claim hands the verified Turn straight to intent. Claim plus intent used two to one full decodes and 25 to 22 SELECT tags. Shared suffix readback removed 25 redundant provenance decodes in the fixed Plan pair. | Keep exact raw after-image comparison, current access, and refusal on a replaced root, provenance, or marker. The joined readback trial saved statements and added 2.6 ms inside readback in both run orders. Keep the simpler proof reuse. |
| Shared fresh claim [#6245](https://github.com/Drakosfire/DungeonMindBuddy/pull/6245) after #6234 | Play reuses the Plan claim proof at first intent. Source-required and anchored pairs each fell **2 → 1** full Turn decodes and **26 → 23** SELECTs across claim and first authorization. Both keep two commits, exact packets, and zero full copies. | The sole decode is the claim. With #6244, the ordinary Play Jev authorizations, outcomes, and selections have zero routine full Turn reloads. Selected-read and writer admission keep their own current checks. Combined local App time was essentially flat. |
| Saved pages [#6214](https://github.com/Drakosfire/DungeonMindBuddy/pull/6214) → [#6215](https://github.com/Drakosfire/DungeonMindBuddy/pull/6215) → [#6236](https://github.com/Drakosfire/DungeonMindBuddy/pull/6236) → [#6237](https://github.com/Drakosfire/DungeonMindBuddy/pull/6237) | Build and Plan use one exact Content query per selected page and share the typed read. Plan commits a following same-ballot passage grant with successful pages. Build puts its page reads and settlement on one claim transaction, reducing four to one commit tags and 31 to 20 SELECT tags for two pages. | Keep the successful prefix on a later page failure and the current claim and access checks. The passage must be durably granted before Core I/O. A separate ballot still grants its own reads. Production timing remains open. |
| Graph support [#6217](https://github.com/Drakosfire/DungeonMindBuddy/pull/6217) | Core's confirmed cap refusal removes a duplicate fallback catalog lookup. The fixed ordinary Plan packet and partial outcome matched. | Keep the checks for unclassified misses and exact non-recap fallback. Measure the effect on an ordinary source-required turn with cap refusals. |
| Selected Worldbuilding bodies [#6225](https://github.com/Drakosfire/DungeonMindBuddy/pull/6225) | One Core batch API call replaced two single-body calls for an ordinary Plan ballot. Four exact Jev requests, two ordered citations, and the 4,556-byte writer packet matched. App work stayed flat. | Preserve durable grants, bounded groups, first verified result on fallback, and the recap passage cap. The in-memory Core pair was 1.563 → 1.564 s. Measure with the serving Core adapter before attributing a time gain. |
| Direct Worldbuilding scope [#6231](https://github.com/Drakosfire/DungeonMindBuddy/pull/6231) | Three consecutive non-recap reads use two Core scope opens, including the final freshness check. All three exact body reads and ordered outcomes matched. | Keep the two source kinds separate on mixed ballots. An epoch change returns to fresh ordered reads. A stable-scope read failure settles the completed prefix. |
| Direct Worldbuilding body batch [#6250](https://github.com/Drakosfire/DungeonMindBuddy/pull/6250) after #6231 | On ordinary Build with the pinned PostgreSQL Core adapter, body-bearing SELECTs and provenance requests each fell **3 → 1**. The same five Jev requests, three ordered exact source identities, and 7,101-byte writer packet matched. The Core group took **5.06 → 3.60 ms** and local request-to-writer-ready was **823.72 → 826.54 ms**. | Keep both freshness scopes, durable grants before I/O, source order, and the isolated recap passage path. A missing slot falls back to ordered reads. A later failure persists the verified prefix. [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json) |
| Shared writer timestamp [#6233](https://github.com/Drakosfire/DungeonMindBuddy/pull/6233) | The write acknowledges the database timestamp directly. Writer settlement SELECTs fell **8 → 6**, with two mutations and the same packet. | The expiry check and final locked image stay. Keep timestamp-substitution refusal in both SQL paths. |
| Build continuation of saved pages [#6239](https://github.com/Drakosfire/DungeonMindBuddy/pull/6239) after #6237 | Build uses the shared Plan producer to commit an eligible same-ballot passage grant with the saved-page outcomes. The paired scopes fell **2 → 1** commits and **39 → 20** SELECT tags. Four Jev inputs, ordered evidence, and the 7,242-byte writer packet matched. | Keep the durable grants before body I/O, exact per-item outcomes, and successful prefix when a later operation fails. The proof covers one eligible passage group. |
| Trace expiry [#6238](https://github.com/Drakosfire/DungeonMindBuddy/pull/6238) | Evaluate lease expiry after the wait for the Turn lock. The local blocked-writer reproduction showed why an early timestamp can admit an expired claim. | Keep schema readiness independent. Combining the schema query and clock showed no consistent saving and could prolong a stale-reader wait. |
| Shared writer [#6240](https://github.com/Drakosfire/DungeonMindBuddy/pull/6240) → [#6241](https://github.com/Drakosfire/DungeonMindBuddy/pull/6241) | Adopt the committed typed Rules acknowledgment from writer admission and remove its ledger reload. The local pair fell **2 → 1** commits and **19 → 16** SELECT tags. The follow-on verifies the Rules packet once and takes the outer envelope from the existing decoded input. | Keep exact final Rules state and boundary rejection. Rebase and recheck writer admission against the other checkpoint drafts as they land. The follow-on removes work without a demonstrated user-visible speedup. |
| Shared writer checkpoint [#6242](https://github.com/Drakosfire/DungeonMindBuddy/pull/6242) after #6241 | Writer authorization, SDK entry, and response stay on the existing suffix. The composed ordinary Plan pair kept the 5,213-byte packet and exact citations. Authorization fell **62.4 → 11.9 ms**, SDK entry **61.2 → 10.8 ms**, and reply capture including outcome **74.4 → 26.0 ms**. | Final completion stayed about **89 ms**. Keep the one-shot send fence and atomic retirement with Rules acceptance. Writer-off dispatch-to-ready was about **702 ms** in both arms. Qualify the production cohort after release. |
| Benchmark fixture [#6243](https://github.com/Drakosfire/DungeonMindBuddy/pull/6243) | Each ordinary Plan test turn keeps its own scripted Jev order. The second capture reaches the local writer transport sink after the first capture stops at writer-ready. | Test-only PR from main. Retain the fresh conversation, exact bytes and detailed timing checks. |

**Release ordering after #6242.** The shared writer owns the marker and timestamp checks from #6232 and #6233. When preparing #6234, apply its own changes after #6230 and rebase its children only once that port lands. The independently reviewed local port on fetched main passed ten checks. Both fixed writer-off pairs removed **one Turn decode and three SELECTs** at the claim and first Jev authorization, with exact requests and writer packets. The shared writer rehearsal passed eleven focused checks on the full held tree, including marker replacement, full-serialization refusal, timestamp substitution, Rules rollback, and a lease that expires after the guard and before the write. Requalify both paths on the actual merge heads after the hold. [Exact port and shared writer proofs](../Reports/evidence/shared-retrieval-held-composition.json)

**Combined local check.** Main `f48bc435252` plus checkpoint head `81203295774`, saved-page head `0f2489522e6`, and Graph support head `e403d418f20` produced verification tree `e657d8eb3e4d4864d75aca85c1db1e898d4495a6`. All 27 focused cases passed on one disposable App with fixed provider responses. The cases covered Build anchoring and exact reopen, Plan saved-page order and failure prefix, Plan Graph-need settlement and citation reopen, Play anchored and source-required turns, checkpoint replacement and expiry, no resend on unknown outcome, and shared source-plus-Graph recap admission. The App clone was removed. This combined check preceded the mixed-ballot proof and #6219. The final production timing comparison and cohort remain open.

**Follow-up on the latest held heads.** Combining [#6219](https://github.com/Drakosfire/DungeonMindBuddy/pull/6219) `2e98f5be43b190b79dd8169e9d496c59a12ee939`, [#6215](https://github.com/Drakosfire/DungeonMindBuddy/pull/6215) `d5b92e95110c787197d44c0771953ebc2e745672`, and [#6217](https://github.com/Drakosfire/DungeonMindBuddy/pull/6217) `e403d418f207a51f8ee851e54b57c49c63219ee2` on the same main produced verification tree `601db7c354cb5ff83c8b7f32c9685d00b696a0f4`. Eleven focused checks passed on one disposable App. They covered the cited Plan second hop, an unavailable second page, the Graph grant and start recovery matrix, Play intent before preparation, Build's anchored skip, and refusal of Graph support that exceeds the recap allowance. The App clone was removed.

**Plan checkpoint and saved-page integration.** On the same main, combining [#6222](https://github.com/Drakosfire/DungeonMindBuddy/pull/6222) `f3d826c2c82152819f069fde7a35618fa114d3e0` with those saved-page and recap-refusal heads produced verification tree `2b25236f136db3d40d09a44130fb94a025340b6b`. Seven checks passed using one disposable App, including exact same-ballot and second-hop reopens, a missing second page, earlier detached claim mutation, and recap refusal. When rebasing, keep the detached view and the partial-failure result in the saved-page return path. Preserve both sets of recovery and second-hop fixture options. The local snapshot resolved these overlaps without changing the draft branches.

**Integrated body batching.** Main `f48bc4352523050e9577afe7f2af238340df200c` with checkpoint [#6224](https://github.com/Drakosfire/DungeonMindBuddy/pull/6224) `bfcc0b26f50766ef49e473a2a2a7e501ad82cce0`, saved pages [#6215](https://github.com/Drakosfire/DungeonMindBuddy/pull/6215) `d5b92e95110c787197d44c0771953ebc2e745672`, Graph refusal [#6217](https://github.com/Drakosfire/DungeonMindBuddy/pull/6217) `e403d418f207a51f8ee851e54b57c49c63219ee2` and body batching [#6225](https://github.com/Drakosfire/DungeonMindBuddy/pull/6225) `ac0a614b3e95d4f81ca4ac79577099b27a77799f` produced local tree `3fcbf47d9afad9d052920eca856841851374b828`. Both sets of ordinary Plan fixture selections and replies were retained in the local resolution. Thirteen of 15 fixed-response checks passed, including anchored Build and Plan, the cited Plan second hop, successful-prefix settlement when a saved page is unavailable, Plan Graph checkpoint recovery, ordinary Play source acquisition and unknown-outcome recovery, and recap cap refusal. Two additional Build controls verified source preparation and native body citation reopen. Each disposable App was cleaned up.

On the integrated tree, the ordinary Plan body pair preserved four exact Jev requests, two ordered citations and the exact 4,556-byte writer packet. Two single Core body calls collapsed to one batch call, and both arms still checked both members. From the first measured App command through writer authorization, the integrated pair recorded **10 full Turn decodes, zero full copies, 26 commits and 297 SELECT tags** in each arm. The earlier standalone pair recorded **33 decodes, four copies, 28 commits and 294 SELECT tags** in each arm. The integrated pair had zero full decodes from page catalog through writer authorization. The difference describes the combined changes. Within the integrated pair, writer-ready was 1.050 s with singles and 1.066 s with the batch, using the in-memory Core adapter. Keep the call reduction and qualify latency against serving Core.

**Build citation recovery passed locally after repairing the fixture.** Both Stafl checks originally failed on the integration tree and pinned main. The clarification fixture omitted the nullable `options` field required by [#5973](https://github.com/Drakosfire/DungeonMindBuddy/pull/5973). Adding that field revealed a second fixture defect. Its fixed ballot could fall back to an unrelated full-document offer, which produced a proposal without the expected recap citation. [#6226](https://github.com/Drakosfire/DungeonMindBuddy/pull/6226) publishes bounded recap geometry with the normal publisher, keeps the broad question free of the expected answer, and selects ordinary bounded offers. The final batch removed one continuation Jev call with exact writer-request and citation parity. The restarted worker concluded the committed observation and reached the writer without another read or Jev call.

Adding reviewed [#6226](https://github.com/Drakosfire/DungeonMindBuddy/pull/6226) head `b00d77d2c1579c0b4d39ca5b28937f13f130f620` to the held integration produced tree `b03472faf8a5534cc3828aacd3bd3ee14f40ed59`. All 24 focused checks passed, including the original Longmont corpus, both Event offer variants, and four shared search controls where unprepared recaps remained unexplored without a whole-document open. The disposable App was removed. Build's Core passage reader used the in-memory fixture, and restart was simulated from the committed App observation. The production route, serving Core cost, and final cohort remain separate release checks. [Proposal citation owner](../../src/application_state/build_proposal/citations.py)

**Combined verification through #6233.** The previous body composition plus reviewed [#6226](https://github.com/Drakosfire/DungeonMindBuddy/pull/6226), [#6232](https://github.com/Drakosfire/DungeonMindBuddy/pull/6232) and its ancestors, [#6231](https://github.com/Drakosfire/DungeonMindBuddy/pull/6231), and [#6233](https://github.com/Drakosfire/DungeonMindBuddy/pull/6233) produced local tree `aa3653d1568768198777aaeedfeb287a807e284b`. All 14 focused controls passed on one disposable App. [Tree pins and exact test nodes](../Reports/evidence/shared-retrieval-held-composition.json)

**Combined verification through #6237.** The newer local tree `bc9d8b6a212cbee3fd364d55bf82b1ce883a4992` adds fresh Plan claim reuse, the patch-equivalent suffix readback change, and Build and Plan saved-page settlement. All **20 focused controls** passed on one disposable App. They covered anchored exits on Build, Plan, and Play, a cited Plan second hop, the Build page prefix after a SQL failure, interrupted source recovery, exact reopens, and the shared source-plus-Graph recap cap. The cap comes from shipped [#6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161). The older mixed-order [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) remains held with its coverage failures. [Exact heads, nodes, and capture measurements](../Reports/evidence/shared-retrieval-held-composition.json)

The fixed mixed Plan pair on that tree used four identical Jev requests and the exact 5,213-byte writer request. Both kept the two ordered pages and bounded passage. The page-and-grant scopes fell from **two to one** commits, **27 to 15** SELECT tags, and **13.9 to 7.7 ms**. In a separate clean replay, the only full Turn decode was at claim. Every measured Jev, Graph, saved-page, passage, and writer-authorization scope reused the admitted Turn. The qualification fixture's refusal probes added eight and 13 test-only decodes inside the Graph grant and observation spans. Use the clean trace to rank ordinary work. The writer-off stop still recorded two decodes for the terminal writer outcome and two for interruption. Production cohort and serving latency remain open. [Trace evidence](../Reports/evidence/shared-retrieval-held-composition.json)

**Later writer comparison.** On held composition `fb4e3b8cfe0a1512188d318f04143635267c7389`, the ordinary Plan fixture included Graph support, two saved pages, and a bounded passage. Against the #6240 composition, the four Jev requests, ordered evidence, and 5,213-byte writer packet matched. The fixture had no Rules lookup. Rules packet inspection fell **2 → 1** passes and **0.146 → 0.075 ms**, with one writer admission commit, 16 SELECT tags, three mutations, and zero full Turn decodes in both arms. A separate Rules-bearing check exercised verification and retained replay. These are local fixed-response checks. [Paired measurements and exact heads](../Reports/evidence/shared-retrieval-held-composition.json)

**Writer settlement is still the larger measured App cost.** The guarded writer checkpoint UPDATE reconstructs the suffix in PostgreSQL and writes the inline execution once. On the same held Plan fixture, three rolled-back probes of that exact UPDATE on one connection took **54.105, 7.809, and 6.792 ms**. The final-row trigger accounted for **52.501, 7.066, and 6.089 ms**, respectively. The outer statement planning was about 0.11 ms each time. The first-probe premium stayed inside the trigger with zero shared block reads reported by the outer plan. Consecutive probes change several caches together, so this establishes sensitivity to reuse on that connection and leaves the exact cause and serving frequency open. The actual fixture still reached writer-ready with the same packet and evidence. Use an uninstrumented first-use comparison to qualify any change. Keep one exact checkpoint commit before writer I/O, current pointer and expiry guards, and final-row and Rules substitution refusal. [Diagnostic and scope](../Reports/evidence/shared-retrieval-held-composition.json) · [Settlement owner](../../src/application_state/agent_conversation/repository.py)

Combining the four final-row predicates into one SQL expression preserved their order, FALSE handling, and violation names. After reinstalling each guard shape to invalidate its function plan, the existing trigger took **45.503 and 38.474 ms**, and the combined trigger took **44.601 and 43.413 ms**. The ranges overlapped in this one alternating, rolled-back sequence. Leave the guard intact. [Guard shape trial](../Reports/evidence/shared-retrieval-held-composition.json)

The writer lifecycle is the boundary for a larger deletion. The ordinary Plan session retires the checkpoint at writer authorization because the generic provider outcome append and ordinary and mixed completion require the inline row. Keeping the checkpoint open through SDK entry alone would move the same cost to the next step. Held [#6242](https://github.com/Drakosfire/DungeonMindBuddy/pull/6242) carries writer authorization, acknowledged SDK entry, and outcome in the existing suffix, then writes the completed execution and retires the marker in the completion transaction. Reuse the existing interrupted or expired claim settlement for partial attempts. Verify SDK entry still precedes transport, duplicate or unknown sends are refused, completed replies and citations reopen byte-for-byte, and the shared path avoids a full inline execution write before transport. Measure writer-ready and saved-reply latency together and count any full rewrites added at completion. [Session owner](../../src/application_state/agent_conversation/native_plan_session.py) · [Append and completion fences](../../src/application_state/agent_conversation/repository.py)

The Build `None-False` trace-count check remains open. It recorded ten instrumented admissions for five trace operations on both fetched main and #6233. The combined run used the adjacent `None-True` control to verify timestamp-substitution refusal. [Inherited failure record](https://github.com/Drakosfire/DungeonMindBuddy/pull/6233)

The earlier ordinary Plan body comparison through #6233 went from **10 to one** full Turn decode through `authorize_native_writer`, from **297 to 351** SELECT tags, and held **26 commits and zero full Turn copies** across the same measured claim-fence operations. The four Jev inputs, 4,556-byte writer packet and two ordered source proofs matched. At that revision, the remaining decode was initial intent authorization. Eight early checkpoint operations each added six SELECTs. The saved work comes from avoiding full inline execution writes and reloads, with checkpoint guards and acknowledgements accounting for extra statements. Body batching uses one API call for two bodies. That local pair reached writer-ready in **599 ms** with singles and **622 ms** with the batch. Use serving Core and the [production acceptance matrix](#3-qualify-the-deployed-result) to qualify user wait. [Retained scope and measurements](../Reports/evidence/shared-retrieval-held-composition.json)

The earlier #6227 Graph pair isolated one larger cost. The old inline Graph-start SQL mutation took about 48 ms in both run orders. The full Turn decode took about 1 ms. Disabling JIT in the disposable fixture left the difference. The next Plan claim handoff needs to prove the exact stored receipt, execution and provenance without pushing the same work into claim. Use combined claim-to-intent timings and operation counts to evaluate it.

[#6228](https://github.com/Drakosfire/DungeonMindBuddy/pull/6228) removes a repeated execution binding in the Graph-need result callback. The fixed writer-off pairs checked the seven-event prefix and eight-event result once each. The earlier path checked the eight-event result twice. Four exact Jev requests, ordered Graph evidence, the 3,991-byte writer packet, full Turn decodes, SELECTs, and commits matched within each pair. Ten checks passed on held integration tree `50a3746b600c9105a861669379e9d52dfd1e903a`. In a separate rolled-back diagnostic on the main-based draft, PostgreSQL attributed **50.012 ms of a 50.324 ms Graph-need result UPDATE** to `turn_graph_validate_update`. Use that result to prioritize moving this write through the existing suffix owner. Preserve the final-row guard and use the existing checkpoint finish path before inline clarification completion if checkpoint admission moves earlier. [Turn Graph write guard](../../src/application_state/migrations/versions/20261123_0195_turn_graph_write_guards.py) · [Checkpoint finish owner](../../src/application_state/agent_conversation/repository.py)

The earlier ordinary Plan fixture ran test-only refusal and inspection calls inside the selected Graph append spans. The clean [#6221 comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/6221) found zero full Turn decodes in the actual grant and observation, with one full copy in each. Use the clean scopes when ranking post-selection work.

<a id="high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory"></a>

### Keep live retrieval state in memory across remaining handoffs

Carry the typed, admitted state through the shared retrieval path while the active attempt can prove that it is current. Remove duplicate passes before carrying their outputs forward. Use [#5778](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778) for measured handoffs across Build, Plan and Play until the design's reconstruction criteria are met. [State ownership and recovery](../Design/DECISION-action-and-retrieval.md#keep-the-admitted-prefix-in-memory-between-steps)

**Restore proven removals first.** Start from the retained performance wins and follow the ordinary serving callers. Prioritize any returned JSON round trip, full-prefix reload, or duplicate proof, catalog construction, or storage operation that a previous slice already removed. Confirm the present caller and the earlier ownership proof, then delete the duplicate at the shared owner. Carry typed state within the active claim when that same proof still holds. Record which prior change supplied the proof and how the current regression check reaches the route. [Retained work removals](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins)

For a mechanical restoration, use a short matched writer-off check for exact packets, evidence and work counts, a targeted check for the relevant failure boundary, and one ordinary signed-in check per affected route. Repeat only when a named result would change the decision. Reserve the full cohort for changed retrieval decisions and final serving acceptance.

The first reuse slice, #5797, is live. The Build recap carried the committed response into both selection recordings, with **zero full Turn decodes** and **21 SELECT tags each** versus 23 in the prior trace. Both still committed once per recording. Total selection wait was almost equal, and the prior recap reached verified writer-ready faster (**37.727 s** versus **68.693 s**, both on the POST clock). Keep both live receipts and the fixed-input proof of the work removed. [Matched checks and production intervals](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-committed-response-into-selection)

1. **Shared writer binding deletions are live.** #5800 reuses the prefix binding across work and evidence projection. #5802 binds the prospective authorized execution once and passes it to packet verification and persistence. The fixed pairs kept exact writer packets and work counts. Treat the earlier **6.302 s** as a verifier envelope and retain the faster and slower live witnesses. [Deployed evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-complete-writer-execution-once)
2. **The writer work handoff is live.** #5804 carries the composed digest through the SDK callback while the work basis still matches and leaves exact packet proof with App. The Build recap's commitment span went from **580.8 ms to 0.1 ms**. The same question reached writer-ready **8.996 s later**, with longer wait before composition and during client setup. [Matched comparison and production partition](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-composed-writer-work)
3. **The guarded checkpoint at writer admission is live.** #5807 removed one full decode and three SELECTs in the signed-in source and anchor controls. A first source run renewed its claim after final selection and took ordinary durable load. The fixed writer-off runs removed the same operations with exact packets and showed a small increase in total elapsed time. [Signed-in comparisons and lease fallback](../Reports/REPORT-send-to-saved-reply-observability.md#after-guarding-the-committed-writer-selection)
4. **The direct-source grant handoff is live.** #5809 removed one full Turn decode and two SELECTs from guarded Build observation. Plan and Play reached the shared producer with their existing settlement paths. The three signed-in recaps reopened all ten citations. [Source route and timing evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-direct-source-grant-into-observation)
5. **One admitted proof for the direct-source grant is live.** #5812 removed three full JSON owner passes in matched Build replays and the ordinary signed-in witnesses reopened ten citations. [Grant measurement](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-direct-source-grant-once)
6. **The historical checkpoint removal survives.** [#5511](https://github.com/Drakosfire/DungeonMindBuddy/pull/5511) restored the locked Turn reuse from [#5285](https://github.com/Drakosfire/DungeonMindBuddy/pull/5285). The ordinary private append still passes its admitted Turn to persistence, the Plan session owns its locked Turn, and open callbacks that receive a mutable Turn keep the durable reread.
7. **The writer prefix round trip is gone.** [#5815](https://github.com/Drakosfire/DungeonMindBuddy/pull/5815) removed the extra execution JSON encode and decode before the Build and Play prefix binding. All 13 signed-in citations reopened. The fixed component did less work and live turns took longer. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-decoded-writer-prefix)
8. **The duplicate Build work codec is gone at validated boundaries.** [#5817](https://github.com/Drakosfire/DungeonMindBuddy/pull/5817) removed two extra round trips on the ordinary Build writer path. The exact writer packet and work counts matched. Live Build reopened all four citations. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-bound-build-work-projection)
9. **Shared host composition binds once.** [#5819](https://github.com/Drakosfire/DungeonMindBuddy/pull/5819) removed one binding across Build, Plan and Play with exact fixed packet or composition parity and 13/13 live reopens. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-shared-writer-composition-once)
10. **One source view per navigation operation.** [#5821](https://github.com/Drakosfire/DungeonMindBuddy/pull/5821) removed repeated Turn bindings and extent scans from source offers and selection validation. The matched bytes and 11/11 live reopens survived. Live turns were slower. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-source-navigation-view)
11. **One pinned Core catalog for capture and offers.** [#5828](https://github.com/Drakosfire/DungeonMindBuddy/pull/5828) removed one enumeration in the matched lexical path, with identical Jev and writer bytes and zero anchored enumerations. All 15 signed-in links reopened, including one Play retry after an intervening release. This leaves the large Play lexical capture unexplained. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-sharing-the-pinned-core-source-catalog)

12. **One construction per verified source member.** [#5837](https://github.com/Drakosfire/DungeonMindBuddy/pull/5837) restored #5326 to `main`, preserving body-before-presentation checks. The fixed lexical replay cut three metadata parses per member, with identical member, Jev and writer bytes and zero anchored constructions. [Fixed and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-restoring-one-construction-per-source-member)

13. **Typed Graph assertion validation.** [#5841](https://github.com/Drakosfire/DungeonMindBuddy/pull/5841) restored #5323 while retaining the complete nested proof before compaction. The fixed Plan pair removed the codec with identical saved locators and model requests. The signed-in Graph citation reopened on all three surfaces. The live exact-history receipt warning and timing limits are recorded separately. [Fixed and served evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-restoring-typed-graph-assertion-validation)

14. **One locked owner for selected Graph observation.** [#5846](https://github.com/Drakosfire/DungeonMindBuddy/pull/5846) removed four full Turn codecs in the fixed pending Build observation. Build, Plan and Play share its event constructor. The prospective suffix validation, current claim and access, and exact grant and observation checks remain. [Fixed and serving receipts](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-locked-graph-observation-owner)

15. **Index acquired extents for the current offer pass.** [#4547](https://github.com/Drakosfire/DungeonMindBuddy/pull/4547) kept identical ordered offers on 21 paired calls and kept the Jev and writer hashes on two frozen cases. The wall-clock samples had large outliers. #5821 shared the acquired view but left the per-candidate scan and repeated identity decoding. The restored index uses the exact artifact, revision and body digest and retains enclosure by a single extent, the Plan full-document exception, and Event-only and lexical nominations. It is rebuilt on a new offer pass. [Historical serving branch](https://github.com/Drakosfire/DungeonMindBuddy/commit/da162481350ae3e4000f562fc109555f064f90b7) · [Shared offer producer](../../apps/live_control_server/services/corpus_source_navigation.py)

16. **Bind the lexical search owner once per transaction.** Each of the grant and observation reuses the admitted Build Turn and the joined source settlement. Core I/O remains between independent, current-claim App transactions. A generic callback keeps detached validation. The fixed source pair removed six full Turn codecs with identical ordered evidence and provider inputs, and the anchored control still skipped search. [Design and matched measurements](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-lexical-source-owner-once)

Ship one handoff per PR. Use a fixed-input writer-off comparison with identical Jev requests, ordered source grants and observations, writer-ready bytes and exact citation reopens. Count full-state loads, encodes and validations, storage round trips, bytes transferred and durable commits. Compare dispatch to verified writer-ready against the serving parent. On the ordinary signed-in paths, verify source-required evidence and anchored preparation skips. Verify that a rolled-back suffix stays out of subsequent inputs, an interrupted turn recovers from the committed checkpoint, changed execution invalidates the retained prefix, and lost claim or revoked access refuses admission. Independently review, merge and deploy before taking the next boundary. The full acceptance gates below still apply.

## 3. Qualify the deployed result

Keep retrieval measurements **writer-off** at the verified writer-ready packet. Separately measure Send to first usable reply and Send to saved render through ordinary production turns. Compare with the serving parent and last qualified baseline using matched surfaces, inputs, corpora, models and timing boundaries. Keep failures and slow cases visible. Keep Gold local.

The goal completes when the shared path is live on ordinary Build, Plan, and Play, anchored turns skip fresh preparation, a genuine second hop contributes new evidence used in the reply, and an interrupted attempt recovers from the committed checkpoint. Verify passage-only acquisition and one shared per-recap cap across passages and Graph support on all three routes. The registered writer-off cohort must reach **15/15 writer-ready packets**, cover **72/72 required evidence items**, reopen **every offered citation exactly**, and achieve **median dispatch to verified writer-ready ≤6.54 s**, with six seconds as the target. Report the slowest case and per-case packet bytes, Jev calls, source batches, commits, full Turn decodes, and copies. Link the timing boundaries, deployment receipt, correlated traces, and measured removals.

**Held acceptance checks.** The earlier composition `a4ed412f8157` passed 13
fixed-response controls. The later composition `e2a4806a99f4` passed 12
controls with the #6251 terminal closure changes and the #6239 fixture
correction. Build, Plan, and Play each exercised an anchored preparation skip.
The Plan second-hop reply cited and exactly reopened evidence from the second
ballot. Interrupted checks preserved the Build and Plan grants and exercised
Build restart after final passage settlement and Play reclaim without reposting
an unknown acquisition. Four checks had previously stopped before the passage
read because older test probes rejected the new closure option. The correction
only changes test forwarding. [Exact heads, test nodes and limitations](../Reports/evidence/shared-retrieval-held-composition.json)

Two writer-off turns on `e2a4806a99f4` used the ordinary routes, fixed Jev
responses, and two saved pages plus one selected passage per turn. The Plan
ballot also opened one Graph selection. Each recorded four Jev requests and
zero full Turn copies. Plan decoded once at the durable claim and zero times
from there through writer admission. Build decoded once at the claim and once
at `authorize_pending_build_opening_with_prompt`, then zero times through
writer admission. Draft #6253 moves the no-draft Build opening onto the
shared claim proof. A matched ordinary source turn went from **2 to 1 full
Turn decodes** and **26 to 23 SELECT tags** across claim and authorization.
Both arms recorded two commits, zero full copies, the same four Jev requests,
and an exact match for the ordered evidence and 7,242-byte writer packet.
The changed App scopes took **65.5 to 64.0 ms**. Replaced root and prompt
rollback checks refused Jev admission. [#6253](https://github.com/Drakosfire/DungeonMindBuddy/pull/6253)

Draft #6254 extends the proof to the row committed after working-draft
capture. The matched source-required draft turn removed the capture readback
decode and the opening reload. Claim and opening went from **3 to 1 decodes**
and **34 to 30 SELECT tags**, with two commits and zero full copies in both
arms. The same four Jev requests, ordered evidence, and 7,663-byte writer
packet matched. The changed App scopes took **86.2 to 80.7 ms**. The captured
draft, claim, and trace roll back together if the write changes or fails.
Continue to verify that a replaced post-capture row refuses the opening.
[#6254](https://github.com/Drakosfire/DungeonMindBuddy/pull/6254)
[Operations, evidence digests and packet sizes](../Reports/evidence/shared-retrieval-held-composition.json)

**Initial trace start.** Draft #6255 moves the trace origin into the fresh
shared claim. The matched Build pair removed one commit, two connection
opens, and one SELECT tag, with the exact Jev requests, evidence and writer
packet unchanged. The measured App scopes took **74.53 to 57.30 ms**.
Ordinary Build, Plan and Play each exercise the single commit in focused
checks. Keep prompt capture before SDK entry. Its file registration, guarded
creation, and committed witness serve distinct purposes. [#6255](https://github.com/Drakosfire/DungeonMindBuddy/pull/6255) · [Prompt capture proof](../Design/DECISION-action-and-retrieval.md#app-proof-of-captured-dispatch-bytes)

**Mixed-ballot closure.** The Build ballot listed the passage before its two
pages, and Build settled the pages first. The old inline proof checked the
last listed handle and left conclusion to a separate commit. Draft #6251 uses
the final source body and still proves every selected read under the locked
Rules gate. The matched held Build pair reduced observation plus closure
from **2 to 1 App commits**, **33 to 17 SELECT tags**, and **18.36 to 7.70 ms**.
The four exact Jev inputs, two ordered pages, one passage, and 7,242-byte writer
packet matched. The ordinary test reopens that passage exactly and refuses
closure with an unfulfilled page. Both recovery boundaries passed on the
held composition. Serving latency and cohort coverage remain open.
[#6251](https://github.com/Drakosfire/DungeonMindBuddy/pull/6251) · [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json)

**Q06-scale Build check.** One synthetic ordinary ballot on `dc37f05e2d98`
opened two saved pages, 29 bounded recap passages through direct reads, and
19 exact Worldbuilding sections. The run decoded the Turn once at claim,
with zero full Turn reloads after claim and zero full copies through
writer-ready. The four acquisition commits covered the pages, direct grants,
direct outcomes with the passage grants, and passage outcomes with closure.
The 23,322-byte writer packet contained all 48 source excerpts in durable
observation order, and each excerpt matched its fixture bytes and digest.
This writer-off check uses synthetic material and Core's in-memory adapter.
The retained Q06 corpus and serving latency still need their registered checks.
[Pins, counters, and reproduction](../Reports/evidence/shared-retrieval-held-composition.json)

**Batch term nomination inside the existing recap scope.** Draft #6258
reduced two ordinary Build calls to the PostgreSQL term reader to one and
**6 to 3 SELECTs** inside that reader. The three exact Jev requests, two
ordered passages, and 6,654-byte writer packet matched. Both saved citations
reopened in each arm. The held synthetic Q06-scale turn used **4 direct term
searches instead of 29**. The existing eight-source bound yielded groups with
16, 16, 16 and 10 candidate pins. App counts held and all 48 excerpts
still matched source bytes in durable order. The scale pass took 1.606 s to
writer-ready versus 1.220 s in the earlier independently seeded run. The
fixed PostgreSQL pair proves scoped work removal. Serving elapsed time still
needs a matched comparison. [#6258](https://github.com/Drakosfire/DungeonMindBuddy/pull/6258) · [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json)

**Plan and Play through writer-ready.** The held saved-page Plan path was
closing the checkpoint after intent, which added six full Turn decodes at
the catalog and subsequent work decision. Draft #6259 reuses the existing
Plan opening session. The matched writer-off pair measured **7 to 1 Turn
decodes**, **263 to 276 SELECT tags**, **41 to 42 mutations**, and 37 commit
tags and zero full copies in both arms. The three Jev requests, ordered page
read and 4,155-byte writer packet matched. Saved-page recovery and active
pointer replacement passed. On the combined tree, both source-required and
anchored Plan and Play fixtures used one runtime decode at claim and zero
full copies through writer-ready. Plan's second-hop passage and Play's
selected passage reopened exactly in local replies. The Plan source fixture
separately inspects two durable grants before I/O. Keep those test-only
reads outside the runtime decode totals. Verify the same deployed routes
with production provider timings after the hold. [#6259](https://github.com/Drakosfire/DungeonMindBuddy/pull/6259) · [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json)

**Stop reading Build reviewed-action state on unrelated appends.** The exact
#6259 trace assigned its net 13 extra SELECT tags to outcome writes (+12),
catalog (+6), authorization (+6), intent settlement (−8), and work selection
(−3). These scopes include pointer locks, bounded storage images, marker and
suffix acknowledgement, and removed full-row reads. The same audit found
15 Build reviewed-action reads on both Plan arms. Draft #6260 restricts that
lookup to Build events that use the binding. The matched main pair measured
**253 to 238 SELECT tags** and the held pair **271 to 257**, with identical
Jev requests, saved-page read and 4,155-byte writer packet in both pairs.
The held Turn still decoded only at claim and made zero full copies.
Instrumented end-to-end time was slightly slower in both pairs. Both route
controls and reviewed Build refusal checks passed. [#6260](https://github.com/Drakosfire/DungeonMindBuddy/pull/6260) · [Exact evidence](../Reports/evidence/shared-retrieval-held-composition.json)

**Pinned registered reference.** Isolated ordinary Build on `80a5e9daf38`
reached **15/15 packets, 72/72 evidence items, 3,526 exact reopens, and a
5.101 s median dispatch to writer-ready**. Q02 was slowest at **9.839 s**.
The writer stopped at local transport. Requalify the final serving revision
and preserve the cross-surface, second-hop, and interruption checks.
[Pinned evidence and per-case counts](../Reports/REPORT-retrieval-rebuilds.md#exact-head-cohort-reached-7272-at-5101-seconds-median) · [Earlier 53/72 regression](../Reports/REPORT-retrieval-rebuilds.md#current-main-lost-evidence-before-writer-packing)

**Latest shared acceptance evidence.** #6195 measured zero acceptance
decodes on signed-in Build and Plan on its deployed image and Play on the
backend-equivalent navigation successor. Build answered from the saved page.
Play answered from the saved scene with zero fresh source settlements. The
Plan and earlier Play source sends reopened the exact published passage. The
receipt records the lost original Play timing trace and the separately
measured successor control. These checks establish the acceptance work
removed and the affected ordinary routes.
[Production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949)

## Evidence at the pause

The [cross-surface coverage and gate check](../Reports/REPORT-send-to-saved-reply-observability.md#cross-surface-coverage-and-remaining-verification) updates this historical checkpoint. It links all six ordinary controls. The [joined Plan reload](../Reports/evidence/live-plan-joined-reload-7a1e08b7189.json) adds the original Send, the detached worker, recovery reads and the saved DOM on the same reply. Preserve unresolved measurements as limits on the claims they affect.

- **Earlier timing gap.** The signed-in production run covered all six ordinary controls, saved and reopened each reply, and captured interrupted Plan and Play turns. Trace retention dropped some ordinary spans. The later Build replay recorded 32.4 s between the fourth Jev body and the fifth dispatch. Named App spans covered 16.9 s. The other 15.5 s included source work and uncovered host work, including App binding reads outside the retained spans. Use these as historical witnesses when checking final trace coverage. [Cross-surface production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209) · [Later Build replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)
- **Component savings are recorded.** At the pause, `5ef3400eac` was serving. The same Build question recorded 159 fewer SELECTs and 53 fewer explicit read-only commits after the World ownership slice. The replay still took 106.5 s to saved render versus 94.2 s on its serving parent. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46889262363) · [Measured wins](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins)
- **Selected-body batching is prepared for non-recap sources.** #5523 matched all 16 selected Q09 bodies in an earlier fixed-input component comparison. The current port keeps that ordered acquisition for non-recap catalogs while published recaps use their existing bounded passage reads. Keep the historical component timing separate from the ordinary Plan result and the pending serving measurement. [Historical #5523](https://github.com/Drakosfire/DungeonMindBuddy/pull/5523) · [Draft #6225](https://github.com/Drakosfire/DungeonMindBuddy/pull/6225)
- **Earlier writer-off evidence.** The ordinary Build cohort at #5376 reached 15/15 and reopened 3,139 citations, with 70/72 required evidence and a 7.871 s median. Later ordinary Q04 and Q09 captures covered their 12 required items. The [pinned registered reference](#3-qualify-the-deployed-result) records the later full-cohort qualification and the remaining production gates. [Retained comparisons](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory)
