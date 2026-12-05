# Shared retrieval execution roadmap

**Objective 2 is active.** Use the deployed observability study to justify each removal. Close a measurement gap when it could change the decision for the current slice. The [shared retrieval decision](../Design/DECISION-action-and-retrieval.md) governs behavior. The [Buddy product roadmap](ROADMAP-demo.md) owns product sequencing. Use the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md) for historical evidence and qualified wins.

**Top retrieval priority.** [Restore passage-only retrieval and the proven batching work](#2-restore-passage-only-retrieval-and-proven-batching). Start with bounded recap geometry on `main`. This sequence leads the active retrieval goal.

## Goal

Make Buddy's one shared retrieval path fast across ordinary Build, Plan, and Play, with proof from Send through the saved reply. **Install and verify observability first. Then assume every step after Send is pointless latency until it earns its place.** A step earns its place by improving the context packet, enforcing a required invariant, or advancing the reply. Show why the user has to wait for it and use the cheapest equivalent implementation.

Start each slice from freshly fetched `main`. Deliver one focused PR at a time. Verify and independently review each runtime slice, merge it, deploy it, and check the ordinary signed-in route before using it as the next baseline.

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

Use this order for the active goal. For each executable slice, obtain independent review on the exact head, merge, deploy, and verify the affected ordinary route before starting the next. Split an admission slice further if its discovery and acquisition owners need separate PRs. Keep the remaining sequence on the roadmap.

| Order | First useful outcome | Check before advancing |
| --- | --- | --- |
| 1 | **Restore bounded recap geometry** in the shared producer using [#5319](https://github.com/Drakosfire/DungeonMindBuddy/pull/5319) and [#5320](https://github.com/Drakosfire/DungeonMindBuddy/pull/5320). Preserve exact byte ranges and split frontmatter, heading-free text, and played/planned boundaries correctly. | Check representative exact selectors and an ordinary source-required path. Trace whether the Q04 range becomes offerable and preserve citation reopening. Anchored controls still skip fresh preparation. |
| 2 | **Enforce passage-only admission and acquisition.** Recover the Build and Play admission rules in one shared owner. Replace live recap body scans with bounded discovery and exact reads. Keep named and authored recap references as scope for bounded passage selection. Reuse existing exact proofs and qualified Graph evidence. | Zero whole-recap offers, reads, or provider inputs in ordinary Build, Plan, and Play, including reassembly across batches. Bound per-recap and packet bytes. Follow Q04 and Q09 through offer, grant, read and exact writer citation. Show which useful passages survive both nomination limits. Record unresolved evidence as partial. [Retained coverage](../Reports/REPORT-retrieval-rebuilds.md#retained-recap-passages-already-exist-for-the-two-historical-misses) |
| 3 | **Priority · Close the near-whole recap gap.** Apply one per-recap budget before text acquisition across source passages and Graph support in Build, Plan, and Play. Bound how much substantive recap text any single span or the union of spans can expose. [Acceptance cases](#prevent-near-whole-recap-reads) | Replay the known large spans and adjacent ranges. In ordinary turns on all three surfaces, prove that a source read and Graph support cannot each spend a separate allowance against the same recap. Preserve required evidence and exact citation reopening. |
| 4 | **Examine the remaining direct-source reads.** Selected published recap ranges already share an ordered Core scope across source revisions. Consecutive direct source choices share the connection and catalog but still refresh scope per source. Use [#5523](https://github.com/Drakosfire/DungeonMindBuddy/pull/5523) only for remaining repeated work. | For fixed selections, preserve exact ordered citations and the verified prefix on interruption. Count Core reads, App SELECTs and commits, and dispatch-to-ready before choosing the next batch boundary. |
| 5 | **Preserve issued source progress batching.** [#5859](https://github.com/Drakosfire/DungeonMindBuddy/pull/5859) restored the queued append after each committed grant group. | The fixed pair kept exact writer bytes and reduced progress commits from nine to four and SELECTs from 36 to 16. The signed-in Build control recorded two queued reads and their completions, and reopened both citations. [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5859#issuecomment-7400404083) |

### Prevent near-whole recap reads

Take this as the next passage-acquisition slice, ahead of further direct-read
tuning. A signed-in Build turn (`bec1d7df-8495-4085-b99d-ad5030a09018`) sent
37 passages from 23 recap revisions. Longmont C1 Session 16 returned 5,674 of
5,954 bytes in one passage. Session 14 returned 7,072 of 7,471 bytes across two
adjacent passages. No result used a full-document selector. The current cap
compares transferred bytes with the stored document length, so a range that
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

Production publication added 34 exact ranges across the 48 recap sources,
raising the searchable catalogue from 464 to 498. Each new range and its
original citation reopened, and a second plan found zero publishable additions
with two collisions still unresolved. The earlier compatibility check found
literal matches for all three known publication gaps. Verify ordinary passage
and writer admission under the cap separately. [Production readback](https://github.com/Drakosfire/DungeonMindBuddy/pull/5939#issuecomment-7424171103)

The rare-name shortlist change is live. Keep chronological priority first and
use the name rule if the passages eligible under the current reservation still
exceed the 32-range shortlist. The held Q07 comparison recovered two of three
missing intervals. The normal-writer production check exercised the shortlist
and reopened its published citations. The full writer-off cohort and the
remaining broad-source ranking and coverage checks remain open. [Serving evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5945#issuecomment-7424953437)

The candidate automatic reader limits each range and the union of admitted ranges to
the lesser of 4 KiB and 80% of the authenticated substantive byte extent. It
refuses frontmatter and keeps the separate rule that sum of transferred bytes
must stay below the exact stored body length. It checks the loaded metadata
before reserving transfer. Nomination can prefer the next highest-ranked pin
that fits without making another text read. Current source selection and Graph
support share that reservation within the attempt, including authored Graph
references. The ordinary Plan reclaim exception ends at the acknowledged
pre-opening prefix, before any source or Graph support grant.

Explicit recap attachments still need bounded admission. Build and Plan's
authored source reader opens the full stored body to derive the original
section selector. Play has a separate pre-claim reader that also opens the
body during recovery. These explicit source reads bypass the automatic
allowance. The stored section ID binds the original global line geometry.
An exact published passage has a different selector and can split that
section. Require an authenticated match or fresh exact selection before
reserving and opening the bounded range. Test pre-transfer refusal for an
unsupported recap selector, exact recovery and non-recap behavior. Saved
citation opening remains its own viewer route. [Build and Plan owner](../../apps/live_control_server/services/native_authored_references.py#L18) · [Play owner](../../apps/live_control_server/services/native_play_graph_owner.py#L37) · [Selector derivation](../../src/application_state/agent_conversation/native_source_catalog.py#L62)

The integrated ordinary Build run at `70eefc4da326` passed the automatic
cap and verified **72/72 required items** with **3,570 exact reopens**.
Its **9.795 s** median missed the **6.54 s** gate. Keep the evidence wins
while resolving the latency shortfall and qualifying the signed-in routes.
[Integrated comparison](../Reports/REPORT-retrieval-rebuilds.md#the-integrated-recap-candidate-recovered-all-evidence-and-missed-the-speed-gate)

Replay of the old ordered acquisition ledgers admitted 252 of 301 ranges in
Q04 and 176 of 232 in Q09. Transferred bytes would have fallen from 207,520 to
148,802 and 214,896 to 129,852. Q09's aggregate counter recorded 233 range
events and the replay had 232 ordered records. The replay held the old
geometry and choices fixed. It measures the rule's effect on those requests.
It cannot establish the narrower proofs' selection, evidence coverage, or
ordinary latency. [Retained acquisition capture](../Reports/REPORT-retrieval-rebuilds.md#compute-literal-passage-terms-at-publication)

Qualify the Session 16 single span, the Session 14 adjacent ranges, and a mixed
source-and-Graph case where either path alone fits and their union exceeds the
limit. Verify exact surviving citations, the existing Q04/Q09 evidence checks,
and the writer-ready packet on ordinary Build, Plan, and Play. Anchored controls
still skip fresh acquisition. Keep the full writer-off cohort gate.

The first capped writer-off candidate passed the range invariant and reopened
594 citations. Q04 stayed at 4/4 and Q09 fell from 8/8 to 6/8. Both misses
were absent before the writer received the packet. The revised route window
restored 12/12 with 636 exact reopens on the same pinned evaluator. Q09 spent
20.123 s to writer-ready in that run. The retained pass established that an
already-covered range should stay eligible after the physical allowance is
exhausted. The corrected head kept 12/12 with 575 exact reopens and used the
existing successful-batch finish on both cases. Q04 reached verified
writer-ready in 11.572 s and Q09 in 8.015 s. Qualify the changed admission
against the registered cohort and verify the ordinary signed-in surfaces.
[Ordinary Build qualification and timing](../Reports/REPORT-retrieval-rebuilds.md#reused-bytes-must-remain-available-when-new-transfer-is-exhausted)

The registered Build run of [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924)
failed qualification. Nine packets were ready, with 27 of their 41 required
items and 2,651 exact reopens. The median of those nine was 11.585 s. Q10
failed source selection before acquisition and the harness left five cases
unrun. Keep the shared cap and exact capture reuse in the draft. The exact
lexical replay found five exclusions from prior transfers, five from the
32-passage shortlist, and three from existing exact proofs that the publisher
skipped without making them searchable. Correct the publication omission in
one prerequisite slice. The held reverse-order check recovered lexical
intervals while rejecting some exact Graph supports. Qualify both proof sets
before changing allocation. Q09 lost
verified support at Build's final relevance vote after a
non-passage read triggered that vote. Use the retained frame and packet-size
comparison to qualify the narrowest safe alternative.
[Failed run and remaining checks](../Reports/REPORT-retrieval-rebuilds.md#registered-build-run-failed-coverage-and-latency-qualification)
[Exact lexical replay](../Reports/REPORT-retrieval-rebuilds.md#exact-lexical-replay-locates-thirteen-missing-intervals)

The mixed-ballot ordering draft of [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924)
exercised the new path in three ordinary Build turns. It gained five required
items and lost two. The inferred episode shortlist correction recovered the
lost Q06 item and preserved all previously covered Q06 required items, with
407 exact reopens and 19.870 s to writer-ready. Q08's first acquisition ballot
was byte-identical across both runs. Its differing Graph choices excluded
the three covering assertions before the cap ran. The Build scope fix on
`main` reached Q10 writer-ready with 5/6 required items. The rebased cap
recovered Q08 at 5/5 and fell to 3/6 on Q10. Q10's first three lexical
transfers left too little of that recap's allowance for one passage carrying
two required items. A bounded subset of the retained ranges fits with the
missing passage. Keep the cap draft held and test the order and timing of
lexical transfers before changing the limit. The remaining Q06 evidence
and full serving cohort still have to qualify.
[Contended shortlist retest](../Reports/REPORT-retrieval-rebuilds.md#smaller-contended-ranges-restored-q10-coverage)

The shorter-first retest preserved existing chronology and rare-name
priority. It restored Q10 to 5/6 and held Q08 at 5/5. The fixed Q10 replay
found a covering 635-byte proof at rank 188 of 215 before the 32-slot
shortlist. It fits alongside the exact recorded reads under the current
cap. The later direct read reused a different slice from the same source.
Use fixed ranks and exact witness coverage to compare slot allocation
before trialing a new ranker. Moving App's existing score earlier left Q10
outside the shortlist and gained no Q07 witness beyond the existing
rare-name rule. The retained Build ballots used zero unopened prose
previews, while 181 of 214 captures later had same-pin source observations.
Evaluate delayed transfer and App re-scoring as separate optimizations once
the cap case is resolved.
[Q10 shortlist parity](../Reports/REPORT-retrieval-rebuilds.md#q10s-last-item-fell-outside-the-lexical-shortlist)

The retained #5376 Q10 packet reached 6/6 from an exact 4,110-byte section.
The current publisher splits it into five matches and the shared cap
refuses the parent. A 3,829-byte complete-line prefix preserves the six
term matches and all six required ranges within the existing cap. Qualify
that publication and nomination path before replacing the shortlist ranker.
The earlier ordinary Q07 draft reached 3/4. Its historical 4/4 packet had
bounded prefixes covering all four required ranges. The same-ballot
verification below records which exact ranges reached the new packet.
[Historical section and bounded prefix](../Reports/REPORT-retrieval-rebuilds.md#the-earlier-q10-result-used-one-larger-exact-section)
[Ordinary Q07 comparison](../Reports/REPORT-retrieval-rebuilds.md#ordinary-q07-retained-the-two-additional-ranges)

The provider-free Core replay published and verified nine bounded prefixes.
Priority restores lexical availability on Q07 and Q10 and still drops two
Q09 items before the shortlist. Trace the metadata workload separately from
prose transfer. Qualify the Q09 control with its original presearch reads
and keep the existing caps on actual reads. Accept a successor only after
same-corpus coverage and cost checks across the retained controls.
[Published prefix result](../Reports/REPORT-retrieval-rebuilds.md#published-prefixes-expose-a-core-term-scheduling-regression)

The independent metadata bound restored old Q09 scans and lexical
coverage, and the resulting shortlist lost evidence on other controls.
Keep the existing index. In the cap draft, use a slot that would be
refused at transfer for an adjacent same-revision match. The edited owner
preserved all original opens in six held cases and recovered the last Q10
range in the same batch. Ordinary Q10 verified the range in a 6/6 writer
packet and reopened all seven citations. Its five Jev calls and four source
groups matched the earlier turn. Q07 reached 4/4 on the new draft by opening
the adjacent 834-byte passage through the direct grant and admitting the
cached 938-byte section through Jev's exact body choice in the same ballot.
Both citations reopened. Q06 kept its existing 5/8 and spent 25.033 s to
writer-ready after nine Jev calls. Both runs used the older 464-passage
publication. At 498 passages, source-level term prevalence and inferred
window tie-breaking recover the lost Q06 and Q10 lexical coverage in the
fixed comparison. An ordinary Build run now carried the repaired exact
591-byte passage to the writer and improved Q06 to 6/8 in 19.052 s. Q10
held 6/6 in 9.186 s. All 419 citations reopened. Resolve the last two Q06
items at the direct-choice and same-revision Graph allocation boundaries.
One covering passage fits and the other exceeds the remaining substantive
allowance by 71 bytes. The next isolated publication kept those limits
and preserved 498 primary pins while adding 160 adjacent proofs.
Ordinary writer-off Build reached Q06 8/8 and Q10 6/6 with 419 exact
reopens. The two recovered Q06 items came from 703- and 538-byte direct
passages. Verified writer-ready took 17.338 s and 8.564 s respectively.
Fresh Jev choices prevent attributing the timing difference to the fallback.
[Adjacent publication and ordinary coverage](../Reports/REPORT-retrieval-rebuilds.md#ordinary-build-recovered-both-missing-q06-passages)

The subsequent registered cohort at `efe95ccf32de` failed both acceptance
targets. It reached 15/15 writer packets and 3,255 exact reopens, with 61/72
required items and 9.355 s median to writer-ready. Keep #5924 in draft.
Use the retained Q03 and Q15 reads to distinguish the upstream nomination
and transfer exclusions. Separately trace the authenticated final writer
ballot. It excluded a covering direct observation in Q06 and another in Q15.
Preserve the recap cap and the exact reopen path. Rank overhead by disjoint
wait. Retained App storage exceeds Jev transport and result handling in
all 15 cases. The serving and signed-in gates remain open.
[Registered coverage and latency](../Reports/REPORT-retrieval-rebuilds.md#the-registered-cap-candidate-missed-coverage-and-latency)

Whole worldbuilding observations explain all eight extra final Build ballots
in the registered run. Holding Graph and the rest of the packet fixed, a
bounded-body projection fit all eight and recovered both observed-but-omitted
items. Compare bounded automatic acquisition at the shared source owner
while preserving explicit source decisions. The measured final-ballot
intervals leave a separate broad latency gap. Find the repeated locked
loads and codecs in SDK entry and outcome settlement using the same
acknowledged prefix, access and expiry probes.
[Whole-article and writer boundary](../Reports/REPORT-retrieval-rebuilds.md#whole-non-recap-reads-triggered-the-extra-writer-ballots)

Start whole-source offer qualification after lexical settlement. Five of
six registered post-search whole reads had proper same-revision sections
on the authenticated ballot. Four were later discarded. Use Q15 as the
redundant-read case and Q16 as the wider-support control. Keep the
explicit and fallback full-source paths and qualify recovery from an
acknowledged mixed batch. The five earlier whole reads need their own
pre-search comparison. [Exact offers and phase cost](../Reports/REPORT-retrieval-rebuilds.md#distinguish-whole-article-offer-timing-from-writer-selection)

The focused Q03 correction reached ordinary Build writer-ready with 5/5
required items and 290 exact reopens in 9.552 s. The 3,360-byte passage
accounts for all three recovered items. Exact reconstruction of the
registered catalogs locates five other upstream items outside the shortlist
and Q14 at the term nomination boundary. Keep the cap and the focused
correction. The remaining cases and latency gate still hold the draft.
[Q03 mechanism and ordinary receipt](../Reports/REPORT-retrieval-rebuilds.md#a-shorter-leading-range-blocked-all-three-q03-items)

The explicit-session cutoff correction put the exact 616-byte Q15 passage
back into the ordinary writer packet. Overall Q15 coverage still fell from
6/9 to 5/9. The held offer projection traced the lost item's catalogued
match to a keyword override of the explicit session-window hint. Use
the offer and omission receipts before changing nomination again.
The observed 4.203 s difference came with different Jev decisions and App
work. [Q15 ordinary receipt](../Reports/REPORT-retrieval-rebuilds.md#ordinary-q15-recovered-the-passage-and-lost-coverage-at-selection)

[Refused-slot result](../Reports/REPORT-retrieval-rebuilds.md#reuse-a-slot-the-recap-budget-would-refuse)
[Ordinary Q10 receipt](../Reports/REPORT-retrieval-rebuilds.md#ordinary-q10-reached-all-six-required-items-after-refill)
[Ordinary Q06 and Q07 verification](../Reports/REPORT-retrieval-rebuilds.md#reuse-a-direct-slot-when-the-cached-section-is-already-selected)
[Q06 publication basis and extra decision](../Reports/REPORT-retrieval-rebuilds.md#q06-qualification-reused-the-catalogue-before-the-production-repair)
[Repaired catalogue shortlist comparison](../Reports/REPORT-retrieval-rebuilds.md#the-repaired-catalogue-exposed-a-shortlist-regression)
[Ordinary Q06 and Q10 shortlist result](../Reports/REPORT-retrieval-rebuilds.md#shortlist-source-prevalence-recovered-the-repaired-catalogue-losses)
[Offer audit](../Reports/REPORT-retrieval-rebuilds.md#unopened-offers-in-the-retained-build-ballots-carry-no-prose)
[Ordinary comparison and next checks](../Reports/REPORT-retrieval-rebuilds.md#moving-selected-lexical-search-ahead-of-graph-reads)
[Ordinary Q06 correction](../Reports/REPORT-retrieval-rebuilds.md#q06-carried-the-recovered-passage-into-its-writer-packet)
[Q08 exact ballot and projected grant](../Reports/REPORT-retrieval-rebuilds.md#q08-changed-selection-on-the-same-first-ballot)
[Q10 source routing](../Reports/REPORT-retrieval-rebuilds.md#q10-passed-source-routing-on-main)
[Rebased Q08 and Q10](../Reports/REPORT-retrieval-rebuilds.md#the-rebased-cap-passed-q08-and-lost-two-q10-items)

Passage-only acquisition and the current raw-byte cap are live. The isolated
Q04/Q09 qualification reached 12/12 evidence items and 722 exact reopens
with the writer off. A later signed-in named recap check exposed direct
ranking's redundant transfers. [#5892](https://github.com/Drakosfire/DungeonMindBuddy/pull/5892)
returned the named quote and its exact citation across all three surfaces
by ranking published terms before opening prose. [#5894](https://github.com/Drakosfire/DungeonMindBuddy/pull/5894)
removed the final Jev ballot for a bounded draft-bound Build discussion.
The live writer request was byte-identical. The fixed check removed nine
commits and 98 SELECT tags before writer-ready. [#5896](https://github.com/Drakosfire/DungeonMindBuddy/pull/5896)
then removed a locked reload, one Turn decode and three SELECT tags from
Build claim. After closing the near-whole recap gap, prioritize the remaining
measured opening and direct materialization costs. The full writer-off cohort
still has to qualify the serving candidate.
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

If an external dependency holds a passage slice, record the exact gate and continue with the first independent slice in this sequence. Return to the held slice when it clears. Keep broader state-reuse and incidental latency work behind this restoration sequence. [Decision and verification boundaries](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps) · [Benchmarks and surviving mechanisms](../Reports/REPORT-retrieval-rebuilds.md#serving-branch-recovery-sweep)

Use the [ordinary retrieval decision table](../Design/DECISION-action-and-retrieval.md#ordinary-retrieval-decision-table) to follow the anchored and source-required routes, find the measured owner of each step, and identify what still needs a matched check. The table links the surviving production wins and the open writer-off cohort and second-hop gates.

Use the completed [locked selected-source batch closure](../Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure) as a comparison example. After restoration, pick subsequent slices by measured foreground wait, frequency and removable complexity. For mechanical changes hold selected work fixed and count reads, scans, validations, SQL statements, writes, commits, acknowledgements, and model calls. Preserve exact packet and citation output. Have an independent Codex subagent challenge both what the slice removes and what it retains. Record the challenge and disposition in the PR.

Delete unearned work. Reuse still-valid proofs and relevant evidence. Batch or overlap necessary work. Use warming, client staging, or background execution when the comparison shows lower user wait and preserves access, freshness, and recovery. Measure misses, invalidation, and contention for background work. Keep anchored turns free of fresh acquisition and keep source preparation shared across all three surfaces. Record the measured win, preserved invariants, and regression check in the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins).

### High priority after redundant work removal — keep live retrieval state in memory

**Next design priority after the restoration sequence.** Carry the typed, admitted state through the shared retrieval path while the active attempt can prove that it is current. Remove duplicate passes before carrying their outputs forward. Use [#5778](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778) for measured handoffs across Build, Plan and Play until the design's reconstruction criteria are met. [State ownership and recovery](../Design/DECISION-action-and-retrieval.md#keep-the-admitted-prefix-in-memory-between-steps)

Pending Build still reconstructs its Turn a second time between ballot
construction and dispatch authorization. The replay of Q06's six held
prefixes reduced CPU time by about 257 ms. Keep locked App authorization and
prove the unchanged request and refusal boundaries before editing this
shared dispatch owner. Check Plan and Play for the same duplicate first.
[Q06 dispatch evidence](../Reports/REPORT-retrieval-rebuilds.md#reuse-the-scope-already-checked-at-ballot-construction)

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

The goal completes when the shared path is live on Build, Plan and Play, anchored turns skip fresh acquisition, and a genuine second hop adds used evidence. The registered cohort must reach **15/15 writer-ready packets**, cover **72/72 required evidence items**, reopen **every offered citation exactly**, and achieve **median dispatch to verified writer-ready ≤6.54 s**, with six seconds as the target. Report the slowest case, per-case packet size, Jev calls, source batches, durable commits, and the timing boundary. Link the deployment receipt, correlated traces, and measured removals from the shared design.

## Evidence at the pause

The [cross-surface coverage and gate check](../Reports/REPORT-send-to-saved-reply-observability.md#cross-surface-coverage-and-remaining-verification) updates this historical checkpoint. It links all six ordinary controls. The [joined Plan reload](../Reports/evidence/live-plan-joined-reload-7a1e08b7189.json) adds the original Send, the detached worker, recovery reads and the saved DOM on the same reply. Preserve unresolved measurements as limits on the claims they affect.

- **Objective 1 remains open.** The earlier signed-in production run covered all six ordinary controls, saved and reopened each reply, and captured interrupted Plan and Play turns. Its trace retention dropped some ordinary spans. The later Build replay exposes a 32.4 s interval between the fourth Jev body and the fifth dispatch. Named App spans cover 16.9 s. The 15.5 s outside those spans includes source work and uncovered host work. Even App binding reads can occur outside these spans. The first ledger should reconcile this interval, then check the matching boundaries on Plan and Play. [Cross-surface production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209) · [Later Build replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)
- **Component savings are recorded.** At the pause, `5ef3400eac` was serving. The same Build question recorded 159 fewer SELECTs and 53 fewer explicit read-only commits after the World ownership slice. The replay still took 106.5 s to saved render versus 94.2 s on its serving parent. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46889262363) · [Measured wins](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins)
- **Selected-body batching is held at review.** The open PR matched all 16 selected Q09 bodies in a fixed-input component comparison. Reassess its current code and matched route evidence before selecting it as a slice. [#5523](https://github.com/Drakosfire/DungeonMindBuddy/pull/5523)
- **The full writer-off gate remains open.** The retained ordinary Build cohort at #5376 reached 15/15 and reopened 3,139 citations, with 70/72 required evidence and a 7.871 s median. Later ordinary Q04 and Q09 captures covered their 12 required items. Their two-case scope leaves cohort-wide coverage and latency open. [Retained comparisons](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory)
