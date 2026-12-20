# How Buddy lost qualified retrieval gains

The original audit compared main at `355115ab34` through December 1, 2026. Later sections track the recovered optimizations and the exact release that passed production qualification. Release, ordinary route, selected evidence and timing boundary are part of every performance claim.

The December 3 [serving-branch recovery sweep](#serving-branch-recovery-sweep) compares a newer main revision with the old serving line and identifies the work still worth recovering. The [shared design now requires passage-only recap retrieval](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps).

**The shared release qualified and shipped.** The exact production revision `1ab882dd906` verified 15/15 packets and 72/72 required items, reopened 3,629 citations, and reached writer-ready in 5.016 s median with zero whole or over-cap recaps. Six signed-in Sends reached the shared path in Build and Adventure Prep and Run. The three anchors used one Jev call each and skipped retrieval preparation and ballots. [Qualified release and production proof](#qualified-release-and-production-proof)

**Two faster candidates failed coverage.** The first integrated tree reached 70/72 at 5.057 s median and the mixed opening tree reached 71/72 at 4.690 s. Both stayed off production. Fixing redundant passage transfer under Q15's physical cap recovered the last missing item. The fixed-cap replay isolates that mechanism. The live before-and-after timing is mixed. [Integrated qualification and first divergences](#integrated-demolition-qualification)

**Earlier Plan and Build runs qualified different evidence contracts.** On main at #5214, ordinary Plan delivered 72/72 required items, reopened 2,786 citations and reached writer-ready in 5.85 s median. The ordinary Build cohort at #5376 delivered 70/72, reopened all 3,139 citations and took 7.87 s. The two lost items have different causes. Q04's adjacent paragraph received no offer. Q09's relevant section appeared on ten ballots and received no read. The historical Plan writer received entire recaps, including those witnesses. Faster appends alone cannot supply either passage. These are observations on different surface contracts, not the effect size of switching drivers. [Historical/current evidence contract and exact misses](https://github.com/Drakosfire/DungeonMindBuddy/blob/4f13806541/Docs/Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md)

**A shared loop was delivered before a shared execution record or offer policy.** #5115 extracted a loop in a four-file diff. It still passed two different advance/dispatch implementations into it. #5216 actually deleted the settled pending Build driver. #5227 moved fresh Build admission after a series of reader PRs. Even on the serving line a Build adapter could enter the shared driver with no lexical observation and offer the full catalog. The equivalent Plan request arrived with ranked sections. Count shared behavior at the first offer, grant, commit and writer projection. Counting shared classes hid the divergence. [Loop extraction](https://github.com/Drakosfire/DungeonMindBuddy/commit/4d54406d83) · [deleted implementation and replacement](https://github.com/Drakosfire/DungeonMindBuddy/commit/8b08741a59) · [ordinary admission diff](https://github.com/Drakosfire/DungeonMindBuddy/commit/4dc45cd1aa)

**Some rework protected data. Some repeated already measured work.** A suffix cannot become visible before old workers and rollback can read it. That justifies reader-first releases and separate grants and observations around external I/O. It does not require rebuilding an already proven prefix for every append, reloading a row already locked, or rebuilding a ballot after it has been acknowledged. Successors repeatedly started from a serving parent with different code, or optimized storage while leaving the caller's full-history codec in place. A test of final bytes can pass in both implementations. [First storage contract](../Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md) · [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/5241) · [acknowledged ballot reuse](https://github.com/Drakosfire/DungeonMindBuddy/pull/5376)

**December 6 main missed the evidence gate.** That revision reached 53/72 required items at a 9.248 s median. The held bounded run reached 72/72. Q06 lost six witnesses before writer packing. [Current-main cohort and first divergence](#current-main-lost-evidence-before-writer-packing)

## Reconstruction

| Period and authority | What actually moved | Evidence and limit |
|---|---|---|
| Spring through November 7 | May sentence routing tested source-aligned breadcrumbs. C1S1 scored 14/16, C1S2 15/15, C1S3 12/13 and C1S13 exposed alias/roster and hierarchy weaknesses. RulesIngestion had already encountered a BM25 candidate-budget wiring error. November's ingestion acceptance concerned the underlying source inventory. | No ordinary Buddy retrieval SLA follows from ingestion, rank metrics or sentence routing. [Historical index with original experiments](REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md) |
| November 2–8, native source selection | #2030 selected source bodies before writing, #2031 enforced selector budgets, #2183 supplied a separate Build dialogue. #2261 and #2269 removed redundant reconstruction, #2271 a duplicate trace write, #2285 optimized acknowledgment. #2265 eliminated duplicate SQL predicates while preserving historical branches and anti-downgrade checks. | On retained Q15 four predicates cost 124.284 ms versus 22.052 ms for the exact native predicate. The November 9 paired API/UI deployment recorded API `d8174ba9`, UI `0e984f79`, schema 0141. This qualifies technical delivery of that slice only. [Predicate, mutation and delivery receipt](../Plans/HANDOFF-RETRIEVAL-native-storage-check-owner.md) |
| November 9, original Plan speed campaign | #2290 gave native JSON a storage owner, #2297 targeted append, #2304 reused admitted execution in one session. #2317 discovered sections, #2321 let a successful final selection close without another Jev finish, #2322 combined opening work with the first read plan. #2323 captured jointly selected same-source extents once. | Matched 15 questions, all 72 items in both #2321/#2322 runs. Jev calls 48→30, input tokens 218,967→206,994, prepared bytes 1,717,843→1,738,829. Start→ready median 6.911→6.541 s, maximum 15.026→13.197 s. Accepted→ready 5.726→5.380 s. Five cases under six seconds. #2323 first run failed to exercise the change, corrected run 6.375 s, 72/72. These runs used TypeSafe jev-1.14.0 with writer off. The records do not identify Astra as the model serving retrieval or establish the identity of the development agent. [Opening contract](../Plans/HANDOFF-RETRIEVAL-opening-batch.md) · [same-source contract](../Plans/HANDOFF-RETRIEVAL-selected-source-admission.md) |
| Writer context and source boundaries | #2329 held context fixed to taste writers using native structured output. #3673 instead froze the measured Jev loop and cleaned the evidence presented to the actual Plan writer. #4254 reused a Plan writer projection. A schema-valid writer result, a shorter packet, and a reopened source are three distinct outcomes. | #3673: 25 turns, 85/85 citations, 33/33 D witnesses. Seven comparable pairs: median authorization 10.28→5.83 s and input 33,073→11,335 tokens. D01 worsened 8.50→15.79 s and 13,117→28,990 tokens. #2329 recorded two timeouts among nine attempts. [Writer context PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/3673) · [frozen tasting](https://github.com/Drakosfire/DungeonMindBuddy/pull/2329) |
| November 22, durable Plan checkpoints | #4426 wrote only newly admitted events and committed ordered suffixes. Recovery reconstructs the sequence. Terminal and writer transitions settle it under the claim lock. | 31 retained browser cases, exact Jev/writer bytes and event order, 4,665 reopened citations. Median 8.309→8.241 s, p95 16.215→14.641 s, **paired median 109 ms slower**, 11/31 faster. Seven suite failures reproduced on parent. A tail gain and a marginal distribution shift did not make the typical pair faster. [Reviewed head and qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/4426) |
| Intent before retrieval | #4987 moved Plan intent ahead of source preparation. #5188 adopted the shared design. The fast opening had performed lexical discovery on writing requests. Bound confirmations, retained-context writing and source-required continuations now needed different behavior before any read. #5237 ported Plan to the #5238 schema-0221 rollback reader. Build required its own deferred opening, readers #5367–70, unavailable-work closure #5371, producer #5372. | #5237's eight ordinary/focused cases covered saved-page-only scope, replay, exact reopening and interruption. They did not exercise the UI Retry picker. Intent-first is an access and unnecessary-work improvement. The cost of a new decision depends on which route actually issues it. [Design](../Design/DECISION-action-and-retrieval.md) · [serving Plan evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5237) · [Build diff](https://github.com/Drakosfire/DungeonMindBuddy/commit/9a6601755e) |
| Shared lifecycle and drivers | #5093 pinned the contract after the Stafl placement gate. #5095 detached checkpoint recovery from Plan surface identity, #5097/#5099 connected Build/Play source events, #5100/#5101 adopted shared final-batch closure. #5115 shared iteration. #5198 reused Build's locked prefix, #5206 preserved corpus batch boundaries, #5207/#5209 expanded checkpoint event coverage, #5216 shared settled dispatch. #5219–22 read older and incomplete states before #5226 wrote results and #5227 changed fresh admission. | Stafl deterministic ordinary HTTP, identical writer bytes and exact reopened excerpt: seven→six continuation calls, 3.091→2.880 s. Original live traces had eleven/eight calls and 846/582 s. Local fixed replies and in-memory Core cannot explain that live delta. [Fixture with original and replay timings](../Experiments/FIXTURE-Stafl-retrieval-continuation.md) |
| Writer prefix and work binding | #5213 reused the decoded prefix, #5214 reused the already verified Plan work binding. Both retained exact request/work checks and standalone historical validation. A storage checkpoint alone does neither. | Retained Q05/Q06/Q08: removed JSON round trip of 2.62–2.78 MB cost 38.49/42.11/44.20 ms median CPU. Duplicate work validation cost 39.94/37.04/45.84 ms. 24 samples each, single thread, no locks/SQL. The later 5.85 s Plan result measures the whole candidate, not the causal savings from these two commits. [Prefix](../Plans/HANDOFF-RETRIEVAL-writer-proof-prefix.md) · [work binding](../Plans/HANDOFF-RETRIEVAL-plan-work-binding.md) |
| Late November through December 1, serving reconstruction | Separate serving-base work changed recap segmentation, eligibility and progress. #5320 produced V3 geometry after #5319 introduced its reader. Explored whole recaps no longer became writer evidence by default. #5374–75 removed duplicate World lookups while preserving source access. #5376 reused the admitted ballot. #5377 reused source identities within projection. #5378 pinned the missing Event→passage join. #5379 integrated with the recovery release. | New read geometry changes what a successful citation can cover. Whole-recap coverage on old Plan cannot validate bounded Build. A serving-branch merge, an integrated image and an accepted production route are separate milestones. [Serving handoff at integration](https://github.com/Drakosfire/DungeonMindBuddy/blob/7181008ffa/Docs/Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md) |

### Why the November performance work kept going

The early authors explicitly recorded negative end-to-end results. At #2269 a fixed ABBA work/provenance join fell from 3.93 to 2.77 ms. At #2271 one guarded SQL statement replaced two payload transfers and median trace save fell from 1.03 to 0.89 ms. At #2285 a single native Turn decode preserved all 72 items but whole-cycle median rose from 11.175 to 12.128 s. At #2290 a rollback-only append fell from about 259 to 240 ms on one large fixture while accepted-to-ready median rose from 9.463 to 10.087 s. These results already falsified the inference from cheaper storage to faster ordinary retrieval. #2297 preserved validation semantics rather than claiming lower latency. #2304 established the guarded private Plan session; later Build work had to reconnect that invariant under a different access owner. #2317 moved lexical discovery ahead of the selection and improved actual request-to-ready from 12.155 to 10.216 s. #2321 and #2322 then reduced actual decisions. [Decode](https://github.com/Drakosfire/DungeonMindBuddy/pull/2285) · [SQL comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/2290) · [guard and verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/2304) · [discovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/2317)

## December 1 release and route map

For the current serving revision and fresh callers, see [qualified release and production proof](#qualified-release-and-production-proof).

| Boundary | Main | Last verified production and integration candidate |
|---|---|---|
| Entry | `agent_turn_service` freezes Build, Play or Plan request authority. Self-contained and confirmed work may terminate before acquisition. Source-required turns prepare the corresponding source turn. | Production receipt **77c5dc4869**, December 1, 14:41 UTC, image digest `sha256:55328f160ff24d1cfc4066c17c0444ee2d563232d18b1d1c0da0532c7cc2c147`. Recovery parent **b7f6eebb27** served earlier. Container, readiness and signed-out auth passed. These receipts contain no signed-in retrieval cohort. [Latest observed deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46670207094) · [earlier serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46557425388) |
| Retrieval | Settled work → PlanJevDriver.run → run_retrieval_loop → selected Graph, corpus and Rules owners → App grant → detached read → observation → final batch or another decision → verified writer projection. Build retains pointer/page checks, Play retains GM/player visibility, Plan retains work binding. | Production contains the shared loop. The dogfood integration head `7181008ffa` combined b7f6eebb27 and `4f13806541`. #5379 squash `e4e2602fc9` has the identical tree. Neither is an ancestor of 77c5dc. No e4e260 deployment found in 500 recent deploy workflow names. A workflow triggered on another ref can deploy an input SHA; use its BUDDY_LIVE log. [Production driver](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/apps/live_control_server/services/plan_jev_driver.py) · [candidate driver](https://github.com/Drakosfire/DungeonMindBuddy/blob/e4e2602fc9/apps/live_control_server/services/plan_jev_driver.py) |
| Bypasses and readers | Historical pending records, unresolved grants, explicit references, saved objects, review confirmations and source-free actions require distinct admission. Current admission changed only after readers could reopen partial and completed turns and recover an acknowledged proposal. | Candidate BuildJevHarness still tests bounded passage admission before older writer selection. An empty catalog can settle without another provider call. Prove the branch was entered and a ballot dispatched before counting an extra vote. Keep historical read/recovery while eliminating fresh duplicate producers. [Candidate Build harness](https://github.com/Drakosfire/DungeonMindBuddy/blob/e4e2602fc9/apps/live_control_server/services/build_jev_harness.py) · [reader-first activation evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5227) |
| Plan writer | #5213 slices already decoded execution. #5214 delegates to the validated work projection when the writer already checked its inputs. | At 77c5dc the writer prefix still passes through dump/validate JSON and the Plan projection validates binding and work again. Both original commits are absent from ancestry **and** the old operations are present in source. The integrated e4e260 tree also reparses the producing prefix and lacks the validated Plan projection helper. This proves an omission on the Plan writer path. It cannot explain a multi-second Build tail by itself. [Production writer](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/src/application_state/agent_conversation/native_writer.py) · [production work projection](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/src/application_state/agent_conversation/plan_jev_graph_packet.py) |


## Integrated demolition qualification

The integrated runtime was `4fd588abe9da868d4a9212c3c8e62ce45e928e18` on main. The starting tree and verified healthy serving image used `8e1417b2fbb54e6ae3d42d344764ed5c1f6c6675`, image config `sha256:d12371b07aa01c0075318dade8b466ba9756fe0cc4f82d5fde61ce30dc3e087a`, and App schema `20261205_0227`. The runtime diff contains 216 additions and 528 deletions under `apps/` and `src/`, for a net removal of 312 lines.

| Landed change | Fixed evidence |
| --- | --- |
| [#6320](https://github.com/Drakosfire/DungeonMindBuddy/pull/6320) | Strict outer writer-request decodes went from three to one. |
| [#6321](https://github.com/Drakosfire/DungeonMindBuddy/pull/6321) | Acquired body catalogs built during fixed Q06 writer verification went from four to one. |
| [#6322](https://github.com/Drakosfire/DungeonMindBuddy/pull/6322) | The explicit-reference Build anchor uses the shared opening checkpoint. Whole Turn decodes went from 21 to one. SQL SELECTs rose from 130 to 196 and commits stayed at 21. |
| [#6323](https://github.com/Drakosfire/DungeonMindBuddy/pull/6323) | Removed 424 runtime lines for the four unused page-selection and coverage producers, their dispatch entries, prompt compilers, and admission proofs. Historical typed readers and exact citation reopening passed. |
| [#6324](https://github.com/Drakosfire/DungeonMindBuddy/pull/6324) | Writer admission removed a full decode over 113 existing Q06 events and ten anchored events. |
| [#6325](https://github.com/Drakosfire/DungeonMindBuddy/pull/6325) | Packet composition removed a full decode over 112 existing Q06 events and nine anchored events. Altered views and recovered writers still exercise the full validation path. |
| [#6326](https://github.com/Drakosfire/DungeonMindBuddy/pull/6326) | Rules setup removed a seven-event Turn decode for Q06 and a repeated receipt and request identity check for the anchor. An otherwise verified checkpoint still refuses revoked access and an expired claim before opening a Rules row. |

The ordinary [send route](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/routes/agent.py#L2561) reaches the same retrieval driver from [Build](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/services/build_jev_harness.py#L668), [Adventure Prep](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/services/plan_jev_harness.py#L223), and [Adventure Run](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/services/play_jev_harness.py#L37). The driver is the sole application caller of the retrieval loop. Its settled Build and shared typed selection branches both use the acknowledged-read and batch-closure owner. Surface policy still supplies intent, scope, current work and access. Saved historical selections and execution proofs retain their readers. [Scheduling call](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/services/plan_jev_driver.py#L1146) · [Acknowledged reads](https://github.com/Drakosfire/DungeonMindBuddy/blob/4fd588abe9d/apps/live_control_server/services/native_retrieval_runtime.py#L161)

The exact fixed writer-off Q06 kept two Jev requests, 48 ordered source pins, two saved-page pins, and the 23,322-byte writer packet. The explicit-reference anchor kept one Jev, zero fresh retrieval ballots and the 7,359-byte writer packet. Fixed local latency pairs moved in both directions. The tests establish the removed operations and exact request and evidence parity.

### Registered writer-off result

The registered Build corpus used Core `88c56794a85ab4fc0efb6b9861d9e3234aa37eb0`, Graph `rev:5c052d7d5bd8e97bfa06fcf161278905`, and source epoch 388. All 15 exact packets reached writer-ready, and all 2,975 citations reopened. Jev made 62 calls with 721,871 input and 168,039 output tokens. The writer stopped at local transport. The median dispatch-to-writer-ready was 5.057 s, with Q04 slowest at 9.855 s.

| Case | Evidence | Exact reopens | Writer bytes | Jev | Source grant groups | App commits | DB Turn decodes | Dispatch to ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 33 | 45,536 | 2 | 2 | 37 | 1 | 2.782 s |
| Q02 | 2/2 | 419 | 251,355 | 6 | 6 | 86 | 1 | 8.877 s |
| Q03 | 5/5 | 17 | 26,749 | 2 | 2 | 36 | 1 | 2.932 s |
| Q04 | 4/4 | 495 | 244,034 | 7 | 7 | 91 | 1 | 9.855 s |
| Q05 | 4/4 | 395 | 199,581 | 4 | 4 | 62 | 1 | 6.643 s |
| Q06 | 8/8 | 403 | 214,341 | 5 | 4 | 72 | 1 | 6.737 s |
| Q07 | 4/4 | 22 | 60,422 | 2 | 2 | 38 | 1 | 2.486 s |
| Q08 | 4/5 | 212 | 160,481 | 5 | 4 | 69 | 1 | 5.888 s |
| Q09 | 8/8 | 71 | 88,353 | 5 | 6 | 72 | 1 | 6.093 s |
| Q10 | 6/6 | 42 | 60,215 | 2 | 2 | 35 | 1 | 2.886 s |
| Q12 | 4/4 | 15 | 24,863 | 4 | 3 | 53 | 1 | 4.894 s |
| Q13 | 2/3 | 60 | 111,090 | 4 | 4 | 62 | 1 | 4.897 s |
| Q14 | 4/4 | 246 | 101,633 | 4 | 2 | 58 | 1 | 5.057 s |
| Q15 | 9/9 | 499 | 183,107 | 6 | 2 | 74 | 1 | 8.547 s |
| Q16 | 5/5 | 46 | 95,830 | 4 | 4 | 62 | 1 | 5.003 s |

Source grant groups count contiguous source authorization runs. App commit tags include read-only transactions. The cohort did not measure per-case model copies. It recorded 1,739 recap range transfers with 33 duplicate exact ranges, zero whole-body requests, and zero individual, physical, or substantive-union cap violations. The reader verified exact citations separately. The run removed all 15 isolated test chats and its fixtures. The private manifest SHA-256 is `ddb9493d76728fc52acb6c94aa4905fd670991073f716e89f84ea5d13aa18a43`. The scoring receipt SHA-256 is `e8ffe451581d9c01619def2a35449eff4692ee17a1908828857b6e9e670e3775`. Gold, exact provider payloads, and reopen records remain local.

**Q08 lost one Graph witness.** The opening and first retrieval request bytes exactly match the retained 5/5 run at `270083d4e8f8` (digest prefixes `c99b71c447e5ac74` and `6326bc6e8bc670ec`). Jev's first retrieval response already differed. The candidate made five Jev calls and explicitly finished with the relevant object still available. The retained run made nine calls and read that object on a later ballot. Its Graph assertions supplied the missing writer evidence. Both runs acquired a different excerpt from the same source through direct passage read. This comparison traces the omission to acquisition. It does not establish a storage or packet regression.

**Q13 still misses the earlier direct companion passage.** The current and previous failing runs send the same initial requests. Both search catalogs promote a different passage from the same recap. The older qualified run at `80a5e9daf38` first admitted a Graph read, then searched and selected direct sources. The Graph read included exact ranges that overlap the direct slice chosen in the current run. The older direct read selected the disjoint companion and reopened it. In the candidate, the automatic scout precedes the first retrieval ballot, and the equivalent Graph evidence arrives after the direct read. The existing disjoint nomination rule depends on bytes acquired by that point. Reproduce the nomination with and without those exact admitted Graph ranges under the same terms, pin inventory and shared cap before changing selection ordering. [Prior fixed selection proof](#rebased-cap-cohort-met-the-timing-gate-and-missed-ten-evidence-items) · [First-ballot scout change](https://github.com/Drakosfire/DungeonMindBuddy/pull/6299)

The integrated release failed the 72/72 gate and did not cut over. The next acceptance evidence is the bounded acquisition correction on Q08 and Q13, followed by the registered cohort on the resulting exact tree. Production Send-to-saved-reply, cap, interrupted recovery and final hosted cleanup remain open.

The fixed Q13 comparison ran the current direct reader against the same isolated Core activation, source pin, terms, chosen sections and cap. With one earlier transfer it selected and reopened the 649-byte current passage. Adding the eight Graph transfers already admitted before direct nomination in the passing run made the incumbent overlap. The same reader selected and exactly reopened the 360-byte passing companion. This establishes the order dependency without a model call. Offering Graph work before an optional host scout restores the earlier choice when a mixed turn has real Graph support. Source-only turns can still scout before their first retrieval ballot. Q08 remains a separate check on whether the model selects adequate Graph evidence.

### Qualification after the mixed opening change

[#6328](https://github.com/Drakosfire/DungeonMindBuddy/pull/6328) lets the first mixed Build ballot select Graph work before optional host scouting. Required discovery and existing grant recovery still run at their original boundaries. Focused ordinary tests and the fixed writer-off Q06 and explicit-reference anchor passed on the independently reviewed head. The full cohort used the exact merged tree `a2b45c0267a5ce2fe127a75bad0e8599d2a9c808` and the same frozen Core corpus and Graph revision as the preceding run. The runtime diff from the serving start is now 228 additions and 531 deletions.

**Coverage improved from 70/72 to 71/72.** The median dispatch-to-writer-ready fell from 5.057 s to 4.690 s. Both are single cohort observations with different Jev decisions. All 15 packets verified and all 3,596 citations reopened. Q08 was slowest at 9.059 s. Jev made 62 metered calls with 685,300 input and 165,289 output tokens. The writer stopped at local transport. The shared recap budget recorded 2,069 transfers and 38 exact duplicate ranges. Whole-body requests and individual, physical and substantive-union violations were zero.

| Case | Evidence | Exact reopens | Writer bytes | Jev | Source grant groups | App commits | DB Turn decodes | Ready | Local transport |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 33 | 45,820 | 3 | 3 | 45 | 1 | 3.105 s | 3.601 s |
| Q02 | 2/2 | 363 | 227,074 | 6 | 6 | 88 | 1 | 7.866 s | 8.131 s |
| Q03 | 5/5 | 290 | 134,826 | 3 | 4 | 47 | 1 | 4.619 s | 4.878 s |
| Q04 | 4/4 | 472 | 187,514 | 3 | 4 | 47 | 1 | 4.748 s | 5.415 s |
| Q05 | 4/4 | 438 | 199,662 | 3 | 3 | 45 | 1 | 5.120 s | 5.430 s |
| Q06 | 8/8 | 448 | 247,099 | 5 | 6 | 70 | 1 | 6.535 s | 6.819 s |
| Q07 | 4/4 | 28 | 78,138 | 3 | 3 | 47 | 1 | 3.271 s | 3.457 s |
| Q08 | 5/5 | 467 | 242,487 | 7 | 7 | 94 | 1 | 9.059 s | 9.353 s |
| Q09 | 8/8 | 119 | 110,006 | 7 | 8 | 91 | 1 | 7.042 s | 7.727 s |
| Q10 | 6/6 | 39 | 76,372 | 3 | 4 | 48 | 1 | 3.855 s | 4.070 s |
| Q12 | 4/4 | 9 | 40,081 | 4 | 3 | 54 | 1 | 3.442 s | 3.624 s |
| Q13 | 3/3 | 52 | 79,585 | 3 | 4 | 50 | 1 | 3.399 s | 3.620 s |
| Q14 | 4/4 | 255 | 118,778 | 4 | 3 | 59 | 1 | 4.690 s | 4.944 s |
| Q15 | 8/9 | 521 | 209,588 | 4 | 4 | 58 | 1 | 6.404 s | 6.973 s |
| Q16 | 5/5 | 62 | 99,129 | 4 | 4 | 59 | 1 | 3.749 s | 4.469 s |

Both timing columns start at dispatch. Local transport includes writer-ready time. Source grant groups count contiguous authorization runs. Commit tags include read-only transactions. Per-case copy counts remain unmeasured. The run deleted all 15 isolated test chats, verified HTTP 404 for each, and removed both disposable database fixtures. The private input manifest SHA-256 is `68d3eff67f28aa1e7f8164ebdac4a7965bac6ab9cf22837b1b1a4aecfa8a8d94`, and the scoring receipt SHA-256 is `604e38806a9653f0637554f9a77ddf2a2862c69502d5f593b1df0c3a5b4140e6`.

- **Q13 reproduced the earlier acquisition order.** The first mixed selection settled Graph support at event 14. The later direct read reopened the original 360-byte companion at event 51. The fixed same-input replay establishes why the overlapping earlier Graph coverage changes nomination. The cohort also restores Q08 to 5/5, with seven Jev calls versus five on the preceding run. Q08's selection changes leave the effect size of opening order unresolved.
- **Q15 lost an acquisition even though the search found the same passage.** Native discovery and the first Jev request match the passing run. The first retrieval ballot grew from 44 to 85 candidates and went from nine exact source section offers to zero. The subsequent search retained the same pinned passage catalog and extent as the passing run. That earlier run opened the passage and also admitted equivalent Graph support. The repaired run acquired neither. Its later ballots carried 78 and 63 candidates. The missing coverage occurs before writer packing. This comparison shows an offer and selection tradeoff, with deterministic recovery of the missing Q15 item still unproven.
- **Production stays on the previous release.** The healthy serving revision and App stamp matched the 8e1417b baseline after the merge. Preserve the Q13 Graph-before-direct behavior and trace the exact eligible Q15 alternatives before changing the offer projection. Verify both from fixed retained inputs before another paid cohort. The 72/72 gate, cutover, signed-in production verification, and hosted test chat cleanup remain open.

### Qualified release and production proof

Buddy `1ab882dd906064d0301f803310265ce7a161cc4e` and Core `1854809e404083f3b3bbae7e9e6d626c9ef58eab` ran the registered writer-off cohort on the pinned derived Graph `rev:5c052d7d5bd8e97bfa06fcf161278905`, source epoch 388.

All 15 packets verified, all 72 required items were covered, and all 3,629 citations reopened exactly. Median dispatch to writer-ready was 5.016 s. Slowest was Q09 at 10.617 s. Jev made 69 metered calls with 794,875 input and 189,035 output tokens. The writer stopped at local transport. Token totals cover observed metered calls. The receipt has no cost figure. [Exact cohort and review receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6330#issuecomment-7575628043)

The corpus trace recorded 1,889 physical ranges and 223 exact reused spans totaling 166,653 bytes. There were 38 duplicate exact physical ranges. Whole-body requests and individual, physical, and substantive-union violations were zero. Every reused span was contained in an earlier transfer on its exact pinned source revision. Q15 returned 9/9 with 36 reused spans.

| Case | Evidence | Exact reopens | Writer bytes | Jev | Source grant groups | App commits | DB Turn decodes | Ready | Local transport |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 30 | 42,371 | 3 | 3 | 45 | 1 | 3.265 s | 3.474 s |
| Q02 | 2/2 | 365 | 232,428 | 7 | 7 | 96 | 1 | 8.667 s | 9.271 s |
| Q03 | 5/5 | 293 | 135,916 | 3 | 4 | 47 | 1 | 4.397 s | 5.051 s |
| Q04 | 4/4 | 476 | 190,779 | 3 | 4 | 47 | 1 | 5.271 s | 5.573 s |
| Q05 | 4/4 | 440 | 202,732 | 3 | 3 | 45 | 1 | 4.734 s | 5.052 s |
| Q06 | 8/8 | 451 | 247,795 | 5 | 5 | 73 | 1 | 6.708 s | 7.393 s |
| Q07 | 4/4 | 30 | 81,928 | 3 | 3 | 47 | 1 | 2.976 s | 3.176 s |
| Q08 | 5/5 | 487 | 249,901 | 7 | 7 | 94 | 1 | 9.000 s | 9.727 s |
| Q09 | 8/8 | 135 | 126,064 | 10 | 12 | 117 | 1 | 10.617 s | 10.852 s |
| Q10 | 6/6 | 39 | 76,309 | 3 | 4 | 50 | 1 | 3.706 s | 3.922 s |
| Q12 | 4/4 | 9 | 40,081 | 3 | 3 | 47 | 1 | 2.795 s | 2.980 s |
| Q13 | 3/3 | 61 | 78,050 | 5 | 6 | 66 | 1 | 5.124 s | 5.326 s |
| Q14 | 4/4 | 263 | 121,362 | 4 | 4 | 60 | 1 | 4.979 s | 5.235 s |
| Q15 | 9/9 | 513 | 206,931 | 5 | 4 | 68 | 1 | 7.106 s | 7.381 s |
| Q16 | 5/5 | 37 | 88,496 | 5 | 5 | 69 | 1 | 5.016 s | 5.221 s |

Both timing columns start at dispatch. Local transport includes writer-ready. Commit tags include read-only transactions. Per-case copies were not measured.

Input manifest SHA-256 `9e023cd1888a3b7226ca819ca1fb16f4d91207138d9ad479a4c1bd5dcc98fc8e`. Qualification receipt SHA-256 `c633233916b5574428f5ba9dfb376797695458c96954fb4ec9166cc5b2d5e041`. All 15 isolated conversations were deleted and returned HTTP 404. Both disposable database fixtures were removed. Raw requests, citation content and Gold remain local.

The fixed Q15 counterfactual isolated a physical transfer limit. The historical successful run and the 71/72 run sent identical first retrieval requests, but chose different Graph objects. A contained 608-byte transfer pushed projected usage to 6,613 bytes against a 6,172-byte ceiling, while the substantive union stayed at 3,907 bytes. Avoiding that transfer brought projected usage to 6,005 bytes and admitted the support. [Fixed budget diagnosis](https://github.com/Drakosfire/DungeonMindBuddy/pull/6329#issuecomment-7574931787)

Core now verifies current access, stored-body integrity, and the exact target proof when reusing a span from already transferred bytes. Buddy indexes only verified and charged lexical captures after the observation commits, within the current attempt. The fixed first Q15 Graph grant restored all three missing supports with 35 reused slots and 16,907 fewer transferred bytes. The fixed Q13 direct read retained its exact 360-byte passage. [Core reader](https://github.com/Drakosfire/DungeonMind/pull/333) · [Buddy fixed grant, interruption and parity receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6330#issuecomment-7575336728)

One shared retrieval loop serves the three ordinary entry points. App owns current claims and evidence admission. Surface policy supplies intent and work scope. The retired Build service entries were `authorize_pending_app_page_selection`, `record_pending_app_page_selection`, `authorize_pending_app_coverage`, and `record_pending_app_coverage`. Their dispatch, prompt and admission wiring was removed with them. The production revision has one call to the loop, with Build and Adventure Prep and Run using the same driver. The fixed writer-off Q06 and explicit-reference anchor showed one strict outer writer decode, one writer body catalog per verification, and no repeated admission, composer or Rules prefix passes at the guarded seams. The cohort recorded one database Turn decode per case. Catalog scopes that materialize newly selected support and standalone verification on recovery still run. The exact unified release has 263 added and 535 deleted runtime lines under `apps/` and `src/` relative to the serving start, a net removal of 272. Recovery still uses the durable checkpoint and exact historical readers. [Shared driver](https://github.com/Drakosfire/DungeonMindBuddy/blob/1ab882dd906064d0301f803310265ce7a161cc4e/apps/live_control_server/services/plan_jev_driver.py#L1146) · [Retired producers](https://github.com/Drakosfire/DungeonMindBuddy/pull/6323)

Production is healthy on the exact qualified revision with config `sha256:6ab21fff3b354003043ceeb4fcf4c13b4fe169684dfb8703a72a52671f80c8ba` and immutable registry digest `sha256:ca7d7f8b61c1e2c1d49b5a6e1690097da2235515cc8d27721bf053b222c2d32d`. App stayed at `20261205_0227`. The matched production Elderwyld Graph stayed at `rev:131d7f948ea7d8b88dec0b7a27fbc912` with activation proof `a1da9fbc73560c08482e581ce1174a8a3eabf7c11a9e71d22a26af2b9c8b3a6e`. [Image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48476172693) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48476533312)

#### Ordinary production Sends

Signed-in Enter completed all six matched requests. All three anchors used one Jev decision and skipped fresh preparation and acquisition. Run stores that intent under a generic retrieval authorization. Its exact wire request contained only requested work and offered zero candidates. Build source acquired the exact saved document under the first candidate ballot. Adventure Prep and Run admitted the same pinned 639-byte recap excerpt after source-required intent. Reopening after browser reload produced four HTTP 200s tied to the three exact Turns, one related-page citation in Build, one body excerpt in Prep, and two body excerpts in Run. Deployed reader checks also compared the pinned citation bytes. The Prep and Run excerpt begins with prose, leaving the exact opening-heading outcome unverified.

The shared cap held on the full ordinary writer-off release cohort and the fixed over-budget Q15 grant. In the live app, a retained new-conversation request disabled the Build composer’s new-chat action. Checking its status left the original request saved and verified no confirmation, then Resolve cleared the blockage without resending it. The resulting new chat executed normally. In the exact-release App fixture, interruption before the lexical observation commits preserves the original durable grant, retains no reusable bytes, and prevents a follow-on Graph or writer call.

Every pair reads baseline → deployed in seconds. Browser and server clocks start at different boundaries. Jev waiting time is the union from dispatch to response body. Host residual here is first Jev to writer-ready outside that union. Writer local transport starts at ready and ends at SDK dispatch. The writer response interval runs from SDK dispatch to its result.

| Ordinary Send | Browser dispatch | Server first Jev | Jev calls | Jev wait | Host residual | Server writer-ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build anchor | 0.756 → 0.017 | 1.836 → 1.589 | 1 → 1 | 0.465 → 0.499 | 1.255 → 1.469 | 3.556 → 3.557 |
| Build source | 0.018 → 0.017 | 1.791 → 1.300 | 2 → 3 | 0.801 → 1.244 | 5.266 → 3.100 | 7.859 → 5.644 |
| Adventure Prep anchor | 0.228 → 0.233 | 1.017 → 1.103 | 1 → 1 | 0.358 → 0.341 | 0.674 → 0.567 | 2.048 → 2.011 |
| Adventure Prep source | 0.245 → 0.215 | 1.223 → 1.037 | 3 → 3 | 1.482 → 1.557 | 5.407 → 8.944 | 8.113 → 11.537 |
| Adventure Run anchor | 0.008 → 0.006 | 1.494 → 2.128 | 1 → 1 | 0.292 → 0.382 | 0.583 → 0.691 | 2.369 → 3.200 |
| Adventure Run source | 0.007 → 0.005 | 1.405 → 1.153 | 3 → 2 | 1.917 → 1.104 | 8.502 → 8.584 | 11.825 → 10.841 |

| Ordinary Send | Local writer transport | Writer response | Browser context-ready arrival | Browser saved reply |
| --- | ---: | ---: | ---: | ---: |
| Build anchor | 0.328 → 0.305 | 2.038 → 2.535 | 3.827 → 3.107 | 8.322 → 7.870 |
| Build source | 0.409 → 0.354 | 1.729 → 1.362 | 7.159 → 5.252 | 14.173 → 9.000 |
| Adventure Prep anchor | 0.248 → 0.253 | 1.105 → 1.877 | 1.991 → 1.996 | 4.998 → 5.765 |
| Adventure Prep source | 0.364 → 0.456 | 1.102 → 1.429 | 7.982 → 11.410 | 11.695 → 15.651 |
| Adventure Run anchor | 0.264 → 0.300 | 1.368 → 2.792 | 2.080 → 2.851 | 5.091 → 7.447 |
| Adventure Run source | 0.761 → 0.483 | 1.606 → 2.026 | 10.855 → 10.221 | 17.465 → 15.504 |

Build’s source turn reached the saved reply 5.173 s sooner while Adventure Prep’s took 3.956 s longer. On the latter, the traced App union rose from 4.515 s to 5.787 s. Jev body wait rose from 1.482 s to 1.557 s. Their overlap was 0.523 s then 0.477 s, and the pre-ready time outside both traced spans rose from 2.508 s to 4.589 s. That residual can include Core materialization and other host work. Each pair is one ordinary observation with real model choices and live load. The fixed Q15 read isolates eliminated transfers. The production pairs show elapsed differences.

All 12 host trace records and six POST timings joined by exact Turn ID. No App storage overflow was reported. Correlation keeps browser context-ready arrival, server writer-ready, local writer transport, response receipt, validation, and saved rendering distinct. Prior incomplete Prep attempts remain in the baseline evidence and are excluded from the six matched pairs.

Private receipt digests pin the before and after timing summaries and reload requests. Baseline timing SHA-256 `bc28d5ecf2e3a853a11f2561d1765a7c04161ce33746e377857f28a103463a2c`, deployed timing SHA-256 `684f236634accc5d7c897ddc654a19223225ccf10963951251c4a6991a1b949d`, and reload citation SHA-256 `2aa67d7cc082b412af485e0adf5449f21d65c9439a9b3d48a314cabfa809f9a6`.

#### Hosted cleanup receipt

On December 10, 2026, Buddy permanently deleted all six owned `[TEST] #6320` conversations after batch confirmation. The Build library reported two deletions and Adventure reported four, with zero failures or skips. An exact App readback compared the same six conversation IDs and 14 Turn IDs before and after deletion. All 20 IDs were present before deletion and absent afterward.

The exact inventory and readback remain local. Inventory SHA-256 `a52bc3c65fed1d3e120bda4b2ff3ae1274d0e472e773b795e2e343a2385375ff`. Post-deletion readback SHA-256 `1b409979de70bc55244db384d0dfe34090a8175fe40cdd8da9ea769033abc469`.

### Wave 1 Adventure Prep replay

On December 10, before the [seeded-search change](https://github.com/Drakosfire/DungeonMindBuddy/pull/6336) merged, the healthy serving image was still `1ab882dd906`. The signed-in replay opened the same Elderwyld Adventure document and opening scene, started a fresh test conversation, and submitted the original anchored request followed by the original source-required request. The anchor quoted the committed opening scene. The second Turn made three Jev calls, settled Graph need without Graph acquisition, selected the direct source, closed one batch and authorized the writer. Its single citation reopened through the UI. It matched the historical index-zero recap extent (1,404–2,043 bytes), source revision `srev:47e40eb0769734401a6e00a8b3bfb1d1554b768e2338c4cc8308dfe6e9af95f8`, and excerpt SHA-256 `1ef2a3d9bb7cfa778277e60bd93240ae3f8089e2053884b0e805ecfb152df455`. A preliminary source-only turn lacked the preceding anchor and was excluded.

Times below are milliseconds from the first Jev dispatch to writer-ready. Both columns use the detailed production trace joined by durable Turn ID. Each App storage span and Jev dispatch-to-response-body interval was clipped to this window. The final row subtracts their union once.

| Measure | Historical deployed turn | Paired replay |
| --- | ---: | ---: |
| First Jev to writer-ready | 10,501 | 7,618 |
| Jev wait union | 1,557 | 1,500 |
| App storage union | 5,043 | 3,619 |
| App and Jev overlap | 477 | 414 |
| Outside Jev wait | 8,944 | 6,118 |
| Outside both App and Jev | 4,378 | 2,912 |

The recorded 8.944-second host delay did not reproduce at that magnitude. Host time outside Jev was 2.826 seconds lower on the matched replay. The first native source materialization took 2.156 seconds historically and 0.729 seconds on replay; the second took 0.154 and 0.197 seconds. These spans may overlap storage. One matched pair supports neither a stable latency estimate nor a change to a particular reader. The earlier production table measures App time across a wider interval. Keep those figures separate.

## Regression ledger

Detection dates below are bounded by the first retained comparison identified. An intervening unsampled commit cannot be blamed from a pair of endpoint captures.

| First demonstrated boundary | Failure, impact and mechanism | Detection and confidence |
|---|---|---|
| #2317→#2321 Plan | Median 10.216→6.911 s and 74→48 calls, yet Q07 rose 4.009 s and Q09 1.700 s. Explicit final-batch closure removed unnecessary decisions on successful reads. | Same cohort immediately exposed tails; selected reads and provider variance changed. High confidence in observations, limited causal attribution of time. [#2321](https://github.com/Drakosfire/DungeonMindBuddy/pull/2321) |
| First #2323 candidate | Grouping existed below the driver, which still forwarded singleton handles. No batching gain on ordinary Plan. Corrected caller avoided 22 repeated captures; callbacks 118→99. | First ordinary cohort caught what owner tests missed, before adoption. High. [Retained failed and corrected run](https://github.com/Drakosfire/DungeonMindBuddy/pull/2323) |
| #4426 Plan versus later Build storage | Persisting a suffix removed the write amplification at one owner. A Build caller still handed grown execution to binding validation and decoded history again. #5198 and #5224 qualified locked-prefix reuse for different receipt families. #5241 draft port measured 0.445→0.290 ms grant, 0.579→0.417 ms outcome plus closure on short typed prefixes. | Verified mechanism by the serving #5237 tree, onset unpinned. Open draft's CPU check omits database, long history and full cycle. Keep failed/partial retry checks. [#5241](https://github.com/Drakosfire/DungeonMindBuddy/pull/5241) · [shared receipt extension](https://github.com/Drakosfire/DungeonMindBuddy/pull/5224) |
| #5214→#5227 ordinary Plan | 72→71 items despite 5.85→5.82 s. Q08 first selection request had identical serialized bytes (digest prefix 808f30779503); returns selected 13 vs 10 offers. Subsequent Graph reads dropped from 587/13 to 224/7. Required paragraph ranked 16th and appeared on neither lexical ballot. | Detected on fresh #5227 cohort after mocked retry/admission tests passed. High that returned choices diverged and loss preceded writer assembly. No evidence that the Build admission diff caused the model to change its answer. |
| Serving #5237 replay | Lexical-match path re-offered already admitted extents. Reader correctly skipped reacquisition but the acknowledged choice opened another ballot. Of 27/39/73 follow-ups in Q06/Q09/Q15, 15/31/68 made no source or writer-passage progress; 15/31/67 of these selected only admitted passages. Q13 second selection added 30 exact writer extents. | Failed traces returned HTTP 409 context_trace_binding_invalid; server logs locate protected binding rejection after response-digest validation. Raw failed predicate unavailable. Size ceiling is a hypothesis. A blanket stop on zero new reads would discard useful subsection promotion. High on repeated offers, unresolved terminal trigger. |
| Bounded Build by #5320 through #5376 | Q04 lost a required adjoining paragraph at nomination. Q09 lost an offered section at selection. Historic projection admitted entire recaps (Q04 lines 1–36, Q09 1–82). Q08 and other Graph cases show why a graph-backed citation can recover evidence absent from lexical offers. | Seven recorded full cohorts retained 70/72 despite improved medians. Exact reopen proves fidelity only for admitted evidence. #5378 identifies missing reverse lookup from authorized revision/extent to cited Event, while broad participant expansion visits 1,157/1,135 Events. High for missing stage, unproven that Event nomination fixes it. [Pinned dependency](https://github.com/Drakosfire/DungeonMindBuddy/commit/4f13806541) |
| Build Q13 guarded session | Four appends fell 4.11→3.81 s; writer-ready rose 25.82→28.20 s at 11697a1d2d. The candidate preserved 3/3 and 38 handles. Source owner resolution later cost 26.0→0.6 ms inside a guard. Separately, a lead-label treatment reduced request size but got 1/3; generic labels got 2/3. | Immediate per-case capture; different selections and overlaps rule out inference from subtraction. Review caught a separate bug where explicit finish labeled an uncovered recap complete. [Rejected experiments and review finding](https://github.com/Drakosfire/DungeonMindBuddy/blob/4f13806541/Docs/Plans/HANDOFF-RETRIEVAL-plan-first-build.md) |
| Serving ack and settlement | Locked checkpoint activation repeated a SELECT. Writer-frontier acknowledgements transferred excess state; #5334 compacted acknowledgment, #5348 reused acknowledged Turn, #5360 compacted writer settlement input. Terminal proof and historical reads still require exact equality and recovery. | Identifiable redundant operations, unknown independent contribution to cohort speed. Detect by locked-read counts, bytes and strict SQL comparison including SQL NULL vs JSON null. [Compact acknowledgement](https://github.com/Drakosfire/DungeonMindBuddy/commit/750dc1e964) · [settlement input](https://github.com/Drakosfire/DungeonMindBuddy/commit/42c7c6fd4c) |

## Measurements and evidence inventory

The following Build series comes from each retained qualification.json. Every row reached writer-ready on 15/15 and scored 70/72 against the same offline oracle digest. #5320 included two carried cases. Subsequent rows used 15 fresh questions. The source choices, model responses and packets vary. The downward median is a release-series observation, not the sum of the PRs' causal effects.

| Serving-line PR | Exact citations reopened | Jev calls | Median writer text tokens, estimated | Median dispatch→ready, s |
|---|---:|---:|---:|---:|
| #5320 | 3,059 | 69 | 23,479 | 12.821 |
| #5326 | 3,043 | 68 | 23,682 | 11.084 |
| #5337 | 2,997 | 61 | 16,172 | 10.345 |
| #5348 | 2,389 | 60 | 19,580 | 8.817 |
| #5360 | 3,044 | 66 | 23,472 | 8.943 |
| #5374 | 2,859 | 70 | 23,132 | 8.669 |
| #5376 | 3,139 | 71 | 23,505 | 7.871 |

At #5376 Q01 took 7.412 s with three Jev waits; Q09 took 29.329 s with twelve. Q09 authorization→response totaled 7.417 s, execution append 5.145 s, trace append 2.047 s, materialization 0.255 s, storage acknowledgment 1.741 s. Provider waits include host/transport. Stage spans nest and overlap. On #5374 the first Q05 ballot alone contained 329 options, 150,906 request bytes. Request size and ten failed opportunities to choose a passage are direct observations. Proportional latency or a counterfactual correct choice cannot be inferred.

Fewer follow-ups alone could not meet the median gate on #5348. Even setting all five multi-ballot cases to zero while retaining the ten measured single-ballot times yields a 6.621 s median. Only two single-ballot cases met 6.54 s. The Build writer had already detached its read session before locking and reconstructing the frontier, transferring a median 1.53 MB outbound. A Plan session-only shortcut could never remove that transfer. See retained-continuation-median-bound.json and writer-frontier-storage-route.md in the #5348 directory below.

The main Plan timing pilot exposes the two independent cost axes. Q05 control→main source appends 12→4, cumulative time 0.96→0.37 s, yet writer-ready 7.32→7.55 s. Q06 24→6 and 9.56→7.44 s; Q08 20→6 and 10.89→7.90 s. Each new Jev decision can issue another grant/observation pair even when a single batch is efficient. In a fixed three-body Build batch at 420116c6e931 the two commits together took 123.08 ms with prefixes of 18/21 events and 130.43 ms at 24/27. One observation per length gives no scaling curve. Append spans, selected bodies, and database commits are different counts.

Timing starts matter. In the separate Q01 **Plan browser** capture EQ7la7, click→request was 589.8 ms, dispatch→first Jev transport entry 3,686.825 ms and dispatch→writer-ready 7,876.377 ms. Detailed host tracing ended 203.347 ms after ready. The local transport intercept stopped the writer; a 503 here was expected. Writer-ready, entering local SDK transport, a paid writer response and completion visible in the browser are distinct endpoints. Never add first-Jev to dispatch→ready. Retain missing boundary timestamps as unknown. [Capture contract](../Plans/HANDOFF-RETRIEVAL-q01-writer-transport-capture.md) · [clock alignment](../Plans/HANDOFF-RETRIEVAL-q01-trace-clock-alignment.md)

<a id="current-q04-and-q09-on-the-ordinary-build-route"></a>

### Q04 and Q09 on the earlier ordinary Build candidate

Both historical misses were covered on `3bea8d80f9fc733ceb21debc8ece3b7c2378302a` with Event offers off. The original Q04 miss now qualified through native Graph assertions. The original Q09 miss qualified with exact passage citations. Q04 covered two required items that passage citations alone did not support. This established that both questions could reach full coverage through that ordinary path. The registered cohort and serving timing gates are still open. [Serving revision receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46874186741) · [Event qualification history](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#ordinary-ballot-qualification-and-current-witnesses)

The two registered questions ran as fresh ordinary Build HTTP turns, serially on one disposable App clone with the same read-only Elderwyld evaluator and grouped witness predicate. Jev was live. Each turn reached the local writer transport guard and made zero external writer calls. The App clone was removed and the Core inventory matched. The first setup attempt was refused before dispatch because one interrupted Build sequence accepts only one turn. Its clone was also removed. [Ordinary writer-off capture boundary](../../evals/buddy_benchmark/workflow.py)

| Measure | Q04 | Q09 |
| --- | ---: | ---: |
| Required evidence, #5376 → current | 3/4 → 4/4 | 7/8 → 8/8 |
| Exact citation handles reopened, current | 610 | 104 |
| Dispatch to writer-ready, #5376 → current | 8.154 → 25.219 s | 29.329 → 36.987 s |
| Dispatch to local writer transport, current | 25.948 s | 37.530 s |
| Completed Jev calls, #5376 → current | 3 → 5 | 12 → 10 |
| Recorded Jev call durations, sum | 7.812 s | 13.410 s |
| Jev input / output tokens | 91,467 / 10,917 | 199,638 / 30,542 |
| Observed whole-source / section reads | 21 / 11 | 24 / 21 |
| Source append spans / elapsed union | 8 / 6.216 s | 20 / 7.713 s |
| Final evidence selection input tokens / units judged irrelevant | 54,232 / 31 of 32 | 75,908 / 41 of 45 |
| Prepared writer request bytes | 234,425 | 80,214 |

The last vote left one uncertain unit in Q04 and four direct-support units in Q09. Q04's 610 reopened handles comprised one passage and 609 assertion citations. Q09's comprised four passages and 100 assertion citations. Dropping the final vote and passing through everything would discard the measured filtering. Prioritize earlier evidence admission and repeated settlement for a fixed-input comparison. Freeze the exact selected work, count physical reads and durable commits separately, and require the same evidence and exact citation proof at writer-ready. Retain an ordinary writer-off check to detect a loss of coverage after the change.

The historical pair used the same registered questions and scoring rule with a different runtime and different selections. The timing changes are observed differences. Jev `duration_ms` includes host/transport work and is distinct from dispatch to response headers. Source append spans sit inside larger retrieval intervals and do not count transactions. The capture establishes neither SQL transaction counts nor browser reply latency. Pricing was unavailable. The private capture is under `.codex/buddy-0226-fingerprint/DungeonMindBuddy/out/app-settlement-check/current-q04-q09.O5jFZF`. Its qualification SHA-256 is `98fb3443064dedaac3934e7e3bf99414174968e441540eca87d1f19b91baa18b`.

### Retained recap passages already exist for the two historical misses

The retained `#5376` Build ballots resolve all 47 Q04 and 46 Q09 recap pairs
to exact authorized native revisions. Every resolved recap has at least one
bounded published proof. On the pinned evaluator Graph at epoch 194, all 48
authorized native recaps have bounded proofs and none carry the geometry
markers added for new intake by #5863. Existing root and extension proofs
already contain all four checked witness occurrences for the two historical
misses. Both sampled proof ranges reopened exactly at 319 and 272 bytes.
[New intake publication](https://github.com/Drakosfire/DungeonMindBuddy/pull/5863) · [Aggregate read-only receipt](evidence/retained-recap-passage-coverage-q04-q09.json)

| Retained ordinary Build question | Bounded published proofs | Scanned spans / bytes | Returned pins | First exclusion of the historical occurrences |
| --- | ---: | ---: | ---: | --- |
| Q04 | 620 | 128 / 100,285 | 32 | One occurrence was outside the candidate prefix. The other had a literal match inside the prefix and missed the return cut. |
| Q09 | 600 | 128 / 103,048 | 32 | Both occurrences were outside the candidate prefix. |

The qualification used the Core #325 lexical reader. It interleaved each
ballot's authorized source revisions by campaign and session and each source's
proofs by start byte. The terms came from the ordinary question. Both reads
reported incomplete and neither result contained a checked witness. Measured
component samples were 32.9–74.7 ms for Q04 and 30.1–30.8 ms for Q09. These
are read-only evaluator observations from the retained Graph. They establish
the effect of the work and result limits under that order. Ordinary Buddy
selection, end-to-end latency, and present production corpus coverage still
need measurement. Gold and witness positions stayed local.
[Core bounded lexical read](https://github.com/Drakosfire/DungeonMind/pull/325) · [Aggregate read-only receipt](evidence/retained-recap-passage-coverage-q04-q09.json)

A later read-only diagnostic used the four Core #327 transfer waves with the
same source order and literal terms. Q04 scanned 492 spans and Q09 493. Both
Q09 witnesses reached the scan and matched literally. Neither survived the
first 32 results. Reusing Buddy's chronology rule on passage hits or on
per-source unions of those hits produced no unique window. Q04 still had one
witness without a literal match, so keep its qualified Graph path. The
larger scan moves the Q09 failure to ranking. It supplies no ordinary
selection or latency proof. [Aggregate diagnostic](evidence/bounded-lexical-nomination-waves-q04-q09.json)

Two retained #323 Event result sets also contained zero complete witness
occurrences for these misses. Each returned 32 incomplete results per case.
The visible-scope and full-capture top-48 sets shared 24 exact rows for Q04
and 25 for Q09. The earlier ordinary controls established Event relabeling
and reopening of surrounding passages. Their source priority was derived
from full-body lexical scores. A passage-only reader needs its own qualified
priority signal before the work cap, and evidence at the return cut.
[Event read and ballot qualification](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#ordinary-ballot-qualification-and-current-witnesses)

Use the existing bounded proofs before scheduling retained publication.
Nomination was the first observed exclusion in the fixed-order Core check.
Preserve the ordinary Graph evidence that already covers Q04 with Event offers off.
For Q09, follow a containing proof through the admitted candidate set, exact
passage offer, grant, reopen and writer evidence. Keep source-only coverage
checks on a case with no supporting assertion. Publish a missing range when
authorized proofs cannot cover it. Carry incomplete coverage when a limit
leaves evidence unexplored. [Shared retrieval decision](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps)

The later ordinary `3bea8d80f9fc` replay cited five successful writer
passages, one in Q04 and four in Q09. A separate read verified all five
saved ranges against the exact evaluator source revisions and slice digests.
Zero had a single existing published proof covering the complete saved
range. The historical witness check qualifies the narrower evidence
occurrences. A release using smaller proofs must qualify the evidence in
its changed packet. A change claiming identical selected reads needs exact
proofs for those original ranges. [Ordinary replay evidence](#current-q04-and-q09-on-the-ordinary-build-route) · [Aggregate read-only receipt](evidence/retained-recap-passage-coverage-q04-q09.json)

#### What publication alone would preserve

On the same read-only evaluator, Buddy's current recap publisher generated
passages from the exact saved source revisions. The ordinary Q04 writer
selected one uncertain whole-recap read alongside the Graph evidence. The Q09
writer selected three whole recaps and one lexical section. All five saved
intervals verified against the source bytes. The current publisher reproduced
the Q09 section's byte range and digest exactly. The four whole-recap
selections require passage-level qualification. The generated passages
contained all four checked historical evidence occurrences across the cases.
[Read-only geometry and ranking receipt](evidence/broad-recap-publication-check-q04-q09.json)

Generate the current geometry for each exact recap revision in the retained
ordinary ballot, then score the generated passages with the existing Buddy
lexical score and ordinary question. The read-only comparison considered
**429 Q04 passages** and **420 Q09 passages** before any scan cap, and ranked
**246** and **209** literal hits. The exact Q09 section ranked third in this recap-only
scope. The ordinary whole-body search had ranked it second. Neither top 32
contained a checked historical occurrence. This isolates the ranking gap
even when every generated passage can compete. The comparison generated
publication inputs locally and made no publication, provider calls, or
ordinary passage selections.

The shared broad path still enumerates exact source revisions and opens
whole recaps before it can score their sections. Core's landed
`search_admitted_native_spans` searches a bounded caller-selected prefix.
Its Event projection covers Graph-backed evidence and the Buddy consumer
currently derives source priority after lexical capture. Preserve the
qualified Q04 Graph path. For Q09, reuse the publisher's geometry and
existing lexical score as the starting point for metadata-first nomination.
Trace the three whole-recap selections to the evidence the bounded route
must supply and measure survival at the candidate and return limits. A
publication-only backfill cannot qualify this cutover, and a higher scan cap
still leaves the observed ranking failure.
[Shared capture owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) · [Pinned Core search](https://github.com/Drakosfire/DungeonMind/blob/05526a899acd8d5f70aee3f71b13b00500457f27/src/dungeonmind/application/vnext/native_source_access.py#L560)

### Skip post-cutoff recap bodies before lexical capture

The ordinary offer producer already excluded recaps after an explicit
session cutoff, even after expansion. Discovery still opened and parsed
those bodies under the shared search grant. Build, Plan and Play now apply
that cutoff before the body batch when the capture's exact registered
origin, revision and digest establish a later session. Unknown placement
keeps its existing behavior. The offer filter remains, and human-adopted
source reads keep their separate grant.

Three alternating pairs on the retained Q14 and Q15 questions held the
evaluator Graph and source epoch fixed. They replayed acquisition and
lexical scoring, without a provider. The surviving catalogs and literal term
sets matched exactly, and all eight retained selected source reads remained
in scope. Distinctiveness ranks changed because they now use only the scanned
scope. The replay measures these components. It leaves ordinary production
latency and evidence qualification to the signed-in and writer-off checks.

| Case | Full bodies before → after | Body bytes before → after | SQL statements before → after | Capture and scoring median |
| --- | ---: | ---: | ---: | ---: |
| Q14, through Session 9 | 71 → 42 | 370,084 → 170,475 | 150 → 69 | 99.278 → 54.202 ms |
| Q15, through Session 10 | 71 → 44 | 370,084 → 180,229 | 150 → 75 | 98.449 → 55.519 ms |

[Matched replay receipt](evidence/retained-post-cutoff-capture-q14-q15.json)

Buddy #5871 activated as `a968df6823b`. In signed-in Build, a Session 3
question reopened one passage whose session could not be verified. The
reply reported independently acquired Graph evidence from Session 23 and
stated partial coverage. The first Plan Session 5 question read an eligible
passage and returned partial without a citation. A narrower Session 5 guardhouse
question in Plan and Play found the correct supporting sentence. Both citations
reopened as full documents. Play finished that direct read before lexical
discovery and retained the citation after reload. These are observed route
and evidence results. The paired component receipt supplies the read-count
and timing comparison.
[Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47282399674) · [First coverage gaps](https://github.com/Drakosfire/DungeonMindBuddy/pull/5871#issuecomment-7403731884) · [Signed-in verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5871#issuecomment-7403798837)

### Direct choices open published recap passages

Buddy #5873 is live on `bbf71ecb1558` with Core #328 at `05526a899acd`.
After the existing exact-revision grant commits, a registered direct choice
reads one bounded batch and selects one supporting range. The App settlement
records the published span and the citation viewer reopens that exact range
under current access. Core exposes the already verified source byte length
without another query.
[Buddy change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5873) · [Core pin](https://github.com/Drakosfire/DungeonMind/pull/328) · [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47287254174)

On the retained Session 5 revision, three alternating read-only pairs compared
one 6,811-byte legacy body transfer with one batch of four published ranges
totaling 6,561 bytes. The bounded reader selected 1,635 bytes containing the
same supporting sentence, with identical offsets and digest against the old
body. The batch reported incomplete and excluded the whole-body proof. Core
still hashes the stored body inside PostgreSQL. The median admitted read was
5.246 ms on the legacy route and 5.583 ms on the bounded route with scoring.
These samples qualify transferred bytes and the known supporting range.
[Exact prior range check](https://github.com/Drakosfire/DungeonMindBuddy/pull/5871#issuecomment-7403815719) · [Matched read samples](https://github.com/Drakosfire/DungeonMindBuddy/pull/5873#issuecomment-7404348805)

The ordinary signed-in test on each surface saved a **Published recap passage**
citation for the named Session 5 guardhouse question. All three reopened the
supporting passage after reload. On the predecessor, the same Build question
returned a **Full document** citation from a conversation that had a previous
answer. The new Build turn used an empty transcript. Provider responses and
acquisitions varied. The live timing difference is observational.

| Ordinary turn | Send → dispatch | Send → context ready received | Send → first usable | Send → saved render | Jev calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build predecessor | 7.7 ms | 52.509 s | 59.892 s | 71.074 s | 5 |
| Build #5873 | 14.7 ms | 36.370 s | 40.682 s | 46.883 s | 5 |
| Plan #5873 | 281.2 ms | Unobserved | 43.332 s | 43.332 s | 3 |
| Play #5873 | 13.9 ms | Unobserved | 37.498 s | 37.498 s | 3 |

The browser's context-ready receipt and the host's verified writer-ready
boundary use different clocks. These traces used the normal writer. Build,
Plan and Play each read the named recap successfully, then observed another
four, five and five sections from that same recap respectively. Their saved
citations used the direct passage. The shared lexical route still does
overlapping acquisition. Qualify its passage-only replacement and the broader
Q09 nomination separately. Keep the writer-off cohort and end-to-end latency
gate open.
[Signed-in traces and limits](https://github.com/Drakosfire/DungeonMindBuddy/pull/5873#issuecomment-7404557590)

### Named recap lexical discovery uses published ranges

Buddy #5875 is live on `c751a5269b81`. The named recap leaves the ordinary
full-body discovery batch. Search opens published ranges, and a selected run
reopens the exact pins after App commits section grants. The focused ordinary
Build fixture records one search, two grants, two exact observations and one
selected Core batch. Its saved citation reopens the exact bytes. The
129-candidate check verifies interleaving across named sources and partial
coverage at the cap.
[Buddy change and review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5875#issuecomment-7404971885) · [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47291685673)

The same Session 5 question in fresh signed-in Build, Plan and Play chats
again saved an exact published citation and reopened its supporting text
after reload. The lexical route observed three named published sections in
Build, two in one group in Plan, and three across two groups in Play. Build
also read an unrelated legacy section. That route still has whole-body
discovery for sources outside the named scope.

| Ordinary turn on #5875 | Send → dispatch | Send → context ready received | Send → first usable | Send → saved render | Jev calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | 6.2 ms | 49.571 s | 57.143 s | 68.490 s | 5 |
| Plan | 215.6 ms | Unobserved | 37.538 s | 37.538 s | 3 |
| Play | 4.4 ms | Unobserved | 44.543 s | 44.543 s | 4 |

Compared with the fresh #5873 observations, Build was 13.20 s later to
browser context ready and 21.607 s later to saved render. Plan saved 5.794 s
sooner. Play saved 7.045 s later and made one extra Jev call. Both Build
turns made five calls. On the execution trace clock, the selected section
observations moved from 26.0 s to 34.5 s, and the fifth Jev authorization
moved from 28.1 s to 39.7 s. These trace markers fall within the same turns
as the browser measurements. Changed provider responses and selected work
leave the Build and Play increases unattributed. The live checks used the
normal writer.
[Signed-in traces and observed timing differences](https://github.com/Drakosfire/DungeonMindBuddy/pull/5875#issuecomment-7405210434)

One local writer-off Build pair used the same fixture question and scripted
Jev policy. The first arm used the legacy full-body route by turning off
named passage routing in the fixture. The bounded arm ran second. Both made
five Jev calls and selected two reads containing the supporting fact. The
first two exact Jev requests matched. The later requests, excerpt digests,
and some fixture IDs differed. Writer packets were 7,735 and 7,757 bytes.
Dispatch to verified writer-ready was 1,449.18 and 1,243.13 ms. The adapter
used in-memory Core and did not retain first-Jev or SQL timing. This ordered
pair exercised the changed route with writer transport stopped. It leaves the
live timing differences unattributed. Keep #5875 out of the qualified latency
baseline while those differences are isolated. The writer-off cohort gate
stays open.
[Local pair and measurement limits](https://github.com/Drakosfire/DungeonMindBuddy/pull/5875#issuecomment-7405267743)

#### Host partition of the slower Build turn

The exact #5875 provider attempts joined to the allowlisted host timing
records for all three turns. Offsets below start at server ingress. Browser
context-ready receipt is a separate milestone from verified writer-ready.
The predecessor container was gone when the logs were collected. Its complete
host record remains unavailable, so this partitions the slow turn without
assigning the between-release difference.

| Surface | Ingress → first Jev dispatch | Ingress → verified writer-ready |
| --- | ---: | ---: |
| Build | 1.609 s | 53.278 s |
| Plan | 2.818 s | 27.001 s |
| Play | 2.959 s | 33.230 s |

In Build, **19.921 s** passed from Jev's fourth response body to the fifth
dispatch. App operation intervals covered **16.381 s**, other retained work
covered **3.470 s**, and **69.8 ms** remained uncovered. The selected body
grant and observation took **4.112 s** and **3.076 s**. They each issued 23
SELECT tags and one commit. The two source materialization intervals totaled
**1.439 s**, including **1.328 s** overlapping a lease renewal. Count that
overlap once. After the fifth response body, App intervals covered **7.164 s**
of the **8.599 s** interval before verified writer-ready.

The body grant and observation producers resolve the pending owner again
after the service has validated the locked Turn. The existing closed owner
handoff covers direct source and lexical discovery producers. Apply that same
handoff to the selected body pair after verifying their exact authority,
execution prefix and recovery boundaries. Preserve the prospective suffix
validation and independent current access checks on either side of Core I/O.
Use a fixed writer-off pair to count the removed validation passes before
accepting a latency improvement.
[Retained timing partition](evidence/live-named-recap-lexical-c751a5269b.json) · [Pending App owner](../../src/application_state/agent_conversation/service.py) · [Selected body producers](../../src/application_state/agent_conversation/native_reads.py)

#### Selected body transactions reuse the current owner

Buddy #5878 is live on `0a8d67353ffe`. The fixed Build comparison removes one
owner binding in the grant and one in the observation. Both arms produced the
same source ballots, writer packets of 6,376 and 13,236 bytes, and exact saved
citation. The mark before the fake writer was **1.293 → 1.107 s** in one
ordered pair. The candidate ran second.
[Fixed comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/5878#issuecomment-7405570461) · [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47295480366)

The same fresh signed-in Build question reached the changed transactions and
reopened its saved published passage. Both releases made five Jev calls.

| Observed host operation | #5875 | #5878 |
| --- | ---: | ---: |
| Selected grant | 4.112 s | 2.916 s |
| Selected observation | 3.076 s | 1.335 s |
| Combined SELECT and commit tags | 46 / 2 | 46 / 2 |
| Fourth Jev response body → fifth dispatch | 19.921 s | 18.701 s |
| Ingress → verified writer-ready | 53.278 s | 71.256 s |

The changed App intervals were **2.938 s** shorter in this observation.
Before the fourth Jev dispatch, the trace was already **9.620 s** later.
Fourth and fifth Jev response-body times added **3.061 s** and **1.509 s**
respectively. The interval after the fifth response body and before verified
writer-ready added **4.912 s**. Those disjoint trace-clock differences and
the shorter source interval explain the direction of the total turn change.
Browser saved render moved from **68.490 s to 88.964 s**. Different provider
timings and selections limit this one production comparison. Keep the fixed
proof of the removed work, and keep total latency qualification open.
[Signed-in verification and joined host times](https://github.com/Drakosfire/DungeonMindBuddy/pull/5878#issuecomment-7405762212)

### Backfill proves ancestry using historical links

One retained-source publication added four proper Session 5 ranges. It walked
543 parent links with 1.67 GB of stored Graph payload through the source root
and took several minutes. The stored size describes the history. Wire traffic was unmeasured. The publisher uses the current Graph and the exact admission
link. Intermediate Graph bodies did not contribute to the new ranges.
[Production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5881#issuecomment-7406855954)

Core #330 reads authenticated revision links during fresh PostgreSQL source
extension. It retains full verification of the current Graph, the publishing
parent, exact source bytes, and the full history for retry and outcome
recovery. On a fixed local fixture, three alternating pairs computed identical
receipts and rolled back. Historical body reads fell from 31 to zero and local
publication median fell from 17.287 to 14.786 ms. The next production check is
one retained-source expansion with exact reopens. User-turn speed remains a
separate writer-off measurement.
[Core implementation and review](https://github.com/Drakosfire/DungeonMind/pull/330)

### Published-recap pair failed broad activation

On Buddy `a3b2306f61fb4431727b7caf9b74bb33f8e1d824`, the two ordinary
Build turns reached writer-ready with 715 exact citation reopens.
Q04 kept 4/4 required items and Q09 fell from 8/8 to 7/8. Each turn also
reassembled one whole recap across proper range reads. Keep broad
activation and the full writer-off cohort gate open.
[Qualified release pin](https://github.com/Drakosfire/DungeonMindBuddy/pull/5883) · [Sanitized capture and check counts](evidence/retrieval-published-recap-q04-q09-a3b2306f61f.json)

The isolated copy started at the retained Elderwyld Graph and epoch 194.
The existing producer added 408 proper ranges to 48 registered recaps
and reused 35 registered intervals. The final Graph retained all 841
old evidence references, the same source revision digests, and the same
entities, assertions and aliases. All 408 new ranges reopened exactly.
The ordinary route used a non-writing Core login, Event offers off,
`jev-1.14.0`, one fresh conversation per question, and a local writer
transport guard. The earlier runtime launch stopped before Jev because
the tokenizer was unset. Its disposable App clone was removed. The
replacement used the verified offline tokenizer and one App clone for
both captures. Both disposable fixtures were removed after verification.
Gold scoring used the registered grouped-witness predicate locally.

| Dispatch-clock measure | Q04 earlier → published | Q09 earlier → published |
| --- | ---: | ---: |
| First Jev transport entry | 386 → 281 ms | 329 → 232 ms |
| Verified writer-ready | 25.219 → 14.343 s | 36.987 → 23.017 s |
| Local writer transport entry | 25.948 → 15.015 s | 37.530 → 23.538 s |
| Jev calls | 5 → 5 | 10 → 11 |
| Body section grants and successful observations, each | 11 → 28 | 21 → 25 |
| Writer request bytes | 234,425 → 237,936 | 80,214 → 69,639 |
| Exact citation reopens | 610 → 612 | 104 → 103 |
| Required items | 4/4 → 4/4 | 8/8 → 7/8 |

The candidate ran with fresh Jev responses, a later Buddy revision, and
added source proofs on a derived Graph. The elapsed differences are
observational. Dispatch excludes browser Send, and the guarded writer entry
has no provider response. Jev reported 218,367 input and 42,671 output
tokens across 16 calls. Costs were unavailable. The trace recorded four
and twelve source grant-group spans. App's completed outer operations
before writer-ready recorded 89 and 124 commit tags. Q09 retained 96 of
143 App operations, so its count is a lower bound. Storage scopes and
enclosing retrieval and provider spans overlap. Use each count and clock at
its own boundary.

**The loss moved downstream.** The missing Q09 item is the historical miss.
Both exact supporting occurrences were published, acquired, and selected.
They reached the final Jev selection together in a single unit, as verified
against the retained request bytes and ledger catalog. The 56-unit,
117,387-byte ballot classified that unit `irrelevant`, which excluded
it from the writer packet. The fourth Jev call selected the range. The
eleventh and final call was the first exact Jev request to include the
complete projected passage. A change to this decision needs to preserve
text-aware relevance and evidence coverage. Make the final decision
justify its work with a fixed-input comparison. Passing all acquired text forward would also change packet
size and relevance, so measure both. [Writer selection and closure](../../src/application_state/agent_conversation/writer_evidence_selection.py)

The earlier 8/8 Q09 run also relied on final selection. Its tenth Jev
request was the first to show both complete supporting occurrences. Jev kept
the 6,294-byte whole-recap unit as `direct_support`. The published-range run
showed the same 23 lines from the same exact source revision, as one
4,110-byte proper passage at the end of the recap. Jev marked it `irrelevant`.
The writer request contained both occurrences before the change and neither
after it. Both final requests were matched against their prompt-reference
digests and the committed selection catalogs. The earlier ballot SHA-256 was
`23caf649eec4667706133c36dc727cc36ffdefa2d3af50211c764f2509c48ef7`.
The published ballot SHA-256 was
`a78fae606e6426282dc749851a180618c0af44f187c9655ce3aec972daa391ef`.

The earlier ballot had 45 units and 324,504 bytes. The published one had
56 units and 117,387 bytes. The passage also had different labels and
relative line numbers. The changed extent, surrounding ballot and fresh
provider responses leave the cause of the different judgment unresolved.
An earlier handle choice in either trace cannot stand in for text-aware
selection. To combine those decisions, show the exact bounded passage at an
existing decision after acquisition and prove that useful evidence survives
to the writer without a second decision on the same input.

Q09 has a specific boundary to test. Its tenth call returned
`finish_retrieval`, and no source read or Graph observation landed before
writer selection. Those calls sent 57,950 and 117,387 bytes. Their recorded
authorization-to-first-response waits were 670 ms and 1,289 ms. A combined
finish and evidence decision could remove one dispatch on that path. Q04 hit
the final batch boundary after its fourth Jev response. It recorded 28 body
and 15 direct source observations before writer selection. Preserve a first
text-aware decision for material acquired in that terminal batch. This pair
rules out deleting the final call across both paths on the same premise.
An offline sizing check composed both unchanged Q09 question sets and
states. The 153-question request occupied 175,319 bytes, with an 82,124
input estimate and a 65,458 peak per-question estimate. The current
accounting accepted it under the existing 262,000 long-context limit. It
would move the earlier navigation call from default to long context. This
establishes capacity only. Sending all 97 navigation questions and 56
relevance questions together has no measured quality or latency benefit.

An offline packet reconstruction checked the alternative of forwarding all
acquired evidence. It reproduced both published writer requests byte for
byte and matched their recorded input estimates before changing only the
evidence frame. Bypassing the vote kept every existing exact body proof and
left Graph support unchanged. It made the omitted Q09 evidence available
again in the packet. The existing Plan passage-only projection produced the
same evidence frame as the unfiltered Build projection on both captures.

| Published Build capture | Body supports, recorded → unfiltered | Writer request bytes | Writer input estimate |
| --- | ---: | ---: | ---: |
| Q04 | 3 → 48 | 237,936 → 313,355 | 107,672 → 141,436 |
| Q09 | 3 → 56 | 69,639 → 166,714 | 34,074 → 77,816 |

Neither packet policy had a local writer context limit or output reserve.
Exact recap body range overlap accounted for at most 9,768 bytes in Q04 and
9,109 bytes in Q09. Eliminating that overlap alone would leave most of the
extra prose. These are retained-input composition checks. The altered
packets did not go through admission or a provider. The relevance vote
therefore has a measured compression purpose, but its separate dispatch
and loss of useful evidence still need to be addressed together.

The exact retained Q09 ballot used the same generic source label for all
55 published recap units. Each unit already had a verified presentation
name, campaign and session in its acquired catalog. The omitted witness
unit had those fields too. Two fixed-input Jev calls changed only those
verified presentation names, with the original model and context mode.
The Q04 call retained the same three units. In Q09, the omitted witness
slot was again classified `irrelevant` and one other previously retained
unit was dropped. No writer ran. This observed comparison leaves the
Q09 gate open and provides no basis to ship the label change alone.
[Exact ballot receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5889#issuecomment-7411142753)

**Range-shaped calls still reassembled recaps.** The instrumented Core
source view recorded zero whole-recap requests. It transferred 972 and
850 recap range records, totaling 713,224 and 663,622 bytes during Q04
and Q09 acquisition. The union of intervals reached one entire source in
each turn. With repeated ranges counted, the total transferred bytes met
or exceeded body size for 47 and 37 recap revisions. Each case recorded
one lexical search. The reassembled source appeared in both a lexical
catalog and a Graph assertion read in each case. Q09 also issued a direct
grant for its reassembled source. These observations identify overlapping
owners. The transfer counts cover the adapter boundary. SQL-internal payload reads and digest work have a separate
boundary. Core reads span bytes to produce term hits and exact pins.
The match shortlist and selected reads open ranges again. The per-source
Core check applies to one call. Check the exact interval union across
discovery, match acquisition and selected reopens in one ordinary turn,
then qualify used Q04 and Q09 evidence before a broader backfill. The
final cited intervals covered zero complete recaps. The largest cited
union covered 99.92% of its body in Q04 and 94.60% in Q09.
[Core nomination and read boundaries](https://github.com/Drakosfire/DungeonMind/blob/c4711ebb02c7c989fd0112b0e715521f709cd3ca/src/dungeonmind/application/vnext/native_source_access.py#L560) · [Published lexical owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py)

#### Compute literal passage terms at publication

Moving literal matching from Core Python into PostgreSQL eliminated passage
prose in the nomination query result. It still read and checked all 422,796
passage bytes during the request. On one disposable PostgreSQL fixture with
48 synthetic sources, both implementations returned the same ordered hits for
all 432 candidate spans. The final SQL variant took **71.477 ms** on its first call
and **32.269 ms** at the median of three repeats. The existing body reader
took **28.057 ms** and **28.244 ms** respectively. These are component timings
in one process, with no Jev calls. The first-call figures carry no cold-buffer
claim. The SQL variant was discarded before merge.
[Existing Core reader at the comparison base](https://github.com/Drakosfire/DungeonMind/blob/c4711ebb02c7c989fd0112b0e715521f709cd3ca/src/dungeonmind/application/vnext/native_source_access.py#L560)

An offline read of 48 retained recap revisions used their 408 new
exact ranges and verified 274,466 span bytes. Applying the existing literal
word and case-fold rules during preparation produced 28,822 term-to-range
memberships. The prepared terms reproduced the existing match on those
specific ranges for Q04 (227 matching ranges, 413 term hits) and Q09
(196 ranges, 348 hits). This checks literal match equivalence on the
prepared ranges. Candidate survival under the live limits, passage
acquisition across read owners, packet coverage, and dispatch-to-ready
latency still need ordinary-path evidence. [Passage-only design](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps)

Core #331 merged at `3875058b23746d86a58b5c2ea61b486e0b57d42b`. On the
fixed 48-source synthetic case, the published-term reader returned the same
432 ordered nominations as the slice reader. It extracted zero source
bytes where the slice reader examined 422,796 bytes. Median repeat time
was **29.612 → 22.370 ms**. This isolates Core nomination under a shared
qualification path. Exact selected reads still verify source and slice
digests. [Core implementation and evidence](https://github.com/Drakosfire/DungeonMind/pull/331)

For Buddy adoption, apply Core migration `0025_native_span_terms` from
the exact landed source tree to the WorldGraph authority. The Buddy
dependency wheel does not contain Core's migrations. Prepare the retained
published pins under the serving interpreter's Unicode term policy and
confirm the runtime role can read the derived rows before switching Buddy's
pin. Check both missing metadata and current authority through discovery
and exact reopen. [Core cutover contract](https://github.com/Drakosfire/DungeonMind/blob/3875058b23746d86a58b5c2ea61b486e0b57d42b/Docs/Handoffs/HANDOFF-RETRIEVAL-core-event-passage-read.md#prepare-retained-passages-before-consumer-cutover)

The [preparation command](../../scripts/prepare_published_recap_terms.py)
pins the current Graph and source epoch, discovers published recap passage
proofs, and emits a preparation digest. Apply that digest with the serving
Python and runtime role. The command uses Core's exact-pin preparation and
checks a literal nomination and exact reopen for each source with searchable
terms. It emits counts and identifiers for the authority, while source text
stays in the process. The current serving reader found **12 passages in two
sources** at `rev:411f545f871957f493621ed3e7e98662`, epoch 1234. This covers
already published passages. It authorizes no broader corpus publication.

The isolated migration rehearsal started on `0024_selective_read_projection`
with two published recaps and four proper passages. The generated Core DDL
applied atomically with `SELECT`, `INSERT` and `UPDATE` on the derived table
for `dmb_graph_runtime`. The current reader returned identical exact hits
after migration. Preparation refused a changed plan, produced identical
results on retry, preserved the Graph head and source epoch, and gave the new
reader the same exact hits and reopens. The disposable database was removed.

Production WorldGraph advanced to `0025_native_span_terms` while Buddy
continued serving on its existing image. Preparation under `dmb_graph_runtime`
wrote terms for all 12 pinned passages. Both sources produced a literal
nomination and an exact reopen under the same Graph revision and epoch.
The release candidate's ordinary Build and Plan published-recap tests and
Play selected-source control passed with fixed provider responses in one
owned App clone. These checks qualify the cutover boundary and leave
production turn latency to the ordinary serving trace.
[Production preparation receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5887#issuecomment-7410267463)

##### Ordinary turns after the term cutover

Buddy `4ac985e2d8` served the 12 prepared passages. The same fresh Session 6
question ran through ordinary signed-in Build, Plan and Play. All three saved
citations reopened with HTTP 200. These are server POST clocks with the writer
enabled. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47327110456) · [Live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5887#issuecomment-7410622609) · [Trace counts](evidence/retrieval-live-published-terms-4ac985e2d8.json)

| Surface | POST → first Jev | Jev calls / source groups | POST → verified writer-ready | Final Jev body → writer-ready |
| --- | ---: | ---: | ---: | ---: |
| Build, serial retry | 1.359 s | 5 / 3 | 39.425 s | 5.338 s |
| Plan | 2.143 s | 3 / 2 | 43.310 s | 19.714 s |
| Play | 1.970 s | 3 / 3 | 46.122 s | 26.191 s |

The first Build attempt stopped at writer-selection authorization after
four acknowledged Jev calls, one search, four body observations and one
direct observation. It reached neither writer-ready nor a saved citation.
The serial retry completed with the same exact excerpt as the prior release.
Both completed Build turns issued 983 App SELECT tags and 91 commit tags.
Writer-ready fell from 44.146 s to 39.425 s. Jev dispatch-to-body fell from
6.278 s to 4.309 s and final Jev body to writer-ready fell from 6.617 s to
5.338 s. The production runs used fresh provider responses, so the live
delta is observational. The first interruption has no established cause.

Plan spent 13.920 s of its final 19.714 s within App operation spans and Play
spent 20.738 s of its final 26.191 s within App operation spans. The App and
retrieval-work spans overlap by 4.050 s and 13.592 s respectively. Once each
overlap is counted once, uncovered time is 83 ms for Plan and 61 ms for Play.
The largest App interval in both tails was `authorize_native_writer` at
5.024 s and 5.714 s. Hold the exact selected reads and writer packet fixed
when judging whether that authorization repeats a proof available earlier.
The broader writer-off cohort, cumulative recap exposure and Q09 evidence
coverage still require qualification.

##### Whole-body lexical fallback retirement

With the publication-term reader deployed, the shared lexical producer
still sent recap revisions without tagged passages to the generic full-body
reader. The optional Event switch also disabled the tagged passage path.
The retirement candidate removes both routes before Core prose acquisition.
Direct source choices use the same recap classification, including sources
without a registry origin. Unprepared recap coverage is reported as partial.
Event scope includes admitted recap metadata independently of lexical matches.
An Event-only hit needs a containing published proof before it can open an
exact passage or become an offer. Missing containing proofs leave Event
coverage partial and preserve the other verified offers.
Exact saved citation reopens retain their original evidence.
[Shared acquisition decision](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps)

The production catalog at `rev:411f545f871957f493621ed3e7e98662`, epoch 1234,
contains 48 admitted recap revisions. All have the registered recap origin.
Only two have tagged passages and prepared terms. The read-only inventory
examined metadata. Switching off the fallback on that state would remove
46 revisions from broad lexical discovery. All 48 artifact, revision and
digest triples match the retained publication plan. Its 396 planned ranges
cover the 46 remaining revisions, each with at least one planned range.
Reuse that plan and qualify required Q04 and Q09 evidence before switching
the serving path. Authored references and the cumulative acquisition limit
across separate Graph and source reads remain separate verification boundaries.

The exact retirement reader at `fa9dd5dab11` was then exercised on the
same isolated derived Graph revision `rev:47b0b4ccb43405f0c8f2c79b3e27b514`
and epoch 242. The landed Core term migration ran before publication. All
408 new ranges reopened exactly, and term preparation produced an exact
nomination for each of the 48 recap sources. The ordinary Build turns used
live Jev, a read-only Core login and one disposable App clone. The writer
stopped at local transport. Both owned fixtures were removed.

| Dispatch-clock measure | Q04 | Q09 |
| --- | ---: | ---: |
| First Jev transport | 317 ms | 240 ms |
| Verified writer-ready | 19.847 s | 20.029 s |
| Local writer transport | 20.188 s | 20.614 s |
| Jev calls / source grant groups | 7 / 6 | 10 / 9 |
| App SELECT / commit tags retained before ready | 1,205 / 114 | ≥1,382 / ≥127 |
| Writer request bytes | 235,167 | 75,505 |
| Required evidence / exact citation reopens | 4/4 / 612 | 8/8 / 105 |
| Whole recap requests / complete recap range unions | 0 / 2 | 0 / 1 |
| Recap transfer bytes / distinct bytes | 477,251 / 232,769 | 364,192 / 179,032 |

Q09's final Jev ballot classified the same 4,110-byte witness-bearing
passage `uncertain` and kept it, with both complete occurrences in the
writer request. The earlier published ballot called it `irrelevant`. The
new ballot had 52 units and 112,013 bytes and used a fresh provider
response. The result qualifies this pair's observed evidence. It leaves
repeatable quality and the 15-case speed gate open. Q09 retained 96 of
121 App operations. Q04 retained all 91. Counts refer to completed App
operations ending before readiness. The pair recorded 235,862 Jev input
and 45,825 output tokens across 17 calls. Cost was unavailable.
[Qualification receipt](evidence/exact-passage-only-reader-fa9dd5dab11.json)

Range reassembly still blocks the production switch. The Q04 turn
acquired one 5,303-byte recap whose retained Graph support alone covered
5,299 bytes, and both turns acquired all 4,353 bytes of another recap
through 31 returned ranges each. Lexical offers, selected body reads,
direct observations and Graph supports shared that source. Removing every
citation from the reassembled revisions retained all 12 required items
when scored locally. A second fixed-capture check charged each returned
recap range in order and refused a transfer once the source's cumulative
bytes would reach its body size. It retained 610 of 612 and 102 of 105
existing citation proof sets and all 12 required items. Recap transfers
would have been 241,676 and 215,670 bytes respectively. The check holds
all later decisions fixed. It qualifies the proposed regression fixture
and leaves changed choices, partial results and live timing to the actual
shared pre-transfer bound.

The first shared-cap candidate, `d8dd8d9258f`, enforced the transfer bound
on the same derived Graph and epoch. Neither case made a whole-recap call
or transferred a full recap's cumulative bytes. Q04 transferred 210,751
recap bytes and reached writer-ready in 22.811 s. Its 4/4 required items and
609 offered citations reopened exactly. Q09 transferred 217,081 recap bytes
and reached writer-ready in 15.869 s. Its authenticated packet covered only
4/8 required items from retained support locations. The bulk citation
verifier stopped because it expected the original batch's unavailable set
to equal the result of an unrestricted historical reopen. The ordinary
citation endpoint checks the cited record and exact proof. Keep the failed
verifier outcome with the coverage failure.
[First shared-cap qualification](evidence/first-cumulative-recap-cap-d8dd8d9258.json)

All four missing Q09 items were present in the transferred ranges, the
committed lexical offers and the selected body grants that settled without
text. They were absent before the writer relevance decision. Discovery had
already paid for their exact bytes. A second transfer competed for the
remaining budget and dropped them. Reuse the captured text under the same
exact source scope after the selection grant. Keep an explicit recovery
check for changed authority or missing in-memory state. The fixed-input
byte reduction alone did not qualify the first cap for rollout.

The reuse candidate at `b287e2ae64` kept the transfer limit and restored
all eight Q09 items at acquisition. The final Jev ballot received both
exact occurrences of the historical missing item in the same 4,110-byte
passage. It sent 47 units and 99,763 bytes. Jev classified the passage
`irrelevant` and dropped it, leaving 7/8 in the writer packet. This is
the same downstream loss observed in the earlier published-range
capture. The fixture used the same Graph revision and source epoch.
Citation readback verified each included assertion's original exact proof
without requiring the historical reopen to reproduce earlier budget
denials. All 674 offered citations reopened. Both isolated fixtures
were removed.

| Writer-off measure | Q04 | Q09 |
| --- | ---: | ---: |
| Dispatch → first Jev / verified writer-ready | 316 ms / 14.958 s | 239 ms / 20.898 s |
| Dispatch → local writer transport | 15.266 s | 21.427 s |
| Jev calls / source grant groups | 6 / 4 | 12 / 10 |
| Retained App SELECT / commit tags before ready | 1,011 / 97 | ≥1,435 / ≥131 |
| Writer bytes / required items / exact reopens | 228,084 / 4 of 4 / 609 | 85,689 / 7 of 8 / 65 |
| Recap transfer bytes / distinct bytes | 207,520 / 181,715 | 214,896 / 176,174 |
| Whole requests / full cumulative recap transfers | 0 / 0 | 0 / 0 |

Q09 retained 96 of 146 App operations. The pair used 190,597 Jev input and
36,605 output tokens. Provider cost was unavailable. The new arms made
fresh choices, so their wall times are observations. The ordinary
provider-free route verified exact reuse with no second physical passage
batch. A focused test verified bounded reopening after an epoch advance. The production
switch still requires full writer-packet evidence on the capped path.
[Reuse qualification](evidence/recap-discovery-reuse-b287e2ae64.json)

On the same retained acquisitions, the existing passage projection can
forward all exact acquired evidence, including the missing Q09 support.
It sends no whole recap rows. Removing the final eligibility request and
forwarding the larger writer projection would reduce combined request
bytes from 249,714 to 245,523 for Q04 and from 185,452 to 166,378 for Q09.
The writer request alone grows from 228,084 to 245,523 and from 85,689 to
166,378 bytes. This is offline packet composition. The final vote still
compresses the writer's input, and the smaller combined footprint
supports testing whether the extra decision pays for itself when the
passage packet already fits. Measure writer-off readiness and signed-in
reply delivery separately before replacing the current handoff.

##### Forward bounded passages without a final Jev vote

Candidate `b4bbbda3e4d` used the same frozen Graph revision and epoch,
published ranges, and ordinary Build questions as the reuse run. The
existing atomic writer authorization admitted the exact acquired passages
when the complete writer request fit the bound. Both turns skipped the
final Jev selection request and its separate receipt. Focused controls
kept selection for an oversized packet or a whole-document acquisition.
[Design](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps) · [Exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5889#issuecomment-7412894520) · [Qualification](evidence/bounded-passage-writer-handoff-b4bbbda3e4d.json)

| Writer-off measure | Q04 reuse → handoff | Q09 reuse → handoff |
| --- | ---: | ---: |
| Dispatch → first Jev | 316 → 327 ms | 239 → 237 ms |
| Dispatch → verified writer-ready | 14.958 → 13.446 s | 20.898 → 16.793 s |
| Dispatch → local writer transport | 15.266 → 14.115 s | 21.427 → 17.014 s |
| Jev calls / source groups | 6 / 4 → 5 / 4 | 12 / 10 → 10 / 9 |
| Retained App SELECT / commit tags before ready | 1,011 / 97 → 913 / 88 | ≥1,435 / ≥131 → ≥1,437 / ≥131 |
| Writer request bytes | 228,084 → 249,039 | 85,689 → 162,304 |
| Required items / exact reopens | 4/4 / 609 → 4/4 / 628 | 7/8 / 65 → 8/8 / 94 |
| Whole recap requests / cumulative body-size transfers | 0 / 0 → 0 / 0 | 0 / 0 → 0 / 0 |

In the reuse traces, the span from the first final-selection preparation
operation to the end of its settlement was 2.323 s on Q04 and 2.050 s on
Q09. That span includes provider time and host work. The ordinary paired
captures used fresh Jev responses. Q09 also made one fewer earlier Jev
call and used one fewer source group. Attribute the deleted final call and
receipt to the change. Treat the 1.511 s and 4.105 s writer-ready gains as
observed differences. Both new packets covered every required item and
all 722 offered citations reopened exactly. The larger writer packets
leave signed-in reply latency open. Q09 retained 96 of 121 App operations.
The writer never made an external request and both fixtures were removed.

##### Rank direct recap passages before transfer

Buddy `c8069ef12ef` served the published terms for all 48 recap sources at
Graph `rev:2fd387a661f326b09aa8084b00c4961e`, epoch 1280. Fresh signed-in
Build, Plan and Play turns asked the same Session 6 question used on #5887.
All three saved an answer that did not establish the requested party action.
Plan and Play each reopened one stored citation with HTTP 200. The Build
reply had no citation and still used the final Jev ballot. The following
measurements begin at HTTP POST and include live provider variation.
[Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47352809400) · [Exact request and timing receipt](evidence/live-direct-recap-regression-c8069ef12ef.json)

| Surface | POST → first Jev | Jev calls / source groups | POST → writer-ready | Browser Send → saved render |
| --- | ---: | ---: | ---: | ---: |
| Build | 2.567 s | 5 / 2 | 39.907 s | 52.289 s |
| Plan | 2.203 s | 3 / 2 | 24.530 s | 34.439 s |
| Play | 2.343 s | 4 / 2 | 52.259 s | 74.974 s |

Build and Play made the direct read before lexical discovery. In both turns
the exact Session 6 revision offered only its 20-byte heading after discovery.
Play sent the heading to the writer. Build's vote dropped it. The Plan turn
searched first. Its exact writer request carried the heading and three full
body passages, including the same byte range Plan previously cited for an
action. The new Plan writer nonetheless described its input as heading-only
and cited the body range. Treat that as an observed writer failure. The
acquisition defect explains Build and Play's missing body evidence.

The same pinned source and budget reproduced the direct-first loss without
Jev or the writer. The direct scorer transferred nine proper ranges totaling
9,417 bytes of a 9,528-byte recap, including overlapping untagged variants,
and returned the heading on the ordinary path. Under the same budget the
replayed later discovery could reopen only one of eight candidates. Direct
data reuse alone could recover three of those exact ranges and lacked the
previous Build witness. Ranking the eight tagged spans from published terms
first opens one 1,645-byte content range. The identical subsequent sequence
reopens seven of eight ranges, including the previous Build witness. The
per-recap cap and grant-before-read boundary stay. This one-source replay
qualifies the mechanism and leaves ordinary answer coverage and latency to
the next signed-in check.

Buddy `d0549862842` answered the same Session 6 lookup on Build, Plan and
Play. Each saved answer quoted a party action, and each citation reopened
the matching sentence with HTTP 200. The signed-in repeats used fresh Jev
and writer responses. These are observed production times.
[Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47357791628) · [Live acceptance receipt](evidence/live-direct-recap-recovery-d0549862842.json)

| Surface | POST → first Jev | Jev calls / source groups | POST → writer-ready | Browser Send → saved render |
| --- | ---: | ---: | ---: | ---: |
| Build | 6.284 s | 5 / 3 | 55.397 s | 67.731 s |
| Plan | 2.290 s | 3 / 3 | 26.484 s | 39.936 s |
| Play | 2.389 s | 4 / 3 | 45.397 s | 60.072 s |

The corrected Build captured a bound editor draft before resolving
`discuss` and `answer_from_sources`. It finished native retrieval with two
proper recap passages and zero saved-section reads. The bound draft alone
made it ineligible for the direct writer handoff. The final Jev selection
request and its durable receipt both remained on that release.

Build spent 1.671 s from POST to trace start and another 4.613 s before
first Jev. Before first Jev, the trace retained 2.352 s of App intervals
and 45 ms of retrieval work with zero overlap. That leaves 2.216 s inside
the trace outside those retained groups. Retention was incomplete. The
largest retained App intervals were turn acceptance at 773 ms, source
binding at 462 ms, and turn claim at 403 ms. This is the next opening-path
comparison boundary. The writer-off cohort and its latency gate remain open.

##### Forward bounded Build passages with the captured draft

[#5894](https://github.com/Drakosfire/DungeonMindBuddy/pull/5894) removed
the presence of a working draft as a reason to vote again on finished,
read-only source discussion. The existing writer authorization still binds
the exact draft and evidence in a single packet. The complete estimate
includes the draft and output reserve. An oversized packet, a whole-document
read or an unresolved edit retains its existing decision path.

The signed-in Build turn on `13089453226` used the same question and
editor page as `d0549862842` in a fresh conversation. Both exact writer
requests were 20,932 bytes with the same SHA-256. Both read two proper
recap passages in three source groups. The writer cited different published
ranges. Each saved citation reopened its quoted passage with HTTP 200.
[Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47361986716) · [Live and fixed receipts](evidence/live-draft-passage-handoff-13089453226.json)

| Measure | Previous | Deployed |
| --- | ---: | ---: |
| Jev calls / final selection receipts | 5 / 1 | 4 / 0 |
| Retained App SELECT / commit tags before writer-ready | 919 / 83 | 814 / 74 |
| POST → first Jev | 6.284 s | 1.597 s |
| POST → writer-ready | 55.397 s | 32.770 s |
| Browser Send → first usable reply | 60.262 s | 36.185 s |
| Browser Send → saved reply render | 67.731 s | 46.084 s |

The fixed local HTTP pair held the source fixture and scripted responses
constant and restored only the prior draft exclusion for the control.
It removed one Jev call, seven retained App operations, 98 SELECT tags
and nine commits through writer-ready. Both ordered citations reopened
exactly and the writer packet stayed at 7,073 bytes. The local writer-ready
difference was 37 ms. The predecessor's live final Jev transport spent
1.598 s dispatch to response body, with separate authorization and
settlement. The 22.627 s live writer-ready difference also includes an
earlier first Jev and shorter intervening spans. Fresh live responses and
host conditions prevent attributing the full difference to the removed
vote. Both openings still did the same nine retained App operations with
87 SELECT tags and nine commits. Their elapsed time moved from 2.352 s to
0.949 s, and POST to trace entry moved from 1.671 s to 0.093 s. Treat
opening work and its latency as a separate investigation. The full
15-case production gate remains open.

##### Reuse the Build claim readback for draft capture

[#5896](https://github.com/Drakosfire/DungeonMindBuddy/pull/5896) reused
the freshly claimed Turn at the draft append while App still held its row
lock. The transaction still writes the claim, trace origin and exact draft
together. The append keeps its expiry and basis checks. A configured
authorization callback retains the load after the callback. Failure after
the draft write rolled back the claim and trace, and concurrent attempts
produced one claim and one pending result in the focused App checks.

The fixed ordinary HTTP pair removed a locked reload, a Turn decode and
three SELECT tags. Both arms had three claim mutations and one commit.
The two exact citation reopens, four Jev calls, one source group and
7,073-byte writer request matched. Trace entry to writer-ready was
1,040.0 → 1,038.1 ms in that local transport check.
[Exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5896#issuecomment-7415766165) · [Image activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47364828259) · [Fixed and production receipts](evidence/live-build-claim-reuse-a708a90cace.json)

| Ordinary signed-in Build | Pre-Jev App SELECTs | Claim SELECTs / decodes | POST → first Jev / writer-ready | Browser Send → saved |
| --- | ---: | ---: | ---: | ---: |
| Source on `13089453226` | 87 | 19 / 4 | 1.597 / 32.770 s | 46.084 s |
| Source on `a708a90cace` | 84 | 16 / 3 | 1.238 / 32.717 s | 44.781 s |
| Anchored on `a708a90cace` | 84 | 16 / 3 | 1.788 / 5.135 s | 9.264 s |

Both live source turns used four Jev calls and three source groups. Their
exact 20,932-byte writer requests matched, and each saved citation reopened
with HTTP 200. The anchored control entered no fresh source preparation,
made no Graph or body acquisition, and disclosed that it could not verify
the saved title from its context. The claim work reduction survived rollout.
The two fresh source runs leave the latency effect within ordinary variation.

##### Reuse immutable Graph offer digests across surfaces

The source-required Build witness on `a708a90cace` spent 2.327 s in source
settlement. Materialization accounted for 1.827 s inside that span. Its
1.049 s Graph catalog included a 405 ms complete-entity read. The same
named-recap query projected 2,876 assertion offers for 20 discovered objects.
[Predecessor and pinned diagnostic](evidence/live-graph-offer-reuse-ef810d2a73c.json)

[#5898](https://github.com/Drakosfire/DungeonMindBuddy/pull/5898) reuses the
wire digest of an exact immutable assertion after Core admits it for the
current query. Graph pin changes replace the cache. Scope, source authority,
labels, witnesses and selected evidence still go through their current
owners. Five alternating folds on the exact admitted records reduced median
work from **528.77 ms to 33.48 ms** with identical ordered offers and hops.
The cold candidate converted all 2,876 records in 499.16 ms. The warm fold
converted zero. A separate fixed ordinary Build pair produced the identical
7,073-byte writer request and two exact citation reopens with the writer off.
[Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5898#issuecomment-7416232767) · [Ordinary fixed check](https://github.com/Drakosfire/DungeonMindBuddy/pull/5898#issuecomment-7416246519)

| Live named-recap turn | Catalog / complete entity read | Catalog outside entity read | POST → first Jev / writer-ready | Browser Send → saved |
| --- | ---: | ---: | ---: | ---: |
| Build predecessor | 1,048.5 / 405.2 ms | 643.3 ms | 1.238 / 32.717 s | 44.781 s |
| Build first after activation | 1,181.0 / 559.0 ms | 622.0 ms | 1.877 / 23.704 s | 32.576 s |
| Build warm repeat | 418.7 / 369.1 ms | 49.6 ms | 1.315 / 24.356 s | 34.094 s |
| Plan | 439.4 / 390.9 ms | 48.5 ms | 1.806 / 19.643 s | 26.476 s |
| Play | 394.5 / 364.1 ms | 30.4 ms | 1.981 / 38.016 s | 51.530 s |

The complete-entity read is nested. Its time is already in the catalog column.

The selective reader initially bypassed this reuse when shared preparation
started using its verified fact cache. On the same production Graph revision
`rev:b9e2dbc5fd2e13bd4d0b3c62242d38e7` and source epoch 1377,
three warm read-only samples per arm kept the identical serialized query and
2,898 ordered assertion offers. The median offer fold dropped from **451.76 ms
to 31.25 ms** and assertion conversions from **2,898 to zero**. Median source
and Graph preparation was **1,520.66 ms before and 991.96 ms after**.
The first candidate sample converted all 2,898 records. Core still admitted
the scoped claims on every sample. The offer fold is inside Graph preparation,
and this probe ends before Jev dispatch.
All five Graph query digests matched. All four new replies reopened one
exact supporting citation with HTTP 200. The warmed Build writer request
was byte-identical to the predecessor at 20,932 bytes. The cold Build
sample took longer to build the catalog and reached writer-ready earlier.
Fresh provider and host timings account for additional variation. These
samples support the warm catalog improvement and leave a full-turn causal
estimate open. The same Play question yielded a 204,265-byte writer packet,
so compare its admitted inputs before attributing its wait to the catalog.
[Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47368102284) · [Exact query and live timings](evidence/live-graph-offer-reuse-ef810d2a73c.json)

##### Restore selective preparation after intent

[#4362](https://github.com/Drakosfire/DungeonMindBuddy/pull/4362) merged at
`b5863945a71d`. Its 31 matched Plan preparation pairs preserved ordered
results and exact citation bytes and reported a **374 ms** paired median
saving. [#4987](https://github.com/Drakosfire/DungeonMindBuddy/pull/4987)
at `9259f16a1ec8` moved intent ahead of preparation. It also excluded
deferred Plan from the selective gate, so that ordinary route bypassed the
qualified reader.

The restoration reuses the same scoped Core reader in admitted fresh
Build, Plan and Play preparation. It carries out verified source membership
and retained Graph facts after closing the Core scope. If the activation is
absent, ordinary preparation opens the same resolved revision after the
probe closes. App's current access, claim and settlement checks still own
admission. The production image attempts the reader by default and the
exact Core revision's published proof is the opt-in. Source-only and anchored paths need no
selective probe. Existing author-selected references and recovery paths
retain their original authority.

On the held cap candidate `8455825c441`, an isolated Q03 comparison kept
2,938 ordered assertion offers, 32 discovery hops, 1,556 exact membership
records and 48 recap extents. After scope close, three actual selected
assertions returned identical support and the same cap reservations. A
bounded recap passage reopened exactly in both arms. Repeat Core
preparation was **353 → 273 ms** in one warm pair. First invocation results
include cache-fill and ordering effects. This isolates the component before
fresh Jev, App settlement and writer-ready. The fixture was removed.
[Exact receipt](evidence/shared-selective-postscope-8455825c441.json)

The signed-in Elderwyld Graph served `rev:b9e2dbc5fd2e13bd4d0b3c62242d38e7`
at source epoch `1377`. A read-only query through the serving Core
connection confirmed the exact Graph digest and the absence of an activation
at that pin. Core's existing publisher then committed the ordinary v1 proof
with that digest. A separate read-only transaction found 20,117 records and
13,233 buckets, matching the preflight. [Serving preflight](evidence/elderwyld-selective-serving-preflight.json) · [Activation receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6035#issuecomment-7437772537)

The serving database had zero selective activations across 148 Graph heads
in the follow-up read-only check. Three lookups for the inactive Elderwyld
pin on one open connection took 0.236–0.520 ms. This measures the lookup
alone. The ordinary path still consumes the observed revision after the
selective scope closes.

Standalone checks on `9e719255d3f` used fixed transports and in-memory
Core. The source-required controls reached shared preparation only after
the admitted decision on Build, Plan and Play. Anchored controls skipped
the selective reader. The Build flag-on and flag-off pair reopened the
selected assertion support at the exact digest. The inactive-projection
control fell back to the already resolved revision after the head moved.
All App fixtures were removed. [Deployment opt-in](../Runbooks/RUNBOOK-buddy-production-deployment.md#3-build-and-start-on-loopback)

The deployed revision `11735d0b2c8` reached selective preparation in ordinary
signed-in Build and Play. The production same-pin comparison preserved 2,740
ordered assertion offers, 32 hops and the exact serialized preparation query
in all four runs. In run order, ordinary, selective, selective and ordinary
took 7.016, 2.881, 3.019 and 2.412 seconds. The final ordinary run was faster
than both selective runs. A consistent preparation saving and the integrated
writer-ready target remain unverified. The Build repeat was interrupted by
opening the next test conversation. Opening a conversation changes the World
pointer, so run signed-in controls serially within a World.
[Live comparison and failures](https://github.com/Drakosfire/DungeonMindBuddy/pull/6035#issuecomment-7438034940)

Play completed and reopened all seven visible assertion citation sections.
Its full saved-reply read failed the frontend's assertion qualification check,
and the composer refused the follow-up. The retained projection reproduced
the failure with Core's audience metadata. The backend already allowed
`lifecycle` and `explicit_release_allowed`, while the frontend required
`standing`. The qualification check now accepts both shapes emitted by the
backend and still rejects mixed or malformed fields. This is a receipt
validation issue. The failed Play follow-up supplies no anchored timing.

### Exact Graph assertion batches

Replay of the retained Q04 and Q09 assertion grants at Graph
`rev:5293c1b237a0064bd16fffd080bfa6b1`, source epoch 194, produced identical
ordered assertion read records through the old and new Buddy owners. The
changed owner checks the same exact grant, reads Core's bounded published
spans and returns the existing citation payload. It removed whole-body
transfers in the two replayed cases. Independent review found that a
single capped batch could omit an otherwise valid support. The conservative
Buddy-only grouping preserved output and increased Q04 from 156 to 302 SQL
statements. Core now schedules transfers from the actual verified widths in
one snapshot. Q04 uses one proof lookup and two physical range statements.
[Review finding and discarded repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/5869#issuecomment-7402749272) · [Core wave contract](https://github.com/Drakosfire/DungeonMind/pull/327) · [Matched replay receipt](evidence/retained-graph-assertion-passage-batches.json)

| Case | App grants / identical assertion reads | Core source bytes before → after | SQL statements before → after | Selected read ms before → after |
| --- | ---: | ---: | ---: | ---: |
| Q04 | 1 / 609 | 313,839 → 184,988 | 156 → 159 | 114.8 → 113.1 |
| Q09 | 2 / 100 | 200,400 → 51,307 | 88 → 92 | 48.5 → 48.5 |

These are medians of five alternating component pairs on the same read-only
evaluator, with the recorded assertion choices held fixed. The extra
statements cover the bounded range and snapshot work and the second Q04 wave.
The timings vary between pairs and leave ordinary dispatch-to-writer-ready
savings unproven. A focused ordinary Plan HTTP fixture used the exact-range
adapter boundary, checked the committed grant before the read and reopened
the saved citation. The retained PostgreSQL replay supplies the adapter
evidence. Broad lexical discovery remains in the passage-only restoration
queue.

The matched ordinary Build writer-off pair held the World and Graph identity
fixed. It preserved all four Jev request bodies, three ordered assertion
payloads and the exact 7,262-byte writer request. An earlier pair generated
different fixture Graph identities and changed assertion order in the writer
packet. The corrected run pinned the inputs before dispatch. Its single
parent-first timing pair does not isolate a latency effect.
[Exact ordinary pair and failed comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/5869#issuecomment-7403024319)

Buddy #5869 is live on `7fdc49d7ca9` with Core #327 at `0534bb6f7fe6`. Signed-in
Build, Plan and Play all started and completed selected Graph assertion reads
for a Stafl question. The exact citation viewer reopened **4/4 Build, 4/4 Plan,
and 2/2 Play** Graph citations. Each reply and its citation handles survived
reload. The reply-details panel still reported an invalid Graph-context receipt
on all three surfaces. The saved replies, selected-read timelines and citation
viewer worked. These live turns qualify the shared acquisition route and
saved evidence. The production writer-off latency and evidence cohort remains
open.
[Activation receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47278781107) · [Signed-in verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5869#issuecomment-7403261639)

### Search experiments

The 31-case Q/D/Forest comparison held ordinary Jev and the writer transport stop constant while changing seeded navigation. There was no hard final-packet cap. MPNet depth 10/20/30/40/50 achieved 95/93/93/99/101 of 119 versus 119 ordinary. Writer-ready medians were 7.31/6.90/6.98/6.94/7.05 s versus 7.34; p95 13.73/16.66/16.70/24.04/15.50 versus 12.50. Jev calls were 106/103/112/107/103 versus 113. Median writer text shrank from 11,023 tokens to 6,506 at depth 50, yet Jev input nearly doubled. Two Q16 trace-binding failures remain in the denominator. Across 184 delivered packets, 47,963 handles reopened (74,828 constituent spans). The four raw artifact digests match the published inventory. More Graph recovery beyond seeds and smaller writer packets did not offset lost evidence. The treatment also changed offer/overlap handling; this does not isolate encoder quality. [Per-case measurements and raw capture inventory](mpnet-jev-2026-11-28/README.md)

#5199 built a callable MPNet+BM25 fusion, Ettin reranker and bounded directed expansion. Five synthetic passages and two links yielded approximately 36/30 ms queries after 2.54 s initialization. An earlier offline winner, a warm lookup and an end-to-end authorized selection answer different questions. #5250 attempted route integration; focused source/Rules tests and a Q13 pilot did not qualify ordinary Build/Plan/Play, and the proposed 15-case live hybrid cohort was not completed. Preserve portable ranking for comparisons; no measured reason to make it the product default. [Portable handoff](../Plans/HANDOFF-RETRIEVAL-portable-hybrid.md) · [integration attempt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5250) · [historical lexical/semantic comparisons](REPORT-ingestion-baseline-and-retrieval-history-2026-11-07.md)

### Use named evidence before the published passage cutoff

The shared lexical producer already has each admitted passage's matched
terms before opening prose. The existing rare-name rule ran after that open,
so it could only affect passages inside the shortlist. Reuse the same rule
before the 32-passage cutoff when a chronological window takes no priority.
Keep the existing term, shortlist, scope, exact-read and partial-result
boundaries. An untruncated result keeps its existing order.

A held writer-off replay on the exact #5924 index and original acquisition
prefix reproduced all 29 Q06 and 31 Q07 baseline opens. Q07's three missed
intervals ranked 148, 148 and 57. Moving the rare-name rule earlier recovered
two intervals, raised lexical evidence coverage from 1/4 to 3/4 and lost no
previously covered item. One new match displaced an unopened shortlist entry,
so physical opens rose from 31 to 32 under the same cap. In Q06, all three
recognized name tokens were already queried. Each matched more than three
passages, so the existing rule recovered neither miss. Their first eligible
containing passages ranked 89 and 102. The retained adjacent-pair rule also
recovered none in a held shortlist projection. These checks establish the
shortlist effect. The ordinary decision, writer-ready evidence and latency
remain to be qualified. [Exact pins and retained replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7424616870)

### Moving selected lexical search ahead of Graph reads

Keep [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) held.
Its mixed-ballot draft ran selected lexical search before the first fresh
Graph grant. In three ordinary Build requests, coverage rose from 8/18 to
11/18, but Q06 and Q08 each lost one previously covered item. Every offered
citation reopened in both arms. All candidate packets are still incomplete.

| Case | Required evidence, retained → draft | Prior items lost / new | Exact citation reopens | Writer bytes | Jev calls / source grant groups | Dispatch → verified ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q03 | 0/5 → 3/5 | 0 / 3 | 337 → 275 | 174,616 → 129,242 | 7 / 8 → 4 / 4 | 17.954 → 10.230 s |
| Q06 | 4/8 → 4/8 | 1 / 1 | 418 → 395 | 199,486 → 204,058 | 9 / 7 → 10 / 8 | 23.499 → 24.905 s |
| Q08 | 4/5 → 4/5 | 1 / 1 | 539 → 256 | 257,978 → 171,198 | 9 / 8 → 9 / 8 | 26.098 → 20.827 s |

The ordinary Build POST ran Jev `jev-1.14.0` with the same registered requests,
request policy and writer disabled at local transport. The exact Core code,
Graph revision, authority, source epoch and 464-passage publication matched.
The retained runtime was `9df62ec3bdf`, captured at `24b2fa9136f`. The draft
was `da26949802e`. Runtime revisions and live Jev decisions differ. Both arms
have the same lexical search query digest in each case. First Jev dispatch
fell between 232 and 346 ms in the draft, on the local request clock. The
local writer transport receipt followed verified writer-ready in all three.
The aggregate receipt preserves both boundaries, overlap-aware host intervals
and App work counts from retained rows. App commit tags include read-only
transactions and some host rows were dropped by retention. These results
locate observed differences and leave the isolated timing effect of ordering
unmeasured. [Aggregate replay receipt](evidence/shared-recap-mixed-ordinary-da26949802e.json)

The [held ordering comparison](https://github.com/Drakosfire/DungeonMindBuddy/blob/da26949802e5a68f97f3ea64f5442ea33f13a0cc/Docs/Reports/evidence/shared-recap-mixed-ballot-prefix-use-9df62ec3bdf.json)
kept all eight earlier required items and exposed five additional candidates
when it held the original selections fixed. The ordinary replay delivered
five newly covered items and exposed two separate loss boundaries:

- **Q06 lost a source at lexical discovery.** The covering source appears in
  the retained search catalog at sequence 20, reaches a direct-source grant
  at 38, and reopens from the writer packet. It is absent from the draft search
  catalog at 16. Neither a later direct read nor Graph support recovers its
  exact range. The retained arm observed Graph support from that source before
  search, but its earlier direct read opened a different source. Search starts
  from the frozen admitted evidence projection. The earlier Graph observation
  alone cannot explain the catalog difference.
- **Q08 lost a Graph object selection.** Both settled queries include three
  assertions that cover the lost item. Expanding the committed selection at
  sequence 13 through the exact object catalog requests 578 assertions in the
  retained arm and 219 in the draft. Those sets include all three covering
  assertions and zero, respectively. The grant order changes after this
  selection. The missing assertions were already outside the first read.

Next, hold the exact committed selections fixed when checking what early
lexical search changes in Q06's candidate scope. For Q08, compare the exact
object offers and the evidence Jev saw before committing the different choice.
Require each earlier covered item to survive alongside new evidence before
running the full writer-off cohort. Keep the shared per-recap limit and exact
authority checks in that comparison. The isolated fixture and its three test
conversations were removed.

### Current main lost evidence before writer packing

The December 6 registered ordinary Build run on `66fc64e9530` reached 15/15
writer-ready packets and reopened all 4,005 citations. It covered **53/72
required items**, down from **72/72** on the held bounded candidate
`70eefc4da32`. Median dispatch to writer-ready was **9.248 s**, versus
**9.795 s** on the held candidate and a **6.54 s** acceptance limit. The slowest
current case was Q06 at **12.755 s**. The writer stopped at local transport in
both arms. The receipt records per-case Jev calls, source batch attempts,
packet size, exact reopens, App work tags and the distinct timing boundaries.
App commit tags include read-only commits. Both isolated fixtures were
removed and all 15 test conversations returned 404 after deletion.
[Aggregate receipt](evidence/shared-recap-main-cohort-66fc64e9530.json) ·
[Held candidate](https://github.com/Drakosfire/DungeonMindBuddy/blob/b7a8c17aaef1407fc180902908dc6232fdd6e24e/Docs/Reports/evidence/shared-recap-integrated-cohort-70eefc4da32.json)

**Q06 lost six items before writer packing.** The physical recap ranges
opened during acquisition already fell from 8/8 to 2/8 against the local
witnesses. The final packet held the same 2/8 even though it reopened 488
citations versus 423. The first retrieval ballot used identical request bytes,
dispatch identity, context mode and all 120 normalized top choices. Confidence
and probabilities differed in 93 answers. The first direct source pin and
saved page matched. The host acquired 482 Graph assertions instead of 402 and
offered 42 lexical matches instead of 60. This localizes a divergence after
the first vote. Later ballots had different inputs and outputs. The existing
main driver reads selected Graph objects before lexical search. The held
candidate moves a selected lexical search ahead of the first fresh Graph grant
and uses a different coverage budget. Hold the mixed ballot and authority
fixed to isolate the order, budget and shortlist effects before carrying
them forward. [Current driver](../../apps/live_control_server/services/plan_jev_driver.py) ·
[Held cap and order changes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924)

**Passage-only I/O still exceeded the substantive cap.** The current cohort
made zero whole-recap requests and stayed below the physical stored-length
limit. Against the held `min(4,096 bytes, 80% of substantive bytes)` cap it
recorded six individual failures and 164 case-source pairs with an over-cap
union. The held run recorded zero on both measures. This measures physical
acquisition and leaves model-side reconstruction to the separate prompt check.
[Current physical budget](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py)

The registered inputs, Core pin, Graph revision, epoch and additive publication
plan matched. Nine extension and nine revision record fingerprints differ
after rebuilding the isolated fixture. Jev was live, and the runs exercised
different Buddy revisions. The cohort supplies observed coverage and timing
differences. The identical first Q06 ballot provides a narrower replay
boundary. #6127 deployed after this capture. Its separate live check reduced
context-mode selection from 1,334.3 to 24.1 ms with both citations reopened.
[Production timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/6127#issuecomment-7448816711)

### The substantive cap changes which evidence survives

Replaying the exact recorded recap ranges through the held substantive cap
would reject **299 of 2,218 reads**, or **361,812 requested bytes**, from the
`66fc64e9530` cohort. That removes four required items from physical
acquisition. All four were present in the held cohort's bounded reads. Its
2,077 recorded recap reads fit the same limit and covered all 72 items.

| Recorded main case | Physical coverage before → after | Rejected reads | Requested bytes rejected |
| --- | ---: | ---: | ---: |
| Q03 | 5/5 → 2/5 | 30 | 40,930 |
| Q06 | 2/8 → 2/8 | 33 | 37,839 |
| Q09 | 7/8 → 6/8 | 3 | 2,374 |
| All 15 | 54/72 → 50/72 | 299 | 361,812 |

The replay uses recorded acquisition order and exact revision digests and
substantive extents for the 48 recaps. It holds the requested ranges fixed
and measures physical acquisition. The 53/72 above measures the writer
packet after selection. A refused range contributes no text in the replay.
The byte difference estimates work avoided without a refill. It supplies
no wall time or prediction of what a new ordinary ballot will select.

All four losses were caused by the cumulative substantive allowance. The
covering intervals fit individually. On the same recorded requests,
lexical-first admission preserved all five Q03 items but took Q09 from six
to five. Shorter-first lexical admission recovered the seventh Q09 item
and left Q03 at two. Neither changed Q06's 2/8. These are checks on the read
order within the retained inputs. Qualify any port with Q03, Q09 and Q06
under fixed selections before a live cohort. Preserve prior evidence
items and treat unoffered Q06 evidence separately from denied transfers.

### Replaying lexical search before Graph under the cap

An isolated replay used the recorded first mixed Build ballot at Buddy
`66fc64e9530`, Core `88c56794a85a`, Graph
`rev:5c052d7d5bd8e97bfa06fcf161278905`, and source epoch `388`. The control
reproduced each case's complete ordered range identities and lexical ranges.
Core term nomination considered the same 498 proofs and returned the same
matches in each arm. The candidate applied the substantive cap and brought
forward the contested lexical shortlist and split route-window rules.

| Case | Captured physical coverage and ranges | Candidate, Graph first | Candidate, lexical first |
| --- | ---: | ---: | ---: |
| Q03 | 5/5, 246 | 2/5, 225 | 5/5, 217 |
| Q06 | 2/8, 235 | 5/8, 220 | 6/8, 219 |
| Q09 | 7/8, 74 | 8/8, 75 | 8/8, 68 |

Q03 had 196 exact Graph ranges before the first lexical search. Those ranges
and three direct-source ranges were on the same ballot as the search. With
that search first, all previously acquired items survived across the three
cases. The replay re-ran lexical nomination and exact passage opening, used
the captured Graph and direct-source requests for the surrounding transfers,
and kept later selections fixed. It establishes physical witness coverage,
with four additional Q06 items and one additional Q09 item. Q06 still lacks
two items. Writer packets, new Jev selections, and dispatch-to-ready latency
require ordinary writer-off checks. Gold stayed local and the replay used
zero provider calls.

The order restores [the held mixed-ballot change](https://github.com/Drakosfire/DungeonMindBuddy/commit/6fc48e916c280bda9e3e1f6185f7ea96cc199809)
at the shared Graph grant boundary. A selected lexical search can now run
ahead of a direct-source batch that used to co-grant it. All three recorded
ballots placed a direct source immediately before the search. Count the
affected grant commits and dispatch-to-ready time on the ordinary path.
Direct-source and lexical selections without a fresh Graph grant still use
the existing co-grant path.

### Ordinary Q09 kept the same score and lost a cited item

The focused ordinary Build qualification on `bdbffb67bad88` reached three
verified writer-ready packets, 17/21 required evidence items, and 766 exact
reopens. It made zero whole-recap requests and had zero per-recap substantive
cap violations. The two opening Jev request bytes matched the retained
captures for each case. Jev chose different first retrieval selections, and
later requests differed. These elapsed differences do not isolate the cap.
[Exact head, work counts, and cleanup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7452244167)

| Case | Writer evidence, retained → candidate | Jev calls | App commits | Dispatch to writer-ready |
| --- | ---: | ---: | ---: | ---: |
| Q03 | 5/5 → 5/5 | 7 → 3 | 88 → 49 | 11.801 → 5.785 s |
| Q06 | 2/8 → 5/8 | 7 → 6 | 93 → 82 | 12.755 → 8.138 s |
| Q09 | 7/8 → 7/8 | 5 → 12 | 69 → 117 | 7.571 → 11.659 s |

Q09 physically acquired all eight items. It gained one in the packet and
lost a different item that was present in the retained packet. The lost
passage matched lexical search, was selected and granted, and settled as a
successful read. The final writer selection judged it irrelevant and kept
10 of the 50 units. A 10,987-byte whole Worldbuilding document read made
the all-passage forwarding guard false. Q06 had two exploration-only
Worldbuilding documents at that boundary. These were separate from recap
acquisition. [Forwarding guard](../../src/application_state/agent_conversation/build_source_free.py#L719) · [Writer selection fallback](../../apps/live_control_server/services/build_jev_harness.py#L657)

An offline projection matched the decoded compacted requests and their exact
input estimates, then composed each pre-vote prefix with the existing
passage-only frame. It excluded all whole-document bodies and estimated
109,842 input tokens for Q06 and 54,460 for Q09. Both fit the existing
128,000-token envelope with 4,096 reserved. The packets grew from 198,668
to 241,537 bytes and from 60,114 to 114,994 bytes respectively. This
establishes envelope room for these captures. Before changing eligibility,
verify the matching App writer proof, exact citation reopening, and the
handling of bounded passages derived from an exploration-only document.
The ordinary Q09 packet regression held [#6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161)
at draft. [#6167](https://github.com/Drakosfire/DungeonMindBuddy/pull/6167)
and [#6168](https://github.com/Drakosfire/DungeonMindBuddy/pull/6168)
shipped the writer change and preserved whole documents explicitly attached
by the author. The App verifier accepted both fixed-prefix packets with
identical Graph records and zero previously covered items lost. Q06 reached
6/8 and Q09 reached 8/8 on those captures. A signed-in mixed Build turn
saved a reply with no writer-selection vote. The rebased cap still needs
ordinary cohort qualification before activation. [Live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6168#issuecomment-7452597690)

### Rebased cap cohort met the timing gate and missed ten evidence items

At Buddy `7405d985676f`, the writer-off Build cohort reached **15/15 verified
packets**, **62/72 evidence items**, **3,576 exact citation reopens**, and a
**5.345 s** median to writer-ready. The retained `66fc64e9530` run had 53/72
and a 9.248 s median. All 53 previously covered items survived and nine were
added. The runs shared registered questions, Core `88c56794a85a`, Graph
`rev:5c052d7d5bd8e97bfa06fcf161278905`, epoch 388, and their ordinary route.
The different Buddy revisions and live Jev selections limit causal timing
claims. The candidate made 1,965 bounded recap range reads, with zero whole
recap requests and zero individual or union cap violations.

| Case | Evidence | Exact reopens | Writer bytes | Jev calls | Source grant groups | App commit tags | Dispatch to ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 21 | 33,933 | 3 | 3 | 47 | 4.702 s |
| Q02 | 2/2 | 369 | 228,718 | 6 | 6 | 89 | 7.950 s |
| Q03 | 5/5 | 273 | 126,089 | 3 | 4 | 49 | 4.783 s |
| Q04 | 4/4 | 487 | 206,827 | 3 | 4 | 49 | 5.647 s |
| Q05 | 4/4 | 427 | 187,381 | 3 | 3 | 47 | 5.302 s |
| Q06 | 6/8 | 443 | 243,613 | 5 | 6 | 71 | 7.007 s |
| Q07 | 3/4 | 27 | 81,553 | 3 | 3 | 49 | 3.920 s |
| Q08 | 5/5 | 542 | 262,236 | 7 | 8 | 95 | 11.201 s |
| Q09 | 8/8 | 66 | 82,148 | 6 | 8 | 81 | 6.317 s |
| Q10 | 3/6 | 36 | 78,117 | 3 | 4 | 52 | 3.981 s |
| Q12 | 3/4 | 8 | 40,142 | 5 | 4 | 65 | 4.919 s |
| Q13 | 2/3 | 67 | 83,433 | 3 | 4 | 52 | 4.062 s |
| Q14 | 3/4 | 258 | 124,738 | 8 | 7 | 100 | 8.182 s |
| Q15 | 9/9 | 515 | 206,421 | 5 | 5 | 71 | 6.963 s |
| Q16 | 4/5 | 37 | 88,540 | 5 | 5 | 70 | 5.345 s |

Source groups count contiguous authorization runs. App tags include recorded
read-only commits. Q08 was slowest. The 68 metered Jev calls used 738,149
input and 179,035 output tokens. Writer calls were intercepted locally. The
run removed all 15 test conversations and both owned fixtures.

The exact evidence set acquired physically and the set verified in the
writer packet match in every case. The ten deficits are all acquisition
gaps. The retained held run had all ten items. Four came from direct
passages in Q06, Q07 and Q13, five came from lexical passages in Q10, Q14
and Q16, and Q12 required both acquisition paths. For Q06, the held 8/8
run acquired both missing items through direct
reads. The rebased run granted both of the same exact source revisions and
successfully read other passages. Both held ranges fit even when added to
all recorded transfers for their revisions. One held range is a primary
proof with one matching query term versus two for the chosen range. The
other is absent from the retained primary nomination list. Reuse the held
same-ballot direct passage behavior and verify proof eligibility before
altering the cap. The 72/72 evidence gate remains open.

The subsequent fixed Q06 replay isolated direct nomination on that same Core
revision, Graph, and source epoch. Both direct grants had an exact cached
incumbent whose section was independently selected later in the same ballot.
With an empty pending selection the reader returned the recorded 834-byte and
360-byte incumbents. With the recorded selections it returned the held
703-byte primary passage and 538-byte adjacent passage. Both were already
published, fit even after charging the recorded bounded transfers, and
reopened with the exact held pins and bytes. The adjacent lookup ran only
when the 584-byte parent was refused by the cap. The writer and provider
were off.

An ordinary writer-off Build capture at `091a1d939f9`, on the same Core,
Graph, and source epoch, acquired both exact held proofs and reached
**8/8**. The retained cohort's Q06 reached **6/8**. The current packet
reopened 446 citations versus 443. Packet bytes were 245,322 versus 243,613.
Both turns made five Jev calls. The candidate recorded five source grant
groups and 72 App commit tags versus six groups and 71 tags. It made 221
bounded recap transfers versus 217. Both runs had zero whole recap reads
and zero cap violations. The test conversation and owned fixtures were
removed.

Dispatch to first Jev was 310 ms versus 238 ms. Dispatch to writer-ready
was 8.003 s versus 7.007 s. The candidate spent 946 ms more in the
disjoint App storage bucket and 204 ms less in the acquisition bucket.
The ballots and their work differed, so the overall delta is an observed
cost of this run. The fixed controls establish the selector mechanism.
The full cohort is still required for the latency and evidence gates.

The next fixed replay, at Buddy `c21c3211075` on the same Core, Graph, and
epoch, reproduced both Q06 proof identities. It also restored the exact
834-byte Q07 proof and 360-byte Q13 proof. Q07's incumbent already had a
separate exact body selection. The restored direct nomination added a new
literal match in a neighboring, nonoverlapping proof. Q13's incumbent
overlapped acquired bytes. The restored nomination found a smaller disjoint
proof with the same number of literal matches. Both alternatives were
already published and reopened byte-for-byte. The successful path adds no
term search or body read for either rule. An unavailable alternative can
fall back to the original pin within the remaining transfer cap.
The source-selection lineage is
[`a66f5e58ff7`](https://github.com/Drakosfire/DungeonMindBuddy/commit/a66f5e58ff7)
and [`93e7c6ba6fa`](https://github.com/Drakosfire/DungeonMindBuddy/commit/93e7c6ba6fa).

Two ordinary writer-off Build captures on that head acquired the same
held proofs. All required items were present and all citations reopened.
Source grant groups and App commit tags stayed constant within each case.
The fixed reads isolate the selection improvement. Live Jev ballots,
packet sizes, and elapsed times varied across the ordinary captures.

| Case and capture | Evidence | Exact reopens | Writer bytes | Jev calls | Source grant groups | App commit tags | Recap transfers | Dispatch to first Jev | Dispatch to ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q07 retained | 3/4 | 27 | 81,553 | 3 | 3 | 49 | 31 | 240 ms | 3.920 s |
| Q07 restored | 4/4 | 35 | 91,754 | 3 | 3 | 49 | 33 | 312 ms | 4.878 s |
| Q13 retained | 2/3 | 67 | 83,433 | 3 | 4 | 52 | 52 | 244 ms | 4.062 s |
| Q13 restored | 3/3 | 52 | 84,302 | 3 | 4 | 52 | 51 | 237 ms | 3.797 s |

Neither restored turn read a whole recap or exceeded a cap. Both dedicated
test conversations and both owned fixtures were removed.

A fixed Q10 lexical replay reproduced the exact order of all 32 opened
passages. The two primary proofs that supplied three missing items in
the held run were among 234 literal matches. Both fit the initial cap
and neither reached the shortlist. Substituting only the held
source-frequency ranking put one target on the shortlist and opened it.
That replay opened 31 passages and retained 19 of the original 32. It
shows where the current path drops the evidence and why the ranking
change alone needs broader retention checks before adoption.

The 15-case fixed replay reproduced every current lexical transfer in
order and every recorded later recap transfer under the same cap. The
held selector on the same Core, Graph, epoch, and queries took projected
physical coverage from 62/72 to 67/72. It recovered three Q10 items and
one each in Q14 and Q16, with zero covered items lost. Q10 and Q16 used
proofs from the first term wave. Q14 used one already-published
1,623-byte section tail found in a second, bounded term lookup. The fixed
comparison reused the later recorded requests subject to the cap.

The narrower port at `fbe0764f759` restores source-revision term
frequency and same-source refill for a cap-refused shortlist slot.
An offline projection through the changed code took Q10 from 3/6 to 6/6
and the control cohort from 62/72 to 65/72, with zero losses. The
restored Q06, Q07, and Q13 evidence still fit when charged alongside this
lexical selection in their retained ordinary captures. Q10 still uses one
term lookup and 32 bounded passages. The cutoff-specific selection that
recovered Q14 and Q16 is a separate remaining step.

The ordinary Q10 writer-off capture at that head covered **6/6** and reopened
38 citations exactly. The retained Q10 covered **3/6** and reopened 36.
Packet size fell from 78,117 to 72,054 bytes. Both used three Jev calls,
four source grant groups, and 52 App commit tags. All 40 candidate recap
transfers were bounded, with zero cap violations. The prior turn made 37.
Dispatch to first Jev was 310 ms versus 233 ms, and dispatch to writer-ready
was 4.709 s versus 3.981 s. The ordinary difference includes the live
ballots and changes in downstream work. The fixed comparison isolates the
selection change. The test conversation and both owned fixtures were removed.

Q12's first witness already reopened in the retained packet. Its missing
direct witness is covered by the same published 834-byte proof restored
in Q07. The restored lexical shortlist admits the 550-byte neighbor
that was present in the held Q12 ballot and absent from the rebased
capture. Both direct passages match the same literal there. On
`ed77cebb1da`, the fixed read kept the 938-byte incumbent without the
selected neighbor and returned the exact 834-byte companion when the
ballot contained that neighbor. Both citations reopened exactly.

The same head restored cutoff balancing. Q16 used a primary match. Q14
used the bounded lookup for already-published section tails, which could
join the confirmed window without establishing it. The fixed 15-case
projection through the new runtime gained five physical items over the
62/72 control and retained all its covered evidence.

| Ordinary writer-off Build at `ed77cebb1da` | Physical evidence | Packet evidence | Exact reopens | Writer bytes | Jev calls | Source grant groups | App commit tags | Dispatch to first Jev | Dispatch to ready |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q12 | 4/4 | 4/4 | 9 | 40,081 | 3 | 3 | 48 | 316 ms | 4.349 s |
| Q14 | 4/4 | 3/4 | 254 | 116,748 | 4 | 4 | 61 | 245 ms | 5.120 s |
| Q16 | 5/5 | 5/5 | 64 | 104,489 | 5 | 5 | 70 | 234 ms | 4.914 s |

All three turns used bounded recap transfers with zero cap violations. All
test conversations and both owned fixtures were removed.

### A restored Q14 proof exposed a separate keyword-ballot omission

On `a841f5b43fd`, a projection of the guarded window supplement against the
retained `66fc64e9530` single-search prefixes preserved the passage offers
for 14 of 15 cases. Q14 gained four passage offers and stayed at 3/4
coverable from those offers. The newer Q15 prefix gained no offers. The
same code added seven offers and increased the count coverable from 2 to 7
on the older held Q15 input. This reuses captured catalog rows and retained
recap presentation keyed by exact source and revision. It exercises the
scope projection before full ballot construction. No source read, provider
call, or writer packet was replayed. It supplied no evidence for adding
the port at that point. [Original held scope evidence](https://github.com/Drakosfire/DungeonMindBuddy/blob/73dfadef3bdabb827259e133ff0fc9203a7fc168/Docs/Reports/REPORT-retrieval-rebuilds.md#supplement-the-keyword-view-with-the-verified-session-window)

With the section tail restored, the ordinary Q14 capture acquired and
matched the missing proof. No retained Jev request offered its exact
label, and no selection or grant named its handle. The held Q14 request
offered and granted the proof. The newer path bypassed the confirmed
window whenever keyword choices were active. Changing only the offer
scope at `e1512e8b80f` restored five eligible sections in both retained
Q14 post-search ballots and removed none. The projection covered 4/4
instead of 3/4. Q12 and Q16 offer order stayed identical. The restored
guard preserves explicit source bounds and skips excluded revisions.

### All 15 packets qualified at 5.244 seconds median, with one Q15 evidence loss

The ordinary Build capture used Buddy `e1512e8b80f`, Core `88c56794a85a`,
Graph `rev:5c052d7d5bd8e97bfa06fcf161278905`, and source epoch 388.
It produced **15/15 packets**, **71/72 evidence items**, and **3,552 exact
citation reopens**. Relative to the earlier 62/72 cohort, it recovered
ten items and lost one. Median dispatch to writer-ready was **5.244 s**
versus 5.345 s in that cohort. Q08 was slowest at 8.611 s. The live
ballots varied. The comparison establishes observed timings and
coverage across those runs.

| Case | Evidence | Exact reopens | Writer bytes | Jev calls | Source grant groups | App commit tags | First Jev from dispatch | Writer-ready from dispatch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 30 | 42,371 | 3 | 3 | 47 | 316 ms | 4.735 s |
| Q02 | 2/2 | 332 | 194,679 | 3 | 4 | 55 | 230 ms | 5.201 s |
| Q03 | 5/5 | 289 | 133,559 | 3 | 4 | 49 | 309 ms | 5.661 s |
| Q04 | 4/4 | 473 | 213,435 | 3 | 4 | 52 | 236 ms | 5.439 s |
| Q05 | 4/4 | 436 | 196,447 | 3 | 3 | 47 | 232 ms | 5.116 s |
| Q06 | 8/8 | 447 | 245,347 | 6 | 6 | 80 | 242 ms | 7.340 s |
| Q07 | 4/4 | 29 | 81,114 | 3 | 3 | 49 | 234 ms | 3.418 s |
| Q08 | 5/5 | 463 | 219,742 | 6 | 6 | 82 | 232 ms | 8.611 s |
| Q09 | 8/8 | 120 | 113,313 | 8 | 10 | 103 | 238 ms | 8.232 s |
| Q10 | 6/6 | 36 | 69,810 | 3 | 4 | 50 | 242 ms | 3.415 s |
| Q12 | 4/4 | 10 | 41,140 | 5 | 4 | 65 | 237 ms | 4.699 s |
| Q13 | 3/3 | 52 | 79,585 | 3 | 4 | 52 | 242 ms | 3.508 s |
| Q14 | 4/4 | 259 | 120,675 | 4 | 4 | 59 | 238 ms | 5.433 s |
| Q15 | 8/9 | 514 | 206,967 | 5 | 4 | 69 | 252 ms | 6.680 s |
| Q16 | 5/5 | 62 | 96,413 | 5 | 5 | 70 | 239 ms | 5.244 s |

There were 2,045 bounded recap transfers, zero whole recap reads,
and zero cap violations. Jev reported 702,253 input and 171,170 output
tokens over 63 calls. The writer stopped at local transport. Both owned
App and Core fixture pairs were removed, along with all 15 dedicated
test conversations.

The source-tree guard stopped the first run after Q02 when a report
edit changed the tracked tree. The remaining 13 cases resumed on the
same exact runtime head. The two restored Core fixtures share the same
archive, Graph, epoch, plan digest, and verified proof geometry. Each
fixture stayed unchanged during its own capture. The nine regenerated
section-tail publication records and revision envelopes differ between
fixtures. Both use publication timestamps from their own restore.

Q15 acquired all nine items physically. The witness-containing 760-byte
child was offered after lexical search but never selected or granted.
The held run selected and reopened the published 1,623-byte proof
spanning that child and its adjacent 863-byte sibling. Their byte union
equals the held proof on the same revision and planning classification.
The child matches cover all three held terms together. The retained
selector can coalesce those same-tier adjacent slots into the exact
published proof and recover the original donors if the combined proof
is unavailable. That is the remaining candidate change for Q15.
[Held coalescing](https://github.com/Drakosfire/DungeonMindBuddy/commit/eb7d8338636)
and [donor recovery](https://github.com/Drakosfire/DungeonMindBuddy/commit/4812a21ed3f).

Production still needs the exact-World publication receipt for the
extents and bounded primary, adjacent, and section-tail proofs. The
receipts underlying this cohort are isolated.

### Exact-head cohort reached 72/72 at 5.101 seconds median

The ordinary writer-off Build cohort at `80a5e9daf38` produced **15/15
packets**, **72/72 evidence items**, and **3,526 exact citation reopens**
on Core `88c56794a85a`, Graph
`rev:5c052d7d5bd8e97bfa06fcf161278905`, and source epoch 388. Median
dispatch to writer-ready was **5.101 s**. Q02 was slowest at **9.839 s**.
Q15 ran first, followed by the other 14 registered cases in a fresh App
clone against the same stable Core fixture and exact runtime tree. The
fixed replay changed only Q15's lexical opens from 30 to 29 by coalescing
the 760- and 863-byte children into the exact 1,623-byte proof. The
focused failure tests recovered the original donors in order within
the existing transfer cap.

| Case | Evidence | Exact reopens | Writer bytes | Jev calls | Source grant groups | App commit tags | First Jev from dispatch | Writer-ready from dispatch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1/1 | 31 | 43,432 | 3 | 3 | 47 | 305 ms | 4.420 s |
| Q02 | 2/2 | 405 | 247,581 | 7 | 8 | 101 | 232 ms | 9.839 s |
| Q03 | 5/5 | 291 | 136,078 | 3 | 4 | 49 | 231 ms | 4.698 s |
| Q04 | 4/4 | 469 | 183,104 | 3 | 4 | 49 | 234 ms | 5.101 s |
| Q05 | 4/4 | 435 | 194,524 | 3 | 3 | 47 | 237 ms | 5.117 s |
| Q06 | 8/8 | 447 | 246,038 | 5 | 5 | 72 | 237 ms | 6.695 s |
| Q07 | 4/4 | 29 | 81,942 | 3 | 3 | 49 | 232 ms | 3.180 s |
| Q08 | 5/5 | 484 | 251,898 | 7 | 6 | 94 | 235 ms | 9.710 s |
| Q09 | 8/8 | 56 | 68,878 | 3 | 4 | 52 | 236 ms | 4.105 s |
| Q10 | 6/6 | 38 | 74,933 | 3 | 4 | 50 | 228 ms | 3.833 s |
| Q12 | 4/4 | 9 | 40,081 | 3 | 3 | 48 | 234 ms | 3.535 s |
| Q13 | 3/3 | 52 | 79,585 | 3 | 4 | 52 | 233 ms | 3.612 s |
| Q14 | 4/4 | 255 | 118,778 | 5 | 3 | 68 | 238 ms | 5.515 s |
| Q15 | 9/9 | 488 | 198,385 | 4 | 4 | 61 | 311 ms | 6.752 s |
| Q16 | 5/5 | 37 | 87,051 | 5 | 5 | 70 | 232 ms | 5.203 s |

The run made 2,031 bounded recap transfers, with zero whole recap reads
and zero cap violations. Jev reported 643,652 input and 156,202 output
tokens over 60 calls. The writer stopped at local transport. The two
App clones, Core fixture, and all 15 dedicated test conversations were
removed. The publisher produced the expected nine section-tail proofs
and verified their exact nominations without reindexing them.

A read-only production check at Buddy `1449d609b28` found App schema
`20261205_0227`. The candidate uses that schema. Elderwyld Graph
`rev:023924ad1b1ca601496e7fdf7ee58ef5`, epoch 1379, had 48 extent
proofs and 498 primary passages. Its exact head had no selective
activation. The bounded and adjacent plans qualified nine section-tail
and 160 adjacent additions respectively. The bounded plan also reported
two unresolved registered passages. Publishing on that exact basis,
activating the resulting Graph, and checking the signed-in routes are
separate release steps.

### Locating the private evidence

Gold, prompts and campaign text stay local. Resolve the paths below beneath the operator's Projects directory. The PR and commit links remain usable without those private files; verifying prompt bytes or timings independently requires the originals.

- November 9 paired runs: `.codex/recorded-names-control/DungeonMindBuddy/out/retrieval-opening-batch-v1/comparison/`, especially timing-and-resource-comparison-v1.json, residual-critical-path-audit-v2.json and merge-settlement-v1.json.
- Main Plan: under `.codex/aw-journal-evidence/DungeonMindBuddy/.lavish/shared-retrieval/`, use ordinary-main-q15.9uwF46 and ordinary-main-shared-q15.nXwgXA (qualification, manifest, revision, per-case capture and readback); ordinary-main-timing.7toF3R contains comparison.json and both writer CPU ledgers.
- Serving: under that same root, ordinary-live-producer-q15.n71HeYOo contains retained-replay-findings.md, replay-retained-progress-final.json, append-validator-comparison.json and shared-append-next.md. Its merged-*-full-q15 directories each contain the per-case manifest, raw requests and readbacks. #5348's historical-coverage-mechanism.json binds the old writer requests and exact extents; #5374's retained-dispatched-jev-ballots.md indexes wire sizes. In merged-5376-full-q15.j_i4zgjj compare captures/Q09/Q09/{dispatch,context-ready,context-trace,detailed-host-trace}.json, missing-evidence-offer-read-audit.md and retained-latency-attribution.md.
- Browser clock: `.codex/q01-browser-run.EQ7la7/capture/`, browser-timing.json plus the Q01 detailed host trace and context-ready record. Do not join its clock to a Build run.
- Mixed recap ordering: in the Buddy worktree, `out/recap-mixed-ordinary.g1AmDb3y` holds the draft capture and `out/recap-registered-cohort.bwoj1637` holds the retained arm. In each `captures` directory, use Q03, Q06 and Q08 `context-{stop,trace,ready,request}.json`, the storage acquisition receipts, and `fresh-citation-readback.jsonl` to trace the committed choices and authenticated writer frame.
- Fixed cap replay: `.codex/shared-ballot-token-count/DungeonMindBuddy/out/q06-cap-fixed/` holds `cohort.py`, `cohort.jsonl`, `cohort-order.jsonl` and `loss-boundary.jsonl`. The replay takes the storage acquisition receipts from `out/current-main-writer-off.v4aXQokM/` and `out/recap-integrated-5924-prepared/` in the `buddy-0226-fingerprint` worktree. Confirm the baseline and candidate identities against the two cohort receipts above. `cohort.jsonl` SHA-256 is `3f1c8656795a01bf426780da8f130b87e4ef4408934f7c8ce7fc90d94c46577f`. `out/confirmed-session-window/projection-counts.txt` in the shared-ballot-token-count worktree holds the separate keyword-window projection counts.

For #5376 the persisted Q01/Q09 execution records contain **1/10 selection batches**, **40/117 body grants**, and **40/117 successful body observations** respectively. Writer authorization references 41/118 read events including one assertion observation each. Only Q01 has a batch-concluded event. Both histories end interrupted at the writer stop. Manifest file hashes and embedded raw-body hashes agree with the retained trace/history bytes. The SQL transaction totals for those turns are unknown. Counting 40 observations as 40 commits would undo the distinction the batching work introduced.

## Qualified retrieval performance wins

Keep the writer transport off in retrieval experiments. Stop at a verified writer-ready packet and reopen its citations locally. For changes inside retrieval, also replay identical selected handles and record what the component did. The component time and ordinary turn time answer different questions.

| Change | What work disappeared | Measured win and limit |
|---|---|---|
| [Reuse the committed direct-source grant at observation](../Design/DECISION-action-and-retrieval.md#carry-the-committed-direct-source-grant-into-observation) | Keep the exact acknowledged prefix between the grant and observation and reuse its admitted source owner. Both durable commits and the current access and result checks stay. | On #5809 the guarded Build observation removed two SELECTs and one full decode. The matched large packet stayed exact, observation returned **29,804 → 7,465 bytes** of SELECT values, and observation took **17.631 → 11.972 ms**. The two smaller fixed pairs took longer through writer-ready. All ten offered citations reopened across the signed-in Build, Plan and Play controls. [Deployed and fixed evidence](REPORT-send-to-saved-reply-observability.md#after-carrying-the-direct-source-grant-into-observation) |
| [Guard the committed final selection at writer admission](../Design/DECISION-action-and-retrieval.md#carry-the-final-writer-selection-into-locked-app-admission) | Reuse one acknowledged, typed Turn at the next App transaction. Check the locked checkpoint and exact packet. A lease advance returns to ordinary durable load. | On #5807, guarded source and saved-page admissions each removed one full Turn decode and three SELECTs. The matched 89,836-byte writer-off packet stayed exact and admission transferred **131,489 → 13,392** bytes of SELECT values. Total verified-ready time increased about 7 ms in both large fixed pairs while the changed scopes took less time. The live lease-advanced recap preserved the fallback and reopened all six citations. [Serving and fixed evidence](REPORT-send-to-saved-reply-observability.md#after-guarding-the-committed-writer-selection) |
| [Reuse the locked selected-source batch owner](../Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure) | One complete Turn round trip disappeared from pending Build closure. The transaction reuses its admitted prefix and keeps the read proof, current access and commit. | The writer-off pair preserved the exact 6,746-byte request, five Jev calls and closure storage counts. A separate fixture preserved exact citation content and digest. The deployed Build trace recorded zero repeated owner bindings. The one fixed pair and two separate live turns leave the production latency effect unmeasured. [Matched and live evidence](REPORT-send-to-saved-reply-observability.md#after-removing-the-second-locked-owner-proof) |
| [Recheck hosted conversation World ownership](../../src/application_state/world_catalog/service.py) | Keep full World admission at the route boundary. Later checks keep current hosted access and read the exact owner and App schema stamp in the same fresh statement. They no longer load World bindings and grants or start an explicit read-only transaction. | Seven alternating read-only pairs on the same admitted World at `38df21cda4` compared two rechecks per arm and returned the same owner. SELECTs fell **8 → 2**, explicit read-only commits **2 → 0**, and median component time **45.561 → 33.075 ms**. Both arms opened two connections, and the new SELECTs still use implicit PostgreSQL transactions. This isolates the catalog read. |
| [Reuse the acknowledged selection during source-group preparation](../../apps/live_control_server/services/corpus_source_navigation.py) | Resolve the selection once from the exact Turn under the claim lock. Check every extent against that selection and the current acquired prefix. The private Plan session uses its already validated execution for its source getters. App still owns the durable grant and outcome. | Seven alternating replays of the retained Q01 pre-section state against `2e425e1ff3` reduced full Turn reconstructions **26 → 2** and host median **837.651 → 82.659 ms**. Both arms issued the same group of 16 ordered grants, materialization requests and exact outcomes. The fixture reuses retained outcomes. These are host preparation timings with no provider or database I/O. [Original private-session reuse](https://github.com/Drakosfire/DungeonMindBuddy/pull/5265) |
| [Reuse the locked selection across App body grants](../../src/application_state/agent_conversation/native_reads.py) | Resolve the acknowledged selection once from the execution already admitted by the locked read producer. Check each ordered handle against that selection and the producing search. Resolve it again against the current execution for a new settlement. | Five fixed-input replays per revision against `3dc3cf4a28` preserved the exact ordered grants and settlement bindings for 11 Q04 extents and 21 Q09 extents. Full Turn codecs fell **13 → 2** for Q04 and **27 → 6** for Q09. Combined producer and settlement-binding medians fell **1,006.406 → 125.912 ms** and **1,090.518 → 212.958 ms**. This measures owner CPU on retained ordinary prefixes and excludes database I/O, source materialization, durable settlement, and provider time. |
| [Reuse the acknowledged retrieval pass binding](../../apps/live_control_server/services/plan_jev_driver.py) | Read the shared execution and its scope once before advancing an acknowledged Build ballot. Resolve the selection, keyword handles and expansion handle from that same binding. App still owns durable source admission and current access. | Three alternating pairs on the retained production Stafl selection at `40fdb14fbf` submitted the same 12 ordered handles to the source reader. Full Turn codecs fell **4 → 1** and pass preparation median **1,260.649 → 278.314 ms**. Seven replays per revision on each of two retained Q09 ballots preserved both batches and reduced their medians **123.359 → 33.975 ms** and **134.436 → 36.192 ms**. The replay stops before grant, source I/O or a provider call. |
| [Batch settled source progress](../../apps/live_control_server/services/agent_context_trace_collector.py) | Keep each verified completion observation and append the settled group's ordered progress together. Live read starts and the source grant and outcome checkpoints keep their own boundaries. | Seven alternating App pairs replayed the same 42 source-progress observations from Q01. The 21 completion writes became three. Across starts and completions, writes, connections and commits fell **42 → 24** and SQL statements **168 → 96**. Local median persistence fell **173.417 → 96.152 ms**. Both arms retained identical ordered observations. This measures trace persistence on a disposable App. [Original serving-branch change](https://github.com/Drakosfire/DungeonMindBuddy/pull/5292) |
| [Group issued source progress](../../apps/live_control_server/services/native_retrieval_activity.py) | Persist a committed group's queued activity in one trace append. Publish named live activity when each read starts. The durable source grant, settled prefix, and verified completions still have their own boundaries. | One fixed writer-off ordinary Build pair against `789f5f4462f` kept six ordered excerpts, seven exact Jev requests, two source batches and the same **8,311-byte** writer packet. Progress operations and commits fell **9 → 4**, progress SELECTs **36 → 16**, and inclusive progress time **42.926 → 19.699 ms**. Dispatch-to-ready was **1.366 → 1.076 s**. This single parent-first pair establishes the work count, with the larger wall-time change unresolved. [Earlier serving-branch grouping](https://github.com/Drakosfire/DungeonMindBuddy/pull/5331) |
| [Batch around sections already covered by the selection](../../apps/live_control_server/services/corpus_source_navigation.py) | An exact excerpt already covered by durable evidence from the same selection leaves no work to settle. Form one ordered group across those positions and prove each omission again against the App state before the first grant. | Replaying the retained Q01 selection against `e375ae356e` and the shared reader with this change reduced section groups **5 → 1** and section append operations **10 → 2**. Both arms preserved the same 14 ordered exact extents and made 14 materialization requests at the fixture boundary. The replay used retained outcomes. App tests verified actual grant and result commits and refused unproven gaps. The replay establishes operation counts. Ordinary wall time remains open. [Q01 trace and coverage proof](https://github.com/Drakosfire/DungeonMindBuddy/pull/5514#issuecomment-7343220146) |
| [Compact live checkpoint images](../../src/application_state/agent_conversation/repository.py) | Compare a PostgreSQL SHA-256 of the exact binary JSONB for the inline execution base. Stop transferring that base just to check equality. Terminal recovery still compares full bytes. | On a locked ordinary Build fixture, the column shrank **13,056 → 32 bytes** with identical other root and child values and no clear loopback latency gain (0.236 → 0.263 ms median). On the frozen production Build prefix derived before its first retrieval ballot, seven alternating read-only SQL pairs returned **1,028,983 → 32 bytes** and took **54.580 → 48.249 ms** median. Both SQL arms reconstructed the same prefix. This measures one column comparison and leaves live lock and turn latency unproven. |
| [Route from the admitted source ballot](../../apps/live_control_server/services/plan_jev_driver.py) | Skip the driver's second source-offer build when applying an admitted selection. The source owner checks current offers before granting reads. The driver still projects any next ballot. | On a fixed acknowledged ordinary Build selection after search with three catalogs, seven alternating pairs against `2d34bed9f1` reduced driver offer projections **2 → 1**. Median fell **17.196 → 14.945 ms**, with the same one ordered source batch and seven next candidates. Both arms stubbed acquisition and closure inside the measured component. The surrounding ordinary route reopened the exact citation. |
| [Shared App checkpoint append](../../src/application_state/agent_conversation/service.py) | Use the Turn already loaded under the transaction's root lock to persist the validated append. Keep the locked storage image and SQL acknowledgements. | The same ordinary Build fixture ran 21 append helper calls and five checkpoint appends per arm. Compared with `fe5c0c9f0a`, helper SELECT calls fell **112 → 97**, repeated locked Turn loads **5 → 0**, and helper Turn hydrations **22 → 17**. Both arms committed 110 times over the whole fixture, including test probes, and verified the writer request and citation reopening. Controlled transports isolate storage work. |
| [Reuse the locked checkpoint marker](../../src/application_state/agent_conversation/repository.py) | Let the append's existing marker check start the checkpoint when needed. Reuse an existing locked marker and its revision, attempt, and event count through the append. | The same ordinary Build fixture against `554fe2767b` made seven pending appends with the same ordered events, passed writer and citation checks, and used **91 → 77 SELECTs** and **21 → 15 mutations** in the append helper. The whole fixture recorded 109 commits in each arm, including test probes. The first marker was created once and later appends skipped six conflict-only inserts. A focused PostgreSQL check verifies startup, stale-marker refusal, rollback and mutation-tamper rejection. This comparison isolates SQL calls. |
| [Build Jev envelope capacity](../../apps/live_control_server/services/build_jev_dispatch.py) | Use one decoded envelope and one set of exact estimates for mode selection, capacity checks and the recorded maximum at the authorization boundary. | Five alternating CPU-only comparisons on the same two digest-verified production ballots reduced tokenizer calls **365 → 122** and **401 → 134**. Median checks took **500.141 → 181.130 ms** and **783.638 → 254.819 ms** with identical wire and authorization views. The earlier SDK mode selection and the later App proof are separate stages. [Live attribution and saved envelopes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5509#issuecomment-7340457829) |
| [Jev per-question capacity](../../apps/live_control_server/services/build_jev_accounting.py) | Count the common model and state prefix once at the pinned o200k boundary. Count each question suffix separately and keep the full request estimate and context limits. | The ordinary Build [#6125 live trace](https://github.com/Drakosfire/DungeonMindBuddy/pull/6125#issuecomment-7448462509) spent 1.334 s in context-mode selection ahead of the second Jev POST. All per-question estimates matched on retained Q06 and Q09 envelopes. On their largest examined envelopes, five alternating CPU-only pairs cut per-question counting medians from **118.777 to 2.904 ms** (49 questions) and **96.620 to 1.959 ms** (146 questions). This comparison isolates counting. |
| [#2321](https://github.com/Drakosfire/DungeonMindBuddy/pull/2321) and [#2322](https://github.com/Drakosfire/DungeonMindBuddy/pull/2322), Plan opening and finish | A successful final read batch can close without another Jev call. The opening combines work selection with the first read plan. | #2321→#2322 reduced 48 calls to 30 across 15 questions and the request-to-ready median from 6.911 to 6.541 s while retaining 72/72 required items. The historical opening did eager lexical discovery. Keep the saved decision and settlement work as the lesson while preserving current intent-first admission. |
| [#2323](https://github.com/Drakosfire/DungeonMindBuddy/pull/2323), same-source section batching | Capture one verified body for multiple selected extents and commit their observations together. The ordinary driver must pass the group to the owner. | The first candidate exercised no multi-section groups. After connecting the driver, callbacks fell from 118 to 99 and 22 repeated captures disappeared. The corrected run reached 6.375 s median and retained 72/72. |
| [#5491](https://github.com/Drakosfire/DungeonMindBuddy/pull/5491), selected direct articles | The App already batched grants and outcomes. Within that batch, Buddy now indexes original membership once, reuses refreshed metadata within an authority epoch and reuses a Core connection. Each read still refreshes authority. Building the verified catalog and full-document excerpt together eliminates a second catalog construction. | The same 12 live Build article pins, in ordered groups of eight and four, took a median **851 → 288 ms** across three alternating observations per version. All ordered catalog and excerpt digests matched. A focused ordinary Build check proved grants precede I/O. An injected second-read failure preserved the first observation. Physical article reads are still serial. [Exact-head evidence and replay fingerprint](https://github.com/Drakosfire/DungeonMindBuddy/pull/5491#issuecomment-7335188263) |
| [Shared App trace append](../../src/application_state/agent_conversation/context_trace_store.py) | Put the live App schema revision check on the existing append connection. The separate connection handshake disappears from each append. | A matched PostgreSQL append against parent `465ad45c0d` reduced physical connections **2 → 1**. Both versions issued five SELECT-tagged calls, including the write CTE, committed once and saved the same observation. Schema mismatch rejected the append before any observation was saved. Treat this as a connection-count saving at the component boundary. |
| [Graph object projection per pass](../../apps/live_control_server/services/plan_jev_driver.py) | Reuse the exact frozen query projection for selection checks, selected reads and next offers within one pass. | Against `d91aa11bbd`, a matched ordinary Build fixture cut direct driver and reader projections **3 → 2** across the initial offer and selected pass, with the selected pass at **2 → 1**. Its durable grants and exact citation reopened in both versions. A local projection-only replay of one fixed selection on the retained Q09 query, 263,945 JSON bytes and 648 assertion matches, took **1.796 → 0.902 ms** median across nine alternating pairs. All 111 ordered assertion IDs matched. This isolates catalog CPU and leaves the full-turn comparison open. |
| [Graph query reuse in the shared source navigator](../../apps/live_control_server/services/corpus_source_navigation.py) | Reuse the settled Graph query when computing the named-recap cutoff and episode focus. A pending Build offer no longer reconstructs its already validated source and Graph binding for either field. | On parent `808416e280`, source offer construction after a lexical search repeated the Build binding twice. The candidate removed both repeats. An exact snapshot from the ordinary Longmont fixture produced the same 155 ordered candidates over 48 catalogs and took **15.993 → 6.232 ms** median across seven alternating pairs. A second snapshot with three catalogs and four candidates took **6.459 → 2.407 ms**. The comparison excludes provider calls and physical source reads. Ordinary fixtures verified source reopening, anchored Build, Plan keyword recovery and Play Graph evidence. |
| [Exact native ballot scope and pins](../../src/application_state/agent_conversation/native_retrieval.py) | Derive both from one freshly validated owner per boundary. Pending Build can use the source and Graph settlement already joined by the Turn codec. App still verifies each exact authorization and response against its own current Turn. | Against `39ae31d9c3`, the same saved ordinary Build post-search prefix (21 events, 1,304,788 serialized bytes) produced equal execution, scope and pins. Seven alternating on-host pairs reduced median projection time at ballot construction **497.185 → 118.080 ms**, with two Turn validations and two binding reconstructions reduced to one Turn validation. At the App proof's binding computation, the median was **225.048 → 122.616 ms**, with one unnecessary binding reconstruction removed. These are CPU-only component timings. They exclude SQL, broker and provider work and cannot explain the full 9.168 s live gap. |

[#5291](https://github.com/Drakosfire/DungeonMindBuddy/pull/5291) reused one frozen Graph object projection per driver pass on `codex/conversation-image-8ab-base` at `9aab5fbdd1`. The integrated release tree `e4e2602fc9` carried that reuse. The ordinary settled Build path on `c7b133e693` independently rebuilt the same catalog for selection validation, opening support, and any next offers. The shared read helper now accepts the invocation-local projection for handles and record IDs. App still owns current grants and observations, and every new pass builds against its own exact query.

The source-offer pair used one running adapter snapshot per case and the same populated Core metadata in both arms. The Longmont parent samples in ms were `17.087, 15.993, 16.010, 15.987, 15.964, 16.067, 15.937`. Candidate samples were `6.223, 6.353, 6.269, 6.297, 6.231, 6.232, 6.216`. The ordinary fixture still reopened the selected passage. This comparison measured one offer projection. The controller pass can also project offers while applying a selection, inside the source reader, and for the next ballot. The component comparison leaves attribution of the 6.751 s live gap between search settlement and next authorization open.

The shared Plan and Play driver removed its routing-time offer projection at `c40c401a0b`. Settled Build removed the equivalent work at `eeac0ba537`. Both changes landed on `codex/conversation-image-8ab-base` and were carried by the integrated release tree `e4e2602fc9`. The serving parent `2d34bed9f1` still rebuilt the list in both branches. A fresh ordinary selection already belongs to its exact admitted parent. Route its corpus handles in order through the same reader. The reader verifies current eligibility before App commits grants. Build recovery without the original in-memory ballot still resolves live offers, and the driver builds a new offer list when another ballot is needed. [#5335](https://github.com/Drakosfire/DungeonMindBuddy/pull/5335), [#5343](https://github.com/Drakosfire/DungeonMindBuddy/pull/5343)

[#5277](https://github.com/Drakosfire/DungeonMindBuddy/pull/5277) merged ballot constructor reuse to `codex/conversation-image-8ab-base` at `f92820cb7b`. The `e4e2602fc9` integration carried the implementation in its tree. Main lacked that constructor reuse at `39ae31d9c3`. This restoration also uses the settlement the Turn codec already joined as part of [#5211](https://github.com/Drakosfire/DungeonMindBuddy/pull/5211). Current access, request and wire-byte verification, attempt checks, and fresh App append still run. A missing settled execution is rejected before reading its source pins.

[#5285](https://github.com/Drakosfire/DungeonMindBuddy/pull/5285) reused the locked Turn for checkpoint appends on `codex/conversation-image-8ab-base` at `50d5a43efe`. The integrated release tree `e4e2602fc9` carried that reuse. The main-based serving parent `fe5c0c9f0a` still reconstructed the Turn twice on this path. Persistence can use the transaction-local Turn while it remains private to App. The ordinary Build access owner passes only the World ID to the external authority. A generic callback that receives the mutable model still requires the independent reload. Persistence reads the locked storage image, checks revision and attempt, verifies the existing event prefix, and acknowledges the suffix or writer frontier before commit. The ordinary Plan session already owns a transaction-local Turn and keeps its existing image guard.

[#5352](https://github.com/Drakosfire/DungeonMindBuddy/pull/5352) compacted live checkpoint images on `codex/conversation-image-8ab-base` at `61dadacf25`. Main-based serving at `9afffe0313` used the compact representation only for the final writer acknowledgement. The checkpoint guard reads the inline execution base. The separately stored event suffix is governed by the checkpoint and append acknowledgements. The restored representation keeps provenance, Rules, receipt, claim, and mutation checks. The older [#4551 tuple cache](https://github.com/Drakosfire/DungeonMindBuddy/pull/4551) measures a different approach and remains an open proposal.

[#5292](https://github.com/Drakosfire/DungeonMindBuddy/pull/5292) landed source-completion batching on `codex/conversation-image-8ab-base` at `0b9b4dc236`. The integrated tree at `e4e2602fc9` includes the batch collector. Main-based serving at `dbaf8bb458` grouped the underlying reads while still appending one trace transaction per completion. Restore the shared collector at that boundary. On capacity rejection, the atomic batch leaves the prior trace intact and the existing single-observation path keeps the admissible prefix.

[#5265](https://github.com/Drakosfire/DungeonMindBuddy/pull/5265) moved the two private source getters to the committed execution on the serving branch at `15ba0da371`. Main at `2e425e1ff3` used the external Turn owner in both getters and repeated it for each section on the host-managed path. The restored session getter still checks that the current controller settled and detaches the returned catalog. The shared reader resolves coverage anew after an earlier group records its result.

The #5491 replay used the same artifact, revision and content digests from the live Build turn on the retained read-only Core Graph revision `rev:5293c1b237a0064bd16fffd080bfa6b1`, source epoch 194. The fixture lacked live revision `rev:d139e89ad2a44cb3d2f651cb7b3f67b8` at epoch 1189. It timed direct-source materialization only, with zero provider calls. Baseline `f248600a18` samples were 1.009, 0.848 and 0.851 s. Candidate `eadaf28c8d`, merged at `96caac09c0`, took 0.279, 0.288 and 0.396 s. The result establishes a component saving under fixed inputs on that fixture. App settlement, broader retrieval and production wall-time savings remain unmeasured for this change.

The shared direct reader also reused the already admitted offer catalog
across selected groups and restricted each presentation lookup to its exact
source. A read-only comparison used four registered Longmont campaign 2
recaps in two groups on `rev:b9e2dbc5fd2e13bd4d0b3c62242d38e7`, epoch
1377. Three alternating samples per arm kept four fresh authority scopes
and the same four ordered outcomes. All four exact passages reopened. After
offer preparation, full-catalog enumerations fell from **eight to zero** and
presentation inputs from **280 rows to four**. Median acquisition fell from
**1,253.26 ms to 423.24 ms**. The timing covers the two direct read groups.
An advanced source epoch still requires a current catalog and Core verifies
every selected passage against its refreshed scope.

[#5326](https://github.com/Drakosfire/DungeonMindBuddy/pull/5326) merged at `fc775847311e` on `codex/conversation-image-8ab-base`. It constructed one final immutable corpus member per open and removed the temporary dump and second provenance decode and validation. On `7241378f29f`, `_build_native_corpus_member` still constructs both members in ordinary shared lexical capture and direct source acquisition. That merge is outside `main` ancestry, and the traced main-based serving revision still contained the original code. The earlier review and 11 focused cases covered metadata and verified reads. Its isolated labelled-wire test failed on both arms before discovery because the fixture used a legacy Jev model name. The later cohort at #5326 reached 11.084 s, but it changed other inputs and code as well. [#5837](https://github.com/Drakosfire/DungeonMindBuddy/pull/5837) restored the removal with exact member, Jev, and writer bytes and preserved corrupt-body refusal before naming. The focused replay cut artifact and revision parses from 2 / 3 to 1 / 1 per member. [Restored owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) · [Fixed and serving evidence](REPORT-send-to-saved-reply-observability.md#after-restoring-one-construction-per-source-member)

[#5323](https://github.com/Drakosfire/DungeonMindBuddy/pull/5323) merged at `b1c48ad83fee` on the same branch. It removed a full JSON encode and decode in `compact_assertion_read`, validated the complete typed dump before dropping duplicate source prose, and kept exact compact wire output. Two focused tests preserved altered-byte and locator refusal, current exact citation reopening and player access rejection. The original operation persisted at `7241378f29f`, and the historical merge is outside `main` ancestry. The ordinary compact Graph observation, authored Graph references and citation replay call this owner. An ordinary recap can bypass it if it selects only native bodies. [#5841](https://github.com/Drakosfire/DungeonMindBuddy/pull/5841) restored the typed validation with identical compact payloads and exact ordinary model requests. The paired observation proves an eliminated codec, while its end-to-end effect remains uncertain. [Restored owner](../../src/application_state/agent_conversation/native_plan_assertions.py) · [Fixed and serving evidence](REPORT-send-to-saved-reply-observability.md#after-restoring-typed-graph-assertion-validation)

For each subsequent change, record the base and exact candidate, selected workload, owning route, time boundary, before and after samples, preserved output, and any failed attempt to exercise the change. Count batches, physical reads and durable commits separately. For concurrent reads, also record the maximum in flight, exclusive read wall time and the handling of ordered outcomes, revoked access and partial failure. Keep the existing grant-before-I/O boundary and verify that a completed sibling stays observable when another read fails. If the component improves, qualify ordinary writer-ready latency separately before claiming an end-to-end gain.

## Send-to-reply observability gaps

The signed-in production receipt at `815e3d08e9` covers an anchored and source-required turn on each surface. All six replies reopened after reload. The anchored turns had zero fresh source settlements. Each source-required turn closed one read batch and reopened its one body citation. Two more turns interrupted in Jev delivery before response headers. Both durably recorded the interruption, and the browser observed the visible failure at 15.064 s in Plan and 10.574 s in Play. [Production receipt and exact trace joins](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

On source-required Build, the four Jev wire-to-header intervals totaled 1.734 s. The turn recorded 29.336 s in foreground App-owned operations before writer-ready, including the Jev acknowledgements and 2.915 s in the external source materialization callback. Use the union of overlapping intervals to measure elapsed time. The App scope recorded 806 SQL driver calls and 87 successful root commits, including read-only transactions. Anchored Build spent 1.969 s admitting prior body evidence, including seventeen Turn decode/validation calls, then 6.318 s authorizing the writer. These traces locate work to investigate. The settled cases used different inputs, and the registered writer-off cohort remains the comparison gate.

The 24,000-byte limit on that release displaced every ordinary span and two late App rows on source-required Build. The durable App batch counts established settlement and left source-level timing open. The next release retained all 33 spans and 37 App operations in one 40,829-byte record. Its five Jev calls spent 2.346 s on the wire before headers. App-owned operations accounted for 23.274 s before writer-ready, and 17.107 s fell outside the union of those categories. Some retained spans measure aggregate work that overlaps other phases. The same question ran with later conversation state and one additional Jev call, so it qualifies retention and leaves latency causality open. [Complete production trace receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5503#issuecomment-7338221979)

The #5508 production pair matched all five Jev request digests, selected Graph assertion identities, source extent and citation digests. Its post-search gap to the next App authorization changed from 9.168 s to 5.865 s, while total server time to writer-ready increased from 62.397 s to 68.990 s. The two turns recorded the same 985 SQL calls and 104 root commits, including read-only transactions. The later trace spent 38.942 s within recorded App windows and another 27.809 s outside the union of those windows and Jev dispatch-to-header intervals. The earlier cumulative host spans cannot place an individual ballot's work inside those gaps. Use the [per-occurrence retrieval timing rows](../../evals/README.md#latency-waterfall) for those comparisons. [Matched production traces](https://github.com/Drakosfire/DungeonMindBuddy/pull/5508#issuecomment-7340013043)

In the #5519 Stafl turn, the fourth Jev call entered transport at 53.775 s and returned headers at 54.367 s on the server clock. The App response outcome took 2.891 s inside the headers-to-acknowledgement interval. The body finished at 57.595 s. Selection settlement ran 61.151–64.700 s, then the settled retrieval pass started at 64.840 s. Its first whole-source grant ran 72.220–76.237 s. Response outcome, selection and grant together recorded 88 SQL selects and eight root commits, including read-only transactions. The 7.380 s from pass start to grant entry is a host gap. Replaying the exact retained selection attributes about one second of that boundary to redundant Turn reconstruction. The remaining time was outside the replay. These server offsets have a separate origin from the browser and display timeline. [Signed-in production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5519#issuecomment-7345263967)

On `c7b133e693`, the ordinary Build Graph fixture reopened its citation from the settled query, but the saved trace omitted the corresponding assertion step. The replay reader recognized the older pending query type and stopped at the newer request receipt without resolving its settlement. The corrected reader uses the exact saved attempt prefix to recover the admitted query and leaves unsettled requests without Graph steps. The fixture checks the reopened byte interval and digest against the compact saved locator.

### Earlier instrumentation baseline

The live Build lookup on `f248600a18` established first Jev transport at 1.67 s after App admission, about 2.46 s after the sampled Enter time. The trace bracketed 9.27 s from the source-scope response capture to the first retrieval ballot authorization, then 29.26 and 29.57 s from retrieval response captures to the next authorizations. App durably completed the reply 100.35 s after admission. That capture did not measure when the saved reply became visible. Exact first dispatch came from the correlated server marker. The later intervals end at authorization and do not establish subsequent transport timings. [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46807404484)

| Existing evidence | Gap to close |
| --- | --- |
| Build browser records Send handler time, context-ready arrival, connected preview DOM at a frame and correlated terminal arrival. [Browser marks](https://github.com/Drakosfire/DungeonMindBuddy/blob/96caac09c0/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L4666-L4761) · [Preview mark](https://github.com/Drakosfire/DungeonMindBuddy/blob/96caac09c0/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L7992-L8007) | The preview frame mark precedes paint. The terminal mark precedes saved history hydration. There is no equivalent Plan and Play timing, correlated failure milestone, or marker for when the verified saved message renders. Browser request dispatch is a separate milestone. |
| The agent trace records monotonic server phases, a first Jev transport marker and host-work spans. The visualizer shows recorded observation offsets. [Server timing source](https://github.com/Drakosfire/DungeonMindBuddy/blob/96caac09c0/apps/live_control_server/services/agent_turn_trace.py#L630-L765) | The visualizer's origin is server-side. A model authorization is not a transport timestamp. Cumulative append and materialization measurements overlap and leave gaps. They do not establish the cost of each locked load, validation, SQL write, acknowledgement or commit on the ordinary route. |
| The offline waterfall aligns retained browser and server clocks where it has matching evidence and stops retrieval at writer-ready or the local writer sink. [Existing capture and report](../../evals/README.md#latency-waterfall) | A writer-off capture cannot measure first streamed answer or saved-browser render. Reuse its clock and overlap accounting for the separate full-delivery trace. |

The shared conversation delivery owner now records these milestones. Add further attribution at the owner of the largest unexplained interval. Preserve the writer-off stop for retrieval comparisons and use the ordinary signed-in path to measure reply delivery.

## Serving-branch recovery sweep

**Restore passage-only recap retrieval before optimizing the full-body path.** The old branch implemented separate admission guards for ordinary Build and Play. The current shared navigator still offers a known recap as a direct source and a discovered recap as a full document. App captures complete authorized source bodies while building the lexical catalog, even if the only eventual grant is a short passage. Those are separate leaks. Removing a writer row leaves the host scan in place, and removing a search offer leaves a direct or authored route to whole-body admission. Keep exact bounded passage acquisition, present access checks, and citation reopening. Keep full-text document viewing outside retrieval. [Build #5260](https://github.com/Drakosfire/DungeonMindBuddy/pull/5260) · [Play #5264](https://github.com/Drakosfire/DungeonMindBuddy/pull/5264) · [current navigator](../../apps/live_control_server/services/corpus_source_navigation.py) · [current lexical acquisition](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py)

### Scope and benchmark evidence

The December 3 sweep compared main `4ea8d607863` and the last verified serving receipt at `c03ff8bf59` against serving tip `4f13806541` and integration `e4e2602fc95`. It followed the first-parent sequence from `5a5ff8f95ee` through `4f13806541`, inspected unmatched retrieval ancestry, and checked the earlier Plan, writer, Core and checkpoint forks listed below. The scoped patch-equivalence walk returned 282 unmatched commits, including reimplementations and unrelated changes. The inventory classifies behaviors at their ordinary callers. A merged PR on a serving ref proves that tree contained the change. The exact image or route capture establishes what ran. [Old integration](https://github.com/Drakosfire/DungeonMindBuddy/pull/5379) · [main-based deployment receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47250055372) · [main comparison tree](https://github.com/Drakosfire/DungeonMindBuddy/tree/4ea8d607863)

The Build guard at `47c110cbbd7` bound passage admission to a versioned corpus settlement and enforced the same policy on writer projection and retained request proof. Play broadened that policy at `ef0eb025dde`. The Build change is outside the ancestry of both the later serving image and the main comparison point. Its predicate is absent from both trees. The same call chain in the later tree restricts prose rendering to Plan and still supports full-document source handles. Later ports restored parts of the common driver and App batching while leaving this policy behind. Preserve a cross-surface negative test at the offer, physical read and provider-wire boundaries so that a future port cannot pass with only the shared driver intact. [Old writer proof](https://github.com/Drakosfire/DungeonMindBuddy/blob/47c110cbbd7/src/application_state/agent_conversation/native_writer.py) · [later writer caller](https://github.com/Drakosfire/DungeonMindBuddy/blob/c03ff8bf59/apps/live_control_server/services/plan_jev_writer.py)

| Retained writer-off cohort | Evidence and exact reopening | Packet and latency |
|---|---|---|
| Ordinary Plan #5214 on main | 72/72 required items, 101 source proofs within 2,786 exact citations | 51,972 median wire bytes, 9,996 estimated median writer text tokens, 5.853 s median to writer-ready |
| Ordinary Build #5320 at reviewed head `67e6310a0c` | 70/72, 3,059 exact citations, 13 fresh cases with Q03 and Q06 carried | 23,479 estimated median writer text tokens, 12.821 s median to writer-ready |
| Ordinary Build #5376 on the serving line | 70/72, all 15 fresh, 788 source proofs and 2,351 Graph citations, 71 Jev calls | 114,094 median wire bytes, 23,505 estimated median writer text tokens, 7.871 s median to writer-ready |

The two endpoint cohorts have 15 saved writer request bodies each. The retained request lengths and digests matched. All 788 #5376 source proofs matched their UTF-8 lengths and slice digests. None began at byte zero with a digest equal to the whole body. The median sum of source proof bytes per case still grew from 20,682 to 67,083. These checks establish the verified extents and packet sizes. They leave host full-body reads, aggregate recap reconstruction, and the effect of changing surface, policies and selected evidence unresolved. #5376 Q09 took 29.329 s with 12 Jev calls and 117 body observations. Its cumulative source materialization was 0.255 s, which rules out that measured I/O as the bulk of this case. The observed #5320 to #5376 median fell 4.950 s across serial changes and different fresh-case counts. There is no isolated effect estimate for passage-only policy. [Retained artifacts and timing boundary](#measurements-and-evidence-inventory) · [old qualification handoff](https://github.com/Drakosfire/DungeonMindBuddy/blob/4f13806541/Docs/Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md)

### Recover in this order

| Status and candidate | What the old work established | What a focused slice must prove |
|---|---|---|
| **Policy gap — bounded recap geometry and admission.** [#5319](https://github.com/Drakosfire/DungeonMindBuddy/pull/5319), [#5320](https://github.com/Drakosfire/DungeonMindBuddy/pull/5320), #5260 and #5264. | `markdown_sections_v3` excluded YAML frontmatter, split played and planned sections at real transitions, and split heading-free text at paragraph or line boundaries. The older parser produced 24 misleading YAML-key headings in the examined input, 15 extending to EOF. None carried the pinned witness. The current catalog has the older whole-body fallback, and offer suppression of a degenerate section can hide the evidence altogether. The old Build and Play writer guards establish named points to recover. | One shared publication geometry with exact bytes and bounded lengths and work. For a separate admission slice, show that ordinary direct, lexical, named, and authored recap routes cannot grant or send whole recaps or reconstruct them from adjacent spans. Prove cited byte ranges reopen and anchored controls skip preparation. Check [current parser](../../src/application_state/agent_conversation/native_source_catalog.py), [current writer gate](../../apps/live_control_server/services/plan_jev_writer.py) and required evidence on all three surfaces. |
| **Coverage gap — find and select bounded witnesses.** [#5270](https://github.com/Drakosfire/DungeonMindBuddy/pull/5270), [#5271](https://github.com/Drakosfire/DungeonMindBuddy/pull/5271), [#5378](https://github.com/Drakosfire/DungeonMindBuddy/pull/5378), [Core #323](https://github.com/Drakosfire/DungeonMind/pull/323). | Bounded opening offers and exact-term survival are reusable. Q04's adjacent passage was missing from offers. Q09's witness was offered ten times and not read. The landed Event read can prioritize exact source revision pins before both caps and return canonical exact spans. This is a nomination tool. Output truncation leaves evidence unexplored. The old branch also distinguished an explored source with no admitted writer witness from clean completion. Current failure counts alone do not cover that case. | For Q04, prove the exact range is offered and reopened. For Q09, follow the offered witness through grant, settled read, and writer admission. Preserve ordinary offers on truncation and use no extra Jev call solely for truncation. Check matched broad and no-match cases. Report eligible work and admitted evidence separately. Bound per-source and whole-packet bytes and record any omitted required witness. [Current consumer](../../src/application_state/agent_conversation/native_reads.py) |
| **Physical batching gap — acquire across selected revisions in one bounded operation.** [#5523](https://github.com/Drakosfire/DungeonMindBuddy/pull/5523). | A held candidate matched all 16 ordered Q09 bodies with Core loads **16 → 2**, authority reads **16 → 4**, App SELECTs **192 → 16** and read-only commits **48 → 4**. Median component time was **190.313 → 29.360 ms**. #5491 shares a connection and catalog work, and #5515 groups settlement. The shared navigation path still makes physical acquisitions separately across distinct sources. | Carry only the exact requested ranges and current authority epoch into a bounded multi-source acquisition. Show ordered result parity and failure or revocation after the first member preserves only the verified prefix. Record actual Core acquisitions, App calls, and writer-ready for identical selections. The fixed full-body comparison is component evidence and its implementation needs adapting to the passage-only rule. |
| **Progress gap — append issued activity once per committed grant group.** [#5294](https://github.com/Drakosfire/DungeonMindBuddy/pull/5294), [#5331](https://github.com/Drakosfire/DungeonMindBuddy/pull/5331). | The old navigator grouped issued observations and marked multi-body work queued. Main regained completion batching with #5516, but the shared navigator still persists starts serially. A later ordinary Build run recorded 41 progress operations, 164 SELECTs and 41 commits, with 5.155 s inclusive of an overlapping claim wait. | Record one ordered issued append after durable grant. Keep queued, actually started if reported, and verified completion distinct. Show the named UI activity and correct recovery before I/O, during a failed group, and after reload across the three surfaces. Compare operation counts and the union of foreground spans. [Live accounting](REPORT-send-to-saved-reply-observability.md#after-binding-the-lexical-source-owner-once) |
| **State gap — avoid reconstructing an execution snapshot unused by trace append.** [#5284](https://github.com/Drakosfire/DungeonMindBuddy/pull/5284). | The old trace store skipped reconstructing the execution for a context snapshot unless that snapshot referred to an earlier attempt on the same turn. Main reconstructs for each snapshot. This is separate from retrieval state kept in memory and from removing the extra schema connection. | Prove the event type, attempt, and retained source dependency before bypassing the read. Preserve previous-attempt lookup and corrupt-prefix rejection where needed. Count full decodes and fetched bytes for identical Save and reload traces. [Current trace store](../../src/application_state/agent_conversation/context_trace_store.py) |
| **Partial state gap — reuse the writer settlement image.** [#5346](https://github.com/Drakosfire/DungeonMindBuddy/pull/5346). | The old non-session path eliminated a redundant image pre-read. Main still has code paths that obtain both images. The guarded session retained the second comparison where Rules updates can advance the image in the same transaction. | Establish one redundant read in a current ordinary path, preserve writer admission and claim checks, and test Rules advancement, mutation rejection, and recovery before deleting it. [Current App repository](../../src/application_state/agent_conversation/repository.py) |

### Smaller candidates and decisions to carry forward

| Family | Current disposition |
|---|---|
| **Build geometry and word counts once.** [#5298](https://github.com/Drakosfire/DungeonMindBuddy/pull/5298), [#5299](https://github.com/Drakosfire/DungeonMindBuddy/pull/5299). | Recover the immutable derived artifacts in publication or a bounded cache keyed by exact artifact, revision, body digest, and selector policy. The old 256-entry caches retained geometry and term counts, with size and section ceilings. Current search still builds sections and term counters. A hit cannot serve as an access proof. Compare fixed warm and cold cases, hit rate and work on invalidation. Prefer this after moving search off body scans. |
| **Reuse ballot identity and skip work on impossible coverage.** [#5313](https://github.com/Drakosfire/DungeonMindBuddy/pull/5313), [#5329](https://github.com/Drakosfire/DungeonMindBuddy/pull/5329), [#5357](https://github.com/Drakosfire/DungeonMindBuddy/pull/5357), [#5377](https://github.com/Drakosfire/DungeonMindBuddy/pull/5377), [#4540](https://github.com/Drakosfire/DungeonMindBuddy/pull/4540). | Current scoping builds addresses for catalog-wide rows, and covering checks construct acquired catalogs and compare source identity before extent rejection. Resolve addresses for emitted or matched rows, return early without eligible prior reads, check the extent first, and reuse identity inside the pinned owner. #5850 indexes acquired extents and #4385 decodes pairs once per validation. Neither gives cross-validation reuse. The older session cache preserved 54 prefixes per case on two frozen cases and saved about 16.5 ms per case at that isolated boundary. Keep exact digest, sequence and selection checks. Measure these together at the owner to avoid micro-PRs for invisible work. [Current coverage](../../src/application_state/agent_conversation/native_corpus.py) |
| **Keep continuation ballots small.** [#5310](https://github.com/Drakosfire/DungeonMindBuddy/pull/5310), [#4580](https://github.com/Drakosfire/DungeonMindBuddy/pull/4580). | The current continuation reattaches reviewed passage text when discovery is enabled. The old guard restricted text to actual request-owned Plan expansion. Recover the general rule that progress proves selection and resolution and an expansion decision gets the text it needs. A narrower query-window experiment projected 56.7 to 34.2 KB across 22 saved bodies but had one positive ordinary case at 25.13 s. Qualify preserved context and choices before clipping expansion windows. [Current continuation](../../apps/live_control_server/services/corpus_source_navigation.py) |
| **Keep lexical noise out of bounded offers.** [#5272](https://github.com/Drakosfire/DungeonMindBuddy/pull/5272), [#5275](https://github.com/Drakosfire/DungeonMindBuddy/pull/5275). | Preserve informative exact-term hits within a bounded opening. The old shared opening filtered rows whose only hit was the `s` split from a possessive. The current word tokenizer still makes that fragment. Test a possessive, a proper name and a no-literal-hit paraphrase together when qualifying the passage index. A lexical mismatch leaves semantic relevance open. [Current tokenizer](../../src/application_state/agent_conversation/corpus_source_search.py) |
| **One compact writer representation with exact citation aliases.** [#5263](https://github.com/Drakosfire/DungeonMindBuddy/pull/5263), [#3290](https://github.com/Drakosfire/DungeonMindBuddy/pull/3290), [#2462](https://github.com/Drakosfire/DungeonMindBuddy/pull/2462). | #5263 reused Plan prose for ordinary Build and Play, dropped raw Graph qualification fields and empty Rules messages, and preserved 38 Build and 59 Play evidence aliases on fixed Q13 packets. World evidence fell 65,329 to 58,779 bytes and 334,590 to 322,702 bytes. The Play baseline contained 286,772 bytes of full documents. #3290 merged only byte-consistent overlapping spans while retaining exact per-citation offsets. #2462 saved 208 median input tokens on its cohort with noisy latency. Main's ordinary writer prose gate is still Plan-specific. Recover common rendering after passage-only admission. Keep structured authoring and Rules contracts, exact citations, and prompt metadata isolation. Qualification needs actual packet limits and answer coverage. |
| **Cold first writer setup.** [#5354](https://github.com/Drakosfire/DungeonMindBuddy/pull/5354). | The old lifespan imported pinned Responses resources once without credentials, a client, or provider traffic. Main has no explicit lifespan pre-import. Check whether resource import still appears inside `writer_client_setup` in a fresh process. Any benefit belongs to cold Send-to-reply measurement, never the writer-off retrieval gate. |
| **Keep old mechanisms that already survive.** [#5285](https://github.com/Drakosfire/DungeonMindBuddy/pull/5285), [#5351](https://github.com/Drakosfire/DungeonMindBuddy/pull/5351), [#5352](https://github.com/Drakosfire/DungeonMindBuddy/pull/5352), [#5325](https://github.com/Drakosfire/DungeonMindBuddy/pull/5325), [#5335](https://github.com/Drakosfire/DungeonMindBuddy/pull/5335). | Current owners already reuse the locked Turn, use a narrow running root projection and a compact checkpoint proof, share envelope estimates, route acknowledged batches without a second offer build, batch settled activity, and reuse decoded writer prefixes. Prior intent-first, named/cutoff source scope, one-batch settlement, and saved-page closure work is reflected in the shared execution. Preserve those semantics. The old guarded mixed session (#5342/#5350) is precedent for one admitted typed state across read kinds. Use the [current typed-state queue](../Roadmaps/archive/ROADMAP-shared-retrieval.md#high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory) to check each live hop. Porting the former session stack would create another owner for the same boundary. |
| **Park proposals that missed their quality or tail gate.** [#4550](https://github.com/Drakosfire/DungeonMindBuddy/pull/4550), [#4513](https://github.com/Drakosfire/DungeonMindBuddy/pull/4513), [#4442](https://github.com/Drakosfire/DungeonMindBuddy/pull/4442), [#4973](https://github.com/Drakosfire/DungeonMindBuddy/pull/4973), [#4979](https://github.com/Drakosfire/DungeonMindBuddy/pull/4979). | Pooling cohorts missed the 119-item gate, with unmatched arms, and exact metadata lookup and source-directory attempts missed tail gates. Forced rank and lead labels lost Build evidence. MPNet and hybrid trials did not qualify across the ordinary cohort. Fresh-source navigation needs an explicit distinction between a fresh-source request and reuse of last turn's citations. A synthetic read-count win still used the prior source in both arms. Test distinct-source identity and insufficient evidence if that behavior is revisited. [Search evidence](#search-experiments) |

The smallest useful recovery starts with bounded geometry and the whole-recap refusal tests. Follow with bounded witness selection and cross-source physical acquisition as separate slices. The issued-progress change is independent of source policy and can use the same fixed ordered grants to isolate its savings. Reuse the existing writer-off gate for the 15-case ordinary cohort and the signed-in anchored and source-required controls across Build, Plan, and Play. Record availability, exact reopening, packet bytes, Jev calls, physical reads, batches and durable commits before drawing latency conclusions. This sweep used retained evidence and did not exercise a new runtime.

## Engineering causes and corrective order

1. **Architecture — preserve authorization, consolidate the next decision.** The design required per-surface intent and access; the implementation also let surface owners determine lexical scope, whole-document eligibility and whether a writer needed another vote. Trace ordinary Build, Plan and Play from Send to the first eligible offer and the writer. For equivalent frozen authority compare offered extents, grants, results and packet bytes. Preserve no-read confirmation, placement, source-free drafting, access denial and productive second hops. Retire one duplicated fresh producer only after current and rollback readers pass replay, stale claim, revoked access and interrupted settlement. Owner: Buddy admission/driver with App State.
2. **Integration — restore qualified hot-path behavior where present-day code still repeats work.** First compare production Plan writer to #5213/#5214 on the same strict receipt and actual entry point. For storage run fixed grant+outcome against short and materially longer prefixes. Require zero redundant prefix codec passes on the fresh guarded path, equivalent exact packet/citation bytes, and no additional full-image transfer where a locked equality proof suffices. Count total SQL statements, commits, bytes, validation, acknowledgment and lock wait; retain explicit fallback and SQL null semantics. Compare both last qualified implementation and release parent. Do not port an entire historical branch. Owner: App State and release integrator.
3. **Quality — fix evidence nomination separately from choice.** At Q04's boundary and on unseen adjoining-paragraph controls, prove authorized Event evidence can nominate a nonlexical exact section. At Q09's boundary show a source-grounded label reaches the controller and the ordinary turn selects and reopens useful evidence. Bound fanout and retain conflict/uncertainty. Do not admit an entire explored recap to inflate coverage. Core owns the reverse evidence join; Buddy owns eligibility, presentation, selection and citation. [Outstanding cross-owner contract](https://github.com/Drakosfire/DungeonMindBuddy/commit/4f13806541)
4. **Measurement — require two complementary tests.** Freeze read selections and vary only prefix length for causal append claims. Separately gate the 15 ordinary questions on 15 writer-ready, 72/72 required, every exact citation reopened and ≤6.54 s median dispatch→ready; publish slowest, per-case calls/batches/commits, packet size and failures. Keep six seconds as the original optimization target. Use same surface, corpus pins, model, resource limits and timing boundaries, then run distinct cross-surface and held-out checks. No cohort result from mocked Stafl, portable ranking, or kernel CPU. Owner: evaluator.
5. **Process and agent execution — stop advancing the baseline past unresolved gates.** #2323's first non-exercising run, #4426's losing median pair, #5241's unfinished SQL proof, #5250's incomplete hybrid qualification and seven consecutive 70/72 cohorts are concrete examples. The records support wasted iterations on labels and repeated ports, not a quantitative allocation of blame to a model or developer. After the first repeated miss, compare historical vs current offer → selection → read → writer before another optimization cohort. Require an exact-head external review receipt or record it missing. Publish image source, rollback reader, branch parents and signed-in evidence separately. Dogfood authorization explicitly left formal acceptance open. Owner: assignment owner and deploy operator.

**Remaining proof.** The deployed 77c5dc source establishes shared loop availability and two missing Plan writer optimizations. There is no matched signed-in three-surface acceptance set in the cited deployment receipt. The #5376 isolated cohort predates integration and later recovery changes. Obtain the next BUDDY_LIVE receipt and its signed-in no-read, long-chat save/reload and multi-hop traces before upgrading the production claim. For the 409 cause, inspect the protected failure code or row on an authorized retained copy. For attribution to Astra, obtain the original development-session or benchmark manifest identifying its role. None of these gaps requires a new architecture to diagnose.

## PR and source index

Each link opens the original PR with its authority, dependency discussion, cumulative code and reported checks. The base names below are the actual GitHub merge targets. Head and landed revision differ for squash merges. “Reported” describes evidence attached to that PR, not an independent reconstruction of a missing reviewer artifact. Open work has no landing revision. The release receipts above govern deployment.

| PR and change | Target | Reviewed or submitted head | Landed revision | Independent review evidence |
|---|---|---|---|---|
| [#2030](https://github.com/Drakosfire/DungeonMindBuddy/pull/2030) RETRIEVAL: select native source bodies before writing | main | `41715a966314` | ee9e266cb6bd | No exact-head approval verified here |
| [#2031](https://github.com/Drakosfire/DungeonMindBuddy/pull/2031) RETRIEVAL: honor verified selector context budgets | main | `5be4d9eb027f` | b5481ab16066 | No exact-head approval verified here |
| [#2183](https://github.com/Drakosfire/DungeonMindBuddy/pull/2183) RETRIEVAL: preserve conversation context in native Build searches | main | `97e11227fd14` | 02e5c158d735 | No exact-head approval verified here |
| [#2261](https://github.com/Drakosfire/DungeonMindBuddy/pull/2261) RETRIEVAL: reconstruct execution without internal JSON roundtrip | main | `844bfb2a0510` | 3b181c34b2ae | See independent review statement in PR |
| [#2269](https://github.com/Drakosfire/DungeonMindBuddy/pull/2269) RETRIEVAL: reconstruct work context without JSON round trips | main | `011b1eabb523` | 659ca5489423 | See independent review statement in PR |
| [#2271](https://github.com/Drakosfire/DungeonMindBuddy/pull/2271) RETRIEVAL: save each trace with one payload transmission | main | `0c2270b4543a` | 888d9cc209a4 | No exact-head approval verified here |
| [#2285](https://github.com/Drakosfire/DungeonMindBuddy/pull/2285) RETRIEVAL: decode stored native Turns once | main | `9bbfc5e2f037` | 1128c3eb605d | See independent review statement in PR |
| [#2290](https://github.com/Drakosfire/DungeonMindBuddy/pull/2290) RETRIEVAL: materialize native storage predicate JSON once | main | `7d0164f63738` | 7abfaccaccf6 | See independent review statement in PR |
| [#2297](https://github.com/Drakosfire/DungeonMindBuddy/pull/2297) RETRIEVAL: unify provider execution transitions | main | `b1608cb5763f` | 5d63a5c742e6 | See independent review statement in PR |
| [#2304](https://github.com/Drakosfire/DungeonMindBuddy/pull/2304) RETRIEVAL: reuse admitted Plan execution through one session | main | `e7a9b922cfdc` | 2e796593cb37 | See independent review statement in PR |
| [#2317](https://github.com/Drakosfire/DungeonMindBuddy/pull/2317) RETRIEVAL: discover source sections before readonly navigation | main | `b29844f0049e` | 33a21f7928ba | See independent review statement in PR |
| [#2321](https://github.com/Drakosfire/DungeonMindBuddy/pull/2321) RETRIEVAL: conclude successful planned read batches | main | `cee04fd1dc78` | 06c42c079569 | See independent review statement in PR |
| [#2322](https://github.com/Drakosfire/DungeonMindBuddy/pull/2322) RETRIEVAL: combine Plan opening work and first read plan | main | `0ff4a6941ef1` | 9e4e68f79809 | See independent review statement in PR |
| [#2323](https://github.com/Drakosfire/DungeonMindBuddy/pull/2323) RETRIEVAL: capture selected same-source extents once | main | `19b07a250c7f` | ec649ddc1da3 | See independent review statement in PR |
| [#2329](https://github.com/Drakosfire/DungeonMindBuddy/pull/2329) COMPOSITION: reuse frozen contexts for blinded model tasting [skip ci] | main | `71cfbaa9d895` | 185e07be2557 | See independent review statement in PR |
| [#3673](https://github.com/Drakosfire/DungeonMindBuddy/pull/3673) RETRIEVAL: freeze the measured Jev loop and Plan writer context | main | `62127c8179ec` | d4e66fe9c97f | See independent review statement in PR |
| [#4254](https://github.com/Drakosfire/DungeonMindBuddy/pull/4254) RETRIEVAL: Reuse the Plan prose evidence projection | main | `42f5e9cb15c7` | e3a1d3095dfc | See independent review statement in PR |
| [#4426](https://github.com/Drakosfire/DungeonMindBuddy/pull/4426) RETRIEVAL: Persist active Plan checkpoint suffixes | main | `5fd20199f1e1` | f1a912f88325 | See independent review statement in PR |
| [#4987](https://github.com/Drakosfire/DungeonMindBuddy/pull/4987) RETRIEVAL: Decide Plan Graph need before acquisition | main | `d8efe68434e0` | 9259f16a1ec8 | No exact-head approval verified here |
| [#5093](https://github.com/Drakosfire/DungeonMindBuddy/pull/5093) RETRIEVAL: Pin shared checkpoint recovery contract | main | `66d509c48b71` | 4890500186b9 | No exact-head approval verified here |
| [#5095](https://github.com/Drakosfire/DungeonMindBuddy/pull/5095) RETRIEVAL: Recover checkpoints independently of surface | main | `26337888188f` | c4ca7d233924 | No exact-head approval verified here |
| [#5097](https://github.com/Drakosfire/DungeonMindBuddy/pull/5097) RETRIEVAL: Append Build source events to the shared checkpoint | main | `9e9d34c23363` | 86ab4888b32e | See independent review statement in PR |
| [#5099](https://github.com/Drakosfire/DungeonMindBuddy/pull/5099) RETRIEVAL: Append Play source events through the shared checkpoint | main | `8a5179472c44` | 03ce7f20fe25 | No exact-head approval verified here |
| [#5100](https://github.com/Drakosfire/DungeonMindBuddy/pull/5100) RETRIEVAL: Finish Build through the shared batch proof | main | `7feba385ed6d` | 76bec68d92d9 | See independent review statement in PR |
| [#5101](https://github.com/Drakosfire/DungeonMindBuddy/pull/5101) RETRIEVAL: Finish Play through the shared batch proof | main | `41e16aec21e5` | 542c871cd2d0 | See independent review statement in PR |
| [#5115](https://github.com/Drakosfire/DungeonMindBuddy/pull/5115) RETRIEVAL: Run Build, Plan and Play on one loop | main | `3f4b9d4c6dc0` | 4d54406d8300 | See independent review statement in PR |
| [#5188](https://github.com/Drakosfire/DungeonMindBuddy/pull/5188) RETRIEVAL: Define when Buddy may acquire evidence | main | `051be16a0452` | 80bdb2ff9c40 | No exact-head approval verified here |
| [#5198](https://github.com/Drakosfire/DungeonMindBuddy/pull/5198) RETRIEVAL: Reuse the locked Build prefix on source append | main | `06d390f2d6d7` | 5a722af07f44 | See independent review statement in PR |
| [#5199](https://github.com/Drakosfire/DungeonMindBuddy/pull/5199) RETRIEVAL: Add portable MPNet BM25 Ettin graph pipeline | main | `9d825aa94699` | 99784822ee9a | No exact-head approval verified here |
| [#5207](https://github.com/Drakosfire/DungeonMindBuddy/pull/5207) RETRIEVAL: Checkpoint Build retrieval decisions | main | `7d002d3ee627` | f89c7b264e70 | See independent review statement in PR |
| [#5209](https://github.com/Drakosfire/DungeonMindBuddy/pull/5209) RETRIEVAL: Checkpoint Build retrieval lifecycle | main | `47355a831a01` | 13ba742337e3 | See independent review statement in PR |
| [#5213](https://github.com/Drakosfire/DungeonMindBuddy/pull/5213) RETRIEVAL: Reuse validated Plan writer proof events | main | `9ceb377844da` | e5542721f5f7 | No exact-head approval verified here |
| [#5214](https://github.com/Drakosfire/DungeonMindBuddy/pull/5214) RETRIEVAL: Reuse Plan writer work binding | main | `608dbd7438e4` | 6d989dce970d | No exact-head approval verified here |
| [#5216](https://github.com/Drakosfire/DungeonMindBuddy/pull/5216) RETRIEVAL: Run settled Build through the shared driver | main | `c64014da987b` | 8b08741a5912 | See independent review statement in PR |
| [#5219](https://github.com/Drakosfire/DungeonMindBuddy/pull/5219) RETRIEVAL: Read unresolved Build on the shared receipt | main | `393e1222fca5` | a6192abc3341 | See independent review statement in PR |
| [#5220](https://github.com/Drakosfire/DungeonMindBuddy/pull/5220) RETRIEVAL: Read Build opening and source settlement on the shared execution | main | `3569ff49d364` | 0207762bc3d4 | See independent review statement in PR |
| [#5221](https://github.com/Drakosfire/DungeonMindBuddy/pull/5221) RETRIEVAL: Read selected Build batches on the shared execution | main | `628bfec87c2b` | 302c7128394b | See independent review statement in PR |
| [#5222](https://github.com/Drakosfire/DungeonMindBuddy/pull/5222) RETRIEVAL: Read complete Build turns on the shared execution | main | `ec9573bcb961` | cb317b005af8 | See independent review statement in PR |
| [#5224](https://github.com/Drakosfire/DungeonMindBuddy/pull/5224) RETRIEVAL: Commit Build source acquisition on the shared record | main | `2053e89b8473` | 1737742c8680 | See independent review statement in PR |
| [#5226](https://github.com/Drakosfire/DungeonMindBuddy/pull/5226) RETRIEVAL: Write Build results on the shared execution | main | `26445486dec5` | 45952e27eb92 | See independent review statement in PR |
| [#5227](https://github.com/Drakosfire/DungeonMindBuddy/pull/5227) RETRIEVAL: Admit ordinary Build through the shared retrieval record | main | `dbe0ab6b1cb5` | 4dc45cd1aaca | See independent review statement in PR |
| [#5237](https://github.com/Drakosfire/DungeonMindBuddy/pull/5237) RETRIEVAL: Run Plan intent before source preparation on serving | codex/conversation-image-8ab-base | `ea58dcbeac80` | ebf542fa23a7 | See independent review statement in PR |
| [#5241](https://github.com/Drakosfire/DungeonMindBuddy/pull/5241) RETRIEVAL: Reuse the validated Build source append prefix on serving | codex/conversation-image-8ab-base | `ee7a6418cd67` | — | See independent review statement in PR |
| [#5250](https://github.com/Drakosfire/DungeonMindBuddy/pull/5250) RETRIEVAL: Integrate shared hybrid Jev seeds on serving | codex/conversation-image-8ab-base | `1ce918121138` | — | No exact-head approval verified here |
| [#5320](https://github.com/Drakosfire/DungeonMindBuddy/pull/5320) RETRIEVAL: Use planning-aware recap bounds in the shared producer | codex/conversation-image-8ab-base | `163d08cf16a3` | 67e6310a0c3c | No exact-head approval verified here |
| [#5337](https://github.com/Drakosfire/DungeonMindBuddy/pull/5337) RETRIEVAL: Reuse App registry transport for selected reads | codex/conversation-image-8ab-base | `f12c8a219f7a` | e16352430326 | See independent review statement in PR |
| [#5348](https://github.com/Drakosfire/DungeonMindBuddy/pull/5348) RETRIEVAL: Reuse acknowledged final-batch context | codex/conversation-image-8ab-base | `3420f74275d5` | 604249a1a409 | See independent review statement in PR |
| [#5360](https://github.com/Drakosfire/DungeonMindBuddy/pull/5360) RETRIEVAL: Send a compact writer settlement input | codex/conversation-image-8ab-base | `a5a6f2793458` | 42c7c6fd4c5d | No exact-head approval verified here |
| [#5372](https://github.com/Drakosfire/DungeonMindBuddy/pull/5372) RETRIEVAL: Resolve Build sources after intent | codex/conversation-image-8ab-base | `4c5ebf99543b` | 9a6601755e3e | No exact-head approval verified here |
| [#5374](https://github.com/Drakosfire/DungeonMindBuddy/pull/5374) RETRIEVAL: Bracket source capture with World binding checks | codex/conversation-image-8ab-base | `c3a094faff41` | 8240a2f22ea6 | No exact-head approval verified here |
| [#5376](https://github.com/Drakosfire/DungeonMindBuddy/pull/5376) RETRIEVAL: Reuse the acknowledged source ballot during acquisition | codex/conversation-image-8ab-base | `eb57426a279d` | 9e8b344b4bcd | No exact-head approval verified here |
| [#5377](https://github.com/Drakosfire/DungeonMindBuddy/pull/5377) RETRIEVAL: Reuse exact source identity within each offer build | codex/conversation-image-8ab-base | `295db932ad05` | d729aea2bc0c | No exact-head approval verified here |
| [#5378](https://github.com/Drakosfire/DungeonMindBuddy/pull/5378) RETRIEVAL: Pin the remaining Event passage dependency | codex/conversation-image-8ab-base | `712dac953c71` | 4f13806541eb | No exact-head approval verified here |
| [#5379](https://github.com/Drakosfire/DungeonMindBuddy/pull/5379) RETRIEVAL: Integrate shared retriever on live recovery lineage | codex/shared-retrieval-dogfood-release | `7181008ffa68` | e4e2602fc956 | No exact-head approval verified here |
