# Shared retrieval execution roadmap

**Objective 2 is active.** Use the deployed observability study to justify each removal. Close a measurement gap when it could change the decision for the current slice. The [shared retrieval decision](../Design/DECISION-action-and-retrieval.md) governs behavior. The [Buddy product roadmap](ROADMAP-demo.md) owns product sequencing. Use the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md) for historical evidence and qualified wins.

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

## 2. Remove one measured bottleneck per PR

Use the [ordinary retrieval decision table](../Design/DECISION-action-and-retrieval.md#ordinary-retrieval-decision-table) to follow the anchored and source-required routes, find the measured owner of each step, and identify what still needs a matched check. The table links the surviving production wins and the open writer-off cohort and second-hop gates.

Start with the [locked selected-source batch closure](../Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure). Pick subsequent slices by measured foreground wait, frequency and removable complexity. Hold selected work fixed and count reads, scans, validations, SQL statements, writes, commits, acknowledgements, and model calls. Preserve exact packet and citation output. Have an independent Codex subagent challenge both what the slice removes and what it retains. Record the challenge and disposition in the PR.

Delete unearned work. Reuse still-valid proofs and relevant evidence. Batch or overlap necessary work. Use warming, client staging, or background execution when the comparison shows lower user wait and preserves access, freshness, and recovery. Measure misses, invalidation, and contention for background work. Keep anchored turns free of fresh acquisition and keep source preparation shared across all three surfaces. Record the measured win, preserved invariants, and regression check in the [retrieval audit](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins).

### High priority after redundant work removal — keep live retrieval state in memory

[#5778](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778) tracks the next handoff. Its first slice, #5797, is live. The Build recap carried the committed response into both selection recordings, with **zero full Turn decodes** and **21 SELECT tags each** versus 23 in the prior trace. Both still committed once per recording. Total selection wait was almost equal, and the prior recap reached verified writer-ready faster (**37.727 s** versus **68.693 s**, both on the POST clock). Keep both live receipts and the fixed-input proof of the work removed. [Matched checks and production intervals](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-committed-response-into-selection)

1. **Shared writer binding deletions are live.** #5800 reuses the prefix binding across work and evidence projection. #5802 binds the prospective authorized execution once and passes it to packet verification and persistence. The fixed pairs kept exact writer packets and work counts. Treat the earlier **6.302 s** as a verifier envelope and retain the faster and slower live witnesses. [Deployed evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-binding-the-complete-writer-execution-once)
2. **The writer work handoff is live.** #5804 carries the composed digest through the SDK callback while the work basis still matches and leaves exact packet proof with App. The Build recap's commitment span went from **580.8 ms to 0.1 ms**. The same question reached writer-ready **8.996 s later**, with longer wait before composition and during client setup. [Matched comparison and production partition](../Reports/REPORT-send-to-saved-reply-observability.md#after-carrying-the-composed-writer-work)
3. **Take the guarded checkpoint at writer admission next.** In both signed-in Build controls the final pre-writer commit was `record_pending_build_writer_selection`. Compare retaining its acknowledged image with loading and decoding the committed Turn in writer admission. The new source witness recorded **208.428 ms** in locked decode and validation. Reuse the existing guard and one-shot claim ownership. Read current Rules under lock, preserve exact access and claim checks, and discard the image on lease advancement or a changed attempt. Refuse storage drift discovered under the same checkpoint. Measure staging and guard costs as well as the work removed. [State and recovery decision](../Design/DECISION-action-and-retrieval.md#keep-the-admitted-prefix-in-memory-between-steps)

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
