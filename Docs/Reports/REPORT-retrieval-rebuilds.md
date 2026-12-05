# How Buddy lost qualified retrieval gains

Audit through December 1, 2026. The comparison point on main is `355115ab34`. Release, ordinary route, selected evidence and timing boundary are part of every performance claim.

The December 3 [serving-branch recovery sweep](#serving-branch-recovery-sweep) compares a newer main revision with the old serving line and identifies the work still worth recovering. The [shared design now requires passage-only recap retrieval](../Design/DECISION-action-and-retrieval.md#retrieve-passages-never-whole-recaps).

**Plan achieved the six-second objective on one later cohort. Shared retrieval has not reproduced that combination on Build.** On main at #5214, ordinary Plan delivered 72/72 required items, reopened 2,786 citations and reached writer-ready in 5.85 s median. The ordinary Build cohort at #5376 delivered 70/72, reopened all 3,139 citations and took 7.87 s. The two lost items have different causes. Q04's adjacent paragraph received no offer. Q09's relevant section appeared on ten ballots and received no read. The historical Plan writer received entire recaps, including those witnesses. Faster appends alone cannot supply either passage. These are observations on different surface contracts, not the effect size of switching drivers. [Historical/current evidence contract and exact misses](https://github.com/Drakosfire/DungeonMindBuddy/blob/4f13806541/Docs/Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md)

**A shared loop was delivered before a shared execution record or offer policy.** #5115 extracted a loop in a four-file diff. It still passed two different advance/dispatch implementations into it. #5216 actually deleted the settled pending Build driver. #5227 moved fresh Build admission after a series of reader PRs. Even on the serving line a Build adapter could enter the shared driver with no lexical observation and offer the full catalog. The equivalent Plan request arrived with ranked sections. Count shared behavior at the first offer, grant, commit and writer projection. Counting shared classes hid the divergence. [Loop extraction](https://github.com/Drakosfire/DungeonMindBuddy/commit/4d54406d83) · [deleted implementation and replacement](https://github.com/Drakosfire/DungeonMindBuddy/commit/8b08741a59) · [ordinary admission diff](https://github.com/Drakosfire/DungeonMindBuddy/commit/4dc45cd1aa)

**Some rework protected data. Some repeated already measured work.** A suffix cannot become visible before old workers and rollback can read it. That justifies reader-first releases and separate grants and observations around external I/O. It does not require rebuilding an already proven prefix for every append, reloading a row already locked, or rebuilding a ballot after it has been acknowledged. Successors repeatedly started from a serving parent with different code, or optimized storage while leaving the caller's full-history codec in place. A test of final bytes can pass in both implementations. [First storage contract](../Plans/HANDOFF-RETRIEVAL-shared-checkpoint.md) · [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/5241) · [acknowledged ballot reuse](https://github.com/Drakosfire/DungeonMindBuddy/pull/5376)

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

## Release and route map

| Boundary | Main | Last verified production and integration candidate |
|---|---|---|
| Entry | `agent_turn_service` freezes Build, Play or Plan request authority. Self-contained and confirmed work may terminate before acquisition. Source-required turns prepare the corresponding source turn. | Production receipt **77c5dc4869**, December 1, 14:41 UTC, image digest `sha256:55328f160ff24d1cfc4066c17c0444ee2d563232d18b1d1c0da0532c7cc2c147`. Recovery parent **b7f6eebb27** served earlier. Container, readiness and signed-out auth passed. These receipts contain no signed-in retrieval cohort. [Latest observed deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46670207094) · [earlier serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46557425388) |
| Retrieval | Settled work → PlanJevDriver.run → run_retrieval_loop → selected Graph, corpus and Rules owners → App grant → detached read → observation → final batch or another decision → verified writer projection. Build retains pointer/page checks, Play retains GM/player visibility, Plan retains work binding. | Production contains the shared loop. The dogfood integration head `7181008ffa` combined b7f6eebb27 and `4f13806541`. #5379 squash `e4e2602fc9` has the identical tree. Neither is an ancestor of 77c5dc. No e4e260 deployment found in 500 recent deploy workflow names. A workflow triggered on another ref can deploy an input SHA; use its BUDDY_LIVE log. [Production driver](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/apps/live_control_server/services/plan_jev_driver.py) · [candidate driver](https://github.com/Drakosfire/DungeonMindBuddy/blob/e4e2602fc9/apps/live_control_server/services/plan_jev_driver.py) |
| Bypasses and readers | Historical pending records, unresolved grants, explicit references, saved objects, review confirmations and source-free actions require distinct admission. Current admission changed only after readers could reopen partial and completed turns and recover an acknowledged proposal. | Candidate BuildJevHarness still tests bounded passage admission before older writer selection. An empty catalog can settle without another provider call. Prove the branch was entered and a ballot dispatched before counting an extra vote. Keep historical read/recovery while eliminating fresh duplicate producers. [Candidate Build harness](https://github.com/Drakosfire/DungeonMindBuddy/blob/e4e2602fc9/apps/live_control_server/services/build_jev_harness.py) · [reader-first activation evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5227) |
| Plan writer | #5213 slices already decoded execution. #5214 delegates to the validated work projection when the writer already checked its inputs. | At 77c5dc the writer prefix still passes through dump/validate JSON and the Plan projection validates binding and work again. Both original commits are absent from ancestry **and** the old operations are present in source. The integrated e4e260 tree also reparses the producing prefix and lacks the validated Plan projection helper. This proves an omission on the Plan writer path. It cannot explain a multi-second Build tail by itself. [Production writer](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/src/application_state/agent_conversation/native_writer.py) · [production work projection](https://github.com/Drakosfire/DungeonMindBuddy/blob/77c5dc4869/src/application_state/agent_conversation/plan_jev_graph_packet.py) |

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

#### Carry the committed selected-body grant into observation

#5878 removed repeated owner binding inside each transaction. The recap
draft at `c843167f793c` also reuses the committed grant's checkpoint in the
next observation transaction. The closed App owner publishes a private copy
only after commit, releases its lock during Core I/O, and consumes
the copy only against the exact current World, conversation, Turn revision,
attempt and final body grant. A newer claim falls back to a full load. A
conflicting image at the same claim is an integrity failure. Current access,
the ordered grants, detached capture and suffix checks still own settlement.

An ordinary Build fixture selected the same two published passages in each
arm with fixed fixture responses. Grant remained at 21 SELECT tags and one
commit. Observation went from **21 to 19 SELECT tags** and **one to zero
full Turn decodes**, with one commit in each arm. Both arms verified exact
published passage readback. A separate guarded arm rejected a corrupted
checkpoint inside a savepoint and returned the committed result for exact
observation replay. The registered direct control passed. The four focused
cases used one disposable App clone with verified cleanup.

The two local fixtures observed grant at 15.1 and 15.2 ms and observation at
15.5 and 12.5 ms, full load and guarded respectively. The fixtures establish
the work counts and readback. The single samples cannot establish a live
latency effect. The fd92 trace retained 22 selected-body observations with
one full decode each, totaling 1,259.6 ms across 15 cases and a per-case
median of 43.4 ms. Four cases have incomplete App rows. These decode times
exclude the cost of retaining a checkpoint and cannot predict the full turn.

Independent review of `c843167f793c` against main `13f8a1124a01` found no
actionable defect in this slice. A changed-claim race, ordinary Plan and
Play and exact candidate serving qualification remain outside these checks.
[Ordinary guarded and fallback controls](../../tests/test_native_direct_source_selection.py)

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

##### The cumulative recap cap held and Q09 lost evidence

Candidate `121923e069` enforced one per-recap allowance across automatic
source passages and Graph support. The derived evaluator had all 48 extent
markers and 56 smaller proofs alongside 408 previously published passages.
The run used the registered ordinary Build questions and stopped at local
writer transport. The read-only evaluator was unchanged during capture, and
both owned fixtures were removed. [Candidate and review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) · [Capture receipt](evidence/shared-recap-cap-121923e069.json)

| Writer-off measure | Q04 qualified baseline → candidate | Q09 qualified baseline → candidate |
| --- | ---: | ---: |
| Required items / exact citation reopens | 4/4 / 628 → 4/4 / 504 | 8/8 / 94 → 6/8 / 90 |
| Dispatch → first Jev transport entry | 327 → 342 ms | 237 → 234 ms |
| Dispatch → verified writer-ready | 13.446 → 16.747 s | 16.793 → 13.498 s |
| Dispatch → local writer transport | 14.115 → 17.035 s | 17.014 → 13.714 s |
| Jev calls / source groups | 5 / 4 → 6 / 6 | 10 / 9 → 7 / 8 |
| Retained App SELECT / commit tags before ready | 913 / 88 → 1,143 / 108 | ≥1,437 / ≥131 → 1,253 / 118 |
| Writer request bytes | 249,039 → 245,607 | 162,304 → 98,919 |

The candidate transferred 270 recap ranges and 191,049 bytes in Q04 and
81 ranges and 90,091 bytes in Q09. No recap exceeded the individual range,
substantive union, or physical transfer allowance. All 594 citations reopened
exactly. Both missing Q09 items had exact published proof coverage and were
already absent from the union of materialized ranges. Each recap received a
direct grant. Read-only nomination on the pinned serving Graph found all
three exact witness-bearing child proofs in the ordinary term results. The
captured direct winners scored higher than their corresponding children. This
establishes the ranking preference on that snapshot. The grant-time budget
and choice sequence on the candidate Graph remain unverified.

Adding the score-ordered matches that still fit after the captured reads
would add two proofs and 867 bytes. Even sending both to the writer would
recover only one missing item. An offline feasibility check held the rest of
the packet fixed and reached 8/8 with five exact ranges totaling 3,837 bytes
across the two recaps. It used evaluation labels locally after capture. The
cap and required evidence can coexist. Selection must preserve that evidence
within the allowance on the registered cases and on an unseen recap.

A tighter replay located the lexical loss. The 27 captured search passages
formed one exact contiguous block in the acquisition ledger, after 35 prior
range reads. The existing route shortlist nominated one missing passage,
which fit at search entry but lost space to earlier passages from its recap.
The other was a matching passage in the route's final session, below the
32-passage cutoff. More free slots after refusals recovered neither. Replacing
the single direct winner on each recap kept at most 6/8 with other reads fixed.

Use the existing route matcher to prioritize a unique campaign and session
window. Let origin and destination terms prioritize multiple exact endpoint
passages within that window. A single-character interior hit stays in ordinary
term order. On the same pinned term results and starting charges, this changes
the simulated search from 27 ranges and 33,611 bytes to 28 ranges and 30,410
bytes. Both missing items can reach the offer stage. This replay stops before
the controller selects passages and establishes no writer-ready speedup.

The same term check exposed a separate Core defect. Ordinary term nomination
scanned 10 of 11 and 9 of 10 proof pins. Partitioning the same inputs exposed
one oversized matching parent per source. Core charges nominal span widths
against a physical per-source limit when returning only terms. All three
required child proofs were already in the ordinary results. Both skipped
parents would fail Buddy's cap if opened. Preserve the physical limit for
prose transfer and handle the term-only defect at its Core owner separately.
[Core term and transfer owner](https://github.com/Drakosfire/DungeonMind/blob/88c56794a85ab4fc0efb6b9861d9e3234aa37eb0/src/dungeonmind/infrastructure/postgres/vnext_sources.py#L1620)

The runtime, geometry, and Jev decisions changed across
the comparison. The timings are observed differences, and the faster Q09 run
fails the release quality gate. Keep the serving reader unchanged until the
missing evidence is recovered within the cap.

##### Exact route-window candidate restores 12 of 12 required items

`1fbe0d4c7a6` ran the same two ordinary Build cases on the same derived
Graph revision and epoch as `121923e069`. It used fresh Jev responses. Both
writer requests stopped at local transport. All 636 offered citations reopened
exactly, and no measured recap exceeded either bound. Both labeled test
conversations were deleted through Buddy and verified absent before both
fixtures were removed. [Rebased draft and independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) · [Sanitized matched capture](evidence/shared-recap-route-window-1fbe0d4c7a.json)

| Dispatch-clock measure | Q04 first cap → route window | Q09 first cap → route window |
| --- | ---: | ---: |
| Required items / exact reopens | 4/4 / 504 → 4/4 / 505 | 6/8 / 90 → 8/8 / 131 |
| First Jev transport entry | 342 → 343 ms | 234 → 240 ms |
| Verified writer-ready | 16.747 → 16.216 s | 13.498 → 20.123 s |
| Local writer transport | 17.035 → 16.831 s | 13.714 → 20.364 s |
| Jev calls / source groups | 6 / 6 → 6 / 6 | 7 / 8 → 10 / 11 |
| Retained App SELECT / commit tags before ready | 1,143 / 108 → 1,107 / 105 | 1,253 / 118 → ≥1,362 / ≥126 |
| Recap ranges / transferred bytes | 270 / 191,049 → 271 / 192,512 | 81 / 90,091 → 103 / 108,052 |
| Writer request bytes | 245,607 → 242,231 | 98,919 → 114,411 |

Q09 spent 10.189 s in eight retrieval controller rounds and 7.173 s in
settled retrieval passes. These parent intervals are disjoint. The first
capped run spent 5.672 s and 5.311 s respectively. The other 0.246 s of the
6.625 s increase sits outside those two parent spans. Inside the acquisition
work, source materialization fell from 1.424 s to 1.407 s. The longer elapsed
time is concentrated in decisions and their settled follow-through. The
earlier full-quality Q09 completed in 16.793 s on different proof geometry
and with fresh Jev responses. Keep these timing differences observational.

All eight required items were already covered by the second settled pass,
which ended 7.443 s from dispatch. The remainder to verified writer-ready
was 12.680 s. Six controller rounds took 7.566 s, later settled passes took
4.068 s, and 1.046 s was outside those intervals. A later Graph grant
requested 53 assertions and returned 42. Those records contributed exact
intervals to the final packet and added no newly covered required item.
The first sufficient prefix is a local evaluation result. At runtime Jev
requested `review_after_reads`, and one selected direct read was unavailable.
The existing prospective closure requires Jev to choose finish on successful
reads and all of that batch's grants to settle successfully. Improve the
choice and completed batch offered to that existing owner. Do not install a
round limit or derive a runtime finish signal from the evaluation labels.

After lexical capture, 14 Q04 and eight Q09 direct observations used exact
proofs already in the earlier lexical catalogs. The matching intervals had
repeat physical transfers and account for 13,963 and 11,226 bytes respectively.
The aggregate acquisition log does not identify each individual invocation.

The first reuse candidate indexed the existing same-attempt capture by evidence
reference. It performs the fresh source check and ordinary exact nomination.
An unchanged authority, epoch and winning pin let the reader use the already
verified excerpt bytes. It preserves the same allowance charge and constructs
the observation from current metadata. A new epoch uses the ordinary open,
and withdrawal keeps the source unavailable.

Fixed-input replay removed all 14 and eight repeated opens at the stubbed
Core transfer boundary. The total omitted bytes matched the 13,963 and 11,226
recorded above. Both arms produced identical catalog and excerpt records and
the same subsequent allowance. The preserved event records still validate
against the retained writer requests of 242,231 and 114,411 bytes. A focused
ordinary Build check verified lexical search, direct grant, reuse, settlement,
and exact saved citation reopening. These checks establish parity and work
removed at this boundary. They do not measure an end-to-end saving.

##### Reused bytes must remain available when new transfer is exhausted

The exact `5709c372265` writer-off observation used the same prepared Graph
and fresh Jev responses. Q04 and Q09 kept 12/12 required items and all 536
citations reopened exactly. Thirteen Q04 and four Q09 direct results matched
the earlier same-attempt lexical proofs. Both labeled chats were deleted and
both fixtures removed. [Fresh capture](evidence/shared-recap-direct-reuse-5709c372265.json)

| Dispatch-clock measure | Q04 route window → reuse | Q09 route window → reuse |
| --- | ---: | ---: |
| Required items / exact reopens | 4/4 / 505 → 4/4 / 462 | 8/8 / 131 → 8/8 / 74 |
| First Jev transport entry | 343 → 346 ms | 240 → 258 ms |
| Verified writer-ready | 16.216 → 21.078 s | 20.123 → 7.713 s |
| Local writer transport | 16.831 → 21.700 s | 20.364 → 7.928 s |
| Jev calls / source groups | 6 / 6 → 8 / 7 | 10 / 11 → 4 / 4 |
| Retained App SELECT / commit tags before ready | 1,107 / 105 → ≥1,349 / ≥127 | ≥1,362 / ≥126 → 838 / 80 |
| Recap ranges / transferred bytes | 271 / 192,512 → 257 / 178,955 | 103 / 108,052 → 62 / 63,125 |
| Writer request bytes | 242,231 → 186,680 | 114,411 → 73,599 |

Q09's second batch used the existing prospective finish proof. It reached
writer-ready 0.436 s after that pass settled. This is observed controller
behavior, with no evidence that reuse caused the six-call difference. The
previous slow Q09 had 11 outside-window direct grants in passes 3 through 7.
Its committed lexical passages establish the same three-session window as the
term replay. Holding the other evidence fixed, deferring all 15 successful
outside-window direct reads after search still covers 8/8. This supports a
reversible source scope check using the existing expansion choice. It does
not establish ordinary throughput or readiness for a new heuristic.

Q04 also asked to finish after pass 2. It had one unavailable direct result
and continued another 10.296 s to writer-ready. The exact 1,833-byte passage
was already captured under the grant's authority. The source had transferred
4,408 of 4,585 bytes and covered only 2,576 unique bytes. Charging the captured
passage again would exceed the physical limit, even though its unique
coverage and stored bytes do not change. A later selected read in that same
pass reopened the exact passage from the capture. Substituting that excerpt
and catalog for the unavailable direct observation made the existing closure
proof accept the 36 settled observations under the recorded finish plan.
This is a fixed-grant closure check. Ordinary choices and timing still need
verification under the corrected accounting.

The corrected direct reader reuses an exact captured pin when it is already
within the shared coverage union. It charges physical bytes for actual
opens. Keep the existing fresh source, exact nomination, excerpt digest,
grant, and successful-batch closure checks. The signed-in, unseen-case and
broader serving gates remain open.

Exact candidate `9df62ec3bdf` retained all 12 required items and reopened
575 citations on the same pinned evaluator. Both cases used the existing
prospective finish after pass 2. Both labeled conversations were deleted
and both fixtures were removed. [Actual-byte qualification](evidence/shared-recap-physical-only-9df62ec3bdf.json)

| Dispatch-clock measure | Q04 conservative → actual bytes | Q09 conservative → actual bytes |
| --- | ---: | ---: |
| Required items / exact reopens | 4/4 / 462 → 4/4 / 499 | 8/8 / 74 → 8/8 / 76 |
| First Jev transport entry | 346 → 318 ms | 258 → 240 ms |
| Verified writer-ready | 21.078 → 11.572 s | 7.713 → 8.015 s |
| Local writer transport | 21.700 → 12.178 s | 7.928 → 8.231 s |
| Jev calls / source groups | 8 / 7 → 4 / 4 | 4 / 4 → 4 / 6 |
| App SELECT / commit tags before ready | ≥1,349 / ≥127 → 838 / 80 | 838 / 80 → 838 / 80 |
| Recap ranges / transferred bytes | 257 / 178,955 → 255 / 174,309 | 62 / 63,125 → 63 / 64,486 |
| Writer request bytes | 186,680 → 231,896 | 73,599 → 76,277 |

The held Q04 closure establishes the removed failure mechanism. The fresh
matched runs changed Jev selections, so the end-to-end deltas are observed
differences. Source-admission changes still require the registered cohort.

##### Registered Build run failed coverage and latency qualification

[#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) at
`24b2fa9136f` attempted ten of the 15 registered ordinary Build turns on one
frozen evaluator with live `jev-1.14.0` and a guarded local writer transport.
Nine turns reached verified writer-ready and covered **27 of their 41 required
items**. All **2,651** offered citation records reopened exactly. An independent
offline check reconciled their handles against all nine authenticated writer
frames and verified the local transport guard. No recap range exceeded the
shared allowance, and no automatic recap body was read whole. All ten labeled
test conversations were deleted and verified absent, and both fixtures were
removed. [Per-case receipt](evidence/shared-recap-registered-failure-24b2fa9136f.json)

Q10 reached two Jev calls before Buddy refused an unresolved source decision
with `build_discussion_source_uncertain`. It never began recap acquisition or
reached the writer. The retained first response chose `discuss` at 0.80. The
second selected `uncertain`, tied with `source_lookup` at 0.39 each, with
`anchored` at 0.22. The refusal recorded that tie before any source grant.
The harness raised on the missing transport and stopped
before Q12–Q16. This is a product refusal followed by a harness abort. A repeat
needs to record case failures and continue collecting independent cases.
[Decision validation](../../src/application_state/agent_conversation/build_intentional_response.py)

All nine ready cases exceeded 6.54 s. Their median was **11.585 s**, and Q08
was slowest at **26.098 s**. First Jev transport began within 337 ms in all nine.
On Q04, disjoint host time included 1.888 s from Jev wire dispatch to response
headers, 0.670 s from headers to recorded SDK result, 4.756 s in additional
App operation envelopes and 2.749 s in additional retrieval setup and settled
passes. Each bucket charges only time outside the preceding buckets. Q08
spent 4.193 s to headers and at least 9.408 s in additional App operations.
Its trace retained 96 of 120 App operations. The per-case receipt preserves
this and other truncation and records counts for SELECTs, mutations and
commits, including commits on read-only transactions.

Q03 reached writer-ready with 337 exact citation reopens and **0/5** required
items. Q09 fell from **8/8 at 8.015 s** in the earlier two-case run to **7/8
at 16.541 s**, with eight Jev calls instead of four. The exact reopened
citations establish integrity for the selected records. The coverage losses
occurred at two different boundaries.

- **Before acquisition.** In Q03, Q06, Q07 and Q08, the union of all
  recorded host search catalog sections failed to cover any of the 13
  missing witness intervals. The matching-section and selected-section unions
  failed the same check. Nine of those intervals had their exact source both
  present in the host catalog and directly granted. None of the 13 was fully
  covered by a successful source or Graph assertion observation. Original
  publication receipts matched their planned coordinates and digests on all
  48 pinned recaps. Their ranges could independently cover six of the 13
  intervals within an empty allowance. Four needed more bytes and three lacked
  coverage in those receipts. The original receipt lacked the coordinates of
  the 56 added passages. The replay below restores the exact final index and
  locates the separate losses at publication, cumulative allowance and
  shortlisting.
- **Before writer admission.** Q09 acquired both fragments of one required
  item. Build's final relevance vote marked one producing read `irrelevant`.
  Its excerpt was absent from the exact serialized writer request and the
  reopened citations. The vote's dispatch through SDK result took 674 ms.
  It ran after settlement because one acquired full-document read disqualified
  the existing all-passages forwarding rule. In a local projection from the
  same pre-vote state, the existing passage view and 90 unchanged, exactly
  reopened Graph assertions covered **8/8**. The compact evidence frame grew
  from **37,648 to 80,345 bytes**. This isolates the lost evidence and the
  packet-size tradeoff. A replacement still needs admission, exact passage
  reopening and end-to-end timing on the ordinary route.
  [Forwarding eligibility](../../src/application_state/agent_conversation/build_source_free.py) · [Read selection](../../src/application_state/agent_conversation/native_corpus.py)

Q10 failed before the cap could affect it. Keep the candidate out of the
serving baseline while these gaps are resolved.
[Per-case proof and timing boundaries](evidence/shared-recap-registered-failure-24b2fa9136f.json)

##### Exact lexical replay locates thirteen missing intervals

The probe restored the same Graph revision, authority epoch, publication plan
digests and 464 indexed passage pins. It read exact source presentation metadata
from the retained App template. For each case, it kept the captured question
and committed search grant, reconstructed the preceding transfers from the
ordered range receipt, and ran the existing lexical search owner. All four
replays opened the same ordered passage refs as the recorded searches. The
fixture was removed without creating conversations or calling a provider.
[Exact replay receipt](evidence/shared-recap-lexical-first-exclusion-f18fe1dc187.json)

| Case | Recap ranges transferred before search | Graph assertions granted before search | Missing published geometry | Excluded by earlier transfers | Missed the 32-passage shortlist |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q03 | 179 | 329 | 2 | 3 | 0 |
| Q06 | 184 | 482 | 1 | 1 | 2 |
| Q07 | 0 | 0 | 0 | 0 | 3 |
| Q08 | 203 | 578 | 0 | 1 | 0 |

The three publication gaps had the same cause. The existing publisher
generated an exact bounded interval for each, including with its passage-count
limit. Each interval already had a registered proof with the same revision,
coordinates and slice digest. The import skipped those intervals as already
registered, and the existing proofs lacked the `recap_passage` annotation.
The oversized-passage backfill considers only annotated proofs, so it left the
gaps in place. Fix this at the publisher and preserve the original proofs.
Core rejects a new registration at identical coordinates. A successor needs
to show exact bounded coverage and nomination for these intervals and keep
the existing proof and index limits.
[Publication owner](../../apps/live_control_server/integrations/dungeonmind/native_recap_source_admission.py) · [Backfill owner](../../scripts/prepare_recap_substantive_extents.py) · [Exact interval registration rule](https://github.com/Drakosfire/DungeonMind/blob/88c56794a85ab4fc0efb6b9861d9e3234aa37eb0/src/dungeonmind/application/vnext/native_source_extension.py#L251-L253)

All ten missing intervals with bounded published geometry were nominated by
Core. The existing index scanned 454 of 464 candidate proofs in each case.
Querying the omitted eligible pins individually added no witness coverage.
Removing the earlier transfers in the diagnostic reopened exactly the five
allowance exclusions. This is a held lexical comparison. It leaves later
Graph support, writer coverage and end-to-end latency open. None of the five
missing intervals or their complete candidate pins was already covered by the
earlier transfer union. Keeping that union and removing only repeat physical
charges could make one interval eligible. The other four still exceed the
unique coverage limit. For each shortlist loss, at least one eligible
containing passage fell beyond the 32-item cutoff.

The shared driver opens selected Graph objects and expands their support
before running selected corpus work from the same ballot. This gives the
first Graph grant access to the entire shared recap allowance even when the
ballot also chose lexical discovery. The model casts independent include
votes, and the decoder lists them in host offer order. Changing execution
order therefore changes host allocation. A separate review challenged whether
lexical-first would preserve Graph support. In the held reverse-order check,
seeding the allowance with the first lexical pass rejected 10 prior range
requests in Q03, 12 in Q06 and 11 in Q08. They were exact supports for 26, 30
and 18 previously returned assertions respectively. The check ends before
requalification, replacement, and writer admission. Keep the order unchanged
in production until a candidate qualifies both proof sets and the writer
packet under the same limit. Preserve grant-before-read and
unfinished-grant recovery at each owner, and leave request-owned Plan opening
discovery at its existing boundary. Address the shortlist exclusions and
geometry gaps at their owners. Keep the full cohort gate and use a case failure
to record a missing packet while continuing independent cases.
[Shared driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Graph object expansion](../../apps/live_control_server/services/native_object_navigation.py) · [Independent include votes](../../src/application_state/agent_conversation/jev_retrieval_contract.py)

##### Account for what the pre-search reads contribute

The ordered pre-search capture contains 566 distinct exact transfers across
Q03, Q06 and Q08. Eleven transfers totaling 8,397 bytes lack a matching
successful Graph or direct observation at that boundary. Dropping just those
11 from the held allowance recovers zero of the five blocked witnesses.
Almost all the exact ranges appear in the authenticated writer citation
readback. That establishes their presence, while the required evidence audit
tests what the reply needed. [Held prefix and writer readback](evidence/shared-recap-mixed-ballot-prefix-use-9df62ec3bdf.json)

| Case | Exact prefix transfers / exact matches in writer citation reopens | Writer assertion handles with displaced support | Required items in retained packet / held after displacement / held plus lexical ranges |
| --- | ---: | ---: | ---: |
| Q03 | 179 / 175 | 28 | 0 / 0 / 3 |
| Q06 | 184 / 181 | 30 | 4 / 4 / 5 |
| Q08 | 203 / 200 | 18 | 4 / 4 / 5 |

The projection holds authority, passage identity and the per-recap limits
fixed. It starts with the authenticated writer frame and removes a citation
handle when seeding the captured lexical ranges before the original prefix
displaces its exact support. It then measures the available evidence if the
controller carries the new ranges forward. The same first ballot selected
all three early read groups in each case. This qualifies a scoped ordering
candidate and identifies what evidence it can displace. A selected
Graph object can contain the only useful support for a different question.
Require actual Jev selection, exact writer citation reopening and held timing
on the changed ordinary route before treating this as a quality or speed gain.
Before verified writer-ready, the held Graph support-open intervals occupied
321, 384 and 611 ms by interval union on the three local host traces. The
source-materialization intervals occupied 1,184, 1,438 and 1,093 ms. These
measure the owning components. Measure the combined critical path separately.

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
All five Graph query digests matched. All four new replies reopened one
exact supporting citation with HTTP 200. The warmed Build writer request
was byte-identical to the predecessor at 20,932 bytes. The cold Build
sample took longer to build the catalog and reached writer-ready earlier.
Fresh provider and host timings account for additional variation. These
samples support the warm catalog improvement and leave a full-turn causal
estimate open. The same Play question yielded a 204,265-byte writer packet,
so compare its admitted inputs before attributing its wait to the catalog.
[Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47368102284) · [Exact query and live timings](evidence/live-graph-offer-reuse-ef810d2a73c.json)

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

The later ordinary Q04 cap candidate selected three Graph objects in one
Jev ballot. Buddy grouped their support into one grant for 609 assertion IDs
and recorded 462 successful assertion reads in one partial result. The
735.1 ms materialization included a 53.3 ms batched assertion lookup,
a 37.6 ms bounded source batch and 611.6 ms across 147 serial support-open
intervals. These three groups did not overlap. The last timer includes
per-ref fallback metadata and opens and does not count individual SQL calls.
Statement and assertion groups still settle in sequence when a ballot needs
both. Statement bundles and the remaining per-ref support path have separate
loops. The Q04 receipt isolates where time was spent within the selected
batch and gives no end-to-end estimate for batching the fallback.
[Shared selection owner](../../apps/live_control_server/services/native_object_navigation.py) · [Q04 timing receipt](evidence/ordinary-q04-graph-support-open-accounting.json)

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

#### Keep literal nominations available beside an inferred episode window

The retained Q06 prefix removed 25 eligible pins before selection. It reduced
the inferred chronology candidates from 26 to 18. The covering passage moved
from rank 40 with an empty prefix to rank 31 with the retained prefix. Replaying
the same nominations reproduced all 31 and 29 opened catalog rows in order.
The rare-name rule changed neither result. For Q08, both protected first Jev
requests were byte-identical at 55,367 bytes with the same 117 offers. The
covering Graph object appeared second in both and Jev selected it only in the
retained arm. The committed choice differs before acquisition starts. [Exact
follow-up](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7425803212)

For a truncated inferred episode window, mix the existing window and Core
literal rankings for membership in the same 32 slots. Deduplicate by exact
published reference. Then open the admitted ranges in their existing order.
Explicit routes retain chronology priority so a late destination or a split
landmark keeps its existing eligibility. Complete lists and the rare-name
fallback keep their established ordering.

This held correction reproduced all 29 retained Q06 opens in exact order. On
the empty prefix it kept 31 opens, replaced eight ranges and kept 17 of the
25 prior window opens. The missing covering passage reached the 32nd slot and
opened. One previously cited passage became unavailable from lexical search.
The conservative held writer check preserved all four previously covered
required items with the other exact proofs and made one more available.

#### Q06 carried the recovered passage into its writer packet

Ordinary Build on `7f674408654` covered **5/8** required items and retained
every item covered in either of the earlier Q06 runs. The covering source
returned to the first lexical catalog. Jev later selected a direct-source read
of that exact passage, and the verified writer packet included it. All **407**
offered citations reopened. The observed transfers spanned 47 recap revisions.
Across source and Graph reads, the largest union was 4,088 bytes and the
largest substantive share was 79.25%. The highest physical share including
repeated bytes was 97.56%. Every recap stayed within both limits.

| Q06 arm | Required coverage | Reopens | Jev calls / source groups | Writer packet bytes | Dispatch → first Jev | Dispatch → verified writer-ready | Dispatch → local writer transport |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Registered retained | 4/8 | 418 | 9 / 7 | 199,486 | 0.267 s | 23.499 s | 24.194 s |
| Earlier mixed order | 4/8 | 395 | 10 / 8 | 204,058 | 0.232 s | 24.905 s | 25.519 s |
| Inferred episode correction | 5/8 | 407 | 8 / 8 | 198,861 | 0.307 s | 19.870 s | 20.156 s |

All three arms used the same registered Build question, Graph revision, source
epoch, 464-passage publication and Jev model. The writer transport was
intercepted locally. The earlier mixed arm and this arm dispatched the same
protected bytes for the first acquisition ballot and authorized the same 482
Graph assertions. Jev selected a different grouping. One extra selected page
read preceded the search in the correction arm. The 31 published-recap
extents in the new catalog match the held shortlist correction in exact order.
The held reconstruction isolates shortlist admission under its modeled prefix.
The packet and timing comparison is observational.

The last source acquisition preceded two more Jev calls, one to close
retrieval and one to choose writer evidence. Their transport-through-SDK
intervals totaled **1.411 s**. The following gaps took **2.735 s** through
verified writer-ready. An earlier ballot requested review after its reads, so
successful acquisition supplies no permission to bypass those decisions.
Use the existing prospective-finish and writer selection rules to test which
later operations can be removed with equal coverage and recovery. The new Q06
packet still lacks three required items. Q08's changed first Graph choice,
Q10's source-scope refusal and the full serving gates remained open at this
revision. [Aggregate
receipt](evidence/shared-recap-episode-q06-7f674408654.json)

#### Q08 changed selection on the same first ballot

Both retained Q08 arms sent the same 55,367 bytes for the first acquisition
ballot. The SHA-256 hash was
`1108ce46ffc392361427535ca1e83232f26fd80cfb31b606068252202f9667df`.
Both authorization events match those retained bytes. The ballot offered
117 candidates from the same pinned Graph query. Jev selected four Graph
objects in the retained arm and two of those four in the mixed-order arm.

After rebasing the cap draft onto `eec747cd662`, projecting each committed
choice through both retained query catalogs reproduced the exact ordered
assertion ID lists. The four-object choice expands to 578 assertions in
either catalog. The two-object choice expands to 219 in either catalog.
All three assertions covering the lost required item were outside the
two-object choice. The first observed loss occurred before a Graph grant,
text transfer or shared-cap reservation. This projection establishes the
grant inputs. A full read with a fixed selection is still needed to measure
what the cap changes after the grant. [Ordinary replay
comparison](evidence/shared-recap-mixed-ordinary-da26949802e.json)

#### Q10 passed source routing on main

[#5953](https://github.com/Drakosfire/DungeonMindBuddy/pull/5953#issuecomment-7426910005)
removed `uncertain` from the fresh Build scope ballot. The ordinary writer-off
Q10 at that head chose `source_lookup` and reached verified writer-ready in
15.584 s. It covered 5/6 required items and reopened all five offered citations.
The prior refusal ended before acquisition and has no writer-ready timing.
The cap draft now includes that routing fix and the ordinary Plan ballot
fix from [#5958](https://github.com/Drakosfire/DungeonMindBuddy/pull/5958#issuecomment-7427534835)
through its main base. Q10 coverage on the combined cap runtime remains open.

#### The rebased cap passed Q08 and lost two Q10 items

The exact rebased runtime `e78963b09d` ran both registered Build requests
with the same 464 published passages and live Jev model as their controls.
Both verified writer packets reached the local transport sink with zero
external writer calls. All 503 offered citations reopened. The owned App
clone and Core fixture were removed.
[Aggregate receipt](evidence/shared-recap-cap-rebased-e78963b09d.json)

| Case | Required coverage | Reopens | Jev calls / source grant groups | Writer packet bytes | Dispatch → first Jev | Dispatch → verified writer-ready | Dispatch → local writer transport |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q08 registered → rebased cap | 4/5 → 5/5 | 539 → 499 | 9 / 8 → 8 / 5 | 257,978 → 202,037 | 0.245 → 0.312 s | 26.098 → 21.434 s | 26.808 → 21.737 s |
| Q10 binary-scope control → rebased cap | 5/6 → 3/6 | 5 → 4 | 9 / 7 → 5 / 4 | 30,692 → 29,473 | 0.311 → 0.238 s | 15.584 → 8.820 s | 15.783 → 9.041 s |

Q08 again sent the exact 117-offer acquisition ballot. Jev selected three
Graph objects that expanded to 571 assertions and the writer packet covered
every required item. Its 233 physical recap ranges transferred 164,493 bytes.
Q10 physically transferred 34 ranges and 40,889 bytes. In both turns every
range and per-revision union stayed within the substantive limits, and every
revision's physical transfer stayed below its body length. Q08's highest
physical share was 99.98%, including overlapping transfers. Its highest
substantive union covered 79.25% of the substantive recap text.

Q10's two losses share one previously cited 951-byte passage. Both turns
authorized the same lexical query. The prior search catalog offered four
ranges from this revision and the rebased catalog offered three. The same
three transfers occurred in both arms and used 3,568 of the 4,096 allowed
bytes. Adding the fourth in that order would use 4,519. An offline replay of
the current reservation owner accepted the observed prefix and refused the
fourth range. The same source's later direct grant reused an acquired
1,804-byte range. Neither turn issued a Graph assertion grant.

The existing cap can carry the five previously covered Q10 items. An
evaluation-only check kept the exact citations from other sources and used
just the 901-byte and 951-byte ranges from the affected revision. Their
combined 1,852 bytes cover the needed evidence from that revision. Use this
as a feasibility check for changing which ranges consume the budget. Keep
the cap and check whether term-ranked offers can defer some prose reads
until selection. Preserve useful preview evidence and include the existing
holdouts before changing the ordinary owner. The two live model sequences
differ, so their elapsed times cannot isolate the cap's latency effect.
[Lexical passage owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) ·
[Ordinary search owner](../../apps/live_control_server/services/corpus_source_navigation.py)

The ordinary Build interruption check exited the worker after both a lexical
observation and a Graph observation were committed. After claim expiry, the
same request returned 409 `turn_receipt_unverifiable`. The attempt and events
were retained, and the retry issued zero provider calls or passage batches.
This establishes refusal at the current route for that frozen attempt.
[Recovery check](../../tests/test_native_direct_source_selection.py)

#### Smaller contended ranges restored Q10 coverage

On `6181dd4453`, the lexical transfer order changes only within a recap
revision whose shortlist exceeds its remaining allowance. Chronology and
rare-name priority still outrank length. Review reproduced a counterexample
to the first draft in which a short ordinary hit could displace a longer
route endpoint. The corrected test retains the route endpoint. Across five
warm batches of 2,000 calls on a retained 32-pin shortlist, the local ordering
check took a median **0.012 ms**. It uses loaded extent metadata and performs
zero Core reads or reservations.
[Review and focused checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7428221834)

| Case | Earlier cap → revised coverage | Reopens | Jev calls / source grant groups | Writer packet bytes | First Jev | Verified writer-ready | Local writer transport |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q08 | 5/5 → 5/5 | 499 → 454 | 8 / 5 → 10 / 7 | 202,037 → 214,970 | 0.312 → 0.306 s | 21.434 → 23.724 s | 21.737 → 24.311 s |
| Q10 | 3/6 → 5/6 | 4 → 4 | 5 / 4 → 5 / 4 | 29,473 → 29,606 | 0.238 → 0.233 s | 8.820 → 8.884 s | 9.041 → 9.100 s |

Both fresh ordinary Build cases used the pinned 464-passage publication with
the writer off. All 458 offered citations reopened. All transferred recap
intervals and per-revision unions met the existing cap. Q10 returned the
exact 951-byte passage in the settled lexical search, included it in the
selected observation and bound it into the verified writer packet. Its
revision transferred **2,715 bytes**, down from **3,568**. Q10 kept every
item covered by the binary-scope control. The one remaining item was also
missing in that control. Its source had a search catalog and a direct grant,
and the search catalog lacked an enclosing passage.

Q08 retained complete required coverage and transferred 21 more recap
ranges in the observed turn. Its two extra Jev calls and two extra source
groups are recorded independently of the local ordering measurement. Both
first acquisition requests matched their prior exact wires, and later live
Jev responses and work counts differed. The timings establish observed
writer-ready durations. The fixed reservation replay isolates the affected
Q10 revision. Keep the draft held while the remaining evidence cases and
the serving cohort gate are open. The isolated App and Core fixtures were
removed.
[Aggregate receipts](evidence/shared-recap-cap-shortlist-6181dd4453.json)

#### Q10's last item fell outside the lexical shortlist

The exact frozen publication has two proofs containing the remaining
witness. The 4,110-byte proof exceeds the 4,096-byte substantive allowance.
The 635-byte proof fits and reaches the term index. The fixed replay verified
454 slice digests and reproduced the exact ordered nominations for four
control cases. On the Q10 question it reproduced all 31 published recap
transfers in their recorded order. The smaller proof matched one term and
ranked **188th of 215**, still 188th after the budget check. Buddy shortlists
32 before opening text. The covering proof would fit with the **2,715
substantive bytes** already acquired from that revision.

The later direct-source grant for that recap reused an exact 901-byte slice
from lexical capture and recorded zero later physical range transfers for
the revision. The reuse returned a different interval from the missing
witness. A source-only offline sort of the reconstructed rows puts the
covering proof second among three unopened, affordable matches. That rank
shows why a one-slot fallback for the same source has no demonstrated
coverage win. Keep the shared cap and exact reuse. Check how the ordinary
selection spends its existing slots on new evidence before adding a vote
or transfer. A larger global shortlist would admit many earlier candidates.
[Aggregate replay and controls](evidence/shared-recap-q10-nomination-6181dd4453.json)

#### The earlier Q10 result used one larger, exact section

The retained #5376 Build request has the same question and source pin. It
covered **6/6** with three Jev calls, reached verified writer-ready in
**6.444 s**, and reopened all 108 citations. Its selected section came
through the settled search catalog, committed section grant and writer
authorization. One exact 4,110-byte interval contained all six required
ranges. The old receipt establishes the citation path. It leaves the
physical discovery transfer open.

That parent section exceeds today's 4,096-byte limit by 14 bytes. Its five
published children match 3, 2, 1, 2 and 3 of the six terms the old section
matched. A complete-line prefix taken directly from the verified historical
bytes ends at **3,829 bytes**. It fits the cap and preserves all six term
matches and all six required ranges. With the existing Q10 literal rank,
its six matches would put it first among the 215 eligible nominations if
Core scanned and nominated it. Publication and ordinary selection remain
open. The held Core schedule reproduced all 454 metadata rows in order.
Inserting the wider proof succeeded in five of 12 same-source positions
and displaced four index rows in each successful placement. The term
reader uses planned range widths even though it returns no prose. Check
publication and Core nomination before paying for a turn. Then qualify
which proof opens under the shared transfer budget. The old and current
runtime paths and evidence packets differ, so the timestamps establish
observed durations for each path.

Q07 independently checks the same shape. Its historical 4/4 packet used
two exact sections of 4,110 and 5,163 bytes for its four required ranges.
Complete-line prefixes of 3,829 and 3,941 bytes, using each source's own
limit, retain all four ranges. Their term overlaps change from 4 to 4 and
5 to 4. Check both historical cases with deterministic publication, then
compare ordinary selection under the fixed corpus and cap.
[Verified old citation and local range check](evidence/shared-recap-q10-historical-geometry.json)

The old Q06 writer packet also has exact passage witnesses for each of the
three items missing from the current ordinary 5/8 packet. They came from
three distinct recaps. The 584- and 592-byte proofs fit their source caps.
The 5,163-byte proof retains its item in a 3,941-byte complete-line prefix.
This checks geometry under independent empty allowances.

#### Published prefixes expose a Core term-scheduling regression

One disposable evaluator recreated Graph `rev:9abf59fe7e13cf0db0425c93e02d778b`,
epoch 299, and all 464 exact pins. It reproduced the current Q07, Q08 and
Q10 ordered lexical opens. Q04, Q06 and Q09 serve as held controls with their
captured presearch transfers. The existing publisher added one complete-line
prefix for each of nine oversized proofs. All nine reopened exactly and
passed individual term nomination. The original 464 pins were preserved.
The replay used the real Core term and text readers and Buddy's lexical
owner. It made zero provider calls and removed the fixture.

| Held lexical coverage | Current publication | Add prefixes | Scan prefixes first | Also prefer broader matching overlaps |
| --- | ---: | ---: | ---: | ---: |
| Q04 | 0/4 | 0/4 | 0/4 | 0/4 |
| Q06 | 4/8 | 4/8 | 4/8 | 5/8 |
| Q07 | 3/4 | 3/4 | 4/4 | 4/4 |
| Q08 | 3/5 | 3/5 | 5/5 | 5/5 |
| Q09 | 6/8 | 4/8 | 4/8 | 4/8 |
| Q10 | 5/6 | 3/6 | 6/6 | 6/6 |
| **Recap bytes opened across cases** | **203,800** | **217,415** | **283,744** | **290,391** |

Q06 exchanged one retained item for a different item when prefixes scanned
first. The combined arm recovered the displaced item and retained the new
one. Q09's two losses persisted across all variants. Q10's two losses
from publication alone first occurred at Buddy's 32-slot shortlist.
These counts cover lexical availability. Writer-ready evidence and
end-to-end latency still require an ordinary run on an accepted candidate.

Q09's losing proof requests reached Core and disappeared before term rows
returned. Reconstructing all four exact scan orders showed that the
same-source cumulative range-width check displaced **16 original rows**
with publication alone and **38** with prefixes first. Core applies that
check before reading its stored term arrays. It transfers prose later under
separate limits. A held schedule that leaves the individual extent,
512-candidate and request wave limits in place while omitting the cumulative
same-source check would scan **473** rows and preserve every previously
scanned pin. This establishes the stage and the effect of that specific
bound. Measure metadata work and check the resulting shortlist before
changing Core or shipping a publication policy. Retain the existing
physical and substantive limits on materialization.
[Exact component and schedule receipt](evidence/shared-recap-published-prefix-probe-75b381ffd71.json) ·
[Core term reader](https://github.com/Drakosfire/DungeonMind/blob/88c56794a85ab4fc0efb6b9861d9e3234aa37eb0/src/dungeonmind/infrastructure/postgres/vnext_sources.py#L1620-L1719)

#### Reuse a slot the recap budget would refuse

The independent term-bound replay verified all 473 slice digests and
reproduced the recorded term order, nominations, shortlist, open order and
bytes across six cases and three observed arms. Letting all 473 rows compete
preserved Q09's held 6/8, and lost two Q07 items, three Q08 items and all
five previously available Q10 items. On Q10 the covering 3,829-byte prefix
still made the shortlist. The 1,804-byte range went first and left too
little allowance for the prefix. Substituting prefixes for their original
oversized parents under the current term schedule preserved Q09 and Q10
and lost a Q06 item. Removing the metadata bound on the original
publication alone also lost two Q07 items. These comparisons reject a
broad publication or metadata-scheduling change as the next cap fix.

Keep the existing term index and shortlist. Preview the exact attempt
allowance in the existing transfer order when the search still has other
eligible term matches. A slot expected to fail that budget can carry a
same-revision, non-overlapping match that touches an already covered or
planned range. Keep earlier recognized priority and prefer the shortest
candidate within that tier. Leave successful originals ordered and append
the replacements in the same Core read. The preview spends no allowance.
Core verifies and reserves each actual read. Replacing a slot keeps the
result partial and spends the new range's bytes against any later direct
or Graph read.

The edited Buddy owner reproduced all six before-change orders through a
held component. The other five cases kept every physically opened pin and
its byte count. Q10 kept its original 31 ranges and added the exact
635-byte adjacent range in the previously refused slot, establishing 6/6
lexical availability without adding a slot or a batch. Its transferred
bytes would rise **35,430 → 36,065**. The warm projection took **0.041 ms**
per held call.
[Held ranking and edited-owner replay](evidence/shared-recap-refused-slot-replay.json)

#### Ordinary Q10 reached all six required items after refill

The ordinary Build request on `c41386fc115` selected the exact 635-byte
section. Its read was authorized and verified, the producing writer
authorization included it, and its citation reopened exactly. The five
already covered items survived. The recap transferred the original **2,715
bytes** and added the adjacent range for **3,350 bytes** under the existing
cap. All actual transfers stayed within both limits across 24 recap
revisions. The writer was stopped locally, and both fixtures and the test
conversation were removed.

| Ordinary Q10 | Before refill | Refused-slot refill |
| --- | ---: | ---: |
| Required evidence and exact citation reopens | 5/6 and 4 | 6/6 and 7 |
| Jev calls and source grant groups | 5 / 4 | 5 / 4 |
| App SELECT, mutation and commit tags | 922 / 82 / 88 | 922 / 82 / 88 |
| Recap range transfers and bytes | 34 / 39,900 | 35 / 40,447 |
| Exact writer input bytes | 29,606 | 32,242 |
| Dispatch to first Jev | 0.233 s | 0.332 s |
| Dispatch to verified writer-ready | 8.884 s | 9.554 s |
| Dispatch to local writer transport | 9.100 s | 9.772 s |

The two turns share the frozen 464-passage publication, provider model and
exact first acquisition request. Later responses and selections differed.
The exclusive time from Jev headers to SDK result rose **353 → 900 ms**,
and App time outside those spans rose **3,333 → 3,820 ms**. Acquisition
outside those spans fell **1,789 → 1,400 ms**. These partitions count
overlap once and establish observed durations. The extra exact range and
complete Q10 packet qualify the coverage change. Q06, Q07, control surfaces
and full serving timing still need their own acceptance evidence.
[Ordinary Q10 receipts and host partition](evidence/shared-recap-ordinary-q10-refill-c41386fc11.json) ·
[Independent exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7429406420)

#### Unopened offers in the retained Build ballots carry no prose

The retained Q04, Q06, Q08, Q09 and Q10 files matched all 19 durable first
and later acquisition authorization digests. They contain 377 exact-section
offers and zero text in the optional preview field. On this ordinary Build
path, Core nominates a bounded passage by its matched terms. App opens the
prose to build the exact catalog and re-tokenizes it to score matches. The
Jev offer uses the source label and matched terms. Plan also displays a
line range. App's distinctiveness rank can affect legacy section membership
on a mixed opening ballot. The historical negative naming experiment
concerned the filter for already acquired evidence.
[Offer builder](../../apps/live_control_server/services/corpus_source_navigation.py) ·
[App scoring](../../src/application_state/agent_conversation/native_reads.py) ·
[Protected wire audit totals](evidence/shared-recap-cap-shortlist-6181dd4453.json)

The physical ledger and committed source observations show what became of
the ranges that opened during search. All seven retained Build captures had
23 other catalogs in the same search, alongside the published recap
passages. A source observation counts either an exact section read or a
direct read of the same pin. Writer authorization also named all 181 of the
successful observations below by at least one read ID for each pin.

| Retained case | Published recap ranges opened during search | Later successful source observations for those pins | Discovery bytes with no such observation |
| --- | ---: | ---: | ---: |
| Q03 | 32 | 31 | 421 |
| Q04 | 30 | 28 | 1,447 |
| Q06 | 31 | 31 | 0 |
| Q07 | 31 | 11 | 19,338 |
| Q08 | 31 | 29 | 5,248 |
| Q09 | 28 | 22 | 9,616 |
| Q10 | 31 | 29 | 4,814 |
| **Total** | **214** | **181** | **40,884** |

The 33 ranges had no exact source body grant or successful same-pin direct
observation. They accounted for 17.7% of the 230,640 published discovery
bytes in these captures. Four runtime revisions contributed to this
count. A fixed-choice comparison is still needed to measure transfers,
selection parity and end-to-end wait under metadata-first acquisition.
The other 181 ranges include exact bytes reused by direct reads. Keep that
reuse and require a pin-bound writer citation once a selected passage opens.
Evaluate any deferral with fixed choices, including mixed legacy sources,
Plan labels and failure recovery.

#### Moving the existing frequency score earlier did not recover Q10

In the held Q07 and Q10 comparison, the replay first reproduced the recorded
physical opens in order. Applying App's term-frequency score formula to the
same eligible published nominations before the cutoff put the remaining Q10
proof at rank **107**, still outside 32. Q07 recovered the same two witness
ranges as the already-landed rare-name rule. The projection uses the
published candidate population and nomination-order ties. It reads prose to
derive counts locally. Keep the existing rare-name rule and shortlist in
this cap slice. Verify any later slot-allocation candidate on unseen
requests and measure index work and writer-ready time.
[Exact-use counts and score projection](evidence/shared-recap-lexical-slot-use.json)

#### Ordinary Q07 retained the two additional ranges

The earlier held rare-name check exposed two additional required ranges.
The later ordinary Build request on the held cap confirmed that two
additional items reached a verified writer packet. The prior covered item
survived. All three were matched, selected and reopened through exact
lexical passages. The remaining interval has an individually affordable
published proof, and no committed search section contains it. Its current
exclusion before catalog materialization still needs an exact reason.
Both runs used the same registered question, frozen 464-passage publication
and Jev model with the writer off. Runtime revisions and live provider
choices differed.

| Ordinary Q07 | Earlier capped run | Current draft |
| --- | ---: | ---: |
| Required evidence | 1/4 | 3/4 |
| Exact citation reopens | 4 | 33 |
| Jev calls and source grant groups | 5 / 3 | 4 / 3 |
| Recap physical ranges and bytes | 31 / 35,109 | 32 / 35,812 |
| Exact writer input bytes | 48,981 | 89,240 |
| Dispatch to first Jev | 0.227 s | 0.312 s |
| Dispatch to verified writer-ready | 8.330 s | 7.731 s |
| Dispatch to local writer transport | 8.522 s | 7.908 s |

The current run kept both recap limits in all 20 transferred source
revisions and reopened all 33 offered citations. Its owned conversation was
deleted and both fixtures were removed. The comparison establishes the
observed evidence and elapsed time on each route. Qualify the final
required item and the rest of the serving cohort before releasing the cap.
[Ordinary Q07 receipt](evidence/shared-recap-ordinary-q07-dce1e07c33.json)

#### Reuse a direct slot when the cached section is already selected

The exact Q07 direct grant previously chose the captured 938-byte passage
with two matching terms. The 834-byte passage was cap-eligible and adjacent
to a captured span. Its one distinct matching term ranked lower. The same
Jev ballot had already selected the 938-byte section by exact handle. An
earlier diversity rule used terms from other captured offers as evidence
that the original winner was covered. Independent review rejected that rule
because Jev can leave a captured offer unselected. A held replay that traded
the original away unconditionally lost a required item on Q06.

The revised candidate assigns the adjacent passage to the direct grant
only when the same contiguous source batch includes the cached winner's
pending exact section. The ordinary Q07 run verified the 834-byte direct
read and the later 938-byte body observation from the same ballot. The
second observation reused bytes already transferred by lexical search.
Both exact extents reached the writer request and reopened. A held
projection preserved previous coverage on all six controls and added the
missing Q07 item with recorded choices held fixed. That projection assumes
the pending section settles successfully under current authority.
[Exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7429845915)

| Ordinary writer-off dispatch metric | Q06 earlier → candidate | Q07 earlier → candidate |
| --- | ---: | ---: |
| Required evidence / exact citation reopens | 5/8 / 407 → 5/8 / 409 | 3/4 / 33 → 4/4 / 30 |
| Jev calls / source grant groups | 8 / 8 → 9 / 8 | 4 / 3 → 4 / 3 |
| Writer packet bytes | 198,861 → 206,642 | 89,240 → 85,311 |
| Transferred recap ranges / bytes | 212 / 158,606 → 214 / 160,094 | 32 / 35,812 → 33 / 36,646 |
| First Jev dispatch | 307 → 349 ms | 312 → 267 ms |
| Verified writer-ready | 19.870 → 25.033 s | 7.731 → 6.717 s |
| Local writer transport | 20.156 → 25.371 s | 7.908 → 6.926 s |

Both arms used the same corpus, questions, and Jev model. They produced no
whole-recap transfers or duplicate exact range transfers. Q07 kept all 58
captured App rows and 75 commit tags. Q06 retained 96 of 106 earlier App
rows and 96 of 113 candidate rows. Commit tags include read-only commits.
Q06's slower turn includes another Jev decision and more App time. Q07's
faster turn includes less Jev transport and App time despite the extra
exact open. The comparisons establish coverage, work counts and observed
dispatch timing. Browser Send, causal latency savings and the full release
cohort remain unverified. Before release, verify that a section separated
by a selection boundary cannot authorize a direct slot change. Both test
conversations and both isolated fixtures were removed.
[Aggregate receipts and disjoint host accounting](evidence/shared-recap-pending-section-1169053dac.json)

#### Q06 qualification reused the catalogue before the production repair

The latest Q06 and Q07 fixture replayed the publisher at `9df62ec3bdf` and
indexed 464 passages. Production already had the #5939 repair with 498
indexed passages. The source bytes stayed the same. The two fixture turns
establish the cap behavior and exact writer proofs on that 464-pin basis.
They leave the current production catalogue unqualified.
[Production readback](https://github.com/Drakosfire/DungeonMindBuddy/pull/5939#issuecomment-7424171103)

The two Q06 arms had the same three missing items. One was present in a
registered 592-byte support proof. The old publisher skipped the interval
because those coordinates were occupied, and the term index had no covering
passage. The current publication planner produced a 591-byte exact range by
trimming the terminal line break. It covers the entire substantive witness
and matches two question terms. Production reopened all 34 replacement
ranges and their original proofs and verified singleton term nomination.
That readback leaves broad shortlist and ordinary writer admission open.

The other two misses had covering 703- and 584-byte pins already in the
index. Each matched one question term. Their selected direct passages
matched two. Neither covering pin added a literal term beyond its source's
lexical capture, and neither touched that captured interval. The Q07
adjacent-passage rule therefore leaves both direct choices as they were.
Current-catalogue qualification should establish their shortlist and cap
disposition before changing the ranking rule.

Both Q06 arms sent the same first acquisition ballot of 55,246 bytes and
selected the same ordered 482 Graph assertion IDs. By the end of the fourth
call, the receipts already held all five required items that ultimately
reached each writer request. The slower run's sixth call selected one body
and expanded the next ballot, adding two section offers. Reads after that
expansion contributed zero new required items to its verified packet. The
ninth call chose writer evidence. The extra acquisition decision occurred
earlier. This held-packet accounting leaves early termination unproven. The
controller requested review after its reads and the question had an
unresolved evidence gap.
[Exact retained nomination and request accounting](evidence/shared-recap-q06-stale-publication.json)

#### The repaired catalogue exposed a shortlist regression

One disposable Core clone applied the already-landed publisher to the
retained 464-passage Graph. The repaired clone reached 498 indexed pins.
All 464 original pins remained exact, source digests and substantive extents
matched, and the publisher again reported two unresolved collisions. The
isolated Graph and epoch identify this clone. The separate #5939 readback
identifies production. The fixed replay used the same questions, audience,
source presentation and presearch reservations with the same Buddy runtime.
It reproduced the earlier ordered Q06, Q07 and Q10 lexical opens.

| Required items covered by opened lexical bytes | 464 pins | 498 pins |
| --- | ---: | ---: |
| Q03 improved | 0/5 | 2/5 |
| Q06 regressed | 4/8 | 2/8 |
| Q07 held | 3/4 | 3/4 |
| Q10 regressed | 6/6 | 3/6 |

Q03 uses the same current runtime for both arms. Its 464-pin order differs
from the earlier ordinary Q03 capture. These counts establish source
availability through the lexical owner. They do not score the full writer
packet or attribute user-facing latency.

Every old literal match and its exact terms survived. All five lost Q06
and Q10 items still had covering nominations and fell out at the initial
shortlist. The transfer cap was downstream of those omissions. Q06's newly
searchable 591-byte proof ranked 26th by literal terms and fell outside the
inferred episode window that competes for the 32 slots. Holding old
relative order on equal term scores recovered Q06's two losses in the
local diagnostic and preserved Q03's gain. Q10 still lost three items.
Holding the old chronology and name priorities also left the Q10 loss.
The partial tie-order result does not qualify a replacement ranker.

This run stopped before App clone creation or provider dispatch and removed
its owned Core fixture. The correction below keeps the 498 exact pins.
[Exact current-catalogue replay and stage counters](evidence/shared-recap-498-publication-shortlist.json)

#### Shortlist source prevalence recovered the repaired-catalogue losses

The shared shortlist counts each matched term once per exact source revision.
In truncated general searches, less prevalent terms rank higher without giving
a recap extra weight for repeating a term across many passages. Exact named
match priority still applies. Inferred chronology breaks admission ties at
the same literal count. Explicit routes also keep transfer priority. The
independent review's example of two contended same-revision ranges now has
a budget test. Keeping the inferred preference through transfer changed no
open, evidence item or byte count on either held Q06 publication.
[Exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7430585764)

On the same 498-passage term results, the fixed shortlist recovered lexical
coverage from **24 to 33** items across ten cases. Q06 moved **2/8 → 5/8**,
Q08 **1/5 → 4/5**, and Q10 **3/6 → 6/6**. The candidate preserved every earlier
covered lexical item in both the 464- and 498-passage arms. Held range bytes
including identical presearch transfers fell **768,946 → 712,021**. The
earlier owner matched the ordinary recorded lexical order in eight cases.
Q04 and Q09 used reconstructed prior shortlists. Seven alternating CPU
pairs per case measured **0.65–1.58 ms** for candidate ranking and reservation
with Core lookup and transfer stubbed. This is a component check.

The exact reviewed runtime `79738a904ba` retained the restored 591-byte Q06
passage in the ordinary 498-passage lexical offer. Jev selected its source.
The direct grant at sequence 41 settled the exact passage at sequence 70.
The verified writer request included it and the citation reopened. Q06
preserved all five prior required items. Q10 preserved all six. Every
offered citation reopened in both new turns.

| Ordinary writer-off dispatch metric | Q06 earlier → candidate | Q10 earlier → candidate |
| --- | ---: | ---: |
| Required items / exact citation reopens | 5/8 / 409 → 6/8 / 411 | 6/6 / 7 → 6/6 / 8 |
| Jev calls / source grant groups | 9 / 8 → 7 / 5 | 5 / 4 → 5 / 4 |
| Metered Jev input / output tokens | 100,803 / 19,237 → 79,187 / 14,921 | 47,506 / 10,424 → 49,312 / 10,530 |
| Writer packet bytes | 206,642 → 208,545 | 32,242 → 34,261 |
| Recap ranges / transferred bytes | 214 / 160,094 → 218 / 161,337 | 35 / 40,447 → 39 / 38,408 |
| App SELECT / mutation / commit tags | 1,418 / 123 / 131 → 1,229 / 108 / 116 | 922 / 82 / 88 → 922 / 82 / 88 |
| Dispatch to first Jev | 0.349 → 0.350 s | 0.332 → 0.265 s |
| Dispatch to verified writer-ready | 25.033 → 19.052 s | 9.554 → 9.186 s |
| Dispatch to local writer transport | 25.371 → 19.712 s | 9.772 → 9.421 s |

These ordinary comparisons used the same questions, source bytes, Build
route and `jev-1.14.0`. Publication, shortlist code and Jev choices changed.
The disjoint Q06 accounting includes **5.819 → 4.199 s** in Jev transport
and SDK result, **8.516 → 7.650 s** in App time outside those spans, and
**5.068 → 4.009 s** in acquisition outside both. These are observed changes.
Q06's earlier capture retained 96 of 113 App rows and the candidate retained
all 89. The commit tags include read-only commits. Neither comparison
measured browser Send or called the writer. Both new cases had zero whole
recap transfers and zero duplicate exact range transfers.

The first attempt failed at the fixture publisher's final extent comparison
because the cached JSON plan used lists where it expected tuples. The failed
fixture was removed before App clone creation or any model call. The retry
restored the tuple shape under the exact plan digest. It deleted both test
conversations and removed both disposable fixtures. The two remaining Q06
items still lack covering lexical offers in the ordinary trace. The full
cohort, cross-surface and deployment gates remain open.
[Fixed replay, ordinary packets and cleanup receipts](evidence/shared-recap-source-prevalence-79738a904ba.json)

The two still-missing Q06 items each came from a recap Jev selected. Their
direct reads reused 834- and 360-byte passages also selected by exact handle
in the same ballot. The first missing item's 703-byte covering proof would
have fit after all ten prior transfers. It adds 360 unique bytes and overlaps
four verified Graph support ranges. The other item's 584-byte proof requires
584 new bytes. The earlier lexical and Graph reads already covered 3,583
bytes of that source, leaving 513 under the 4,096-byte union allowance. The
join binds prior Graph observations to exact ledger ranges before the direct
grant. Removing repeated physical transfers would preserve that union and
would still leave the covering proof 71 bytes over the limit. All 12 of its
earlier Graph support ranges appeared in the verified writer citations, so
dropping only unused supports would leave the same allowance. The shortest
complete-line extent covering the missing item is 583 bytes. The recorded
513-byte remainder rules out the existing complete-line trimming approach
for that item.

The ordinary Graph offer promises complete admitted object support. On
Q06's first selection Jev chose six objects, and the shared owner expanded
them into one grant for 482 assertion IDs. The read returned 402 assertions
and marked 80 unavailable before the later ballot selected either direct
recap. In a fixed projection of the exact prior reads and final citations,
withholding either of two complete assertions independently freed enough
unique bytes for the 584-byte passage. Each projection kept all six already
covered items and raised coverage to seven of eight at the existing limit.
One rejected trade at the level of a single support span would have lost a
previously covered item. A runtime decision has to preserve complete
assertion proofs and use evidence available before the read. The fixed
projection establishes that such a trade exists for this packet, but it
does not qualify a selection rule or show how later Jev decisions would
change. [Object expansion and grant](../../apps/live_control_server/services/native_object_navigation.py#L44)
· [Complete support requirement](../../apps/live_control_server/services/native_graph_reads.py#L910)

Graph materialization took 780.7 ms. Its assertion lookup, bounded source
batch, and 80 serial support-open intervals took 52.2, 45.5, and 654.1 ms
respectively. The three child groups did not overlap. The support-open
timer includes per-reference fallback metadata and text opens. It does not
count SQL calls or include the App grant and observation transactions.
This repeats the dominant cost in the earlier Q04 capture. [Q04 timing
receipt](evidence/ordinary-q04-graph-support-open-accounting.json)

The ordinary bounded reader now reuses Core's verified recap classification
when the shared budget refuses a proof. The fixed Q06 grant replay preserved
all 402 ordered assertion packets and the same 80 ordered unavailable
assertions. It replaced 80 fallback catalog calls with zero and reduced
PostgreSQL connection execute calls from 489 to 169. Across two reads per
arm, median component time fell from 587.2 to 112.8 ms. Core used the older
read-only evaluator epoch with the same 482 selected assertion IDs and 32
prior lexical transfer reservations. The replay verified every resulting
proof and byte against the original citation readback. It ran neither the
App grant or observation transaction nor a Jev or writer call. Unknown misses
keep their checks for whole non-recap supports. [Fixed grant replay and
boundary checks](evidence/shared-recap-source-prevalence-79738a904ba.json)

The 4 KiB cumulative ceiling is what excluded Q06's 584-byte passage.
Admitting it at that point would cover 4,167 of 5,929 substantive bytes
(70.3%), within the independent 80% ceiling. A fixed replay of the original
Q04 and Q09 ledgers removed the absolute cumulative ceiling and kept the
same individual-span and physical-transfer limits. The 80%
cumulative arm transferred 41,838 more bytes in Q04 and 36,213 more in Q09.
Each turn would admit 37 additional ranges and displace one under the
retained order. The highest per-recap coverage was 78.3% and 79.9%,
respectively. This bounds the cost in those two old captures. It gives no
latency or packet-coverage result for the changed allowance. The draft keeps
the current limits. [Fixed ordered ledger comparison](evidence/shared-recap-source-prevalence-79738a904ba.json)

For both recaps the selected body handle pointed to the exact direct
incumbent. Running the ordinary coverage predicate on the captured prefix
showed that the body handle was unresolved before the direct observation
and satisfied immediately after it. Neither incumbent received a separate
body grant. A distinct direct passage leaves the exact body handle
unfulfilled and requires it to settle on its existing grant and captured
proof path. A fixed check needs to demonstrate that settlement and the
writer reopening both choices. [Covered body selections](../../src/application_state/agent_conversation/native_corpus.py#L1110)

The frozen direct term scan reproduced the two actual incumbents. The
703-byte proof passed the per-source scan and ranked first among eligible
uncaptured passages. For the 584-byte proof, all three fitting alternatives
were already covered except for one byte each. Simply using the next fitting
passage would add negligible evidence. The retained exact source contains a
208-byte punctuation-bounded interval that covers the second item and fits
even after every recorded transfer. It matches one question term. That
interval establishes suitable geometry. Publication, exact reopening as its
own proof, and selection still need qualification.

The direct reader can now use an eligible published range whose first half
adds earlier context and whose tail overlaps the attempt's reserved coverage.
It does this only when the same ballot separately selected the exact cached
winner, after trying the existing adjacent passage with a new term. The
held replay reproduced all 20 Q06 and eight Q10 incumbent choices at both
transfer bounds. The earlier-context rule changed three Q06 choices and
added 2,581 bytes with a projected seven of eight. Choosing any new range
would add 12,600 bytes for the same projected coverage. Q10's eight choices
and all six items were preserved. The ordinary Build fixture settled the
original body handles without rereading them and reopened all three saved
citations, including the new direct passage. Live writer-ready coverage and
latency remain open. [Pending-body comparison](evidence/shared-recap-source-prevalence-79738a904ba.json)

Dropping the in-memory Build ballot after the direct observation first
returned HTTP 503. The rebuilt offer list hid a selected passage fully
contained by the new direct text. Grant settlement still required its exact
published byte and line coordinates. Resume now carries the acknowledged
published passage handles through offer filtering and grant preparation.
The same-claim fixture resumed with one direct grant, settled both pending
body passages without another transfer, and reopened all three saved
citations. Three adjacent retained Graph and search checks also passed.
After process loss and lease expiry, the existing App owner interrupts an
authorized Build execution. A user retry creates a fresh turn.
[Evidence](evidence/shared-recap-source-prevalence-79738a904ba.json)
· [Resume owner](../../apps/live_control_server/services/plan_jev_driver.py#L868)
· [Claim expiry](../../src/application_state/agent_conversation/service.py#L1745)

For the second missing item, a 538-byte punctuation-bounded range extends
the 208-byte interval through the next reserved support. It would add 487
unique bytes and stay within both limits even after all observed transfers.
It crosses two publisher sections with the same played or planned
classification. The publisher has no such exact span among the current
proofs. Adding this range alone to the frozen source leaves 5,942 candidate
bytes below the 6,172-byte per-source scan ceiling, so all twelve existing
pins and that pin would fit in isolation. Across the 48 frozen recaps, the
general publisher rule produced 160 shorter adjacent ranges. Scanning all
of them after the primary ranges admitted only eight and omitted the
538-byte proof. A broad alternate catalog would therefore add publication
work without recovering this item.

The producer keeps those shorter proofs separate from the ordinary lexical
and Event shortlist. The direct reader consults them only when its cached
incumbent has a separate selected body handle, the existing direct ranking
found no useful alternative, and a matching primary proof was refused by
the current byte allowance. It checks proposed geometry before the term
lookup, then opens the shortest exact matching proof. The held replay
needed one extra lookup of two candidates in Q06 and selected the 538-byte
range. There was no extra lookup across the eight comparable Q10 choices.
Together with the earlier direct correction, the held Q06 coverage is eight
of eight, assuming the original evidence remains in the packet. This adds
3,119 physical bytes in the projection. The ordinary Build fixture reopened
the two previously captured exact citations and the selected adjacent proof.
The frozen evaluation sources remained read-only. The actual publication,
index readback, writer-ready packet and live timing still require
qualification.

For a staged corpus, prepare and validate the digest-bound
`--adjacent-passages` plan through the existing extent publisher, then use
the existing exact term preparation command against the resulting Graph
basis. Report the primary and adjacent counts separately. Keep the original
lexical inventory and prior exact citation identities in the comparison.
[Publisher](../../scripts/prepare_recap_substantive_extents.py)
· [Term preparation](../../scripts/prepare_published_recap_terms.py)
· [Fixed scan and evidence accounting](evidence/shared-recap-source-prevalence-79738a904ba.json)

##### Ordinary Build recovered both missing Q06 passages

The disposable Core fixture published 160 adjacent proofs across 46 sources
and preserved all 498 primary pins with their exact identities. A repeat plan
found nothing to publish. Term preparation added all 160 adjacent rows at
Graph `rev:ab3993ec9269a1ef6333d45a191689c3`, epoch 379. The 538-byte
target matched a question term and reopened exactly before the ordinary
check. Publication and indexing ran offline.

The ordinary Build route at `dda298cb2486` captured two verified writer
packets with the writer provider disabled. Q06 kept all six previously
covered items and gained two from direct-source observations. One reopened
an existing 703-byte proof and the other reopened the new 538-byte proof.
Q10 retained all six items. The runtime reopened all 419 offered citations
exactly. Both turns had zero whole-recap transfers and zero repeated exact
recap ranges.

| Dispatch-origin measure or work count | Q06 before → candidate | Q10 before → candidate |
| --- | ---: | ---: |
| Required evidence | 6/8 → 8/8 | 6/6 → 6/6 |
| Exact citation reopens | 411 → 412 | 8 → 7 |
| First Jev dispatch | 0.350 → 0.347 s | 0.265 → 0.240 s |
| Jev calls | 7 → 7 | 5 → 5 |
| Source grant groups | 5 → 6 | 4 → 4 |
| Physical recap bytes | 161,337 → 165,275 | 38,408 → 39,636 |
| Writer packet bytes | 208,545 → 201,098 | 34,261 → 32,624 |
| App SELECT / mutation / commit tags | 1,229 / 108 / 116 → 1,241 / 110 / 117 | 922 / 82 / 88 → 922 / 82 / 88 |
| Verified writer-ready | 19.052 → 17.338 s | 9.186 → 8.564 s |
| Local writer transport | 19.712 → 17.627 s | 9.421 → 8.774 s |

The commit tags include read-only transactions. Candidate Q06 spent 6.683 s
in disjoint App storage time and 3.836 s in Jev transport and result handling.
Q10 spent 3.087 s and 2.751 s respectively. The runs held the questions,
source bytes, primary pins, surface and Jev model fixed. Fresh Jev choices
and the additive publication prevent a causal latency estimate. The two-case
median was 12.951 s. This pair left browser Send, the registered cohort, and
production Build, Plan, and Play to later verification. Both test conversations were deleted and
verified absent. Both owned fixtures were removed.
[Publication, ordinary packets and cleanup receipts](evidence/shared-recap-source-prevalence-79738a904ba.json)

Both items also had exact Graph evidence in earlier captures. All seven
historical assertion owners were discovered in the current query and
offered through the same object. The object was third in the catalog, its
label shared no literal question term, and the first ballot skipped it.
None of the seven owners reached a grant. On the retained evaluator, adding
the omitted object with the original grant produced eight of eight in a
held coverage projection while expanding the grant from 482 to 808
assertions. Selecting it alone retained seven of eight and displaced one
previously covered item. The smallest qualifying two-object combination in
the bounded replay still requested 680 assertions. This comparison used
evaluator knowledge to identify the object and held the nine later source
passages fixed. It does not qualify a new ranking rule, the later byte
ledger, or the ordinary packet. Prefer exact narrow passage recovery over
expanding complete object closure. Earlier per-assertion ballots also hit
the provider context limit. [Direct and Graph fixed checks](evidence/shared-recap-source-prevalence-79738a904ba.json)
· [Original object navigation decision](../Plans/HANDOFF-REFERENCE-native-object-retrieval.md)

Q06 transferred 42 ranges wholly contained in an earlier range of the same
source revision, totaling 19,574 bytes. There were no exact duplicate range
identities. Retained earlier bytes independently verified the slice digest
for 21 contained transfers totaling 15,733 bytes. Q10 had no contained
transfers. This bounds an opportunity to reuse verified Graph support bytes
while preserving exact proof identity. Runtime savings and lifetime checks
for any reuse change remain open. [Exact range and cap accounting](evidence/shared-recap-source-prevalence-79738a904ba.json)

The subsequent rebase carried main's #5972 contextual-search authorization.
The acquisition and ranking owner stayed byte-identical. Both retained
ordinary packets revalidated against their exact authorized writer requests
with the same unbound query digest and original cutoff. Thirty-seven
focused recap checks and 34 contextual and scope checks passed on the
rebased executable. Ordinary delivery on that executable remains a release
check. [Independent rebase review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924#issuecomment-7431095392)

##### The registered cap candidate missed coverage and latency

At reviewed executable `efe95ccf32de`, every registered ordinary Build turn
reached a verified writer packet and reopened its offered citations. The draft
failed acceptance with **61/72 required items** and a **9.355 s median** against
the **6.54 s** limit. The retained ordinary Build control reached 72/72 and
7.393 s. The runtime, Graph publication and live Jev decisions differ, so this
comparison establishes the observed gap and leaves its causal attribution open.

| Measure | Registered writer-off candidate |
| --- | ---: |
| Verified packets and exact reopens | 15/15 packets, 3,255 citations |
| Required evidence | 61/72, eight fully supported cases |
| Jev calls and tokens | 87 calls, 828,918 input and 185,977 output tokens |
| Median dispatch to first Jev | 0.239 s |
| Median dispatch to verified writer-ready | 9.355 s |
| Slowest verified writer-ready | Q08, 20.203 s |
| Automatic recap transfer | 2,017 ranges, 1,509,435 bytes |

The recap ledger found zero whole-body requests, zero individual or union
violations of the substantive limit, and zero sources whose physical
transfers reached the body size. It found 38 repeated exact ranges.
The local writer transport intercepted every request. This leaves browser
Send and delivery unmeasured. Both isolated fixtures were removed. The 15
test conversations were deleted and verified absent.

Matching the 11 missing items against exact source revision and digest located
two distinct boundaries. Nine could be covered by the verified primary
publication alongside the packet and already observed ranges. They lacked
enough coverage in the recorded catalog or any successful source or Graph
observation. The packet places that gap upstream of the writer. Scope, term
nomination, shortlist contention and transfer reservations still need to be
distinguished. Q03 accounts for three of those items and Q15 for two. Trace
those routes on the retained metadata before changing the publisher or cap.

The other two items had complete direct observations. The final relevance
ballot labeled the only covering direct units `irrelevant` and omitted them.
Q06 lost its 703-byte unit after acquiring it. The new 538-byte proof was
still offered and reopened. Q15 lost a 779-byte unit at the same selection
boundary. Reconstruct the ordinary final ballot and check the authenticated
packet against the recorded acquisitions before changing the relevance rule.
[Final Build selection owner](../../apps/live_control_server/services/build_jev_writer_selection.py)
· [Selection closure](../../src/application_state/agent_conversation/writer_evidence_selection.py)

In every case the retained, disjoint App storage bucket exceeded Jev
transport and result handling. Across cases the respective medians were
3.869 and 2.645 s. Acquisition outside both had a 2.139 s median. These
are separate distributions. For Q08, nine Jev calls and seven source grant
groups produced a 211,141-byte packet. Its 20.203 s writer-ready included
6.828 s of additional App time, 5.303 s of Jev transport and result handling,
and 2.847 s of acquisition outside both. The App trace retained 96 of 116
operation rows. Prioritize App work with fixed evidence and provider
responses, and keep the trace truncation visible in any savings claim.
Serving activation and ordinary signed-in verification remain open.
[Registered per-case receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Whole non-recap reads triggered the extra writer ballots

Eight cases dispatched a final Build relevance ballot. In each, the only
eligibility failure for the existing bounded passage handoff was an
ordinary direct read of a whole worldbuilding article. The eight runs read
114,860 bytes across 11 such observations. Jev discarded ten observations
totaling 92,588 bytes. Its Q16 ballot kept one 22,272-byte article as direct
support. The fixed Q16 packet would retain the same four required items
without that whole source. That check establishes its contribution to the
registered coverage, with useful context outside those items still possible.
[Passage handoff](../../src/application_state/agent_conversation/build_source_free.py#L719)
· [Ordinary Build caller](../../apps/live_control_server/services/build_jev_harness.py#L654)

Reconstructing the original semantic writer frames matched all eight
protected inputs and input estimates. A held alternative forwarded their
already observed proper body passages and preserved the original Graph
frame. The projection recovered both rejected items, retained all previously
covered items and fit the existing packet budget for all eight cases. For
Q06, forwarding every observation would have occupied 282,522 request bytes
and exceeded the input-plus-output budget. Forwarding only proper passages
projected 247,695 request bytes against the recorded 205,187. Q15 projected
192,668 against 185,516. The alternative uses retained observation
coordinates. It has no new authorization, exact readback, writer response
or live latency result.

The eight final calls had a 0.701 s median transport and result interval
and 1.090 s median of separate retained host work. The median union was
1.837 s. Subtracting those unions from their own turns in the registered
cohort would move the median from 9.355 to 9.256 s. Seven turns had no final
ballot, including Q04 at 9.256 s. Removing the ballot can preserve acquired
evidence and improve the affected turns. The cohort still needs a separate
reduction in the work that all turns pay.

Keep the packet size check, exact citeable authority and the existing work
boundary. Compare bounded source nomination at the shared owner before
changing writer policy. Automatic mixed discovery should be able to select
an exact section of an eligible article. Explicit full-source selections
still need their admitted source semantics. For the first fixed comparison,
use the eight recorded prefixes and preserve useful evidence and grants.
Check unchanged refusal for exhausted budget, incomplete reads and stale
authority. Use the anchored and ordinary cross-surface controls before
claiming a shared win.

Both upstream Q15 misses came from sources present in the real search
catalog. The missing intervals had zero overlap with its sections. One item
needed two intervals, one of which was read but omitted from the final packet.
The other interval still had no covering catalog section or observation.
Reuse the exact selected-search and Graph grants and obtain the corresponding
ordered Core term results, shortlist and reservation dispositions before
blaming a specific cap or raising it.
[Fixed projection and acquisition boundaries](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### A shorter leading range blocked all three Q03 items

The current owner reproduced all 30 registered Q03 catalog pins in exact
order with the same unbound request, the retained 498-pin Core term output
and an empty pre-search passage reservation. The older ordering reproduced
only 18. All three missing items had a covering range in the first term
position, in the 32-slot shortlist and in the final attempted slots. The
first open took a 40-byte leading passage and left 3,352 bytes against a
3,360-byte covering passage. It had three literal matches, all present in
the following passage, which had eight. The physical bytes still fit the
stored body. The substantive union was eight bytes over its limit.

Preferring term supersets in any contended sibling set recovered all three
Q03 items and lost three previously covered Q10 items. Keep the general
shorter-first order. Within a contended pair in the same exact revision and
priority tier, try the later range first when the disjoint leading range's
terms are a strict subset. The held current-owner replay changed Q03 lexical
coverage from 2/5 to 5/5. Its 30 opened ranges used 24,644 → 27,964 bytes.
The other nine controls in that replay kept their exact opened order and
coverage, including Q10 at 6/6.
[Exact order, refused bytes and control comparisons](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

Ordinary writer-off Build on reviewed `297fcc34106` returned **5/5**,
up from **2/5**, and reopened all **290** offered citations. The 30 catalog
pins matched the corrected fixed order exactly. The new 3,360-byte passage
reopened once. Removing just its proof from the new packet would remove all
three recovered items. The replay used the same Graph revision, epoch,
658 indexed proofs and Jev model. The isolated fixtures were removed, and
the dedicated test conversation was deleted and verified absent.

| Measure | Registered Q03 → corrected ordinary Q03 |
| --- | ---: |
| Dispatch to first Jev | 0.240 → 0.309 s |
| Jev calls / source grant groups | 4 / 4 → 4 / 4 |
| App SELECT / mutation / commit tags | 802 / 73 / 77 → 802 / 73 / 77 |
| Writer packet bytes | 134,904 → 135,150 |
| Physical recap bytes | 142,014 → 145,955 |
| Exact citation reopens | 296 → 290 |
| Verified writer-ready | 8.446 → 9.552 s |
| Local writer transport | 9.030 → 9.791 s |

Both runs had zero whole-recap requests and zero observed cap violations.
The commit tags include read-only transactions. The captured Jev choices
differ, so the elapsed change leaves the cost of the reservation ordering
itself unisolated. The corrected case still exceeds 6.54 s.
[Ordinary Q03 and exact passage receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Exact registered catalogs split the remaining upstream exclusions

Digest-checked retained source bytes reproduced all 498 indexed primary
slices and all 15 registered lexical catalogs in exact order. The corrected
owner changes the opens in Q03, Q12, and Q13 on that held input. The Q12
and Q13 changes leave every previously covered lexical item and every
required item in the old writer packet covered in the projection.

Five remaining upstream misses fall outside the 32-slot shortlist. Two
are in Q15, and Q12, Q13, and Q16 have one each. A single covering Q16
pin is rank 33 with four same-source pins already in the shortlist. Q12
and Q13 have covering pins at ranks 51 and 36. Q15 includes a rank-61
covering pin and an item whose unobserved part requires other matching pins
alongside the retained evidence. Removing the 16-term ceiling in a held
projection produced no new lexical coverage in Q12, Q13 or Q15.

Q14's historical 4,110-byte passage covers the missing item with four
literal matches. Its current admissible 863-byte child has zero matches.
The same complete-line 3,829-byte prefix previously identified for Q10
also covers Q14 and retains all four matches. The parent and that prefix
both would be refused in the observed metadata schedule. Core has already
charged 2,885 bytes to the 6,294-byte source. The largest complete-line
prefix that fits the schedule there is 3,247 bytes and leaves the Q14
item uncovered. The ordinary Q14 turn chose the source directly and read
a different 1,804-byte passage. Keep the metadata and text transfer
boundaries visible. A new bounded proof still needs to be nominated,
selected, and reopened through the ordinary route.
[Registered nomination, shortlist and reservation receipts](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Preserve literal order after an explicit session cutoff

With exact term results and source scopes held, the main lexical owner at
`982d6e524dd` opened evidence for 42 required items and moved
580,785 bytes. The substantive cap draft opened evidence for 58 and moved
472,587 bytes. Main's physical-only rule let 23 case/source pairs exceed
the draft's substantive ceiling. Removing just that ceiling while keeping
the draft ranking yielded 57 items, 514,396 bytes and 21 over-limit pairs.
These are ordered lexical transfer projections. They do not score the
eventual writer packet or establish a production latency difference.

Q15 was the only case where main's lexical opens covered an item absent
from the cap draft's opens. Its 616-byte passage ranked 27th on main,
then 53rd after the draft's source-prevalence rerank. It fit both limits
even alongside the other admitted ranges from that source. The physical-only
draft projection still misses the passage. Preserve existing Core literal
order when the caller already applies an explicit session cutoff. Keep
chronological priority, rare-name handling and all transfer checks.

The runtime replay retained the exact open order in the 12 unscoped cases.
The three scoped cases changed order. Q15 improved from six to seven
lexically covered items and transferred 2,707 fewer bytes. Q14 and Q16
held their required lexical coverage. They transferred 440 and 2,007
additional bytes respectively. [Matched order, transfer and coverage receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Ordinary Q15 recovered the passage and lost coverage at selection

Ordinary writer-off Build at `eedc2b0f643b` admitted the exact 616-byte pin
at position 26 among 30 published recap passages. Jev selected it and its
citation reopened in the writer packet. The registered run and this run
bound lexical search to the same original query. The published catalogs
shared 24 pins. Counts from the mixed source matches include nonrecap
sections and cannot establish a change in Core term candidates.

The exact packet join retained five of the prior six required items and
added none. A different catalogued 649-byte match could have supplied the
lost item. The shared offer projection replay dropped it at both
post-search ballot prefixes. The 15 acknowledged keywords bypassed the
session-window hint that would have kept the passage. The passage itself
matched the selected keywords. Clearing only the keyword override in the
projection restored that match and retained the recovered 616-byte pin.
This replay uses captured catalog hits, the retained source labels and
the existing scope owner. It establishes the filter's effect on the
passage. Provider selection and packet coverage under that changed offer
set remain unproven.

Of the three other missing items, two were individually coverable by
acquired units the final ballot marked irrelevant, and one was missing
upstream. The change qualified the specific passage recovery. Q15 still
missed its ordinary coverage gate.

| Writer-off ordinary Build Q15 | Registered | Cutoff order |
|---|---:|---:|
| Required evidence | 6/9 | 5/9 |
| Citations reopened exactly | 471 | 488 |
| Recap transfer bytes | 159,643 | 156,085 |
| Whole recap reads or substantive violations | 0 | 0 |
| Jev calls / source grant groups | 8 / 5 | 6 / 4 |
| App SELECT / mutation / commit tags before ready | 1,353 / 121 / 127 | 1,011 / 91 / 97 |
| Writer packet bytes | 185,516 | 191,989 |
| Dispatch to first Jev | 0.239 s | 0.340 s |
| Dispatch to verified writer-ready | 17.456 s | 13.253 s |
| Dispatch to local writer transport | 18.228 s | 13.533 s |

Both runs used the same frozen Core projection and returned Jev model.
Fresh decisions changed call and grant counts. The 4.203 s difference is
observational. Disjoint App storage accounted for 9.118 s and 6.878 s.
The local transport marker is downstream of writer-ready. Browser Send
and saved reply were outside this isolated check. No writer provider call
ran. The test conversation returned 404 after deletion, and both owned
fixtures were removed. [Ordinary Q15 receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Supplement the keyword view with the verified session window

Replacing the keyword view with the window dropped 27 of 35 projected
offers in held Q16. Four previously coverable evidence items disappeared,
including three coverable by sections the original ballot had selected.
Keep the current keyword-qualified offers and add the valid window's exact
matches at the shared source navigator. Both sets pass the original cutoff.

With the original captured authority, catalog and first post-search ballot
prefix held, 14 registered cases projected identical offer sets. Registered
Q15 gained seven offers and five coverable evidence items. The later Q15
capture also gained seven offers and five coverable items at that boundary,
including the 649-byte match. None of its existing offers was removed. The
counts measure scope before downstream candidate construction.

Ordinary Build at `e44167c2f675` kept all five items from `eedc2b0f643b` and
all six from the registered packet. It reached **8/9**. The exact 616-byte
passage reopened again. The exact 779-byte passage changed from irrelevant to
direct support at final selection, and its reopened range covered two of the
recovered items. The 649-byte catalogued match remained without an exact read.
Different evidence covered its item. One item still lacked sufficient upstream
evidence. All **484** offered citations reopened. No whole recap or cap
violation occurred. Jev calls and source grant groups stayed at six and four.
First Jev took 0.314 s. Writer-ready moved from 13.253 s to 13.465 s, and local
writer transport from 13.533 s to 13.745 s. The packet was 190,171 bytes. Fresh
decisions preserve the observed comparison and prevent attributing the change
in coverage or latency solely to offer scope. No writer provider call ran.
The test conversation returned 404 after deletion, and both fixtures were removed.

Independent review identified an explicit campaign counterexample. A keyword
ballot may add the window only when the request and contextual scope have no
separate source, campaign, or opening-sessions hint. A recap excluded by the hard cutoff or an
observed named bound cannot confirm continuity. The updated projection retains
the ordinary Q15 offer sets against their captured inputs. The ordinary run
above predates that guard. [Scope matrix and ordinary receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Refill a refused recap slot with a less-represented match

The last Q15 witness had a 760-byte proof at literal rank 57 of 63. The
held term and reservation replay reproduced all 30 ordinary catalog pins in
order. A larger span from that recap was refused. The refill then spent its
slot on a 635-byte neighbor, adding a term already represented in every
admitted span of the revision. After that refill the 760-byte proof also
exceeded the remaining substantive allowance. Increasing the shortlist
alone would leave that conflict.

At an explicit session cutoff, the existing refill can prefer an eligible
adjacent match whose query term appears less often in admitted spans from
the same revision. Keep the same slot, priority tier, and byte checks. The
matched replay admitted the exact 760-byte proof in place of the 635-byte
neighbor. The revision's selected bytes rose from 3,350 to 3,475 under a
4,096-byte ceiling. One more requirement became coverable. No measured
lexical coverage dropped, and the other 14 cases opened exactly the same
pins in the same order. This is a transfer projection. It demonstrates
availability before Jev selection. [Refill comparison](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

The ordinary writer-off run at `7683f7456f57` reproduced all 30 projected
catalogue pins in order, including the exact 760-byte transfer. Twenty-nine
pins were shared with the earlier ordinary case. The new range had no
selected read and did not reach the writer. The exact host passage projected
one unique section label at each of three retained ballot prefixes. That
label matched one entry in each authenticated provider request. The exact
handle is absent from the durable selections and from the retained sample
of exclusions. The label join establishes offer visibility without a direct
exclusion receipt. The packet retained six of the
previous eight items. The same acquired 779-byte passage that supported
two items before was marked irrelevant and omitted at final selection. The
same 10,987-byte nonrecap whole-document observation kept the bounded
forwarding path from applying in both runs. Holding back that observation
alone made the existing forwarding predicate accept each retained prefix.
The new packet covered **6/9**
with **504** exact citation reopens and zero substantive-cap violations or
whole recap reads. Seven Jev calls and four source grant groups took
15.565 s to verified writer-ready, compared with six calls, four groups and
13.465 s. App storage accounted for 7.601 s in the latest disjoint trace.
The refill explains the catalogue substitution. Fresh decisions changed
later inclusion and work. The 2.100 s timing difference and the packet
regression are observed outcomes. The held side isolates the refill change
at transfer only. The test conversation returned 404 and both disposable
fixtures were removed. An earlier attempt stopped at the clean-checkout
guard before a provider request. Its Core fixture was removed.
[Ordinary refill receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

The other shortlist misses need different treatment. Under retained inputs,
Q12's 834-byte covering span is fourth among affordable adjacent
alternatives and has three refused slots. Q13's 360-byte covering span fits
but has no adjacent admitted range. Q16's 863-byte covering span fits alone,
but there is no refused slot and the source has only 395 substantive bytes
left. A wider refill pool alone does not qualify any of these three cases.
[Held slot and byte checks](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Distinguish whole-article offer timing from writer selection

Five whole-article grants came from ballots that selected lexical search
at the same time. The search settled before the direct reads, so those
reads had an existing catalog by the time their grants ran. Jev made its
decision before seeing that catalog. None of the 11 selected full-source
labels was literally named in the user request, and every authenticated
ballot already contained guidance to prefer adequate smaller sections.
The other six decisions occurred after search. Five of those six had proper
sections from the same exact source revision on the authenticated ballot.
The join uses the whole-document candidate's displayed campaign suffix and
checks the exact section label and matched terms. The bare catalogue title
missed these matches. Four of the five whole reads were discarded as
irrelevant, after transferring 43,948 bytes. Jev kept the fifth, the
22,272-byte Q16 article, as direct support even though three sections were
offered. Removing that article in the held packet preserved measured Q16
coverage. Its usefulness beyond the measured items is unresolved.
Withhold only the four discarded reads in these prefixes and Q08 and Q15
are the only cases where that removes every whole-document blocker. Q06
also had a pre-search whole read. Q16 still had its direct-support article.

In each of the latest two Q15 runs, Jev chose the same 10,987-byte article
despite two proper sections already on its ballot from that revision. It
discarded the article in both final ballots. Together the two section
offers spanned 10,149 bytes. Their presence establishes an available
alternative. Reading both would still transfer most of the article.

| Latest ordinary Q15 prefix | Final Jev transport through SDK result | Final host work outside that interval | Recorded / held bounded writer bytes |
|---|---:|---:|---:|
| Additive session window | 0.658 s | 1.275 s | 190,171 / 198,708 |
| Scoped refill | 0.605 s | 1.021 s | 194,817 / 205,284 |

The exact protected writer frames and the original estimates reproduced in
both captures. Holding Graph and the rest of each request fixed, the
bounded evidence projection fit the existing input and output reserve.
In the scoped refill run it also retained the 779-byte passage that covered
two items lost in final selection. The bounded packets are larger because
they carry more acquired sections. The durations above measure the
existing final stage without overlap. A changed ordinary route must still
qualify packet authorization, reopen its citations and measure total wait.

The narrow candidate change belongs at shared new-ballot offer projection
after lexical settlement and existing scope filters. Defer an automatic
whole nonrecap offer when a proper same-revision section survives in that
ballot. Preserve named and user-adopted sources, the whole-source fallback
when no proper section is offered, and make the existing metadata expansion
reachable when the user's task needs broader context. Prove that its next
ballot restores the deferred whole action even when no other scope filter
would have emitted an expansion choice. A matching section can support one
part of an unnamed article synthesis while missing the rest of the article.

Build can settle lexical search before applying a whole-source choice from
the same acknowledged ballot. Recovery can reconstruct the outstanding
choices from current offers. Keep deferred display choices out of the
execution eligibility check. Revalidate an acknowledged full-source choice
against its exact source, grant and current authority. Withhold unrelated
handles. The five pre-search decisions need a separate comparison since
they had no lexical alternatives yet.

Use Q15 to test whether deferral eliminates the redundant full read and
final ballot. Use Q16 to check whether wider support stays reachable.
Verify the explicit whole-source and single-section controls, the Plan
passage vote after inspecting a document, exact citation reopening, and
grant recovery before changing the shared default. Full-source transfer,
scope, and authority still use their existing validation and read owner.
The candidate owner's held prefix projection defers five comparable
registered whole-source offers and both recent Q15 offers. Existing
expansion is available at each affected ballot. The Q14 whole-source
fallback stays available because no matching proper section survived to
its original wire ballot. Three directly bound pre-search full choices
remain available. Two earlier titles could not be bound uniquely and are
outside the held comparison. The held projection changes visibility.

At `11899be382d5`, two ordinary Build requests produced writer-ready
packets without a whole nonrecap read or a final Jev selection call.
All 571 offered citations reopened. Q15 kept all six prior items and
regained two. Q16 kept all four prior items. From the Q16 revision that
previously supplied a 22,272-byte whole citation, the new packet reopened
three proper passages of 703, 813 and 4,046 bytes.

| Writer-off ordinary Build | Required coverage | Jev calls / source grant groups | Dispatch to verified writer-ready | Writer packet bytes |
|---|---:|---:|---:|---:|
| Q15, scoped refill to deferral | 6/9 → 8/9 | 7 / 4 → 5 / 3 | 15.565 → 11.166 s | 194,817 → 192,571 |
| Q16, registered cohort to deferral | 4/5 → 4/5 | 7 / 5 → 6 / 4 | 12.165 → 10.821 s | 90,770 → 113,413 |

The Q15 baseline is `7683f7456f57`. Q16 uses the older registered
execution at `efe95ccf32de`, so its comparison also spans intervening
recap and scope changes. Both use fresh Jev choices. The table describes
observed changes in work and wait. The held projection isolates the offer
change. Q16 completed without using expansion in this run. The focused
expansion control verifies that the scope-bound choice restores the whole
offer. Both test conversations returned 404 after deletion, and the owned
App and Core fixtures were removed. The final receipt guard preserves the
same held offer outcomes. Full-cohort and signed-in gates remain open.

The remaining Q15 item is downstream of catalogue construction. Its
760-byte proof matched a unique section label in both retained provider
ballots after search. The exact handle has no selected read. The remaining
Q16 item is upstream of choice. An in-memory replay matched all 31
ordinary published catalogue pins in order and the exact transfer prefix.
Its 863-byte proof was held literal rank 49 and fell outside the shortlist.
It fits alone and would exceed the allowance after the four admitted
same-revision spans. The earlier rank 33 observation came from a different
recorded ordering. Neither current gap is another final-ballot omission.

###### Recover a distinct cutoff match within the existing recap budget

In Q16, two admitted passages from the affected revision had identical
matched term sets. Two later window candidates each added one different
term and fit when substituted for the later duplicate. Taking the first
in literal order swapped in 760 bytes and recovered no measured item.
Counting the newly represented term once per exact source revision ranked
the 863-byte alternative first. Its new term matched 14 revisions versus
16 for the other candidate. The actual owner replay replaced only the
901-byte duplicate, used 38 fewer bytes, and made the remaining Q16 item
coverable by the existing packet plus that span. The other 14 cases kept
their exact open order. Both the shortlist size and the source allowance
stayed fixed. A term signature is a ranking hint. Distinct passages can
share a signature, so the held coverage check and ordinary qualification
remain necessary.

Ordinary writer-off Build on `32c344be01c2` recovered **5/5 required items**
and all **77 offered citations** reopened exactly. The comparator used
`11899be382d5`, the same source, Graph, placement and dependency pins and
the same Jev 1.14.0 budget. Both runs used fresh provider decisions and
separately restored fixtures. The candidate removed 8,436 recap transfer
bytes and three duplicate exact-range transfers. The request still made
six Jev calls and added a selected source batch. It reached writer-ready
725 ms later in this pair.

| Q16 dispatch-clock measure | Previous → candidate |
| --- | ---: |
| Required items / exact citation reopens | 4/5 / 99 → 5/5 / 77 |
| First Jev transport entry | 242.82 → 309.97 ms |
| Verified writer-ready | 10.821 → 11.546 s |
| Local writer transport | 11.030 → 11.764 s |
| Jev calls / completed metered calls | 6 / 6 → 6 / 6 |
| Search / direct / selected grant groups | 1 / 2 / 1 → 1 / 2 / 2 |
| Retained App SELECT / mutation / commit tags before ready | 1,145 / 101 / 108 in both |
| Recap ranges / physical bytes | 61 / 60,092 → 51 / 51,656 |
| Largest recap coverage union | 3,701 → 3,663 bytes |
| Writer request bytes | 113,413 → 103,228 |
| App storage outside earlier counted spans | 4.697 → 5.529 s |
| Acquisition outside earlier counted spans | 1.623 → 1.319 s |

Both captures retained all 85 App operation rows. Their timing begins at
dispatch and stops at the local writer boundary. Neither capture made a
writer provider request. The isolated App and Core fixtures were removed,
and the candidate conversation returned 404 after deletion. The ordinary
catalogue matched all 31 predicted pins in order, and the incoming
863-byte pin reopened in the writer packet. Removing its containing
passage proof from the retained packet leaves the newly recovered item
uncovered. The held swap isolates the shortlist mechanism. The ordinary
timing and work deltas include changed Jev decisions and cannot isolate
that mechanism. The largest increase inside accounted App storage was
`settle_pending_build_source` at 349 → 1,087 ms, including its source
materialization callback at 240 → 979 ms. This callback ran outside the
App transaction and before the search grant, so the later swap could not
have caused that increase. Later selection and observation validations also
took more time. The trace leaves their cause open.

Independent review required the search owner to check the original user
request, contextual scope, lexical query and exact-revision presentation
before enabling the hint. Any extra source scope or independently settled
named recap bound vetoes the swap. The check uses the already-admitted
prefix and capture metadata, after current guest access is confirmed.
The revoked-access control verifies that a denied capture never loads
cold presentation. The check adds no source read or Turn validation.
The ordinary run preceded this boundary correction. Replaying the corrected
gate on the saved prefixes and retained presentation produced the same
31-pin Q16 order and preserved the other 14 orders. Independent review
approved executable `15b4eb4a2c4e` against `b670c9439e7a` after 16 focused
checks. The owner ran 54 focused checks. The 15-case coverage,
latency, and signed-in release gates remain open.
[Ordinary and held receipts](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

Q15 had already opened the exact 760-byte passage at catalogue position
30 of 30. Its unique label appeared at positions 60 of 75 and 48 of 62 on
the authenticated ballots. Thirteen other search matches shared its only
term, and five shared the exact term set. Neither selection records a
reason for skipping this row. Its catalogue acquisition already supplied
the bytes to the request-local capture. The existing preview wire can
show those bytes without another source read or authorizing writer use.
Its ordinary Plan control proved separate selection, authorization, and
citation reopening. Q15 still needs a way to choose a small useful set of
previews without using the evaluation answer. The existing read authority
check still owns admission when Jev selects a passage.
[Existing preview wire and boundary](../Plans/HANDOFF-RETRIEVAL-native-section-preview-wire.md)
[Whole-source ballot receipts](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### Bound the Q15 preview idea before adding prompt work

The first post-search Q15 ballot chose 12 exact sections, one Graph object,
and one saved page. All 12 chosen sections preceded the missing passage.
Three were from the same exact revision and two came from adjacent recaps
in the same campaign. Jev then chose no new candidate and finished. The
existing standalone cutoff window already includes the missing passage.
It contains ten captured ranges across three revisions, totaling 6,677
bytes. Taking whole previews in retained order under 1, 2 or 4 KiB never
reaches the missing passage. Its term set is unique within its revision
and shared across three revisions in the window.

An offline comparison verified the archived body and slice digests for
all ten ranges, with no database restore or provider call. Nine sections
survived the held first-ballot projection. Seven joined uniquely to the
authenticated wire. Two repeated labels could not be disambiguated from
the retained ordering, so the estimate covers only the seven joined rows.
The 38,608-byte request had no unopened previews. Divide each candidate
budget evenly over the nine projected sections and only attach verified
text to the seven joined rows.

| Offline shape | Preview text bytes | Added serialized bytes | Missing witness fully visible |
| --- | ---: | ---: | --- |
| Full text of seven existing spans | 4,046 | 4,407 | Yes |
| Historical two-window sentence extraction | 4,107 | 4,448 | Yes, with whitespace normalization |
| Equal prefix allowance, 1 KiB | 724 | 1,067 | No |
| Equal prefix allowance, 2 KiB | 1,408 | 1,753 | No |
| Equal prefix allowance, 4 KiB | 2,776 | 3,121 | Yes |
| Matched-term-centered allowance, 4 KiB | 2,727 | 3,078 | No |

Only local scoring used the witness. A literal-term-centered slice can
hide the material even with enough room for a prefix to expose it.

A single matched decision pair sent the authenticated original and the
4 KiB equal-prefix projection through the same Jev SDK, in that order.
Both used default context, requested and returned Jev 1.14.0, and received
HTTP 200 without retries. The trial changed only seven candidate previews
and the existing untrusted-text warning. All candidate choices stayed
available. Both responses skipped the target and asked to review after
selected reads. The preview response dropped two exact sections, added
two different sections and added four Graph objects. It kept the same
saved-page selection. Eleven selections stayed the same.

| One Jev boundary | Original → bounded preview |
| --- | ---: |
| Serialized bytes | 38,608 → 41,729 |
| Metered input / output tokens | 9,676 / 2,397 → 10,422 / 2,397 |
| Exact sections / Graph objects / saved pages selected | 11 / 1 / 1 → 11 / 5 / 1 |
| Transport entry → SDK result | 496.8 → 482.7 ms |

Neither response selected the missing proof. The result provides no basis
to add this preview to the ordinary wire. The two fresh responses can vary
even on identical input. This was a single transport-only pair, with no
App or Core work, source reads, writer packet, citation reopen, or
end-to-end latency result. Cached input and cost were unavailable. Gold
stayed local. [Matched decision receipt](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

The older comparative producer reached 3/3 on Q13 in 20.23 s with six
Jev calls, compared with 35.67 s and seven calls in the older ordinary
control. That comparison bundled a different selection menu and removal
of a writer ballot. The search record grew by 59,070 bytes, and exact-head
review found that the producer suppressed eligible mixed and expansion
choices. The PR was parked. The merged wire seam and the parked producer
provide different evidence. [Merged wire #5204](https://github.com/Drakosfire/DungeonMindBuddy/pull/5204)
[Parked comparative producer #5258](https://github.com/Drakosfire/DungeonMindBuddy/pull/5258)

###### Keep Q14 publication separate from term scheduling

The archived term index confirms that the existing adjacent publication
supplies no covering Q14 proof of the exact selected source. Its one
adjacent proof reopens and its term binding matches. This leaves the
1,341-byte, two-term complete-line candidate as verified geometry only.
Substituting the older 3,829-byte prefix in a held slot after Core term
scheduling made no difference because the parent never reached the term
result. Keep the proof shape and nomination as separate gates.

The missing evidence sits in an 863-byte primary passage with zero literal
matches. Its preceding 760-byte passage has two matches. Both are the final
groups of the same oversized played section. Joining those two contiguous
groups produces a 1,623-byte range with the two query matches and the
missing evidence. The existing adjacent rule only emits a span shorter than
the left primary passage. That rule cannot produce this range. The lexical
owner also enumerates `recap_passage` proofs. Existing adjacent proofs are
reserved for the direct-read fallback, so adding one there would leave
the ordinary term nomination unchanged.

Apply the geometry rule without the evaluation answer. For each oversized
authored section, combine its last two contiguous primary groups when
their exact union fits the existing single-span cap. This yielded nine
prospective proofs over 48 digest-verified recaps and 446 sections.
Widths were 1,161–1,736 bytes, with no heading, frontmatter or planning
crossings. Q14 was scored after generation.

The held Q14 term schedule reproduced 217 requested proofs, 215 scanned,
and every recorded match. Inserting the unsigned tail range at each of the
12 positions of its source found seven positions where the current App
owner would open it. Two fail Core's per-source scheduled-width bound and
three miss the 32-slot shortlist. The historical saved catalogue agrees
with its old replay receipt. The current replay changed that catalogue's
order and pins, so this comparison holds the term schedule and scope while
simulating current App policy.

Using the existing bounded publisher item and Core's deterministic ID
allocator puts the single tail proof in source position eight. Core admits
it in the held schedule, where it ranks **34** and the App shortlist still
leaves it unopened. The existing matching left passage ranks 36 in the
recorded term output and also never opens, so there is no already-used
slot for a simple replacement. This rules out that exact publication-only
proposal for the held Q14 case. No proof was published. A revised proposal must show
why the containing passage gets a slot without widening the shortlist or
dropping existing evidence, then verify ordinary selection and reopening.
[Schedule and identity receipts](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

Promoting every confirmed-window hit or breaking all literal-score ties at
the cutoff opened the tail in the held Q14 replay. Both variants also lost
three lexical witnesses. The old writer packet did not independently
cover them after removing the passage that the new order displaced. A
single tied-slot promotion preserved the witnesses and still missed the
tail. Retain the literal priority outside the existing verified
same-revision budget swap.

Publishing all nine tails as ordinary term candidates recovered the Q14
lexical witness, while losing two in Q07, one in Q10, two in Q12 and four
in Q16. It displaced the exact 863-byte Q16 proof from the held opens.
Publishing only the Q14 tail still lost one Q10 lexical witness. In that
variant, the wider tail contained the Q16 proof and opened, preserving
that range's bytes but changing its citation identity. Putting all new
proofs at the end preserved the previous Core scans and scheduled none
of the added proofs. These are held projections. The unchanged physical
caps and identical old packet unions cannot qualify the changed
acquisition paths.

Q14's actual direct grant reused the 1,804-byte passage from the lexical
capture. At least 2,800 bytes for that revision had already opened when
the direct path ran. The proposed 1,623-byte tail does not overlap those
ranges and cannot fit. Replacing the 951-byte range instead preserves its
two terms in a different selected passage of the same priority tier and
fits inside the current cap. The 951-byte range was absent from the
stored writer's reopened passage proofs. A held swap preserves 30 opens,
increases the projected transfer by 672 bytes, and gains the missing
lexical witness without losing the original three. Literal overlap is
still only a ranking signal. Keep the old packet and exact reopen checks.

Keep the nine section tails separate from primary term scheduling. Only
a standalone cutoff with a window confirmed by primary matches can check
one extra term wave, and an existing successful primary swap skips the
extra lookup. Candidate tail sources must already appear in the confirmed
window and have multiple shortlisted passages. The exact tail's terms
must match the continuity established by the primary scope. A replacement
must preserve the donor's terms elsewhere in the same priority tier and
pass the existing per-attempt reservation. Tail registration is additive.
Existing primary proofs, adjacent fallbacks, and user citation authority
stay intact.

In the held replay Q14 keeps 30 opens and gains one coverable item. Q15
keeps its opens despite the optional lookup. Q16 keeps its existing
31 opens and 863-byte swap with zero extra lookup. Other held cases have
no applicable window. The actual App search reproduced those results with
retained Core term results and mocked opens. The Q14 and Q15 secondary
lookups requested two term pins each. This isolates the ranking mechanism
and does not measure Core storage work.

Ordinary writer-off Build Q14 on `8156a83da068` covered **4/4 required
items** and reopened all **258 offered citations**. In the one owned Core
fixture the publisher retained 658 prior indexed proofs, added and
indexed nine tails, and produced an empty repeat plan. The archive's
recap body digests, entities, assertions and aliases were unchanged. The
derived Graph revision changed with the nine new proofs. Both runs used
Jev 1.14.0 and fresh provider decisions. The retained Q14 comparator at
`efe95ccf32de` predates other shortlist and whole-source changes as well.
The 1,623-byte tail was the only new proof among the 30 search passages.
It joined the committed search and a selected body-read grant, and its
exact citation reopened in the writer packet. Removing that proof from
the retained packet leaves the recovered item uncovered. The 951-byte
donor was absent. The real trace records the opened passages, while
the held replay establishes parity for the primary term request schedule.

| Q14 dispatch-clock measure | Retained → candidate |
| --- | ---: |
| Required items / exact citation reopens | 3/4 / 247 → 4/4 / 258 |
| Dispatch → first Jev transport entry | 227.9 → 313.6 ms |
| Dispatch → verified writer-ready | 15.339 → 9.475 s |
| Dispatch → local writer transport | 15.594 → 9.709 s |
| Jev calls / search, direct and selected source groups | 8 / 1,2,2 → 5 / 1,1,1 |
| App SELECT / mutation / commit tags retained before ready | ≥1,303 / ≥117 / ≥123 → 865 / 78 / 84 |
| Physical recap ranges / bytes | 133 / 104,476 → 128 / 102,917 |
| Writer request bytes | 110,949 → 119,911 |

The candidate captured all 66 App operation rows. The earlier run retained
96 of 97. Disjoint App storage fell from 5.473 to 4.164 s, and acquisition
outside earlier spans fell from 2.913 to 1.193 s. The capture does not
isolate the optional term lookup's latency. The writer was intercepted
at local transport in both arms. These are observed request totals, with
different Jev choices and earlier code in the comparator. They establish
the candidate's coverage and exact reopening, and leave the causal timing
effect and cohort performance open. The Q14 test conversation returned
404 after deletion, and both disposable fixtures were removed.

Review required the publisher to count all indexed primary, adjacent and
tail proofs before adding any repair. A prior already-bounded recap can
derive a tail when two registered child ranges support the exact union
and agree on planning. Publication tests cover capacity, child scope and
idempotence after the ordinary Q14 run. A full index also preserves
reporting of existing planning conflicts. The ordinary retrieval path is
unchanged by those publication fixes. Independent review approved
`a899d4e6d158` against main `949fb8a7eea9` after focused capacity,
conflict and idempotence checks. The owner ran 86 focused checks.
[Q14 publication, coverage and timing receipts](evidence/shared-recap-registered-qualification-efe95ccf32de.json)

###### The reviewed recap reader reached 69 of 72 evidence items

Draft [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) at
`fd92d0edae7c` delivered 15 verified writer-ready packets out of 15 and
reopened all 3,445 offered citations exactly. Required coverage rose from
61/72 to 69/72. Fully supported cases rose from eight to twelve. Q12, Q13
and Q15 each missed one item. The 8.903 s dispatch-to-writer-ready median
improved on the prior registered cohort's 9.355 s and exceeded the 6.54 s
gate by 2.363 s. The candidate passed the recap bounds on these turns.
Coverage, latency and production acceptance remain open.

Both runs used 15 fresh ordinary Build requests, the same registered
question and witness manifest, the same recap bytes, and the same Jev
model and budget. The earlier runtime was `efe95ccf32de`. The candidate
fixture kept the prior Graph assertions and all 658 indexed proof
identities, and published and indexed nine additional proofs. Its repeat
publication plan was empty. The writer provider was disabled and the
local writer transport was intercepted. Cases used fresh Jev decisions,
and both the reader and published proof inventory changed. The timings
and scores compare observed ordinary turns and do not isolate the effect
of a single change. The two runs each removed their isolated App and Core
fixtures and verified HTTP 404 for all 15 created conversations.

| Case | Evidence before → candidate | Ready before → candidate | Jev calls | Source grant groups | Graph source batches | Exact citation reopens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1 → 1/1 | 7.997 → 7.415 s | 4 | 3 | 1 | 29 |
| Q02 | 2 → 2/2 | 11.351 → 19.014 s | 8 | 7 | 2 | 316 |
| Q03 | 2 → 5/5 | 8.446 → 8.224 s | 4 | 4 | 1 | 289 |
| Q04 | 4 → 4/4 | 9.256 → 11.562 s | 4 | 4 | 1 | 478 |
| Q05 | 4 → 4/4 | 9.234 → 8.800 s | 4 | 3 | 1 | 435 |
| Q06 | 7 → 8/8 | 17.347 → 25.015 s | 10 | 8 | 2 | 419 |
| Q07 | 4 → 4/4 | 6.399 → 6.327 s | 4 | 3 | 0 | 25 |
| Q08 | 5 → 5/5 | 20.203 → 24.525 s | 10 | 9 | 1 | 469 |
| Q09 | 8 → 8/8 | 13.362 → 15.535 s | 8 | 8 | 2 | 114 |
| Q10 | 6 → 6/6 | 8.568 → 8.380 s | 5 | 4 | 0 | 8 |
| Q12 | 3 → 3/4 | 8.497 → 6.375 s | 4 | 3 | 0 | 9 |
| Q13 | 2 → 2/3 | 9.355 → 8.903 s | 5 | 4 | 1 | 20 |
| Q14 | 3 → 4/4 | 15.339 → 8.478 s | 5 | 3 | 1 | 257 |
| Q15 | 6 → 8/9 | 17.456 → 12.378 s | 6 | 3 | 2 | 514 |
| Q16 | 4 → 5/5 | 12.165 → 10.052 s | 6 | 5 | 1 | 63 |

The candidate made 87 Jev calls, the same total as the prior cohort. Median
first Jev transport entry was about 234 ms. The median case spent 2.625 s
in Jev transport through SDK result, 3.905 s in attributed App storage and
1.644 s in acquisition after subtracting earlier categories. These are
separate medians of disjoint per-case spans. The App recorder kept 1,112
of 1,188 rows. The packet size, physical recap transfers, storage counts
and local writer transport timestamps for both arms are in the
[aggregate receipt](evidence/shared-recap-reviewed-cohort-fd92d0ed.json).
Local transport follows writer-ready. This fixture does not measure
browser Send, live writer time or saved render.

The slowest case, Q06, reached the first Jev call in 234 ms and then made
ten calls, up from seven. Its measured spans include 6.338 s in Jev,
7.246 s in App and 5.495 s in acquisition. Q08 entered Jev in 234 ms,
made ten calls, and spent 6.009 s in Jev, 7.002 s in App and 5.395 s in
acquisition. Both traces kept 96 of 122 App rows. Q06 and Q08 respectively
recorded at least 1,399/1,401 SELECT tags and 129/129 commits. The Graph
source batch timers total about 46/40 ms. The larger intervals were
execution append and native source materialization, which overlap other
timers. Trace counts make fewer decision-driven acquisition and settlement
passes a candidate for a held replay. They do not establish that every
extra read was redundant or that faster Graph batches would recover the
observed tail.

The three gaps occur at different points.

- **Q12, search catalogue admission or earlier.** One item requires two
  intervals. The packet contains the first through a 703-byte proof. A
  published 834-byte primary proof covers the missing 271-byte interval.
  Neither of the two passages for that source in the actual search
  catalogue covers it. No later read or packet proof supplied it. A
  separate held replay ranked the proof 56th, beyond the 32-result
  shortlist. The ordinary turn did not retain its exact term ranking.
  [Shortlist admission](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py#L941)
- **Q13, before successful acquisition.** A published 360-byte primary
  proof covers the missing 81-byte interval. None of the ten same-source
  acquisition ranges or 28 final same-source proof occurrences cover it.
  The trace cannot identify the exact nomination or admission boundary.
  [Direct acquisition](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py#L1124)
- **Q15, ballot selection.** The actual lexical catalogue contained a
  760-byte proof that covers the missing 126-byte interval. The owning
  source offer appeared in three authenticated Jev requests. Each request
  matched its recorded authorization digest. Jev selected that offer in
  none of the three. No grant, observed read or final packet covered the
  interval. The capture gives no reason for the choice. This confirms
  that expanding publication alone cannot recover this gap.
  [Ballot construction](../../apps/live_control_server/services/corpus_source_navigation.py#L901)

**Keep the existing shortlist width.** With the frozen term results and
recorded transfer prefixes, the held owner reproduced all 15 ordered
lexical catalogs by exact source revision, byte range and slice digest.
Q12 opened 29 ranges and Q13 opened 31. Using only the remaining empty
slots and preserving every admitted range added 15 reads across the
cohort. Taking the next affordable match cost 9,940 extra bytes.
Prioritizing terms new to an already admitted source cost 11,169.
Neither recovered either missing item. Q12's three extra reads and
Q13's one show that capacity alone cannot recover the right proof.
The term results were retained from the prior frozen publication.
Exact output parity backs this comparison at the transfer boundary.
The ordinary turn's complete ordered term responses remain unavailable.

Both missing revisions already had an ordinary direct grant. The 834-byte
Q12 proof and the 360-byte Q13 proof fit the retained physical and
substantive budgets immediately before and after those reads. Reconstructing
the term matches from verified slices gives each candidate the same
literal-match count as its observed direct incumbent. A shortest-first
tie would give Q13 its 360-byte proof, but the incumbent's observation
never reached the writer. Q12 would choose a different 550-byte range.
Across 155 of 200 published direct outcomes whose incumbent could be
reproduced, the held tie change substituted 56 reads and projected 37,804
fewer physical bytes. With subsequent decisions held, it recovered
neither item and removed one required item each in Q08 and Q09. Keep
the current direct tie rule. This screening did not rerun the provider
or qualify a new ordinary finish.

**Q15 had a different failure.** At the first post-search ballot, Jev
selected the other three offers from the target's exact source revision.
The 760-byte proof appeared in two later ballots as the only remaining
offer from that source. Its authenticated candidate
contained a kind and label with zero preview bytes. The historical 9/9
packet covered the item through a 4,110-byte passage and assertion
supports. The existing preview comparison skipped the target in both
arms.

A local packet projection kept every existing citation and added the
last unselected matched passage from an exact revision only if every
other matched passage had reached the writer and the new passage adjoined
one of them. Q15 would reach 9/9 with 760 more source-text bytes,
using a slice already captured during discovery. Across the 15 packets
the rule would add 18 proofs and 17,934 source-text bytes in nine cases.
Requiring a new literal term on the exact revision still adds 16 proofs
and 16,672 bytes and misses Q15. This evidence gives no basis to forward
the broader set. Any narrower change still needs existing settlement
grants, packet accounting and exact reopening. The projection ran
neither the provider nor the ordinary writer.

In Q06 and Q08, none of the 49 and 43 successful direct and selected-body
observations respectively shared an exact range between the two lanes,
and neither case repeated an exact physical recap range. The second
retrieval ballot still authorized 27 direct and 19 selected-body reads
in Q06 and 16 and 16 in Q08. The current batch shares a Core connection and
reuses the source catalog within an authority epoch. The remaining work
is primarily distinct choices and per-source work. Exact duplicate reads
cannot explain the tail.
[Direct batch owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py#L1319)

In the four slow turns, the final-packet proof origins already cover every
required item by the second retrieval ballot. This preserves the
productive second ballot in three of the four cases. The later choices
supplied five packet-proof occurrences in Q06 and 64 in Q09, and supplied
none in Q02 or Q08. Every final proof occurrence joined to an acquisition
origin in these four captures. The span from the third retrieval ballot
dispatch to writer-ready was 9.072 s in Q02, 15.004 s in Q06, 15.098 s in
Q08 and 8.485 s in Q09. These spans include later selection, storage,
acquisition and writer preparation. They cannot be claimed as savings
from deleting any one step. In Q06, Q08 and Q09, ballot two asked to review
after reads. Q02 asked to finish if the selected batch succeeded and
still issued three more retrieval ballots. The same batch-settlement
proof refused Q02's partial Graph result with seven unavailable
assertions and Q06's two failed direct reads. It accepted 33 and 24
settled reads in Q08 and Q09 respectively when checked against their
recorded review choices. Those two had successfully settled reads
and continued because Jev had requested review. A focused finish-policy
comparison should hold the first two selections and their exact read
outcomes constant, keep the partial-batch behavior, and check coverage
and downstream writer evidence. A fixed two-ballot cutoff has no
qualification for unseen questions.

The authenticated third-and-later retrieval requests carried 148,323
wire bytes in Q02, 223,431 in Q06, 259,563 in Q08 and 235,954 in Q09.
They used 39,470, 59,023, 68,017 and 62,293 metered input tokens
respectively. Every current candidate and examined-subject row in
those requests carried only a kind and label. Some ballots supplied
selected keyword lists. None supplied the text of the settled passages
as selected evidence. The model could navigate more labels, but the
request did not support a content-level review of whether the latest
reads answered the question. Use the existing prospective finish and
exact batch-settlement proof when they apply. A subsequent review earns
its wait only when the request gives Jev enough new information to
decide what to acquire next.

Hold accepted coverage constant when measuring local work removal. The
ordinary live Build, Plan and Play checks, anchored skip, productive
second hop and recovery gates still apply.

###### The shorter matching direct passage recovered Q12

Ordinary writer-off Build at `9fa16557c64` kept the three previously
covered items and recovered the fourth. The selected direct read
substituted the published 834-byte passage for the 938-byte incumbent.
Both match the same literal term. The new passage adjoins an exact
captured section that the same ballot separately selected. Removing the
new proof from the candidate's final packet removes the recovered item.
The held comparison of 155 reproduced direct choices changed Q12 alone.
The remaining 45 outcomes were outside that exact held comparison.

Use the existing direct grant and one open in the successful path. An
equally matched alternative must be shorter and adjoin a current captured
section pending on that same ballot. It must add disjoint text and fit the
shared cap. Independent review identified a potential loss if that
alternative could no longer open. The corrected path tries the original
pin once in that case if it still fits. It keeps any charged bytes and
propagates integrity and authority errors. Focused checks cover a
successful fallback, an exhausted budget, a stale selected section,
different terms and overlapping ranges.

| Q12 dispatch measurement | Retained `fd92d0edae7c` | Integrated `9fa16557c64` |
| --- | ---: | ---: |
| Required evidence / exact citation reopens | 3/4 / 9 | 4/4 / 9 |
| First Jev transport entry | 0.229 s | 0.316 s |
| Jev calls / source grant groups | 4 / 3 | 4 / 3 |
| Physical recap ranges / bytes | 30 / 31,917 | 30 / 31,813 |
| Writer packet bytes | 40,198 | 40,081 |
| App SELECT / mutation / commit tags | 740 / 67 / 72 | 740 / 67 / 72 |
| Verified writer-ready | 6.375 s | 6.695 s |
| Local writer transport | 6.551 s | 6.863 s |

Both runs had zero whole-recap transfers and zero cap violations. They
used the same question, corpus digests, frozen Graph and Jev model with
the writer disabled. The candidate includes an updated main and fresh
Jev responses. The exact proof substitution accounts for 104 fewer
physical bytes and identifies the evidence that recovered the item. The
elapsed difference has several possible causes. The registered full
cohort latency and live gates remain open.

The first targeted preflight lacked the frozen publication receipt
required by the geometry verifier. It stopped before provider dispatch
and cleaned up Core. The corrected run verified the receipt digest,
removed both fixtures and confirmed HTTP 404 for its test conversation.
The integrated executable head was independently reviewed against main
`80e2ba18cff1` and passed 49 focused checks.
[Focused qualification and exact proof ablation](evidence/shared-recap-reviewed-cohort-fd92d0ed.json)

For Q15, the published 1,623-byte section tail covers the two adjacent
760-byte and 863-byte ranges exactly. The held secondary-term replay
already returns it. Its match terms are already represented, so the
current one-for-one substitution keeps both narrower proofs. Replacing
the pair with their existing tail in the held shortlist leaves 29
opens instead of 30, with the same byte charge. The other 14 ordered
shortlists stay the same. If the merged offer retains the selection
earned by the 863-byte passage, the projected packet covers 9/9. The
[ordinary check below](#one-published-proof-replaced-two-q15-ranges)
confirmed that selection.

Q13's last writer-selection call also had a concrete blocker. The first
ballot chose an 808-byte whole article alongside search. Search then
catalogued five proper sections from that revision before the direct
grant. The existing deferral rule could only consider offers on the
already accepted ballot, so the whole read stood. The article contributed
no final proof or required evidence. The whole read made the existing
passage-only forwarding path ineligible, and the final writer vote
omitted the direct recap passage. Across five cases that chose a whole
article alongside search, removing only the whole-article proofs from
the fixed final packets changed none of the registered witness counts.
One of those whole articles did contribute a citation. A future change
to early whole-source offers must qualify that path and preserve explicit
whole-source requests. Q13 still needs the missing 360-byte proof.

An archive-only check accounted for all 160 adjacent proofs. It verified
the five for Q13's exact source against their source bytes and term index.
None covers the missing interval. The already published 360-byte proof
still fits after the recorded reads. Prioritizing rare, unrepresented
term combinations for refused slots added a 1,735-byte proof in the
held Q13 shortlist and left coverage at 2/3. No other held case gained
coverage from that rule. Keep the ten observed range transfers and their
byte limits as the comparison basis for the next Q13 selection check.

###### One published proof replaced two Q15 ranges

Ordinary writer-off Build on `4812a21ed3fb` produced a 9/9 packet.
The lexical catalogue offered the exact 1,623-byte compound in place
of its 760- and 863-byte parts. Jev selected it, Buddy settled its exact
read grant, and its citation reopened in the final packet. Removing
that proof alone lost the recovered item. The original run offered
both parts and carried only the 863-byte proof into the packet.

The held replay of the executable change kept the same requested refs,
term inputs, waves and physical byte count. It removed one Q15 open
and preserved the ordered offers of the other 14 cases. Coalescing uses
the existing secondary match only after the earlier window balance
leaves the shortlist unchanged. The parts must touch on the same exact
source revision, cover the combined extent, share its priority tier
and retain their matched terms. The full source group must still fit
the shared cap. If the combined proof is unavailable, the existing
batch reader can retry its parts together in their original order.
Charge attempted bytes and propagate integrity and authority errors.

| Q15 dispatch measurement | Retained `fd92d0edae7c` | Integrated `4812a21ed3fb` |
| --- | ---: | ---: |
| Required evidence / exact citation reopens | 8/9 / 514 | 9/9 / 498 |
| First Jev transport entry | 0.237 s | 0.310 s |
| Jev calls / source grant groups | 6 / 3 | 6 / 4 |
| Physical recap ranges / bytes | 226 / 157,911 | 225 / 156,865 |
| Writer packet bytes | 208,213 | 204,062 |
| App SELECT / mutation / commit tags | 1,011 / 91 / 97 | 1,061 / 95 / 101 |
| Verified writer-ready | 12.378 s | 13.262 s |
| Local writer transport | 13.164 s | 13.854 s |

Both writer-off runs kept the same question, model, budget, exact source
digests, Graph revision and publication plan. Each run left its Core
snapshot unchanged. The publisher supplies fresh creation times.
Storage fingerprints differed for the nine extension envelopes and
their revision rows. The semantic and exact proof checks matched.
Both runs recorded zero whole-recap transfers and cap
violations. Fresh decisions changed the observed work and timings.
The one-open saving at unchanged bytes is established by the held
comparison. The ordinary run qualifies the selected evidence and
shows a longer observed wait.

Independent review approved the integrated executable head against main
`a3b788064ff` after the availability fallback. All 57 focused checks
passed. The disposable fixtures were removed and the test conversation
returned 404. The combined cohort and the live surface checks remain open.
[Focused Q15 qualification and proof ablation](evidence/shared-recap-reviewed-cohort-fd92d0ed.json)

###### Q13 recovered the historical proof and missed its early finish

Ordinary writer-off Build at `f46a01acf43a` reached **3/3** and reopened
all **44** offered citations. The direct reader opened the existing
360-byte proof in place of the old 649-byte match. The final evidence
vote selected the new read as direct support. The earlier vote had
omitted the 649-byte read. Removing the new proof from the candidate
packet removes the recovered item. The retained [#5376](https://github.com/Drakosfire/DungeonMindBuddy/pull/5376)
Q13 packet used the same 360-byte source range and slice digest to
qualify 3/3.

Prefer an eligible disjoint passage when the uncached incumbent
overlaps charged bytes and the alternative is no wider with the same
number of literal matches. The reader keeps the current grant, term
queries and shared cap. The existing Q12 companion and cached paths
keep their precedence. The original uncached choice remains the fallback
if an unavailable alternative leaves enough budget. The held check
reproduced 155 of 200 published direct outcomes. Four changed, with
1,912 fewer physical bytes across those choices and no witness loss
under fixed writer selection. Q13's writer inclusion required the
ordinary check. Equal match counts can involve different terms, so the
combined cohort still matters.

| Q13 dispatch measurement | Retained `fd92d0edae7c` | Integrated `f46a01acf43a` |
| --- | ---: | ---: |
| Required evidence / exact citation reopens | 2/3 / 20 | 3/3 / 44 |
| First Jev transport entry | 0.232 s | 0.312 s |
| Jev calls / source grant groups | 5 / 4 | 10 / 6 |
| Physical recap ranges / bytes | 52 / 47,713 | 63 / 56,198 |
| Writer packet bytes | 31,899 | 37,047 |
| App SELECT / mutation / commit tags | 936 / 84 / 89 | ≥1,385 / ≥123 / ≥127 |
| Verified writer-ready | 8.903 s | 18.175 s |
| Local writer transport | 9.136 s | 18.377 s |

The two initial retrieval requests were byte-identical between arms.
Both second ballots asked to finish if selected reads succeeded. The
candidate's second response chose a different exact source, and one
direct read returned `native_body_unavailable`. That source was
unselected in the retained arm and differs from the source of the
recovered proof. In a held reconstruction, none of its five published
proofs matched any of the 17 direct query terms. The ordinary trace
recorded zero byte transfers from it. The failed direct read prevented
the exact selected-batch closure, which the retained arm satisfied
with 41 observation proofs.

The candidate made five more retrieval ballots. They included two
partial Graph observations and a metadata expansion. Every final
packet proof had an attributable acquisition origin. The first two
ballots supplied all three required items. The later ballots added
38 exact proof occurrences and no additional required item in the
recorded packet. They may affect the answer outside the registered
witnesses. The writer provider was disabled.

Disjoint Jev transport time rose from 2.215 to 4.920 s, App storage from
3.482 to 6.352 s, acquisition from 2.046 to 2.751 s, and controller
preparation from 0.450 to 2.025 s. The candidate retained 96 of 117
App rows, so its operation counts are lower bounds. Fresh decisions
diverged on the identical requests, before the changed direct choice.
This run confirms the evidence recovery and a slower observed route.
It gives no basis to attribute the elapsed difference to the rank rule.

The historical #5376 Q13 run reached writer-ready in 6.186 s from the
same dispatch boundary. It discovered lexical matches before one
candidate ballot, authorized 80 selected section reads and made
three total Jev calls. It used no separate final evidence-selection
vote. Its 122,749-byte writer request, broader catalogue and reported
controller identifier differ from the current run. Inspect the
historical request-owned discovery and the current Build search ballot
before adding another ranking treatment. Current Plan already uses
`NativeBodyNavigation.discover_initial` after its scope is authorized.
Any comparable Build path needs the same scoped grant, anchored skip,
productive follow-up and recovery controls. A fully examined source
with no matching passage and a failed authorized read have different
consequences for finish. Qualify that distinction before letting it
close a batch.

The integrated head was independently reviewed against main
`eb29eeb26ab`. All 67 focused checks passed. Both disposable fixtures
were removed and the test conversation returned 404. This is a
single-case qualification. The combined cohort, latency gate and
signed-in Build, Plan and Play verification remain open.
[Q13 proof and timing receipts](evidence/shared-recap-reviewed-cohort-fd92d0ed.json)

###### Early Build discovery changes the first ballot

All 15 retained writer-off Build turns had an acknowledged `source_lookup`
before their first retrieval ballot. All 15 first ballots selected lexical
search and keyword hints. Twelve also selected Graph objects, 11 selected
direct sources and four selected pages. Moving search before the ballot can
give that same decision better offers. These choices give no basis to count
the whole ballot as removable.

The local candidate reuses the shared discovery grant and observation after
Build settles corpus authority. One published-recap Build discussion recorded
both before the first retrieval authorization. The ballot offered exact
sections and keyword hints, and the selected citations reopened. The anchored
Build control and existing Plan discovery check also passed. These were
three focused tests with fixture transports and one disposable App database.

The current Build scope does not distinguish broad corpus lookup from a
direct read or sufficient Graph support. The existing direct-only fixture
uses the same opening scope and question as broad retrieval and requires
zero corpus scans. Early discovery would add a scan there. The retained
15 cases establish frequency only within that cohort. Keep this candidate
out of the release baseline until direct and Graph controls and a matched
ordinary writer-off capture establish the work and evidence impact.

###### Separate complete recap searches from failed reads

The Q13 batch selected 46 handles and requested finish after successful
reads. The unsuccessful source had five published primary pins with zero
matches in the 17 direct query terms. The five ranges total 5,442 bytes
against the source's 5,670-byte scan bound. The held inventory fits both
Core term batches. The retained turn lacks a Core completion receipt.

The independent challenge found that the existing finish vote assumes a
successful read. The missing recap could carry a unique requested detail,
even when another selected read succeeds. The tested draft added a
separate prospective choice. When Jev explicitly accepts an empty literal
result from a selected recap, App can use that result for closure alongside
at least one successful selected evidence read. The empty outcome supplies
no writer excerpt or citation. The producer needs a complete primary
publication marker and a complete scan of every admitted primary pin for
each term batch at the exact granted revision and authority epoch. The
marker records generation of the bounded primary inventory. It carries
no commitment to every historical proof or any proof excluded by the
grant's audience. The option describes only the admitted scope. Budget
refusal, a short scan and unavailable or changed authority prevent closure.

The held Q13 prefix closes on 37 positive observation IDs only when the
test substitutes both that prospective choice and a source-bound empty
outcome for the one unavailable read. Each substitution alone leaves the
batch open. This proves the closure boundary on the recorded order. It
leaves Jev's choice and elapsed savings open.

At reviewed head `9f720095615`, the isolated restore reproduced Graph
`rev:5c052d7d5bd8e97bfa06fcf161278905` and source-authority epoch 388.
The actual direct Core producer returned 2/2 complete term batches,
five pins scanned per batch, zero matches and zero text opens. It found zero
publication completeness markers on the selected source and returned no
empty-search receipt. The Core fixture was removed. A synthetic ordinary
Build check had passed with a complete marker and reopened its positive
citation after one ballot. The frozen Q13 source cannot use that behavior.
The draft removed the new Jev choice and receipt before release qualification.
There were no paid calls or measured turn savings for this change.

###### The SDK boundary reloads the admitted Turn on both sides of Jev

The retained App rows include SDK entry and controller outcome settlement
in all 15 cases. The median case logged five calls to each owner. SDK entry
logged 108 SELECT tags and five full Turn decode and validation passes,
with 434 ms in its inclusive envelopes. Outcome settlement logged 103
SELECT tags and five full decode and validation passes, with 382 ms in its
inclusive envelopes. Treat these as separate distributions and check
overlap before using them in a foreground estimate.

Joining exact native-retrieval authorization attempts to SDK transport
intervals finds 48 corresponding entry operations and 48 full Turn decode
and validation passes. These exclude the opening and final relevance
authorizations. The median per-case entry envelopes total 405 ms, including
124 ms of nested Turn decoding and validation. A local decode improvement
alone leaves other App waits in the budget.

Both transactions call the same pending Turn loader. Earlier writer and
direct-source slices already pass an acknowledged in-memory prefix through
that loader under the current App pointer, locked root, append-only
checkpoint, leaf, claim and access checks. SDK entry has a separate one-shot
decision and validates the captured request. The outcome transaction checks
the actual result and publishes a checkpoint for the next consumer. Keep
both lifecycle records and the authorization checks.

An isolated prototype on `6cd444ad15f3` carried the acknowledged retrieval
authorization to SDK entry in the existing claim handoff. The closed App
access owner staged an owned copy with its acknowledged storage image and
published it after commit. The prompt capture wrote its separate trace row,
so it could leave the Turn checkpoint current. Entry consumed the handoff
once after matching the exact revision, attempt and last authorization event
type. A new draft event or lease revision required a durable load. The
same-revision guard and the fresh prompt, access and expiry checks remained.
The `sdk_entered` commit still protected against sending the same admitted
request twice after an uncertain acknowledgement.

One matched fixed-response ordinary Build pair each made two retrieval
authorizations and entered Jev twice for those authorizations. Turning reuse
on removed **two full Turn decodes** and reduced entry SELECT tags from
**42 to 38**. Authorization stayed at **40 SELECT tags**. Both arms kept all
four authorization and entry commits and reopened the fixture citations
exactly. Authorization plus entry scopes totaled **53.2 ms with the durable
load and 50.4 ms with reuse**, including the extra copy at authorization.
The timings are one local pair. Seven separate tests passed for exact entry
replay, missing or changed prompt capture, changed request bytes, lost access,
expiry and handoff invalidation. Those tests exercise the existing boundaries
without the guarded ordinary route. The disposable App clone was removed.
No provider time or integrated turn saving was measured.

Leave SDK entry unchanged in the recap cap candidate. Preserve this as a
separate handoff after qualifying the cap. Test same-revision checkpoint
corruption and loss of a retained handoff on the guarded route before any
production rollout. Include the grant copy and entry together when measuring
larger prefixes. The local pair does not establish a material contribution to
the cohort's 2.363 s median shortfall.
[SDK entry and outcome](../../src/application_state/agent_conversation/service.py#L4410)
· [Guarded loader](../../src/application_state/agent_conversation/service.py#L3583)
· [Existing checkpoint proof](../../src/application_state/agent_conversation/repository.py#L285)

###### The integrated recap candidate recovered all evidence and missed the speed gate

Draft [#5924](https://github.com/Drakosfire/DungeonMindBuddy/pull/5924) at
`70eefc4da326` produced **15/15 verified writer-ready packets, 72/72 evidence
items and 3,570 exact citation reopens**. Q12, Q13 and Q15 each recovered their
missing item in the same run. Every case was measured against the shared
automatic recap cap and passed. Median dispatch to verified writer-ready
was **9.795 s**, up from **8.903 s** at `fd92d0edae7c` and **3.255 s above**
the 6.54 s gate. Two of 15 cases met the time bound in each run. The draft
remains unmerged and signed-in acceptance remains open.

Both runs used the same 15 registered ordinary Build requests, exact recap
bytes, Graph `rev:5c052d7d5bd8e97bfa06fcf161278905`, source-authority epoch
388, Core revision and Jev configuration. They used fresh Jev responses and
intercepted local writer transport with the writer provider off. Publication
reproduced 658 prior indexed proof identities and nine indexed section tails.
The scoring pass used the retained extent manifest after verifying the same
qualified Graph and source digests. Both owned databases were removed and
all 15 synthetic conversations returned 404 after deletion. Gold and raw
captures stay local. The receipt reports server dispatch, first Jev,
writer-ready and local writer transport. Browser Send and saved render need
their own signed-in capture.

First Jev stayed near **235 ms**. The disjoint App storage median rose
from **3.905 to 4.439 s** and acquisition from **1.644 to 1.963 s**. Median
Jev transport through SDK result fell from **2.625 to 2.352 s**. Separate
per-case medians do not add to the median turn. The narrower provider-entry
prototype above was left out of this integrated run.

| Case | Evidence before → candidate | Writer-ready s | Jev calls | Source grant groups | Graph source batches | App commit tags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q04, candidate median | 4/4 → 4/4 | 11.562 → 9.795 | 4 → 4 | 4 → 4 | 1 → 1 | 80 → 83 |
| Q09, candidate slowest | 8/8 → 8/8 | 15.535 → 23.072 | 8 → 12 | 8 → 13 | 2 → 2 | ≥126 → ≥126 |
| Q12 | 3/4 → 4/4 | 6.375 → 5.448 | 4 → 4 | 3 → 3 | 0 → 0 | 72 → 72 |
| Q13 | 2/3 → 3/3 | 8.903 → 15.334 | 5 → 9 | 4 → 8 | 1 → 1 | 89 → ≥127 |
| Q15 | 8/9 → 9/9 | 12.378 → 12.113 | 6 → 6 | 3 → 4 | 2 → 2 | 97 → 98 |

Fresh choices changed the work. Q09's first retrieval envelope digest
matched, while the exact authorizations differed and Jev chose 23 handles
instead of 21. The four extra ballots included several single-read choices.
Acquisition outside App and Jev rose from **2.256 to 5.847 s**. The trace
establishes the selection divergence before the extra work. It cannot
attribute the slowdown to a particular code change.

Q13's first two retrieval envelope digests matched. Both second ballots
requested finish after successful reads. The candidate selected a different
source set and recorded one direct read as `native_body_unavailable`.
That outcome prevented the requested closure. Four more retrieval ballots
followed. The failed grant matched the exact source pin, authority, query,
17 normalized terms and session exclusion in the earlier held Core
diagnostic. Both term waves in that diagnostic found zero matches. Core
had no primary publication completeness marker and issued no empty receipt.
A typed empty observation requires that missing proof. Keep the current
failure semantics until the proof exists.

Target repeated decision and acquisition cycles while preserving the
productive second hop. The provider-entry prototype removed work, and a
separate final relevance vote ran in two of the six earlier cases just
above 6.54 s. Even removing those two vote intervals in their entirety
would only bring Q10 and Q13 to about 7.12 and 7.11 s on the earlier run.
Qualify any earlier passage nomination against anchored, direct-only and
Graph-only controls before changing when those routes search.
[All 15 case measurements, trace coverage and cleanup](evidence/shared-recap-integrated-cohort-70eefc4da32.json)

###### Earlier lexical discovery leaves most of the speed gap

The six closest turns above 6.54 s in the integrated run were Q01, Q03,
Q10, Q05, Q14 and Q04. The first retrieval ballot selected lexical search
in all six. Their second ballots authorized 15, 12, 21, 18, 5 and 18 body
reads from the new search catalog respectively. All of those observations
reached writer authorization. Moving search before the first ballot could
expose those handles sooner. It changes the decision input and preserves the
need to acquire selected evidence.

The second controller round, including Jev transport once, took **1.276,
1.192, 1.041, 1.499, 0.887 and 1.534 s** in that order. The gaps to the
gate were **0.946, 1.813, 1.828, 1.932, 2.176 and 3.255 s**. Even removing
each whole round would get only Q01 under the gate. The second-round bound
excludes any additional work caused by moving the search or by changes in
what Jev selects. Retain the Plan request-owned precedent and leave early
Build discovery out of this candidate. The ordinary Build scope can permit
Graph-only or direct-only evidence, and only a later selected search handle
currently authorizes lexical discovery. [Build scope owner](../../src/application_state/agent_conversation/build_intentional_response.py#L308) · [Plan request-owned search](../../apps/live_control_server/services/corpus_source_navigation.py#L620) · [App search grant](../../src/application_state/agent_conversation/native_reads.py#L274)

All six turns also issued a separate Build scope call before retrieval.
Its Jev transport took **248–285 ms** and its named App authorization
took **14–19 ms**. Generic prompt, entry and outcome timers could not be
joined reliably to those individual attempts. A combined intent and scope
ballot is a separate candidate for straightforward discussion. Any combined
proof must keep placement after admitted intent and preserve the distinct
contextual-query, attachment, image and authoring paths. Current pending
Build requires the intent-only request and distinct captured scope proof.
Reusing the older combined handler alone would fail those validators.
[Intent verifier](../../src/application_state/agent_conversation/build_intentional_response.py#L392) · [Retained resolution proof](../../src/application_state/agent_conversation/build_intentional_response.py#L1154)

###### Split measured Graph preparation out of App settlement

In the same six turns, the named `settle_pending_build_source` operation
took **338–1,096 ms**. Its nested materialization took **229–987 ms** and
ran with the App lock and transaction released. The owner spent **109–118
ms** outside that phase. That is a wall-time bound, including connections,
access checks, loads, validation, write and commits. Its nested storage
metrics cannot be added together to explain that bound.

Reclassifying only six named Graph preparation phase types inside the
settlement window across all 15 cases moves a median **142 ms** to measured
Graph preparation. App's median changes from **4.439 to 4.304 s**. This
preserves the Jev intervals and each exact ready clock. Four cases have
partial App retention. The remaining materialization is still carried in
the settlement envelope. In Q10, the union of named Graph intervals was
**539 ms** inside the **747 ms** owner. In Q01, the known Graph union was
**190 ms** inside the **1,096 ms** owner. The retained trace lacks a distinct
source preparation and identity split for Q01.

The scoped Core entity search took **347 ms** in Q03 and **455 ms** in Q10.
The initial Graph projection envelope in both was under **1 ms**. Keep
current access, exact authority and proof checks at the owning boundaries.
Investigate the overlap between Core search admission and the later complete
entity batch on the same `KnowledgeReadContext`. Search admits its term
witnesses and obtains a provenance snapshot. The complete entity batch
obtains a snapshot for its wider assertion set. Compare the exact overlap,
then qualify shared work against identical ordered offers, hops, gaps and
proofs before changing either read. The opt-in selective Plan reader covers
a different route and still needs same-query equivalence for these turns.
[Source settlement](../../src/application_state/agent_conversation/service.py#L3630) · [Shared Graph query](../../apps/live_control_server/services/native_graph_reads.py#L548)

###### Intent-first routing bypassed the proven selective preparation path

[#4362](https://github.com/Drakosfire/DungeonMindBuddy/pull/4362) merged
`b5863945a71d` after a fixed 31-pair comparison of Plan's pinned preparation.
Its selective scope moved p50 from **1.093 to 0.721 s**, with a **374 ms**
paired median saving and a **347–388 ms** paired 95% bootstrap interval.
Ordered query results and citation bytes matched. The isolated D02 HTTP
replay kept every controller request and the writer packet exact, and saw
no full revision parser event. The opt-in required an eligible Plan request,
`DMB_PLAN_SELECTIVE_QUERY=1` and an active proof at the exact revision.
An activation miss closed the selective scope before reopening the same
requested revision through the ordinary reader. The PR establishes bounded
fixed-input parity and preparation savings. Serving activation and an
ordinary Build or Play win remain separate claims.

[#4987](https://github.com/Drakosfire/DungeonMindBuddy/pull/4987) at
`9259f16a1ec8` moved Plan intent ahead of source preparation. It put
`not can_defer_plan` on the selective gate and gave ordinary deferred Plan
`prepare_source_and_graph(prepare(...))` after intent. Subsequent Build and
Play paths share that ordinary preparation owner. The selective helper is
still present, so the useful restoration is to compose its qualified scope
inside admitted fresh preparation. Keep intent-first timing, its exact
same-pin fallback, current authority, and the no-preparation exit. Leave
source-only and retained-authority recovery on their current paths until
they have matching proof. Qualify the publication at the serving Graph pin
and verify exact ordered offers, gaps, selected support, packet bytes,
citation reopens and anchored skips before changing the serving route.
[Selective helper](../../apps/live_control_server/services/plan_source_turn.py#L63) · [Deferred gate and preparation](../../apps/live_control_server/services/agent_turn_service.py#L8061)

The retained archive's only selective activation belonged to an older
Graph revision. The Core-only check republished the integrated head
`rev:5c052d7d5bd8e97bfa06fcf161278905` at epoch 388 in an owned fixture and
activated the existing selective reader for that exact pin. Both arms
reproduced the entire retained Build `NativeGraphQueryV4`, including
authority, ordered offers, status, gaps and hops. The source authorities
also matched across arms. The reader used a restricted Core login after
activation. No App database or provider was used, and the fixture was removed.

| Retained query | Exact assertion offers and hops | First ordinary → selective | Repeat ordinary → selective |
| --- | ---: | ---: | ---: |
| Q03 | 2,938 and 32 | 931.0 → 378.9 ms | 361.3 → 279.9 ms |
| Q10 | 2,870 and 32 | 478.4 → 290.9 ms | 361.6 → 281.9 ms |

Each question ran ordinary first and selective second. The ordinary arm
kept the existing parsed revision and assertion digest caches. Fixture
publication warmed database buffers before either arm. The repeat pairs
establish about **80 ms less elapsed preparation** on these two inputs.
First-invocation differences include cache fill and ordering effects. This
check stops at the verified query, before selected read, writer packet or
live routing. The next runtime slice should qualify the existing selective
reader behind admitted preparation, with an exact activation and matching
ordered support on the ordinary route. The integrated latency gate remains.
[Exact activation and query comparison](evidence/shared-selective-preparation-18557701453.json)

#### Reuse the scope already checked at ballot construction

Q06 also exposes a second full Turn reconstruction before dispatch. The
host derives scope at ballot construction, checks the current execution
against that prepared prefix, and then derives the same scope through the
Turn codec again. Five alternating CPU-only pairs per acquisition ballot
preserved all six scopes. The component medians summed to **277.111 ms**
with the second codec and **19.736 ms** with the checked reuse projection.
The retained prefixes ranged from 0.94 MB to 2.51 MB. These measurements
exclude App, SQL and provider time. No user-facing speed change was tested.

[#5210](https://github.com/Drakosfire/DungeonMindBuddy/pull/5210) reused the
validated owner and pins within locked proof verification. [#5277](https://github.com/Drakosfire/DungeonMindBuddy/pull/5277)
reused that work within ballot construction. The separate dispatch
`selected_scope(turn)` reconstruction was already present at #5277 and
survived those changes. This is a distinct remaining duplication.

Independent review found that equality of scope and execution alone is
weaker than the full codec's question and provenance checks. The revised
local projection checks both on the same snapshot, rejects changed inputs,
and preserves the scope after a lease-only change. Before implementing the
separate dispatch slice, verify that the locked App path refuses an expired
or stolen claim, revoked access and a changed or corrupted Turn before any
transport. Preserve the exact request, grant, response proof and recovery.
[Dispatch owner](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Locked authorization](../../src/application_state/agent_conversation/service.py) · [Held component measurements](evidence/shared-recap-q06-stale-publication.json)

The same component check on 52 retrieval prefixes from the reviewed
cohort matched every scope. Five alternating pairs per prefix compared
the existing second codec with a check of the already validated
execution, receipt, question, provenance and Turn identity. The median
paired CPU saving summed within a turn was **59 ms** across the cohort,
**373 ms** for Q06 and **378 ms** for Q08. Synthetic changes to the
execution, receipt, question, provenance and Turn identity refused.
A lease-only change preserved the scope. This makes the duplicate codec
a candidate for removal within the pending dispatch path. Its measured
size leaves most of the 2.363 s median gap open. The check used no App
transactions or provider calls and did not exercise the locked claim
or access boundary.
[Per-case held scope results](evidence/shared-recap-reviewed-cohort-fd92d0ed.json)

#### Count trace snapshots whose execution result has no consumer

The 15 retained Build traces from the reviewed cohort contain 139 context
snapshots with no historical source references. The Q13 companion trace
contains 17 more with no such references. These are observation counts.
They establish neither SQL call counts nor wall-clock savings.

[#5284](https://github.com/Drakosfire/DungeonMindBuddy/pull/5284) skipped
execution reconstruction for ordinary snapshots and kept it for prior
attempts of the same turn. The current generic trace append reconstructs
for every snapshot. Its historical-source check consumes current execution
only when it must resolve admission of an earlier attempt of this turn.
The reconstruction SQL also checks stored checkpoint and suffix integrity.
Before restoring the deletion, exercise that corruption boundary alongside
ordinary snapshots, historical citations, stale claims and same-turn retry.
Compare exact persisted observations, reconstruction counts and the paired
trace append span under the same authorized input.
[Append owner](../../src/application_state/agent_conversation/context_trace_store.py)

On `8568e6f0a8d`, seven alternating pairs used a synthetic running Plan
with a split execution checkpoint in one disposable App clone. The probe
substituted only #5284's execution-read predicate into the actual append
owner. Each arm began at the same trace revision and rolled back after
readback. The saved observation matched in all seven pairs. SQL statements
fell from five to four and reconstruction calls from one to zero. Median
append time was 1.061 ms before and 0.774 ms after, with a 0.281 ms median
paired saving. These are local component measurements on a synthetic
prefix. The retained production snapshot count does not establish the
latency savings for larger or concurrent turns.

The restored predicate allowed an ordinary observation on a deliberately
corrupt execution checkpoint. The execution reader still refused that
same checkpoint. This moves the failure boundary to the owner consuming
execution. The prior-turn reference, stale attempt, prompt authorization
and authored-reference controls passed. The same-turn Build retry fixture
stopped at GM authorization before it reached trace append. Keep that
route unqualified. The App clone was removed and the runtime predicate
was exercised only in the test process.

#### Separate exact repeated recap reads from contained ranges

The same 15-case cohort recorded 2,027 successful bounded recap transfers.
Four repeated the exact recorded revision, range and slice digest, totaling
4,984 bytes. Another 311 transferred ranges were wholly contained in one
earlier range from the same revision, totaling 170,492 bytes across 11
cases. Zero required joining earlier ranges for full coverage. Q13 had no
exact repeat and five single-parent overlaps totaling 4,034 bytes.

A geometry join found one candidate observation at both ends for 159 of
the 311 contained ranges. The largest candidate pairs were Graph to Graph
(123) and search to Graph (32). The transfer rows lack caller IDs and epoch,
and the Graph observations do not establish both epochs. These are upper
bounds on candidate work. They do not establish authorized cache hits or
elapsed savings. Preserve the existing exact lexical capture reuse.

Core checks the exact admitted span and then hashes the current stored body
when transferring a bounded passage. Reusing text from an earlier snapshot
can pass the child digest while hiding corruption elsewhere in the body.
Returning a refusal from the existing reservation callback would also
leave a reused range out of Core's wave and per-source accounting. Keep
both integrity and schedule with the read owner. A fixed comparison should
reuse one parent only in a verified snapshot, preserve the ordered proof
inventory and refuse an altered body or changed authority. The retained
ranges give no evidence for a general overlap-merging cache.
[Core transfer and integrity owner](https://github.com/Drakosfire/DungeonMind/blob/88c56794a85ab4fc0efb6b9861d9e3234aa37eb0/src/dungeonmind/infrastructure/postgres/vnext_sources.py#L1597)

### Locating the private evidence

Gold, prompts and campaign text stay local. Resolve the paths below beneath the operator's Projects directory. The PR and commit links remain usable without those private files; verifying prompt bytes or timings independently requires the originals.

- Trace append parity: `out/trace-append-probe.F14DN4` holds the scoped test predicate, exact paired component measurements, named boundary runs and App cleanup receipt.
- Recap range containment: `out/recap-final-cohort.lLiUhR/captures` and `out/recap-q13-companion.IzoyOy/captures` contain the storage-acquisition ledgers and durable observations. Match revision, interval and digest before inspecting the candidate event; retain missing and ambiguous associations.
- Q10 shortlist parity: the Buddy checkout's `out/recap-cap-shortlist.AeRg4k/q10-exact-nomination-local.py` reads exact intervals from the retained local evaluator. It joins `out/recap-lexical-nomination.3TbuuHXK/indexed-replay.json` to the pinned original capture and emits aggregate results.
- Q10 historical citation geometry: `out/recap-cap-shortlist.AeRg4k/q10-historical-geometry-local.py` verifies the original #5376 writer authorization and citation readback against the later pin inventory and digest. It scores the complete-line prefix locally without a database or provider.
- Published prefix component replay: `out/recap-bounded-prefix-probe.0lk6wl8x` holds the owner receipt, private candidate orders, `prefix-probe.py` and `index-loss-local.py`. Only aggregate coverage and counts appear in the repository receipt.
- Refused-slot replay: the same directory holds `metadata-replace-parent-shortlist-local.py` and `runtime-refill-replay-local.py` with the exact local stage receipts. Both load required evidence only after the retrieval forecast runs.
- Ordinary Q10 refill: `out/recap-refill-q10.xuvqi9br` holds the reviewed revision, frozen corpus receipt, authority-to-writer join, exact citation reopens and fixture cleanup.
- Retained slot use and held score projection: the same directory holds `audit-recap-discovery-usage-local.py` and `recap-existing-score-projection-local.py`. The first joins committed writer and source receipts without a database. The second recomputes matching and a held score from exact pinned local slices. Both emit aggregate values.
- Ordinary Q07: `out/recap-current-q07.cng_sr5o` holds its writer-off capture, comparison, exact reopens and fixture cleanup receipts.
- Same-ballot Q06 and Q07: `out/recap-direct-q06-q07.zskh6rft` holds both exact writer-off captures, the source owner join, comparison and cleanup receipts. The Graph timing receipt uses Q04 in `out/recap-physical-only.McSTma6l`.
- Q06 publication and decision diagnosis: `out/recap-bounded-prefix-probe.0lk6wl8x/q06-geometry-and-rounds-local.py`, `q06-missing-nomination-local.py` and `q06-publication-gap-local.py` join the writer citations, the frozen term index and the current publisher using digest-verified retained evidence. `out/recap-lexical-nomination.3TbuuHXK/production-publisher-fix-verify.jsonl` holds the production readback.
- Repaired-catalogue replay and dispatch projection: `out/recap-current-publication.HF6rSE99` holds the exact 464- and 498-pin inventories, retained term responses, publication and cleanup receipts, and the provider-free owner comparisons.
- Repaired shortlist ordinary qualification: `out/recap-498-shortlist-ordinary.U2yUFMHw` holds the exact Q06 and Q10 requests, citation readbacks and cleanup receipts. It also holds the two digest-verified publication plans needed to reuse the same fixture basis. The earlier failed preflight log is in `out/recap-498-shortlist-ordinary.Ase2gu0W`.
- Reviewed recap cohort: `out/recap-final-cohort.lLiUhR` holds the frozen publication and readback receipts, exact route captures, citation and lifecycle receipts, and the aggregate derivations. `held_empty_slots.py` replays ordered shortlist admission, `held_captured_neighbors.py` projects existing discovery slices, `held_direct_tie.py` screens a direct rank tie, `held_late_ballot_impact.py` attributes the final packet to successive ballots, and `held_dispatch_codec.py` compares the scope reuse check. The witness join for the three misses uses the registered local evaluator and the retained offer and grant records.
- November 9 paired runs: `.codex/recorded-names-control/DungeonMindBuddy/out/retrieval-opening-batch-v1/comparison/`, especially timing-and-resource-comparison-v1.json, residual-critical-path-audit-v2.json and merge-settlement-v1.json.
- Main Plan: under `.codex/aw-journal-evidence/DungeonMindBuddy/.lavish/shared-retrieval/`, use ordinary-main-q15.9uwF46 and ordinary-main-shared-q15.nXwgXA (qualification, manifest, revision, per-case capture and readback); ordinary-main-timing.7toF3R contains comparison.json and both writer CPU ledgers.
- Serving: under that same root, ordinary-live-producer-q15.n71HeYOo contains retained-replay-findings.md, replay-retained-progress-final.json, append-validator-comparison.json and shared-append-next.md. Its merged-*-full-q15 directories each contain the per-case manifest, raw requests and readbacks. #5348's historical-coverage-mechanism.json binds the old writer requests and exact extents; #5374's retained-dispatched-jev-ballots.md indexes wire sizes. In merged-5376-full-q15.j_i4zgjj compare captures/Q09/Q09/{dispatch,context-ready,context-trace,detailed-host-trace}.json, missing-evidence-offer-read-audit.md and retained-latency-attribution.md.
- Browser clock: `.codex/q01-browser-run.EQ7la7/capture/`, browser-timing.json plus the Q01 detailed host trace and context-ready record. Do not join its clock to a Build run.
- Mixed recap ordering: in the Buddy worktree, `out/recap-mixed-ordinary.g1AmDb3y` holds the draft capture and `out/recap-registered-cohort.bwoj1637` holds the retained arm. In each `captures` directory, use Q03, Q06 and Q08 `context-{stop,trace,ready,request}.json`, the storage acquisition receipts, and `fresh-citation-readback.jsonl` to trace the committed choices and authenticated writer frame.
- Episode shortlist correction: `out/recap-episode-q06.SViptKXr` holds the exact Q06 run, both comparisons, the first failed fixture setup, and the successful cleanup receipts. `q06-latest-rounds.jsonl` partitions the decisions and reads, and the `captures` directory holds the protected requests and exact readbacks.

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
| **Keep old mechanisms that already survive.** [#5285](https://github.com/Drakosfire/DungeonMindBuddy/pull/5285), [#5351](https://github.com/Drakosfire/DungeonMindBuddy/pull/5351), [#5352](https://github.com/Drakosfire/DungeonMindBuddy/pull/5352), [#5325](https://github.com/Drakosfire/DungeonMindBuddy/pull/5325), [#5335](https://github.com/Drakosfire/DungeonMindBuddy/pull/5335). | Current owners already reuse the locked Turn, use a narrow running root projection and a compact checkpoint proof, share envelope estimates, route acknowledged batches without a second offer build, batch settled activity, and reuse decoded writer prefixes. Prior intent-first, named/cutoff source scope, one-batch settlement, and saved-page closure work is reflected in the shared execution. Preserve those semantics. The old guarded mixed session (#5342/#5350) is precedent for one admitted typed state across read kinds. Use the [current typed-state queue](../Roadmaps/ROADMAP-shared-retrieval.md#high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory) to check each live hop. Porting the former session stack would create another owner for the same boundary. |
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
