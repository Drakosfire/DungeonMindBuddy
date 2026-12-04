# Buddy Send-to-saved-reply observability study

## Findings

**Foreground App work dominates the measured source-required turns.** In the six-turn signed-in matrix, the foreground App envelopes covered **73.585 s in Build, 30.162 s in Plan, and 32.307 s in Play** on the source-required turns. Jev's dispatch-through-consumed-body intervals totaled **7.795 s, 2.699 s, and 2.920 s** respectively, across **six, three, and three attempts**. The envelopes can overlap. App's full-turn scope includes admission, settlement, capture, acceptance, and callbacks such as provider acknowledgements. The effect of changing the decision count still needs a same-input comparison. [Signed-in matrix](#current-signed-in-matrix) · [Ordered turn ledger](#ordered-production-turn-ledger)

**Startup matters, particularly for a short saved-context turn.** The source turns reached first Jev **2.097–2.950 s** after host ingress. In one Plan source turn the committed-revision GET occupied **387.1 of 393.1 ms** before browser dispatch. Browser verification then took **0.1 ms**. The host scopes for that GET counted **eight App connections and 21 SELECT tags**. A later Build trace bracketed **120.6 ms** of pre-context work in World access, source binding and continuity lookup. Its App envelopes included **90.7 ms** in connection calls. These are observed costs at separate boundaries and on separate turns. [Plan revision receipt](#production-plan-committed-revision) · [Build pre-context timings](#before-context-assembly)

**The original 15.497 s was a residual outside named App rows.** In the original Build trace, **32.404 s** elapsed between the selected-source response body and final evidence-selection dispatch. **16.907 s** lay inside named App intervals. Later traces measured source reads, offer construction, settlement and writer preparation on comparable call paths. On one later Build turn, four direct-source grant and observation calls occupied **12.969 s**. Execution validation and Turn decoding and validation alone accounted for **5.024 s of disjoint child time**. The original trace lacks the child timestamps needed to assign that historical residual precisely. [Original interval ledger](#exact-ledger-between-jev-attempts-4-and-5) · [App batch decomposition](#direct-source-batch-settlement)

**Saved-scene Play now skips fresh preparation.** On the corrected release, the signed-in Play control accepted `discuss`, used one Jev call and skipped source and Graph preparation. The earlier sample used two calls and spent **1.859 s** in preparation. The external recap control accepted `read_source`, used three calls and reopened the source after reload. Its writer-ready time increased from **29.307 s** to **39.211 s** across the two live samples. [Saved-context controls](#saved-context-controls-across-surfaces) · [Corrected Play intent live acceptance](#corrected-play-intent-live-acceptance)

**Writer-ready, provider delivery, and saved render are separate boundaries.** A Build base-reply acceptance took **10.294 s**, including **6.20 s** in locked output proof and binding validation after **3.978 s** of earlier host normalization. In a different Build turn, seven full-history and seven retry-context GETs accounted for **35.309 s** of aggregate browser request time and counted **98 App connections, 189 SELECT tags, and 49 commits** while the turn was running. That was overlapping work. The active-message response supplied the saved frame while a full-history read was still outstanding. These observations identify expensive delivery work and its owners. They leave the impact of overlapping reads on the POST unresolved. [Locked completion](#locked-base-reply-acceptance-in-production) · [Full-history and retry receipts](#full-history-and-build-retry-context-receipts)

## What tracing costs

| Comparison | Anchored | Source-required | What it measures |
| --- | ---: | ---: | --- |
| Median diagnostics-on finalization delta under terminal contention | +8.44 ms | +23.06 ms | Exact same-host interval with a bounded competing history read in both arms |
| Median synchronous log emission in the same on arms | 0.66 ms | 1.03 ms | Logger call within finalization |
| Detectable saved-render difference in those pairs | 2.551 s | 2.250 s | Estimated sensitivity at 80% power from observed paired variability |
| Detectable saved-render difference in earlier isolated serving-image pairs | 353 ms | 90 ms | A separate workload under tighter timing variation |

All 12 terminal pairs matched saved results and counted App, Core and provider work. Source-required pairs preserved exact citation reopening. The finalization increase was resolved on the host clock. Both saved-render confidence intervals included zero. The earlier and later sensitivity bounds apply to their own workloads. Full live turns competing with each other remain outside the measured workloads. The fixed-input encoder change reduced median source projection and final encoding from **33.113 to 1.875 ms** with identical retained bytes. [Terminal pairs](#paired-timing-with-a-competing-terminal-history-read) · [Ingress pairs](#paired-timing-with-one-competing-history-read) · [Earlier isolated pairs](#serving-image-paired-check) · [Exact-byte encoding check](#exact-byte-cap-remeasurement)

## Where to make the next changes

| Priority | Owning boundary | Change to test and acceptance check |
| --- | --- | --- |
| 1 | Shared source grants, observations and batch closure | Reuse already-validated state for the same locked Turn revision and exact authority. Eliminate redundant decode and binding passes where the caller can demonstrate that identity. Require fewer validations and a lower App interval union on the same selected reads, with grant-before-read ordering, exact reopens and interrupted recovery. Compare browser dispatch to verified writer-ready with the writer off. |
| 2 | Shared intent and preparation gate | Give explicit saved-only answers a shared decision to skip fresh source and Graph work. Use Play as the first witness, then exercise the same gate on Build and Plan. Require zero fresh preparation for the saved-only controls and unchanged evidence coverage and exact citation reopening for source-required turns. |
| 3 | Saved delivery reads | Keep active-message publication small. Reserve full Turn and retry projections for the workflows that need them. Compare connection and read counts and durable completion to saved DOM. Verify exact retry, source reopen and saved reply behavior. |
| 4 | Writer acceptance | Identify when locked output proof repeats earlier normalization on the same result and Rules revision. Measure the proof and binding intervals before and after the smallest provable reuse. Require the same saved content and citations, refusal of stale or mismatched proofs, and a durable reopen. |
| 5 | Initial authority and committed-revision reads | Identify connection and ownership work repeated within the same fresh read. Compare App connection counts and Send to first Jev on ordinary Plan while keeping current authorization and exact revision binding. |

Keep component and product acceptance separate. #5491 cut median selected direct-article materialization from **851 ms to 288 ms** on the same 12 pins across three alternating observations per version. The ordered digests matched. The physical reads in that comparison were serial. In a separate production pair, #5508 reduced a matched post-search gap from **9.168 to 5.865 s**, while elapsed time from server trace start to writer-ready rose from **62.397 to 68.990 s**. The historical **5.85 s** ordinary Plan benchmark was measured to writer-ready on its pinned cohort with **72/72 required items** and **2,786 citation reopens**. Compare future work to that evidence using the same surface, corpus, models, budgets and timing boundaries. Keep evidence coverage, exact reopen, packet size, Jev attempts, source batches and durable commits alongside wall time. [Qualified retrieval gains](REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins) · [Plan six-second baseline](REPORT-retrieval-rebuilds.md#reconstruction) · [Matched #5508 production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5508#issuecomment-7340013043)

## How to read the timings

Follow browser Send and dispatch on the browser clock. Join host ingress, first Jev, verified writer-ready, local writer transport, durable completion and final ASGI body through the exact turn and POST receipt. Use measured bounds when relating the two clocks. Saved DOM can precede terminal receipt because history can publish the reply first. Sum only disjoint intervals and distinguish durable mutations from read-only commits. Background history and activity requests have their own receipts and overlap the POST.

Named foreground windows cover **95.21–99.09%** of the POST across the six successful signed-in turns. A later Build recap saved in **43.235 s** from Send and reached **99.48%** coverage of its **41.967 s** POST. The later turn verifies coverage on that path with a different decision sequence. A named envelope may still contain internally unassigned work, and the earlier trace caps can omit entire spans. Keep the interrupted turns, failed sends, omitted rows and unjoined requests in the evidence. The study supports the priorities above while the remaining gaps stay open. [Ledger definitions](#ordered-production-turn-ledger) · [Build handoff coverage](#after-build-source-settlement) · [Coverage and open gates](#observability-gate-status)

## Current signed-in matrix

The live backend and dependency files match `74b14d64bfd` in the Plan title control, the Build source and Play heading controls on `1cc1d2b30bf`, and the newly completed Build editor, Plan source and Play source turns on `e9ab29d85a4`. The intervening deployed changes affect navigation, menu stacking and document creation controls. The six turns ran through normal Send. All saved replies reopened, including supporting passages on the three Longmont Session 3 source turns. Every primary trace reported complete retention. [Prior production receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365002144) · [Full matrix and image receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

| Case | Browser Send to saved render | Server ingress to first Jev | Server ingress to verified writer-ready | Named server coverage | Outside named server windows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build editor heading | 10.718 s | 2.065 s | 7.428 s | 98.06% | 199.4 ms |
| Build source | 114.941 s | 2.097 s | 95.763 s | 99.09% | 1,052.2 ms |
| Plan saved title | 24.747 s | 3.348 s | 17.299 s | 97.08% | 683.8 ms |
| Plan source | 44.374 s | 2.445 s | 33.864 s | 95.21% | 2,089.0 ms |
| Play saved heading | 19.664 s | 3.767 s | 13.520 s | 97.09% | 546.7 ms |
| Play source | 46.000 s | 2.950 s | 35.539 s | 98.55% | 669.5 ms |

Coverage uses the union of named foreground server windows and excludes background renewals and whole-route and response projection umbrellas. An App envelope can contain nested and still-unassigned work. Browser elapsed comes from the browser marks. The causal terminal-event bounds put Send to first Jev at **2.105–2.157 s** for Build source, **2.726–2.863 s** for Plan source and **2.954–3.005 s** for Play source, under the equal-clock-rate assumption. The separate transport legs remain unassigned. [Clock method](#bounds-from-matched-browser-and-server-stream-events) · [Exact offsets and interval accounting](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

Across the source turns, the foreground App union was **73.585 s** Build, **30.162 s** Plan and **32.307 s** Play. Jev dispatch through consumed response body totaled **7.795 s**, **2.699 s** and **2.920 s**, respectively, across six, three and three attempts. The provider envelopes can overlap host work. Plan's middle attempt retained its body mark and lacked an SDK result mark. The Build source POST counted **982 SELECT tags and 99 commits** inside foreground App scopes, including read-only commits. Those counts exclude browser history requests. [App counts and attempt timings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

Plan source in this matrix left **726.4 ms** between committing the selected Graph grant and entering App observation. The measurements below break down that boundary on a later image. A second **410.1 ms** followed native source selection and preceded the App batch close. This interval includes the shared closure check. Play left **367.0 ms** for the saved-scene control and **324.6 ms** for the source turn between candidate and request preparation. The shared loop constructs its Jev client and enters dispatch in that interval. The work within the batch-close and request-preparation brackets remains unresolved. [Graph read owner](../../apps/live_control_server/services/native_object_navigation.py) · [Shared retrieval loop and batch close](../../apps/live_control_server/services/native_retrieval_runtime.py) · [Gap endpoints](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

### Saved-context controls across surfaces

| Surface and serving revision | Browser Send to saved render | Server ingress to first Jev | Server ingress to verified writer-ready | Recorded source path |
| --- | ---: | ---: | ---: | --- |
| Build `6b03ecc1821` | 11.427 s | 1.780 s | 7.571 s | Source-scope ballot and prior-body admission check. No fresh source materialization or selected Graph materialization recorded. [Current Build ledger](evidence/live-build-anchored-6b03ecc1821.json) |
| Plan `74b14d64bfd` | 24.747 s | 3.348 s | 17.299 s | No source or Graph preparation rows recorded. [Baseline Plan ledger](evidence/send-to-saved-reply-ledger-v1.json) |
| Play `580b0fd7573` | 14.076 s | 2.040 s | 8.436 s | Both source authority and the Graph query ran. No fresh materialization recorded. [Current Play ledger](#current-play-anchored-control) |

These controls used different saved work, prompts, and deployed revisions. They establish the observed routes and work, with no controlled latency contrast between surfaces.

The signed-in Build anchor returned the exact editor heading, and the same reply reopened after reload. The **10.981 s** POST retained all **49 spans, 28 work intervals, 26 App operations and two Jev attempts**. Named work covered **97.86%**. The largest unassigned interval was **93.4 ms** between committed resolution and context assembly. The opening-intent append ended at **3,085.4 ms** and source-scope resolution ended at **5,375.3 ms** from ingress. That **2.290 s** interval includes authorization, prepared-prompt capture, SDK entry, the second Jev decision, usage and App resolution. App then spent **313.3 ms** on the prior-body admission check. The source-scope authorization builds an evidence-free ballot and validates current World access. The completely retained trace shows no shared-source settlement, selected Graph materialization, source materialization, or native batch closure. This is a bounded trace observation. [Build intent and acquisition path](../../apps/live_control_server/services/build_jev_harness.py) · [Source-scope ballot owner](../../apps/live_control_server/services/build_pending_source_scope.py) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47087998152)

On the browser clock, dispatch took **6.0 ms**, first usable render was **9.794 s**, and saved render was **11.427 s**. All nine browser history request IDs joined. Five active-message reads recorded **54 SELECT tags and 12 commits**, and four full-history reads recorded **64 SELECT tags and 22 commits**. Refresh five published the saved reply before the full-history GET returned headers. Four same-turn activity reads recorded **48 SELECT tags and 12 commits**, with **1.137 s** of overlapping POST time. The history and activity counts are separate from the foreground POST counts of **285 SELECT tags and 36 commits**.

### Ordered production turn ledger

The [correlated ledger](evidence/send-to-saved-reply-ledger-v1.json) publishes **873 named intervals** from the six completed POSTs above and the controlled Plan reload. Each case has the serving revision, durable turn ID, trace ID, outcome, retention counters, and SHA-256 of the retained input. The export contains timings and allowlisted operational metadata. The six input hashes match the [production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663).

To follow a turn, start with `browser_from_send_ms`. The saved DOM and terminal receipt can arrive in either order. Then use `post_asgi_marks_ms` and the ordered `rows` on the POST ingress clock. Each Jev attempt has its dispatch, headers, App acknowledgement, body and SDK result where recorded. The Plan source turn lacks the second attempt's SDK result, so its named transport row ends at the retained response body. The writer marks separate verified writer-ready, dispatch, SDK result, reply capture and durable completion. Use the [matched event bounds](#bounds-from-matched-browser-and-server-stream-events) for comparisons across clocks.

| Row group | Owning boundary and why it runs |
| --- | --- |
| `asgi` | [Hosted auth](../../apps/live_control_server/services/hosted_auth.py) and the [turn route](../../apps/live_control_server/routes/agent.py) authenticate and check access. [Hosted timing](../../apps/live_control_server/main.py) and the [stream owner](../../apps/live_control_server/services/build_construction_stream.py) bracket trace finalization, response projection and delivery. |
| `phase` | [Turn execution](../../apps/live_control_server/services/agent_turn_service.py) resolves the owner, accepts and claims work, prepares context, and enters the controller. Source authority and statement-query intervals cover shared preparation after intent where present. |
| `app` | [Conversation App service](../../src/application_state/agent_conversation/service.py) owns durable state, authorization and settlement. Its [storage observer](../../src/application_state/storage_observation.py) records counts and aggregate timings for measured connections, locked loads, decoding, validation, SQL, write readback and commits. SELECT and mutation are driver tags, and commits include read-only transactions. |
| `host` | The [retrieval loop](../../apps/live_control_server/services/native_retrieval_runtime.py) prepares and applies choices. The [Graph reader](../../apps/live_control_server/services/native_object_navigation.py) and [corpus read owner](../../apps/live_control_server/services/corpus_source_navigation.py) acquire evidence. [Controller dispatch](../../apps/live_control_server/services/plan_jev_dispatch.py) and the [writer owner](../../apps/live_control_server/services/plan_jev_writer.py) build requests and handle the proof and reply handoffs. |
| `jev`, `writer` | [Controller dispatch](../../apps/live_control_server/services/plan_jev_dispatch.py) and the [writer owner](../../apps/live_control_server/services/plan_jev_writer.py) record transport envelopes. App callbacks can run inside them. |

**Reconcile elapsed time by interval union.** Clip each row to the cutoff, sort all distinct starts and ends, and classify each slice by the rows present. `sole_named_row_ms` and `concurrent_named_row_ms` divide each clipped row by whether another named row covers the same time. They describe trace overlap, including nesting. They do not assign CPU time or divide overlapping SQL and validation timers. Sum the sole-row time, the time covered by two or more rows counted once, and the uncovered time to reproduce the cutoff. For example, Build source's **115,272.400 ms** consists of **48,564.397 ms** with one named row, **65,655.834 ms** with multiple named rows, and **1,052.169 ms** uncovered. The ledger keeps every uncovered interval and the names of all recorded operations. Background claim renewal and whole-route envelopes are outside this union.

**Account for requests outside the turn POST separately.** The Plan source revision GET occupied **274.6 ms** of **280.7 ms** before dispatch. Its separately joined hosted receipt reached headers at **222.0 ms** on the GET clock. Three App scopes accounted for **eight connections, 21 SELECT tags and six read-only commits** with no recorded mutations. The **52.6 ms** difference between the browser GET duration and hosted time to headers is unallocated across their boundaries. The Play source saved DOM came from active-message refresh 13. The GET receipt ID for that refresh is unavailable in this capture. The [separate browser and host history joins](#production-play-saved-delivery) quantify overlapping GET work on other Play turns.

**Keep the reload and qualification limits visible.** Plan disconnected at **3,252.8 ms** and finished its worker at **15,223.0 ms**. The primary coverage stops at disconnect. The separate ingress-to-durable calculation covers **14,923.465 ms** of that longer window. Browser marks were lost on reload. The same durable reply reopened without Retry, with zero model calls in the recovery projection. That proves recovery. The successful Build anchor proves grounding in the current editor, and the archived saved-page attempts remain unqualified. Complete interval retention still leaves uncovered time, App child work that lacks its own timestamps, and unjoined browser work. The [diagnostics pairs](#matched-source-pairs-with-periodic-polling-held-off) remain a separate comparison with ordinary live contention unresolved.

#### Current Plan source turn

On `580b0fd7573`, ordinary signed-in Plan answered a question from the original Longmont Session 3 recap. The cited passage contained the quoted sentence, and the same durable reply reopened after reload. On the browser clock, dispatch was **249.8 ms**, terminal receipt **32.327 s**, and first usable and saved render both **33.150 s**. The committed revision request occupied **232.0 ms** before dispatch and browser body decoding took another **12.1 ms**. The matching revision receipt reports **182.0 ms** from its server ingress to headers across App World access, revision read and binding. The **50.0 ms** difference to browser headers remains unallocated. The browser context-ready mark is deliberately unavailable on this route. The reply-context frame is gated on Build in the server route, and the browser marks it from the Build reply observer. [Production image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076926859) · [Joined Plan evidence](evidence/live-plan-source-580b0fd7573.json) · [Stream route](../../apps/live_control_server/routes/agent.py) · [Browser observer](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

On the POST clock the three Jev attempts dispatched at **2.051 s**, **4.430 s**, and **16.027 s**. The second attempt retained response body and acknowledgement marks but has no SDK-result mark. Verified writer-ready was **23.854 s**, durable completion **31.566 s**, and the final ASGI body **31.904 s**. Named intervals covered **98.52%** of the POST. The trace retained all 80 primary spans, 56 work intervals and 43 App operations. The largest unassigned interval was **146.8 ms**, after `_record_plan_graph_need_result` and before `_transition_plan_graph_need` begins. Source authority and the Graph statement query took **379.4 ms** and **1,307.9 ms** after that decision. Later selected Graph materialization was **62.2 ms**. The final source selection ended **73.0 ms** before the recorded batch closure began, and the App closure took **245.5 ms**. These offsets leave the uncovered time in earlier runs unresolved. [Graph-need handoff](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Selected Graph owner](../../apps/live_control_server/services/native_object_navigation.py) · [Batch closure](../../apps/live_control_server/services/native_retrieval_runtime.py)

All nine captured browser receipt IDs joined. The eight active-message reads accounted for **80 SELECT tags and 16 commits**, while the committed revision GET accounted for **21 SELECT tags and six commits**. The browser omitted four earlier refresh rows and retained the final full-history request start without its receipt ID. The successful final active-message read published the saved reply. Separately, 11 same-turn activity GETs began before the POST body and overlapped **7.705 s** by union, with **132 SELECT tags and 33 commits**. These GETs are outside the foreground POST counts of **386 SELECT tags and 60 commits**. The overlap leaves the activity reads’ effect on foreground latency unproven.

The Graph-need dispatcher now marks the successful SDK return on the admitted attempt before the existing result append. It separately times existing usage capture, owned client close, and the claimed-state read and classification before Graph settlement. These intervals share the bounded trace and add no App, Core, or provider calls. A provider failure before SDK return has no return mark. A later App append failure can still retain the successful SDK return. Report unassigned time between these marks separately. [Graph-need dispatcher](../../apps/live_control_server/services/plan_graph_need_dispatch.py)

On `ba360d4f6ac`, the same question in a fresh signed-in Plan conversation saved, reopened after reload, and showed the quoted sentence in the cited passage. The Graph-need response body ended at **6,772.3 ms**, the SDK returned at **6,777.5 ms**, and the App result append ran from **6,777.7–7,300.8 ms** on the POST clock. The next durable transition began at **7,460.8 ms**. Of the **160.0 ms** between the two App operations, usage capture occupied **150.0 ms**, client close **0.7 ms**, and the settlement-state read rounded to **0.0 ms**. The remaining **9.3 ms** fell between named marks. The primary retained all 80 spans, 60 work intervals, 44 App operations and three Jev attempts. The earlier **146.8 ms** remains unassigned in its own capture. [Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47083857763) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47084212160) · [Joined evidence](evidence/live-plan-graph-need-handoff-ba360d4f6ac.json)

Verified writer-ready was **30.962 s** from server ingress and the POST body finished at **41.545 s**. On the browser clock, dispatch took **209.1 ms**, terminal receipt was **41.847 s**, and saved render was **42.253 s**. Both captures used the same prompt with live provider responses. They identify the measured work in each run while leaving any latency effect of the new instrumentation unproven.

#### Selected Graph grant to observation

The shared selected-read path now times the grant lookup, read preparation, authority before and after materialization, the materialization itself, and preparation of the App observation. The progress records before and after the read have their own App timings and driver counts. The grant commit precedes Core, and the observation commit follows the authority recheck. Materialization covers statement bundling, assertion support projection, and their support checks. A control that performs zero selected Graph reads produces zero intervals at this boundary. Earlier historical citation replay calls the reader directly, outside the current selected-read sequence. [Graph navigation](../../apps/live_control_server/services/native_object_navigation.py) · [Pinned readers](../../apps/live_control_server/services/native_graph_reads.py) · [Progress capture](../../apps/live_control_server/services/native_retrieval_activity.py)

Three ordinary signed-in source turns on `5a1636f1e17` each exercised one selected Graph grant and observation. All three traces reported complete retention. The saved replies and supporting citations reopened. The handoff starts when the App grant ends and closes when App observation begins. The before and after progress writes each used one commit. The after write sits outside the handoff. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47022822078) · [Image, durable turns and exact offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5653#issuecomment-7366114060)

| Surface | Grant-to-observation | Materialization | Both authority checks | Pre-read progress | Outside named handoff windows | App grant and observation combined |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build | 1,337.1 ms | 1,208.0 ms | 86.6 ms | 41.1 ms | 1.3 ms | 3,821.0 ms |
| Plan | 702.1 ms | 537.4 ms | 75.7 ms | 35.0 ms | 50.0 ms | 443.2 ms |
| Play | 895.9 ms | 754.8 ms | 92.2 ms | 40.9 ms | 1.2 ms | 1,249.5 ms |

The remainder uses the union of all named intervals, including lookup and preparation. Build's two adjacent App settlement spans reported **46 SQL SELECT tags**, **two commits** and **1,126.4 ms of execution validation**. Child operation timings describe those App spans and are counted within them. Core access, support reads, projection and integrity work still share one materialization span. The live samples locate cost on the serving image. A controlled comparison would be needed to measure a latency change. [Operation counts and scope boundaries](https://github.com/Drakosfire/DungeonMindBuddy/pull/5653#issuecomment-7366114060)

Whole-POST coverage was **98.98%** in Build and **96.00%** in Plan. Plan's largest remaining foreground gap was **514.1 ms** between App body-search observation and Jev request preparation. Build's was **361.8 ms** between pending selection and the settled retrieval pass. Play disconnected **39.669 s** from ingress before terminal delivery. The worker saved at **43.871 s** and the browser recovered the same turn through **Check saved request**. That projection recorded zero provider dispatches. The recovered case has no browser timing or completed POST coverage, and the disconnect cause is unresolved. [Completed and interrupted timing receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5653#issuecomment-7366114060)

The materialization phase carries the selected record family and grant count. Its synchronous child work appears as cumulative per-turn counters for assertion lookup and verification, statement bundle and publication lineage, batched and individual source opens, span projection, and read validation. Each counter reports its elapsed sum, number of invocations, and failure count. The lookup and source-open scopes include the verification their interfaces perform. Compare cumulative child time to the sum of the materialization intervals in the same turn. Historical reopening and authored-reference reads use their existing uninstrumented calls. [Selected reader](../../apps/live_control_server/services/native_graph_reads.py) · [Statement proof and ancestry](../../apps/live_control_server/services/native_statement_answer_context.py)

The retained Stafl recap question exercised the assertion reader on the backend-equivalent `3ac73d7bcf6` image in Build and Plan. The worker clock brackets one grant per successful turn. All selected assertions passed verification and final read validation. Counts measure logical invocations at the named interfaces. The Core spans still include Core’s own validation and storage work. [Exact revisions, offsets, and operation counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5664#issuecomment-7367420609)

| Surface | Assertion count | Materialization | Core lookup | Core admitted source batch | Buddy assertion verification | Projection and final validation | Outside child scopes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Build | 363 | 801.4 ms | 241.2 ms | 273.3 ms | 204.9 ms | 17.0 ms | 65.0 ms |
| Plan | 21 | 139.4 ms | 58.7 ms | 67.4 ms | 6.6 ms | 0.6 ms | 6.1 ms |

Build also spent **3.310 s** on the App grant and observation outside that materialization. Its trace retained all **97 spans** at **79,552 bytes**, 448 bytes below the log limit. Build’s saved render at **148.029 s** preceded terminal receipt at **150.215 s** on the browser Send clock. Plan saved at **44.874 s**. A Play source-path turn completed and reopened its citation with a fully retained trace and zero selected Graph materializations. The retained Play assertion case dispatched Jev before a later cutover and had no terminal record in its pinned capture. The first Plan attempt was also interrupted at a cutover, and another attempt lacked a matched server POST before a reload. The sample set measures the component budget and retains those coverage limits. [Signed-in traces, citations, and interruptions](https://github.com/Drakosfire/DungeonMindBuddy/pull/5664#issuecomment-7367420609)

#### Selected Graph read preparation before the grant

The retained Plan source turn `agent-trace-9226fccbebcf` ended its opening selection append at **22,593.6 ms** from ingress and began App's first selected Graph grant at **23,137.1 ms**. The **543.5 ms** between them includes host preparation, with no retained component offsets in that trace. The ordinary Plan opening now records its selection check and related-page catalog refresh. The Plan and Play driver times the acknowledged selection check. The shared Graph reader records the existing read-state scan, catalog construction when needed, ordered record selection for each family, and binding immediately before the grant. Pending Build records construction in the pass that already supplies its catalog to the reader. Claim-lock acquisition can fall between grant binding and App's operation start. The new rows have offsets and failure flags in the same bounded log, with no duplicate cumulative spans. [Retained Plan turn](https://github.com/Drakosfire/DungeonMindBuddy/pull/5672#issuecomment-7368013509) · [Plan and Play driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Shared Graph reader](../../apps/live_control_server/services/native_object_navigation.py)

The pre-grant rows yield to the existing work and phase timeline at the row and byte limits. The retention receipt marks omitted detail. A replay of the retained **79,730-byte** Build trace exercises this boundary without rerunning the turn. [Build trace and retention receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5672#issuecomment-7368013509)

On `b49402da98f`, the ordinary signed-in Plan and Play source replies saved and reopened their citations. Both primary traces retained all 80 spans. The first selected Graph grant in Plan followed the requested-work append. In Play it followed a retrieval-selection append. All values in the table use ASGI ingress as their time origin. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47044514742)

| Surface | Selection append ended | First selected grant began | Between the two marks | Catalog construction | Named scopes added in that interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plan | 20,491.1 ms | 20,622.8 ms | 131.7 ms | 24.9 ms | 29.8 ms |
| Play | 8,183.8 ms | 8,251.5 ms | 67.7 ms | 27.9 ms | 30.6 ms |

In Plan, **99.8 ms** elapsed before the opening-selection check began. That earlier handoff can include the dispatcher's provider-usage append, its client close, and the return from `asyncio.run`. The new read-preparation scopes consumed **29.8 ms**, with **2.1 ms** between their endpoints and the grant. In Play, **36.8 ms** passed before the selection application began. Its enclosing application span overlaps the new scopes. The old **543.5 ms** Plan observation remains a separate run. [Dispatcher ownership](../../apps/live_control_server/services/plan_jev_dispatch.py)

The dispatcher brackets the existing usage capture and the close of a client it owns. The Play and pending Build retrieval rounds borrow their loop's client and skip the per-round close. A usage row can include claim acquisition, validation and a durable context-trace append, or no append if capture is exhausted. These are elapsed windows. They neither count individual App operations nor cover the remaining transition back to the caller. The new rows yield to existing work and Graph preparation rows at the trace limits. [Shared dispatcher](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Shared retrieval client owner](../../apps/live_control_server/services/native_retrieval_runtime.py)

On deployed `91fe60a3029f`, ordinary signed-in Plan and Play recap turns saved replies and reopened their sources. Plan retained **80 spans and 58 work rows**. Play retained **80 spans and 75 work rows**. Both retained every recorded row. The timings below use ASGI ingress as the origin. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47049492351)

| Surface and trace | Selection append ends | Application starts | Handoff | Usage capture | Owned client close | Unallocated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Plan `agent-trace-c927d7fdc69d` | 22,436.4 ms | 22,745.5 ms | 309.1 ms | 281.4 ms | 1.2 ms | 26.5 ms |
| Play `agent-trace-3b66538a8082` | 9,299.2 ms | 9,347.1 ms | 47.9 ms | 42.3 ms | Skipped by client ownership | 5.6 ms |

Plan had **22.5 ms** before usage capture began and **4.0 ms** between close and application. Play had **5.3 ms** before usage capture and **0.3 ms** afterward. The first Graph grant started at **22,782.8 ms** in Plan and **9,388.7 ms** in Play. The table attributes the matching windows on this image. The earlier Plan **99.8 ms** and Play **36.8 ms** windows remain unallocated in their original traces.

Two Build attempts submitted immediately after starting a new conversation. Traces `agent-trace-83789e328a9c` and `agent-trace-754910405d2d` ended in `build_first_jev_driver_creation`, before durable turn creation or Jev dispatch. The browser retained both requests for recovery and reported a conversation-change conflict on the second. Those attempts cannot measure the dispatcher handoff.

After waiting for the new conversation to finish switching, Build saved and reopened its source on the same image. Trace `agent-trace-28636b666671` retained **97 of 97 spans, 95 of 102 work rows, 70 App rows, and six Jev attempts** in **79,990 bytes**. The named union covers **99.21%** of the **129.219 s** POST. The log omitted the new dispatcher tail intervals. **42.4 ms** elapsed from the last pending selection before the first Graph grant to the start of the enclosing settled pass. Its breakdown remains unknown in this live sample.

An isolated fixed-response Build run on the same image retained all **86 spans and 52 work rows**. Its usage capture took **33.9 ms** and ended **0.2 ms** before the settled pass. The per-round client close was skipped because the loop owned the client. This fixture verifies the shared Build route and does not measure the missing live interval. The isolated worker and its owned App clone were removed. The fixture hosting and cleanup receipt SHA-256 is `6d0d609b1353001929d51a10c19f960f7afb6c894093fb115a9217f417c88fde`.

#### Retrieval proof before writer composition

On the signed-in Play turn `agent-trace-3b66538a8082`, last selection application ended at **33,098.4 ms** and writer packet composition started at **34,925.7 ms** on the ASGI ingress clock. The **1,827.3 ms** between them includes the shared loop's client close, projection of the retrieval proof, and return to the harness. The Play proof path rebuilds its current Run source frame through the existing owner. Closing the loop client and projecting the proof now have separate log-only windows. With no client to close, there is no close row. When loop execution fails, the existing client cleanup still runs and the writer proof is skipped. Early driver exits that prepare a proof inside preflight remain accounted for inside preflight. Compare the union of the new rows with the handoff and report remaining time on its own. [Shared loop](../../apps/live_control_server/services/native_retrieval_runtime.py) · [Proof owner](../../apps/live_control_server/services/plan_jev_driver.py) · [Play source projection](../../apps/live_control_server/services/plan_source_turn.py)

On deployed `fa8aeb08960`, the same recap question in a fresh signed-in Play conversation saved and reopened its citation. Trace `agent-trace-29669205dab9` joins durable turn `bddc6ea7-d0e4-4128-9a87-a3481f2b4949` to its POST. It retained all **80 spans, 76 work rows, 49 App rows, and three Jev attempts** in **59,518 bytes**. All offsets below use the ASGI ingress clock. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47052160865)

| Boundary | Offset or interval | Elapsed |
| --- | ---: | ---: |
| Last retrieval selection application ends | 29,561.9 ms | — |
| Shared client close | 29,562.0–29,562.8 ms | 0.8 ms |
| Retrieval proof projection | 29,564.5–29,567.0 ms | 2.5 ms |
| Writer packet composition starts | 29,569.6 ms | — |

The measured operations cover **3.3 ms** of the **7.7 ms** handoff. The remaining **4.4 ms** lies between those boundaries. The earlier 1,827.3 ms did not recur. Live workloads and machine conditions can vary, so this repeat neither assigns the historical stall to one operation nor demonstrates a speedup.

The ordinary Build source turn also saved and reopened its citation. The browser rendered the first usable reply at **154.729 s** and the saved reply at **175.430 s** from Send. Named windows cover **99.48%** of the server POST, including **106.322 s** of foreground App intervals and **13.533 s** across six Jev dispatch-to-body envelopes. Those intervals can overlap. The **79,936-byte** server trace retained **89 of 103 spans** and **92 of 102 work rows**, with no pre-grant detail retained. It still records two selected Graph grants, covering **363 and 4 assertions**. [Production traces and exact offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5690#issuecomment-7369215992)

An isolated ordinary Build fixture used the same serving image, fixed responses and one owned App clone. The complete trace `agent-trace-fb0335b9e6b8` records one catalog construction in the settled pass before the shared reader entered the App grant. The verified reuse confirms the instrumentation path, and the larger live Build turn's pre-grant duration remains unmeasured. The isolated worker and clone were removed. [Build fixture receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5690#issuecomment-7369215992)

#### App grant and observation work

In that Build sample, the App grant and observation took **1,745.1 ms** and **1,564.9 ms**. The retained counters together reported **878.6 ms** of execution validation, **690.5 ms** of SELECT time and **445.0 ms** of write readback. These scopes can nest. Even adding every counter as an upper bound on measured time leaves about **392 ms or more** outside the counters. Pending Build checks the current World twice per operation. Plan and Play have their own transaction authority path. The selected-read producer now records a counter for event creation and checks shared by all surfaces. Pending Build also counts its existing World checks. Graph materialization still sits between the two App operations. [Build and Plan baseline](https://github.com/Drakosfire/DungeonMindBuddy/pull/5664#issuecomment-7367420609) · [Shared event producer](../../src/application_state/agent_conversation/native_reads.py) · [Pending App owner](../../src/application_state/agent_conversation/service.py)

On the server-equivalent `596f1c4139b` image, three signed-in Sends each recorded one event producer during the grant and one during observation. Pending Build ran two current-World checks in each operation. Every measured invocation succeeded, and each grant and observation committed once. Plan and Play saved and reopened their citations in the browser. [Timing deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47035935053) · [Exact live offsets and driver counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5672#issuecomment-7368013509)

| Surface | App grant / observation | Event production within App | Current-World checks within App | Materialization between grant and observation |
| --- | ---: | ---: | ---: | ---: |
| Build | 1,379.6 / 1,864.0 ms | 520.6 / 801.2 ms | 67.2 / 150.4 ms | 363 assertions in 1,785.4 ms |
| Plan | 596.9 / 356.2 ms | 46.0 / 7.0 ms | — | 21 assertions in 128.2 ms |
| Play | 1,055.5 / 888.9 ms | 125.6 / 144.2 ms | — | 367 assertions in 912.1 ms |

In this Build capture, event production occupied **1.322 s** and current-World checks occupied **218 ms** within the **3.244 s** App grant and observation envelopes. Connection, SQL, locked load and other App counters can overlap. Their elapsed sums exceed the enclosing time, leaving the exclusive remainder unmeasured. These are observations of existing work with different assertion sets and serving conditions.

Build returned an error after both Graph operations completed, before writer-ready. Its fourth Jev call and pending controller outcome append recorded errors. The failed POST retained all **68 spans**, and the server handed off the final body at **97.963 s**. The largest gap was **4.024 s** between the last named scope of the failed append and trace finalization. The saved-request check did not recover a reply. Separately, the first Play attempt disconnected during a cutover and has no matching terminal record. The Play row uses a fresh conversation on the healthy successor. [Failure and recovery receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5672#issuecomment-7368013509)

The historical runtime-dispatch umbrella ended at **95,527.1 ms** from ingress, after the failed append's last named scope at **93,928.4 ms**. It divides the **4.024 s** gap into **1,598.7 ms** through the end of Build harness execution and **2,425.0 ms** from there to trace finalization at **97,952.1 ms**. On this revision, the first interval can include diagnostic capture and claim shutdown. The second includes the response handler's interruption check and any App settlement it performs. The individual operations still have no timings in that historical record. [Failed turn receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5672#issuecomment-7368013509) · [Historical call path](https://github.com/Drakosfire/DungeonMindBuddy/blob/596f1c4139bd546cb8fb904f094bc84998025b80/apps/live_control_server/services/build_jev_harness.py#L159-L190)

The ordinary Build harness records the failure diagnostic store and the existing App append for its failure observation separately. The shared Plan and Play response handler records its failure observation at the same App timing boundary. Build and Plan time claim shutdown after an execution error. Play overrides execution and stops its claim before returning to the shared handler. That stop has no dedicated scope. Build, Plan, and Play time the App transaction that settles an owned running turn as interrupted. The transaction row includes driver counts, including when settlement returns an error. Successful turns skip these failure scopes. Compare the scopes in order and preserve time between their endpoints. [Build failure owner](../../apps/live_control_server/services/build_jev_harness.py) · [Shared response handler and Plan execution](../../apps/live_control_server/services/plan_jev_harness.py) · [Play execution](../../apps/live_control_server/services/play_jev_harness.py) · [App interruption owner](../../src/application_state/agent_conversation/service.py)

On deployed `0bf4a79533`, the signed-in Build editor control quoted the visible heading and reopened after reload as durable turn `b87983a2-ccf4-4e0c-9df0-6b63448e3689`, trace `agent-trace-809f1c689d9c`. On the browser clock it dispatched at **7.6 ms**, rendered a usable reply at **10,098.2 ms**, received the terminal event at **11,452.6 ms**, and saved at **11,798.1 ms**. On the server clock it reached first Jev at **2,047.2 ms**, writer-ready at **7,758.9 ms**, durable completion at **11,290.0 ms**, and final body at **11,347.3 ms**. It retained all **49 spans** and skipped the failure scopes. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47042201055) · [Timing PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/5683)

In an isolated worker from that same serving image, the ordinary Build path reached a synthetic opening transport failure and persisted an interrupted turn. The retained trace `agent-trace-a5b71c5e3356` kept all 35 spans. Its diagnostic store took **27.5 ms**, App observation append **32.3 ms**, claim shutdown **0.2 ms**, and App interruption **293.4 ms**. The interruption used two connections, ten SELECT tags, one mutation and one commit. The mutation took **236.5 ms** inside that transaction envelope. The first fixture attempt stopped at a read-only artifact path before it reached the intended fault. The passing repeat used private writable fixture storage, and both owned App clones were removed. This verifies the named failure boundaries on the deployed code. The earlier source-required production failure remains the reference for the long teardown gap. [Exact image and offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5683#issuecomment-7368793412)

The earlier Build editor control quoted its visible heading and reopened. It ran one App source-scope authorization with zero Graph statements or fresh source materializations. The direct saved-title request declined, and the saved-body request qualified its answer as draft-only. Both were retained outside the successful controls. Plan's saved-title control skipped Graph and fresh source acquisition. The Play saved-heading control still ran Graph preparation and recorded zero fresh materializations. [Controls and refusal outcomes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

#### Candidate construction and Jev client setup

The Plan source gap starts at completion of App's initial body-search observation and ends at request preparation for the opening ballot. Ordinary traces now retain the opening candidate assembly and dispatch construction as a phase. The same Jev client factory records provider and transport setup for Build, Plan and Play, including client construction failures. A shared retrieval loop records setup once even when it sends several ballots. The factory phase ends before request preparation, App authorization or a provider dispatch. Compare these sequential phases on the worker clock, then reconcile any space between their endpoints. [Plan opening](../../apps/live_control_server/services/plan_jev_harness.py) · [Shared Jev factory](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Retrieval loop](../../apps/live_control_server/services/native_retrieval_runtime.py)

On `c1e866d71cd`, Plan accounted for **445.4 of 447.0 ms** in that bracket. Candidate assembly and dispatch construction took **441.9 ms**, and client setup took **3.5 ms**. The candidate phase includes constructing the offered and examined sets and binding the opening ballot. Plan's first client setup earlier in the same turn took **195.5 ms** and a separate Graph-need client took **2.0 ms**. Each setup includes imports, provider and transport construction. The cause of that variation remains unmeasured. Play recorded **one 1.1 ms client setup across three Jev attempts**. Its first candidate-to-request bracket was **1.2 ms**. Build retained two client setup phases of **1.4 ms** and **1.2 ms** and used a retained citation with no fresh body search or shared candidate phase. These are new samples and leave the earlier Play gaps unattributed. [Exact phase offsets and deployment](https://github.com/Drakosfire/DungeonMindBuddy/pull/5657#issuecomment-7366495006)

All three primary records retained their spans, and all three saved replies and citations reopened under their original durable turn IDs. Build and Play covered **98.39%** and **99.42%** of their completed POSTs. Plan covered **97.60%** through disconnect at **19.183 s**. Its worker saved at **24.338 s**, and **Check saved request** returned the same reply with zero new model calls. Plan and Play browser marks were unavailable after navigating between surfaces. Build saved render at **17.026 s** on the browser Send clock. Build and Play spent **7.0 ms** and **9.3 ms**, respectively, encoding the primary trace and **0.2 ms** each in synchronous logging. Those component timings leave the diagnostic-on versus diagnostic-off effect under live contention open. [Joined traces, recovery and browser timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/5657#issuecomment-7366495006)

### Stream delivery and saved-history recovery

The Send POST streams the reply. The browser also reads active conversation messages. The first saved DOM can come from that history path after App commits, even while the original POST continues. On the Play source turn, active-message refresh **13** supplied saved render at **46,000.0 ms** from Send. The terminal stream result arrived **106.3 ms** later. [Browser recovery owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [Joined Play receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

The first Plan source attempt completed its POST on `7d07524e273` and lost browser timing during an authentication availability interruption around the successor deployment. Its saved reply and citation reopened under the same durable turn. The replacement sample supplied the intact browser timings above. In a separate controlled Plan reload on the successor, the POST disconnected at **3,252.8 ms** from ingress and closed at **3,258.4 ms**. The worker continued to **15,223.0 ms** durable completion. History recovered the same reply without a Retry click. The capture has one turn POST and one zero-ms saved projection with zero model calls. Its normal worker made two Jev calls and one writer call. The pre-disconnect ledger covers **97.48%**, and the reload lost the browser marks. This row qualifies recovery and remains separate from completed POST coverage. [Interruption, recovered turn and cutover receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365662663)

#### Current Plan interruption and recovery

On `ba360d4f6ac`, a signed-in source-required Plan turn was reloaded after its durable turn was visible and the reply was still running. The reloaded conversation opened the same durable turn and cited passage without a Retry click. The quoted line was visible in the source reader. The bounded log joins one POST to the durable turn. Its worker trace has three Jev attempts and four model calls. A separate `replay` trace for the same durable turn has zero model calls, zero recorded elapsed milliseconds and no correlated turn POST. The zero mark measures the replay trace envelope and leaves the full recovery GET duration unknown. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47084212160) · [Joined interruption evidence](evidence/live-plan-interruption-ba360d4f6ac.json) · [Durable projection owner](../../apps/live_control_server/services/agent_turn_service.py)

On the host POST clock, the browser disconnected at **8.705 s** and the last ASGI body was at **8.709 s**. The detached worker dispatched its third Jev at **21.310 s**, reached verified writer-ready at **31.003 s**, and durably completed at **42.326 s**. Named intervals cover **99.14%** through disconnect and **97.77%** through durable completion. The two largest detached gaps were **395.6 ms** between source selection and batch-closure entry, and **302.0 ms** between the Graph-need transition and the page-catalog append. The primary retained all **80 spans, 59 work intervals and 44 App operations**. These are gaps within the recorded worker, distinct from browser recovery. Reload retired the browser Send clock and left the final history receipt unjoined. [Batch closure](../../apps/live_control_server/services/native_retrieval_runtime.py) · [Plan orchestration](../../apps/live_control_server/services/plan_jev_harness.py)

Ten successful same-turn activity GETs started after disconnect and before durable completion, with **120 SELECT tags and 30 commits**. Activity GET intervals intersected **10.070 s** of the detached worker's window. This separate workload can coexist with recovery. The capture leaves its effect on worker progress unmeasured.

Build, Plan and Play now retain the browser history entry key, time origin and Send offset in the existing pending request envelope. A reload of that history entry uses the checkpoint to place newly observed history reads and the saved DOM on the original browser-relative timeline. The diagnostic record requires the exact saved-turn idempotency key and surface, and the conversation when it was known at Send. Prior-page intermediate marks remain unavailable. Browsers without the entry key or clock observation still recover the product request. The checkpoint stays local to the existing recovery envelope, which supplies the unchanged request to the server. Recovery uses the existing history receipt and adds no storage operation or network call. [Browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Ordinary conversation owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

The first signed-in production check on `270aff67baa` reloaded an admitted Plan source turn while it was running. The reply appeared under the same durable turn after reload, and the first Full document citation reopened the recap with quoted support. The matched original POST disconnected at **3.451 s**, first Jev dispatched at **2.225 s**, and the detached worker reached writer-ready at **27.516 s** and durably completed at **36.875 s**, all on the POST clock. The replay record contained zero model calls. The loaded browser entry asset matched the deployed bundle, and the context trace diagnostics rendered. **The browser reply timing section was absent.** Its original Send-to-saved duration and exact recovery GET receipt remain unobserved. An isolated page in the same managed browser confirmed that its reload exposes both the browser navigation timing and the same history entry key. That page does not establish which condition prevented Buddy from restoring the checkpoint. [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47098695382) · [Retained live check](evidence/live-plan-reload-timing-270aff67baa.json)

Two isolated recovery cases reproduced the missing timing panel while the reply still recovered. A history push during startup changes the current entry before the timing observer resumes. The browser keeps the reloaded entry on its document activation. An unrelated pending Ask also prevented the previous singleton check from selecting the clock. Recovery now qualifies each checkpoint against the activation entry before selecting a unique match. The existing idempotency and conversation checks still guard saved reply publication. These cases identify conditions that can hide the timing record. The first production capture did not retain the checkpoint decision. [Shared browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Plan recovery regression cases](../../apps/live-control-ui/src/planSurface/WorldPlanAgentConversation.worldHistory.test.tsx)

On deployed `7a1e08b7189`, an ordinary signed-in Plan source turn was reloaded after admission while the reply was running. The same durable reply and its quoted recap citation reopened without a retry click. The replay trace recorded zero model calls. The browser joined original Send to both first usable and saved DOM at **52.767 s**. All **11** browser recovery GET receipts joined to host records. The original POST disconnected at **3.301 s**. First Jev dispatched at **2.249 s**, verified writer-ready was **24.283 s**, and the detached worker durably completed at **35.893 s** on the POST clock. The recovered browser record had no pre-reload dispatch, context-ready or terminal-stream mark. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47101316139) · [Correlated recovery receipts](evidence/live-plan-joined-reload-7a1e08b7189.json)

Refresh 6 published the saved reply. Its active-message GET started **16.263 s after durable completion** on the same host clock. The browser started the fifth and sixth polls **24.000 s apart**, consistent with the pending-Ask recovery backoff. The publishing GET took **349.2 ms** to browser headers, including **291.9 ms** from server ingress to headers. In that server span, principal lookup and hosted World access took **76.0 ms** and **127.2 ms**. Route scope took **37.2 ms** and the active-message App read took **48.6 ms**. The browser marked saved DOM **5.8 ms after headers**. Its full-history receipt read ran in parallel with render and returned headers **685.8 ms after the saved DOM**.

The 11 causal request and header bounds put POST ingress at **265.5–313.0 ms** after browser Send, conditional on stable clock rates during this capture. Under that alignment, durable completion preceded saved DOM by **16.561–16.609 s**. The **16.263 s** same-host wait needs no browser-to-host clock alignment. Individual network legs and pre-reload browser work remain unresolved. [Browser backoff and history publication](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [Per-request clock bounds and App work](evidence/live-plan-joined-reload-7a1e08b7189.json)

On page exit, the shared browser timing owner can record the pending Send's observed phases, preparation intervals and page-exit mark in one tab-scoped session slot per surface. An exact reload match still requires the original pending Send's history entry, browser time origin, turn and surface scope. Saved reply publication still verifies the durable turn's correlation. An unreadable snapshot leaves the original checkpoint available, and open intervals keep an unobserved end. The snapshot contains timing and allowlisted receipt identities and is separate from the exact recovery envelope. Its tab-session write runs at page exit. The ordinary turn POST, App, Core, and providers receive no additional work. Prior-page history refreshes remain a separate observation boundary. [Shared browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts)

A local Chromium component comparison retained seven synthetic Send steps and one dispatch mark. In **30 alternating pairs of 2,000 iterations per arm**, snapshot serialization and the tab-session write added median **7.68 μs** per invocation, with paired batch averages spanning **6.40–10.65 μs**. The sample snapshot was **964 UTF-8 bytes**. These are batch averages for an isolated write. The comparison excludes renderer shutdown, page load and the ordinary recovery path. [Component samples](evidence/browser-reload-snapshot-cost.json)

#### Pre-reload browser timing in production

On deployed `3f5a64a2c3e`, an ordinary signed-in Plan recap Ask was visible as running before reload. Its recovered Diagnostics kept **six Send preparation steps**, dispatch at **209.8 ms**, page exit at **4,269.4 ms**, and first usable and saved render at **55,456.6 ms** from the original Send. The exact committed-revision read receipt joined. That request ran **3.7–207.0 ms** on the browser clock and took **157.0 ms** from host ingress to headers. The browser span includes the remaining transport and scheduling time. The same saved turn reopened without Retry. Its citation reopened the recap introduction exactly, and the reply reported that the result lacked supporting event details. This proves the timing join and citation reopen for a partial retrieval result. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47117551724) · [Browser and host receipts](evidence/live-plan-reload-snapshot-3f5a64a2c3e.json)

On the POST clock, first Jev dispatched at **2,566.9 ms**, the browser disconnected at **4,026.1 ms**, and the detached worker finished at **34,857.8 ms** after **three Jev attempts**. Verified writer-ready was at **26,679.1 ms**. The separate recovery projection had zero model calls. All **11** browser history receipt IDs joined. One earlier full-history read was aborted before its response headers were observed, so its browser end and ID remain missing. The publishing GET began **20,167.6 ms** after durable completion on the host clock. Twelve committed-revision and history joins bound POST ingress to **252.2–298.1 ms** from browser Send, conditional on stable clock rates. That bounds durable completion to saved render at **20,300.7–20,346.6 ms**. Browser context-ready, terminal-stream receipt, and reply validation remained unobserved in the interrupted document. [Exact timing joins and exclusions](evidence/live-plan-reload-snapshot-3f5a64a2c3e.json)

The first post-reload history request began **5,006.3 ms** after page exit on the recovered browser timeline. The split among navigation, application startup, and the first recovery refresh remains open. [Browser timeline](evidence/live-plan-reload-snapshot-3f5a64a2c3e.json)

#### Plan source batch closure

The shared batch-closure helper now records separate intervals for the existing claimed-turn snapshot and the host proof of successful selected reads. It records waits of at least **0.1 ms** on the existing claim lock while taking the snapshot or entering App for the closure. Any snapshot lock wait is nested in the snapshot interval. The App write still revalidates the proof under its own lock and keeps its own timing row. A proof that requires more review can produce a host proof interval with no closure write. These marks add no App, Core, or provider requests. [Shared closure owner](../../apps/live_control_server/services/native_retrieval_runtime.py)

On `6b03ecc1821`, a signed-in Plan source turn took **89.2 ms** from the end of source selection at **21,303.8 ms** to App closure entry at **21,393.0 ms** on the POST clock. The claimed-turn snapshot took **66.1 ms** and the host proof took **22.8 ms**, with **0.3 ms** between named rows. No claim-lock wait met the **0.1 ms** recording threshold. The separate App closure took **204.9 ms**. The trace retained all 80 spans, 62 work intervals, 44 App operations and three Jev attempts. These marks explain the measured handoff in this source turn. The **395.6 ms** in the interrupted capture remains unassigned in that capture. [Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47087639864) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47087998152) · [Joined evidence](evidence/live-plan-batch-closure-6b03ecc1821.json)

The verified writer packet was ready **27.920 s** after server ingress. The browser recorded dispatch at **221.9 ms**, terminal receipt at **42.463 s**, and saved render at **42.829 s** from Send. The answer reported partial retrieval. The same durable reply and cited passage reopened after reload, and the quoted sentence was visible in the source reader.

#### Locked App batch closure

In a retained signed-in Build source turn on `74592964f94`, App's `conclude_native_read_batch` took **1,058.3 ms**. The existing counter durations summed to **808.7 ms** and can overlap. Their sum leaves at least **249.6 ms** outside the counted work at the recorder's displayed precision. The operation recorded four connections, 24 SELECT tags, two mutation tags and one explicit commit. [Baseline operation and receipt hashes](evidence/live-build-locked-batch-baseline-74592964f94.json)

The locked closure path now records the existing producer's Turn owner binding and proof of successful selected reads. Pending Build also records its access-scope construction, both current-access callbacks and the Rules closure gate. A replayed closure still verifies its identity and returns before repeating the selected-read proof. Failures end their own intervals at the existing refusal boundary. App child intervals use the existing bounded primary and companion records, separately from the host-side snapshot and closure proof above. Nested driver and validation measures need an interval union. [Closure producer](../../src/application_state/agent_conversation/native_batch_completion.py) · [Locked App owner](../../src/application_state/agent_conversation/service.py)

On `0e273269450`, ordinary signed-in Build answered from the Longmont C2 Session 3 recap. The locked App close ran from **22,077.3 to 23,486.4 ms** on the POST clock. All **44 child intervals** joined across the primary and companion receipts. Their union covers **1,372.0 of 1,409.1 ms (97.37%)**, with **37.1 ms** unassigned. The App row counted four connections, 24 SELECT tags, two mutation tags and one explicit commit. The earlier host closure proof took **151.3 ms** in a separate interval. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47123726562) · [Joined evidence and interval partition](evidence/live-build-locked-batch-closure-0e273269450.json)

| Locked App work | Time | Recorded overlap |
| --- | ---: | --- |
| Turn decoding and validation | 242.5 ms | None |
| Execution validation, two calls | 385.2 ms | None |
| Producer Turn owner binding | 243.6 ms | None |
| App selected-read proof | 28.1 ms | None |
| Current-access checks, two calls | 97.6 ms | 96.7 ms of connection or SELECT time |
| Rules closure gate | 33.9 ms | 32.8 ms of SELECT time |
| Write and readback | 129.1 ms | 127.5 ms of locked load, SQL, or both |
| Commit | 19.2 ms | None |

The three Turn and execution checks accounted for **871.3 ms** of disjoint time, or **61.8%** of the close. Check locked revision, authority and Rules identity before reusing any of that work. The earlier **249.6 ms** lower bound still belongs to its own trace. This capture identifies the largest measured costs in the new turn and cannot establish a timing improvement. [Retained baseline](evidence/live-build-locked-batch-baseline-74592964f94.json)

The browser recorded **6.2 ms** to dispatch, **39.357 s** to first usable render, and **48.374 s** to saved render. On the separate server clock, the first of four Jev attempts started at **2.260 s**, with verified writer-ready at **34.485 s** and local writer dispatch at **35.459 s**. After reload the same durable reply and first full-document citation reopened, and the quoted sentence was visible. The browser check verified the source and displayed text. An independent byte and digest comparison remains unavailable for this witness. [Browser and host marks](evidence/live-build-locked-batch-closure-0e273269450.json)

#### After removing the second locked owner proof

#5753 reused the receipt and execution proved inside the same locked Build transaction. The two execution validation scopes that remain cover pending owner admission and the new suffix. The selected-read proof, current-access checks, Rules gate and commit keep their original boundaries. [Decision and reasons for retention](../Design/DECISION-action-and-retrieval.md#locked-selected-source-batch-closure) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5753#issuecomment-7381588627)

The fixed-response writer-off pair matched the complete **6,746-byte** writer request, five Jev calls, one source-batch close, and **22 SELECT tags, two mutations and one commit** in that close. Dispatch to first Jev transport entry was **318.9 / 305.7 ms** and dispatch to verified writer-ready was **1,708.0 / 1,575.9 ms**, parent then candidate. The close recorded **15.076 / 13.660 ms** and one extra owner binding in the parent only. A separate ordinary Stafl fixture matched prepared requests, source ballots, reopened citation content and excerpt SHA-256. Recovery passed after interruption following both the grant and the observation. These short fixtures establish work reduction and exact output. The single timing pair has no production effect estimate. [Writer-off receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5753#issuecomment-7381765149) · [Citation and recovery receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5753#issuecomment-7381633331)

On the deployed `67a238e954a` image, the ordinary signed-in Build recap turn closed one batch in **968.338 ms**. All **43** child intervals joined and covered **947.854 ms**, leaving **20.484 ms** unassigned. The trace retained the two current-access checks, Rules gate, exact selected-read proof and commit. It recorded zero second owner bindings, four connections, 24 SELECT tags, two mutation tags and one explicit commit. The old turn spent **1,409.122 ms** in the corresponding close. These separate production samples exercised four Jev calls each with independently generated decisions and different runtime conditions. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47131516885) · [Exact receipts](evidence/live-build-batch-owner-reuse-67a238e954a.json)

The first Jev transport entered **2.202 s** after POST ingress and verified writer-ready followed at **33.172 s**. The separate browser clock measured **6.6 ms** to dispatch, **39.600 s** to first usable reply, and **51.201 s** to saved render. The saved reply and first full-document citation reopened after reload and the source displayed the supporting sentence. The browser witness establishes that reopen and leaves byte comparison to the fixed-input fixture. The earlier live turn saved in **48.374 s**. [Earlier live data](evidence/live-build-locked-batch-closure-0e273269450.json)

## Production matrix after shared source instrumentation

In the historical Build source capture on this release, Jev dispatch-to-headers covered **2.541 s** of the **75.795 s** before writer-ready. Named App intervals covered **47.846 s**, and **10.829 s** of the pre-writer window fell outside the retained timed intervals. The cap omitted 17 ordinary spans. Treat this as coverage evidence for that revision. [Instrumentation and deployment](https://github.com/Drakosfire/DungeonMindBuddy/pull/5528)

The seven signed-in turns below ran through ordinary Buddy Send on `6eddc28622b5298f8157dc3f634e8c8dee4c44c9`, registry digest `sha256:3894b76c228ae165ab9fb3f46f6da2669b3f69823dfab6a81f8c70ec1413104f`. Each surface used its saved work. The source-required turns asked the same question about the original Longmont Session 3 recap. All six replies reopened after reload under the same durable turn; the three source-required citations reopened and displayed the supporting sentence. This was a browser reopen check. The captured evidence does not include independent byte and digest comparison. Build and Play linked the full document. Plan linked the named recap passage. Build reported partial retrieval. [Image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46927821279) · [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46928413342) · [Build live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5528#issuecomment-7352575511)

Each browser column is milliseconds from that browser's Send handler. First visible and saved refer to observations before paint. The server offsets below use a separate clock. A dash denotes an unobserved marker. The interrupted browser lost its timing marks when reloaded.

| Ordinary case | Dispatch | Context ready received | First usable DOM | Terminal received | Reply validated | Saved DOM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build saved page | 7.0 | 7,562.0 | 10,621.6 | 12,335.2 | 12,336.3 | 12,844.5 |
| Build source | 9.7 | 68,902 | 81,234 | 103,229 | 103,232 | 103,081 |
| Plan saved page | 232.6 | — | 13,434.9 | 13,005.7 | 13,006.7 | 13,434.9 |
| Plan source | 236.2 | — | 41,684.5 | 41,298.8 | 41,300.7 | 41,684.5 |
| Play saved scene | 3.7 | — | 16,913.3 | 16,345.1 | 16,346.5 | 16,913.3 |
| Play source | 3.8 | — | 48,202.9 | — | — | 48,202.9 |
| Play reload during delivery | — | — | — | — | — | — |

Build source rendered the saved reply before the original terminal mark. Play source rendered a saved reply while terminal receipt and validation stayed unobserved. The durable history and POST response can reach the UI separately. This capture leaves the exact delivery path for the missing Play marks unresolved. A first Plan control attempt also stayed at “Getting things ready” after Send following a new-conversation click. Its draft remained visible and no corresponding terminal trace was found in the bounded log check. A fresh control after history settled completed. The stall has no correlated trace or proven cause. [Browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Conversation send and recovery owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

The interrupted Play browser reloaded while the accepted turn had no assistant reply. The recovery panel initially showed the saved request; the same durable turn then rendered a successful reply without a Retry click. The host retained one live attempt with three Jev calls and one writer call, plus one zero-ms durable replay with no provider dispatch. This verifies browser delivery interruption and saved-history recovery. The server continued to completion.

### Correlated server ledger

Offsets are milliseconds since the turn trace started inside the route. Add `agent-trace-` to each trace suffix to find the allowlisted server record. The durable turn ID correlates the browser card. Writer dispatch is transport entry. The reported model token totals include Jev and the writer. Prices were unavailable for these calls.

| Case | Trace suffix | Durable turn ID | First Jev | Jev calls | Writer ready | Writer dispatch | Reply captured | Durable completion |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build saved page | `f2423e4b3bbd` | `fea6631c-e6b5-470a-9ef9-04084a18308f` | 2,389.0 | 2 | 8,084.0 | 8,458.7 | 11,122.3 | 11,911.3 |
| Build source | `fd7aa3282778` | `a6dd7faa-93a2-4a02-9c4e-87677af6ef8e` | 3,046.0 | 5 | 75,794.7 | 77,555.4 | 86,957.2 | 101,452.8 |
| Plan saved page | `5281b1b3aa12` | `a43fdf6d-3daf-4e41-b71e-a1e9848ffd2d` | 2,307.0 | 2 | 8,381.5 | 8,855.1 | 11,194.4 | 12,393.2 |
| Plan source | `0b726280fb56` | `db4fa909-b852-4f76-a4ee-c055d05b9e26` | 2,555.3 | 3 | 30,603.8 | 32,754.9 | 37,004.7 | 40,440.5 |
| Play saved scene | `c594519b89da` | `d5e21cdb-bcb4-4cc3-ba63-8bcbf801438f` | 2,117.1 | 2 | 11,277.3 | 11,883.9 | 13,830.8 | 15,967.0 |
| Play source | `a2c08b59cd27` | `f99d6133-de04-4fe2-99f6-e61a5d5744f0` | 2,457.3 | 3 | 31,688.9 | 34,230.2 | 39,977.9 | 46,373.8 |
| Play reload during delivery | `ff91d1ef3bba` | `922167a7-738a-4733-87b9-2f242b19c53e` | 2,374.5 | 3 | 27,862.1 | 29,117.3 | 35,619.9 | 40,950.1 |

The next columns partition the server window through writer-ready. First take the union of named App intervals, then add disjoint Jev dispatch-to-headers time. **Other timed** adds only previously uncovered parts of retained host phases, retrieval-work intervals, and Jev headers-to-body intervals. Runtime-dispatch and admission umbrellas are excluded. The remaining column is time outside those windows. Timed envelopes can still contain work without its own mark. Read-only transactions contribute to the driver commit count, and driver tags do not establish the database's scan work.

| Case | App union, ms | Jev wire, ms | Other timed, ms | Outside timed windows, ms | App rows | SELECT / mutation / commit | Spans retained | Reported tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Build saved page | 5,804.2 | 730.8 | 786.7 | 762.3 | 18 | 251 / 28 / 28 | 25/25 | 3,395 |
| Build source | 47,845.5 | 2,540.8 | 14,579.6 | 10,828.8 | 44 | 761 / 69 / 72 | 35/52 | 62,205 |
| Plan saved page | 5,675.8 | 1,119.9 | 539.2 | 1,046.6 | 17 | 189 / 26 / 31 | 26/26 | 9,285 |
| Plan source | 20,156.1 | 1,249.5 | 4,931.2 | 4,267.0 | 39 | 390 / 51 / 56 | 39/39 | 31,057 |
| Play saved scene | 5,389.2 | 668.3 | 4,412.1 | 807.7 | 19 | 262 / 37 / 32 | 37/37 | 18,189 |
| Play source | 21,150.6 | 1,122.0 | 7,768.1 | 1,648.2 | 39 | 528 / 64 / 55 | 42/42 | 53,686 |
| Play reload during delivery | 18,731.3 | 1,178.9 | 6,398.4 | 1,553.5 | 41 | 536 / 64 / 57 | 42/42 | 54,950 |

All Jev attempts and all named App and retrieval-work rows survived. App counts are for the full turn. Their intervals include nested statement times, decoding and validation, write/readback, and explicit commits. Omitting 17 ordinary spans makes the Build source timed coverage incomplete. The remaining interval on Plan source survives full retention, so trace retention alone cannot explain it. These are single live observations with different passage offers, graph work, packet sizes, and model outputs. They do not isolate the effect of a runtime change or quantify any speedup.

### Source and Graph ownership

| Case | Selected-source windows | Grant groups | Materialization windows | Materialization time, cumulative |
| --- | ---: | ---: | ---: | ---: |
| All three saved-work controls | 0 | 0 | 0 | 0 ms |
| Build source | 1 | 2 | 3 | 1,946.5 ms |
| Plan source | 1 | 2 | 3 | 1,647.6 ms |
| Play source | 2 | 4 | 3 | 3,342.4 ms |
| Play reload during delivery | 2 | 3 | 4 | 2,268.5 ms |

Grant and materialization counts are measured calls to the instrumented boundaries. Multiple grants can occur in one selection. The materialization windows can include authority checks and cannot be added to the enclosing selection or App unions. The Build selection (25,330.0–41,703.2 ms) included 1,421.1 ms of selection validation, two grants, three materializations, and five App progress records. The named App union within this window was 12,915 ms. Validation, grant and materialization windows covered another 9,106 ms, including 5,712 ms overlapping App. The combined coverage left just 64 ms. The wider third-body to fourth-dispatch gap was 17,060.7–49,439.5 ms, including the pass around selection and 3,043 ms of settled offer projection after selection. [Shared source boundary](../../apps/live_control_server/services/corpus_source_navigation.py)

The saved Build and Plan controls have complete retention with no recorded native Graph projection or source materialization. Build still authorized the source-scope decision. Play did record source authority, two existing source-preparation App rows, and a Graph projection, entity search, complete entity read and match catalog. Its source authority spanned 3,273.0–3,922.9 ms and the statement-query envelope ran 3,923.0–6,365.4 ms, between the first Jev response body at 2,703.8 ms and second dispatch at 8,410.6 ms. The reply used the current Run scene and no fresh source body materialization was recorded. The trace establishes that this control went through Graph preparation. It has no explicit skip or routing reason. [Shared preparation and runtime dispatch](../../apps/live_control_server/services/agent_turn_service.py)

This matrix verifies the shared source instrumentation, saved replies, and delivery interruption recovery on `6eddc28622`. On that image, browser Send preparation in Plan, missing Play terminal marks, hosted ingress and authentication, pre-acceptance history and receipt work, and saved-history hydration remained open. The matrix provides single-run timing observations. Hosted trace overhead needs paired evidence.

### Opening history and hosted HTTP boundaries

On `6f0c25ac18`, three ordinary continuations reopened their saved replies. Build's opening dialogue read took **522.5 ms**, Plan's canonical history read **407.7 ms**, and Play's **451.0 ms**. Each read issued four driver SELECTs and one explicit commit. Admission receipt preparation followed the read and took **20.3 ms**, **98.0 ms**, and **20.0 ms**, respectively. All six intervals ended before App acceptance. The three trace receipts include first Jev and saved-render offsets, with separate server and browser origins. [Production image and correlated receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5538#issuecomment-7353208890)

The hosted turn POST attaches an HTTP timing record to the existing request log. Its monotonic origin is ASGI entry. The route reserves the internal trace ID before the worker starts, so HTTP exit can precede worker start and both records can still join. Add a turn trace offset to the retained trace's `http_start_to_turn_trace_ms` to place it on the same server axis as hosted principal lookup, write-origin check, World selectors, World access, route entry, stream preflight authorization, response headers, and final response-body handoff. A denial before the route can leave only the HTTP record. The body handoff mark describes the last ASGI send and leaves browser receipt to the browser clock. [HTTP observation](../../apps/live_control_server/main.py) · [Hosted authorization](../../apps/live_control_server/services/hosted_auth.py) · [Turn route](../../apps/live_control_server/routes/agent.py)

On deployed `36ba65837c`, the ordinary signed-in Plan control joined `agent-trace-6e276a1a4201` to the hosted request receipt. Principal resolution took **40.7 ms**, World access **41.5 ms**, and stream preflight authorization **22.2 ms**. From ASGI entry, headers were ready at **129.9 ms**, the turn worker began at **131.9 ms**, and first Jev dispatched at **3,049.9 ms**. The worker's route authorization took another **13.3 ms**. The opening canonical history read took **574.2 ms**, followed by receipt preparation and App acceptance. Durable completion occurred at **14,258.8 ms**, followed **103.1 ms** later by the final body handoff. The ASGI disconnect notification followed handoff by **0.2 ms**. This was a completed response. [Joined live trace, full offsets, and release receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5542#issuecomment-7353520540)

On the independent browser clock, this Plan turn spent **272.4 ms** before dispatch and **415.4 ms** between validation and the saved DOM mark. Ordinary Plan Send requests the committed revision before dispatch. Its contribution and the contribution of reply-history hydration remain unmeasured. The reply reopened under the same durable turn. [Browser receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5542#issuecomment-7353520540) · [Plan Send and recovery owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

Browser Send preparation uses the same send clock and saved-turn join as the browser reply marks. The diagnostics record working-context capture on Build and Plan where used, Plan's optional conversation start, committed-revision verification and authoring binding, and exact recovery-request storage on all three surfaces. Recovery-request timing includes serialization, applicable pending-slot wait, write, and readback. Intervals describe elapsed work at their owning call boundaries, including any waits inside those calls. The time between intervals and before dispatch remains visible by subtraction on the browser clock. [Browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Send paths](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

### Browser Send preparation in production

The three ordinary signed-in continuations on `0cbdd576d2` gave each preparation interval below. The table uses milliseconds from Enter. A dash marks an absent operation. All three saves reopened under their original durable turn IDs, and each turn joined its complete hosted HTTP and turn traces. Build and Play returned the requested headings or scene title. Plan returned the named heading instead of the preceding heading in the saved Plan. This is a successful timing and delivery capture with a failed grounded-answer check. [Production image and correlated receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933)

| Surface | Working context | Committed revision | Authoring binding | Recovery request | Dispatch | Unallocated before dispatch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build | 0.2–4.2 | — | — | 4.2–7.6 | 8.3 | 0.9 |
| Plan | 0.3–3.5 | 3.6–544.7 | 544.7–546.1 | 546.2–546.2 | 546.9 | 1.2 |
| Play | — | — | — | 0.1–2.7 | 2.9 | 0.3 |

The Plan revision step accounted for **541.1 ms of 546.9 ms** before dispatch in this sample. It includes the API round trip and browser verification on return. The capture leaves their separate costs open. Each turn used an existing conversation, so conversation setup was absent. Plan recovery storage finished below the report's 0.1 ms display resolution. The figures describe three live observations with distinct saved anchors and provider work. The Play trace still recorded a **1,332 ms** Graph statement query. [Browser and server offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933)

#### Production Plan committed revision

The current committed-revision GET carries an opaque receipt that joins it to the browser's request row. The browser records response body and JSON after successful headers and measures verification of the revision and selected target separately. The numbered revision route stays outside this observer. [Browser timing](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Committed revision route](../../apps/live_control_server/routes/workspace_documents.py)

On `26b70367a6`, an ordinary signed-in source turn sent from a saved Plan reopened its reply and supporting recap passage after reload under durable turn `643d5bb5-99d9-45a3-ba9a-32872c78a8ed`. The browser marked the revision GET from **3.2 to 390.3 ms** after Send, followed by **0.4 ms** for body and JSON and **0.1 ms** for verification. The authoring binding took **1.4 ms**, recovery request storage **0.1 ms**, and dispatch followed at **393.1 ms**. The GET took **334.6 ms** from hosted ingress to headers and returned **1,743 bytes**. The **52.5 ms** difference between the two request durations remains unassigned across the browser, proxy, transport, and host boundaries. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46978690041) · [Joined browser and server receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5588#issuecomment-7359984066)

| Hosted GET boundary | Elapsed, ms | App connections / SELECT tags / commits |
| --- | ---: | ---: |
| Principal resolution | 67.7 | Unattributed |
| Hosted World access | 140.6 | See nested check |
| Document and World check, nested | 135.6 | 4 / 11 / 3 |
| Current committed revision | 92.4 | 3 / 6 / 2 |
| Bind revision to authorized World | 28.5 | 1 / 4 / 1 |
| Response projection | Below 0.1 | None measured |
| Handler return to headers | 2.3 | None measured |

The three App scopes recorded **188.5 ms** in connection calls and zero mutation tags. The document and World check sits inside hosted World access. The counters establish driver work, with database row visits still unknown. The browser and host use separate clocks. [Hosted phase and driver receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5588#issuecomment-7359984066)

First Jev dispatched at **3,294.3 ms** on the POST's ASGI clock. Three Jev requests spent **1,413.7 ms** between dispatch and headers. Writer-ready was **29,482.1 ms**, durable completion **39,562.4 ms**, and body handoff **39,932.0 ms**. The browser recorded **14 active-message invocations** and retained eight, all with hosted joins. The final active-message response supplied the first usable and saved frame at **40,392.6 ms**. The original terminal response arrived at **40,462.9 ms**. The final exact full-history GET started **6.4 ms** before the saved frame. The browser retired the refresh before observing the GET's end or ID. The Plan turn recorded no Build retry-context request. [POST and history receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5588#issuecomment-7359984066)

## Evidence and clocks

The first reconstruction uses the ordinary signed-in Build turn at `5ef3400eac`, server trace `agent-trace-c1fa80b7b1d9`. All 42 named App rows, 18 retrieval-work rows, five Jev attempts, and 41 ordinary spans survived retention. The browser trace joined to the same turn through the first Jev attempt. Use each clock for differences within that process. The receipt supplies identity correlation. It lacks a measured browser/server clock offset and uncertainty for this turn. The prior signed-in matrix supplies cross-surface coverage and failure controls. [Build receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180) · [Cross-surface receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Browser marker | Time from Send |
| --- | ---: |
| Request dispatch | 13.9 ms |
| Build context-ready notification | 80.019 s |
| First usable reply in the DOM | 93.151 s |
| Terminal response received | 104.766 s |
| Saved reply in the DOM | 106.452 s |

The browser mark samples the reply DOM before paint. The saved reply and both source citations reopened after reload. The context-ready notification has its own delivery boundary. The verified writer-ready packet has a separate server marker after writer authorization. [Design and marker semantics](../Design/DECISION-action-and-retrieval.md#trace-the-whole-turn-from-send-to-visible-reply) · [Signed-in receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)

| Jev attempt and purpose | Wire dispatch | Response headers | App acknowledgement | Body consumed |
| --- | ---: | ---: | ---: | ---: |
| 1. Opening intent | 2,256.7 | 3,126.0 | 4,054.4 | 4,058.6 |
| 2. Source-scope decision | 5,891.7 | 6,309.1 | 6,767.1 | 6,769.7 |
| 3. First settled retrieval ballot | 14,477.2 | 14,945.4 | 15,414.3 | 15,415.9 |
| 4. Selected-source ballot | 37,668.4 | 38,233.2 | 38,867.0 | 38,868.5 |
| 5. Final writer evidence selection | 71,272.3 | 71,951.0 | 74,199.6 | 74,201.1 |

Offsets in the last table are milliseconds since the server trace started. The sum of dispatch-to-headers intervals is **2.998 s**. The headers-to-body window includes the existing App acknowledgement, which overlaps named App work. Writer offsets from the same server origin are **86.011 s** verified ready, **87.634 s** transport entry, **89.121 s** headers, **92.959 s** usable preview, **93.631 s** SDK result, **95.836 s** reply captured, and **103.496 s** durable completion. The trace ended at **103.507 s**. [Transport timing owner](../../apps/live_control_server/services/agent_turn_trace.py) · [Evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180)

## Exact ledger between Jev attempts 4 and 5

Read the rows top to bottom. They partition **38,868.5–71,272.3 ms** on the server clock. The settled retrieval pass spans **40,844.2–62,951.0 ms** and overlaps both named and unnamed rows. Counts in App rows are driver SELECTs, mutation-tagged statements and explicit root commits. Those counts include read-only commits. A SELECT tag alone gives no server scan count.

| Start–end, server ms | Elapsed ms | Observed boundary and purpose | SELECT / mutation / commit |
| --- | ---: | --- | ---: |
| 38,868.5–39,308.3 | 439.8 | From response body to recorded selection start. Host work remains unallocated. | Unknown |
| 39,308.3–40,753.3 | 1,445.0 | App records the acknowledged retrieval choice under its current claim. | 23 / 2 / 1 |
| 40,753.3–44,358.2 | 3,604.9 | Selection enters the settled pass 90.9 ms into this row. The next grant follows offer validation and direct-group preparation. The trace lacks their individual times. | Unknown |
| 44,358.2–46,043.2 | 1,685.0 | App grants the selected direct-source reads before I/O. | 23 / 2 / 1 |
| 46,043.2–49,652.5 | 3,609.3 | Direct-source grant to observation. Three article starts and outcomes are visible. Core read, World provenance checks, host verification, and progress recording share the interval. | Unknown |
| 49,652.5–51,597.2 | 1,944.7 | App settles the direct-source outcomes. | 23 / 2 / 1 |
| 51,597.2–52,692.3 | 1,095.1 | Completion progress and next-group staging occur on this call path. The trace records the elapsed gap. | Unknown |
| 52,692.3–54,870.4 | 2,178.1 | App grants the selected section reads. | 23 / 2 / 1 |
| 54,870.4–57,405.0 | 2,534.6 | Section grant to observation. Six reads are visible. Per-member authority, physical I/O, checking and progress remain undivided. | Unknown |
| 57,405.0–59,302.8 | 1,897.8 | App settles the exact section observations in order. | 23 / 2 / 1 |
| 59,302.8–59,440.0 | 137.2 | Section observation to closure start. Host work remains unallocated. | Unknown |
| 59,440.0–62,930.3 | 3,490.3 | App closes the successful final read batch. One full Turn decode and two execution validations are observed inside this operation. | 24 / 2 / 1 |
| 62,930.3–66,982.7 | 4,052.4 | Final 20.7 ms of the settled pass followed by 4,031.7 ms before writer-selection authorization. Catalog construction, stage and SDK request preparation are on the path. Their individual timings are absent at this revision. | Unknown |
| 66,982.7–69,761.8 | 2,779.1 | App authorizes the final evidence-selection request. | 25 / 2 / 1 |
| 69,761.8–69,774.1 | 12.3 | Transition to protected prompt capture. | Unknown |
| 69,774.1–69,938.1 | 164.0 | App records the exact prepared prompt. | 10 / 1 / 4 |
| 69,938.1–69,939.0 | 0.9 | Transition to the SDK entry acknowledgement. | Unknown |
| 69,939.0–71,262.3 | 1,323.3 | App acknowledges entry for the admitted request. | 23 / 2 / 1 |
| 71,262.3–71,272.3 | 10.0 | SDK entry acknowledgement to outbound Jev dispatch. | Unknown |

The source span named `native_source_materialization` totals **6.280 s across the turn**. It is cumulative and includes World checks on the call path. It cannot be added to the source windows or the settled pass. The exact source grants and settlements above come from the [shared source navigator](../../apps/live_control_server/services/corpus_source_navigation.py), the [Core source adapter](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py), and the [shared retrieval driver](../../apps/live_control_server/services/plan_jev_driver.py). The final ballot belongs to the [Build writer-selection driver](../../apps/live_control_server/services/build_jev_writer_selection.py) and its [ordinary harness](../../apps/live_control_server/services/build_jev_harness.py).

### Reconciliation on the current source path

The signed-in Build source turn on `51d76c0e846` joins the turn POST, all **23** successful activity GET receipts, the **172** direct-source App children and **215** named POST rows. The saved reply and supporting passage reopened. Its browser timing marks did not survive the reload, so the table below remains on the host clock. The [six-turn matrix](#ordered-production-turn-ledger) supplies intact browser marks on its own captures. [Joined Build ledger](evidence/live-build-source-turn-51d76c0e846.json) · [Production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5711#issuecomment-7373352917)

| POST interval | Elapsed | App union | Other POST only | Outside named POST | Activity GET overlap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ingress through final ASGI body | 99,851.800 ms | 64,299.035 ms | 33,660.385 ms | 1,892.380 ms | 47,053.000 ms |
| Ingress through first Jev dispatch | 1,962.200 ms | 1,208.000 ms | 609.863 ms | 144.337 ms | 0 ms |
| Fourth Jev body through fifth dispatch | 17,761.400 ms | 9,786.814 ms | 7,913.886 ms | 60.700 ms | 9,643.700 ms |
| Fifth Jev body through writer-selection dispatch | 8,860.500 ms | 7,063.700 ms | 521.318 ms | 1,275.482 ms | 4,948.900 ms |
| Verified writer-ready through durable completion | 17,130.400 ms | 11,576.000 ms | 5,533.300 ms | 21.100 ms | 9,920.000 ms |
| Durable completion through final ASGI body | 1,104.000 ms | 0 ms | 1,089.100 ms | 14.900 ms | 0 ms |

Named POST intervals cover **97.959 s of 99.852 s (98.10%)**. App union, other POST only and outside named POST sum to elapsed. App union includes overlap with other POST phases. The last column measures activity GETs independently and is excluded from that sum. The POST ledger retains **990 SELECT tags and 101 commits** in foreground App rows. Activity receipts accounted separately for **276 SELECT tags and 69 commits**. The activity GETs overlap **127.361 ms** of the uncovered POST intervals. The POST work and any contention in that overlap remain unmeasured. [Activity-stage breakdown](#hosted-live-activity-receipts)

The old **15.497 s outside named App rows** belonged to a five-attempt turn. The current fourth-to-fifth window precedes another retrieval ballot. Inside that window, the settled pass ran **44,032.0–55,447.8 ms**, including **1,132.0 ms** of source materialization and **3,431.8 ms** of offer projection on separately timed boundaries. Its pass-only envelope covers **259.5 ms** without a more specific retained POST row. The phase-matched boundary to the **writer-selection** ballot is now fifth-to-sixth. It contains **7.064 s** in named App work, **0.521 s** in other named POST work, and **1.275 s** outside named POST rows. These captures followed different decision and source paths. The elapsed differences do not isolate savings or reconstruct the historical unmeasured work.

The largest uncovered interval in the new capture runs **63,650.3–64,916.2 ms**. App had recorded the pending native selection, and the shared driver entered its next settled pass at the later endpoint. The call path can publish exclusion progress after recording the selection and then return through controller dispatch before advancing. The record cannot assign the **1,265.9 ms** to either operation. The primary retained **93 of 97 spans and 92 of 104 work rows**, so an omitted row may cover part of that gap. The first writer preview mark at **89.172 s** is server-side. Durable completion occurred at **98.748 s**. Verify browser timing separately before claiming the user saw either milestone at those offsets. [Selection acknowledgement](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Shared retrieval loop](../../apps/live_control_server/services/native_retrieval_runtime.py)

The shared controller records `controller_selection_post_append` after a fresh selection append, covering exclusion progress, gap capture when applicable and in-memory selection publication. The existing `controller_usage_capture` measures any usage recording, and `retrieval_round_completion` covers the driver's call accounting and round observer before the next pass. Compare these offsets with the selection and next-pass marks. Record any space between them and any omitted rows. The intervals add no App, Core or provider calls and share the existing bounded trace. The new marks cannot reconstruct the historical gap. [Controller](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Driver](../../apps/live_control_server/services/plan_jev_driver.py)

On `580b0fd7573`, a fresh ordinary signed-in Build turn on Stafl’s Chronology answered from the original Longmont Session 3 recap. The same durable reply reopened after reload. The first full-document citation displayed the quoted sentence. The complete primary retained 97 spans, 71 work intervals, 49 App operations, four Jev attempts and five model calls. [Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076500655) · [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076926859) · [Joined browser and host evidence](evidence/live-build-controller-handoff-580b0fd7573.json)

The selection append ended at **14,196.7 ms** and the next pass began at **14,228.4 ms** from POST ingress. Of those **31.7 ms**, **28.8 ms** were usage capture, **0.1 ms** were post-append work, and **2.8 ms** fell between named intervals. Round completion started and ended at the same recorded tenth of a millisecond. First Jev dispatched at **2.987 s**, verified writer-ready was at **29.142 s**, and durable completion was at **42.233 s** on this host clock. This turn had four Jev attempts. It did not reproduce the historical six-attempt turn’s 1.266 s gap.

On the browser clock, Send to dispatch was **5.9 ms**, first usable reply was **35.140 s**, saved render was **42.724 s**, and the terminal message arrived at **43.072 s**. Active-message refresh 15 published the saved reply before the terminal message. The browser preserved that refresh’s server receipt ID and omitted seven earlier refreshes. Both clocks stay in the evidence with their own origins.

### Where the named App time went

Both retained Build runs had nine nonoverlapping App rows between the fourth response body and the fifth dispatch. The rows had identical counts in the metric categories below. Amounts are cumulative seconds within the named App windows. A locked-load scope includes SELECTs and row transfer. The write/readback scope includes SQL and acknowledgement checks. A statement can mutate data and still have a SELECT command tag, as the execution-event suffix insert does. The driver timers include the round trip. [Storage measurement owner](../../src/application_state/storage_observation.py) · [Locked image and suffix write](../../src/application_state/agent_conversation/repository.py)

| Observed scope | Count in each run | `5ef3400eac`, s | `a7916d0835`, s |
| --- | ---: | ---: | ---: |
| Connection setup | 34 | 1.299 | 1.316 |
| Driver SELECT tag | 197 | 2.578 | 2.444 |
| Driver mutation tag | 17 | 0.068 | 0.092 |
| Locked load | 24 | 1.808 | 1.789 |
| Turn decode and validation | 8 | 4.075 | 3.887 |
| Execution validation | 13 | 3.444 | 3.805 |
| Write and readback | 8 | 0.301 | 0.279 |
| Explicit root commit | 12 | 0.269 | 0.651 |
| Named App wall time | 9 rows | 16.907 | 18.535 |
| Outside the named App rows | — | 15.497 | 12.991 |
| Fourth body to fifth dispatch | — | 32.404 | 31.526 |

The metric sum overstates measured coverage whenever scopes nest. Even if every metric were disjoint, subtracting their sum would still leave at least **3.06 s** and **4.27 s** unassigned *inside* the named App rows. These are lower bounds, separate from the time outside the rows. The baseline batch closure illustrates the owner sequence. It took **3.490 s** and recorded one Turn decode at **1.036 s** and two execution-validation calls totaling **0.822 s**. The service loads the owned turn, validates the pending execution, runs the closed producer, then validates the appended execution before persisting it. The next Build replay had the same counts and spent **2.158 s** on that operation. These timings establish where time accumulated in each capture. The replay does not isolate the effect of a code change. [Pending source operation](../../src/application_state/agent_conversation/service.py) · [Baseline production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5522#issuecomment-7346718180) · [Replay production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

### Direct-source batch settlement

The first live Build qualification counted **172 child intervals** in four direct-source App operations lasting **13.528 s**. Its **79,911-byte** primary log lost every child timestamp. When detail exceeds the primary ceiling, `dmb_agent_turn_app_storage_overflow` now carries displaced intervals in a single record of at most **16,000 UTF-8 bytes**. It uses the existing log sink and turn clock. The primary retention flag still describes the primary record. The companion reports whether its own expected operations and intervals fit. Join the two by trace ID and durable turn and attempt when present, then verify the zero-based `app_storage_index`, operation and outer timestamps. If the parent was also trimmed, the companion still supplies its operation and interval. A missing companion or an incomplete count leaves that time unqualified. [Live loss](https://github.com/Drakosfire/DungeonMindBuddy/pull/5707#issuecomment-7372302168) · [Retention owner](../../apps/live_control_server/services/agent_turn_trace.py)

A local component replay used retained source telemetry with a synthetic 172-child pressure shape. In **48 alternating pairs**, the primary log stayed byte-identical at **79,812 bytes** and the companion retained all 172 timestamps in **7,012 bytes**. Projecting and encoding the output through an in-memory logger increased median time by **0.320 ms**, with paired deltas from **+0.023 to +65.534 ms**. The full range includes the outlier. This comparison excludes disk and production contention. Sample SHA-256 `b566250f4d3a93841ca1368c91282feef18ca7c38ca5f1090dfda4a4ac231374`.


On deployed `51751128dbe`, a fresh signed-in Build turn saved and the same card reopened its supporting passage after reload. The **79,977-byte** primary record and **7,023-byte** companion matched by trace, durable turn, App index, operation and parent endpoints. The companion preserved all **172 child intervals**. The primary still reported incomplete retention for its own record. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47068079203) · [Live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5708#issuecomment-7372629744) · [Exact App intervals](evidence/direct-source-app-intervals-51751128dbe.json)

| Direct-source operation | Turn-clock interval, ms | One measured child, ms | Overlapping children, ms | Outside child coverage, ms |
| --- | --- | ---: | ---: | ---: |
| First grant | 27,765.872–31,127.740 | 1,420.575 | 1,848.349 | 92.944 |
| First observation | 33,348.814–35,601.648 | 897.619 | 1,299.751 | 55.464 |
| Second grant | 57,829.143–61,292.390 | 2,412.220 | 999.978 | 51.049 |
| Second observation | 61,750.542–65,641.721 | 1,318.467 | 2,481.387 | 91.325 |
| **Total** | **12,969.128 ms** | **6,048.881** | **6,629.465** | **290.782** |

The child union covers **97.76%** of these four App calls. Where only one measured child was active, execution validation accounted for **2,795.925 ms**, Turn decoding and validation for **2,228.440 ms**, SELECTs for **341.097 ms**, connection for **275.224 ms**, and commit acknowledgement for **234.501 ms**. The **6,629.465 ms** of overlap includes nested work and must be counted once. The interval export preserves every offset and outcome flag so an engineer can inspect which measurements overlap. The two live samples establish retention and location of work. They leave the effect of tracing under matched end-to-end conditions open.

The direct-source grant and observation now retain individual App timing intervals where one of the existing metrics runs. Each `storage_intervals` entry groups `[start_offset_ms, end_offset_ms, failed]` by the existing metric name, on the same monotonic turn clock as its parent. These child offsets resolve to **0.001 ms**. `storage_interval_count` records how many were observed, including any above the **192 per operation** collection bound or removed by the log byte ceiling. Aggregate counts remain when detail is trimmed. The shared Build, Plan and Play source path uses the same owner. Existing SQL, lock/load, decode, validation, write/readback, producer, and transaction measurements supply the timestamps. A commit interval includes the driver's database acknowledgement. The separate application acknowledgement operations still have their own outer timing.

Clip child intervals to the App operation, then use their union to calculate coverage and their intersections to calculate overlap. Report the uncovered interval separately. A storage interval can contain SQL and validation, so its full duration cannot be added to its children. The observer captures timing and fixed metric names only, with no additional reads, writes, or provider calls. [Storage observer](../../src/application_state/storage_observation.py) · [Trace projection](../../apps/live_control_server/services/agent_turn_trace.py)

A local component comparison ran **24 alternating pairs of 80 iterations** through 40 synthetic nested phases per operation. Capturing, projecting and encoding the child detail added a median **73.1 µs per operation**, with pair averages from **72.3 to 74.8 µs**. The standalone log payload grew from **896 to 1,933 bytes**. This comparison measures instrumentation on a fixed phase shape in memory. Retained sample SHA-256 `e57b56b177739b9f91b6f2d93ac0def0a85eaf2b1a9986f76095f767e7a14bf1`.

In Build trace `agent-trace-844b1e3994d9`, two `observe_native_direct_sources` calls took **19,750.0 ms** together. Even crediting all existing counter durations before removing overlap leaves at least **9,993.4 ms** outside the counters. The corresponding calls on `agent-trace-ea44795633c7` took **4,253.5 ms**, with a lower bound of **1,600.9 ms** outside the counters. Both totals are measured App callback windows. They do not include the physical Core source read.

The shared direct batch grant and observation time event production in App. Owner resolution and the two selection and authority resolutions have nested counters inside that producer. Pending Build also times its two existing access checks outside the producer on the same transaction. Plan and Play use their existing transaction authority and have no pending-access counter. The metrics apply to the batched direct-source entry points. A refused first access check skips the producer. A rejected durable grant can time the failed producer and skip the second access check. Statement, assertion, and other source paths retain their own boundaries. [App source event owner](../../src/application_state/agent_conversation/native_reads.py) · [Pending access owner](../../src/application_state/agent_conversation/service.py)

On deployed `a645275b78f`, the signed-in Build recap reply saved and reopened its Full document citation. Trace `agent-trace-7468e7859d39` joins durable turn `f110bb3a-2fa4-4e88-9e39-efcfd9a04d3f` to its **155.586 s** POST. The **79,826-byte** record retained all **75 App rows**, **82 of 103 spans**, and **93 of 108 work rows**. The named server interval union covers **99.26%** of the POST. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47058326053)

| App operation | Total | Event production | Owner inside event | Selection inside event | Authority inside event | Two access checks outside event |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First direct-source grant | 2,291.5 ms | 702.6 ms | 346.7 ms | 186.8 ms | 162.1 ms | 39.7 ms |
| First direct-source observation | 3,107.2 ms | 1,330.0 ms | 459.4 ms | 694.7 ms | 170.2 ms | 125.5 ms |
| Second direct-source grant | 2,465.0 ms | 987.0 ms | 304.5 ms | 224.0 ms | 447.7 ms | 373.4 ms |
| Second direct-source observation | 3,404.5 ms | 1,677.1 ms | 588.2 ms | 478.2 ms | 588.9 ms | 56.8 ms |

The two observation calls spent **3,007.1 ms** on event production, including **2,979.6 ms** across the three disjoint children. Access checks took **182.3 ms** outside the producer. The other **3,322.3 ms** in the two App operations includes already timed locked load, execution validation, write, and commit work. Those existing counters can nest, so the production sample gives no exclusive split of that remainder. The earlier **9,993.4 ms** lower bound stays with its original capture.

The pending transaction runs `pending_native_owner` before invoking the producer. The producer's owner resolution runs it again, and selection resolution reaches the same check through `native_retrieval.current_selection`. Each call reconstructs the Turn through JSON validation. Authority resolution separately decodes the prepared receipt and execution to rejoin the source settlement. The child timings measure these existing paths. They do not establish the savings from changing them. [Pending Turn owner](../../src/application_state/agent_conversation/build_pending_native.py) · [Selection owner](../../src/application_state/agent_conversation/native_retrieval.py) · [Prepared source authority](../../src/application_state/agent_conversation/build_source_free.py)

On the browser Send clock, dispatch was **6.6 ms**, the browser received the context-ready marker at **117.610 s**, first usable reply rendered at **134.372 s**, the terminal frame arrived at **155.732 s**, and the saved reply rendered at **156.954 s**. Server verified writer-ready was **126.651 s** from ASGI ingress. The browser and server values have different clock origins and the two ready markers describe different boundaries.

In **24 alternating local pairs of 5,000 iterations**, the six empty nested App scope invocations added a median **3.83 μs** per operation, with pair averages from **3.79 to 3.93 μs**. This isolates counter recording from actual settlement and log emission. The retained component sample SHA-256 is `f5e3883f103f247bf56accb0aa69608341523821b6464a7d54d3d9644617f4f3`.

## Deployed writer-selection timing

The signed-in Build replay at `a7916d0835`, trace `agent-trace-4762af38c58e`, saved its reply in **117.595 s** and reopened both citations. The verified writer packet was ready **85.688 s** from server trace start. The new marks account for **2,869.2 of 2,883.2 ms** between the end of the settled pass and the start of App authorization. This leaves **14.0 ms** in transitions between measured stages. The two live turns used the same question and variable provider output. [Deployment and correlated trace](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

| Phase before App authorization | Time in this replay |
| --- | ---: |
| Initialize writer selection | 2,701.6 ms |
| Stage the request | 4.2 ms |
| Prepare the SDK request | 80.8 ms |
| Host portion of authorization before App begins | 82.6 ms |
| Between measured stages | 14.0 ms |

The first catalog took **2.1 ms inside initialization**. All four catalog constructions took **5.9 ms** across the turn. Initialization still needs a split among the terminal proof, frozen opening request read, semantic state and question construction. App authorization, protected prompt capture and SDK-entry acknowledgement are separately bracketed in the receipt. The log retained all **33** work rows, **42** App rows and **5** Jev attempts. It retained **37 of 49** ordinary spans. [Phase offsets and retention](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

Two provider-free ordinary Build fixtures at `0aff42d9a4` timed the calls inside initialization. With an explicit Graph reference, the total was **0.489 ms**, including **0.120 ms** for the catalog and **0.208 ms** to reprove the native terminal state. The pending Build fixture with a settled native-source batch took **1.470 ms**, including **0.127 ms** for the catalog, **0.974 ms** for the terminal proof and **0.176 ms** to reopen the frozen opening request. The actual protected file read and verification took **0.169 ms inside that last interval**. These short local runs prove the measurement boundaries. Neither reproduced the production delay. On the live route the terminal proof and reopening of the protected prompt need separate timings before the 2.7 s can be assigned. [Writer selection owner](../../apps/live_control_server/services/build_jev_writer_selection.py) · [Frozen request lookup](../../apps/live_control_server/services/build_pending_app_pages.py) · [Protected file reader](../../apps/live_control_server/services/agent_prompt_evidence.py)

### Shared writer preparation in production

On healthy serving revision `1927770a93`, the ordinary signed-in Build control repeated the Longmont Session 3 recap question on the saved Stafl Chronology page. The reply reopened at durable turn `54c54087-c6ce-4e0a-8b3f-6cf29ce9c67c`, joined to host trace `agent-trace-b8fd61bc3234`. The full-document citation reopened and showed the supporting sentence. Independent citation byte and digest comparison was outside this capture. [Signed-in receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5547#issuecomment-7355025853) · [Exact image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46935608917/attempts/3) · [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46941418515/attempts/2)

The interval from settled writer evidence at **84,533.2 ms** to App writer authorization at **89,132.0 ms** took **4,598.8 ms** on the host trace clock. The union of the new writer-work intervals covers **4,593.4 ms**, leaving **5.4 ms**. Nested rows describe work inside their parent interval. [Shared writer](../../apps/live_control_server/services/plan_jev_writer.py)

| Work | Start–end on turn trace, ms | Elapsed, ms | Within |
| --- | ---: | ---: | --- |
| Packet composition | 84,537.4–85,808.0 | 1,270.6 | — |
| Evidence frame | 84,541.1–84,806.4 | 265.3 | Packet composition |
| Work frame | 84,806.5–85,550.4 | 743.9 | Packet composition |
| Output schema | 85,573.4–85,574.9 | 1.5 | Packet composition |
| Client setup | 85,808.4–88,511.6 | 2,703.2 | — |
| SDK preparation | 88,511.7–88,552.7 | 41.0 | — |
| Wire validation | 88,552.9–88,554.1 | 1.2 | — |
| Pre-App authorization | 88,554.3–89,131.7 | 577.4 | — |
| Input accounting | 88,555.5–88,572.2 | 16.7 | Pre-App authorization |
| Work commitment | 88,576.2–89,128.5 | 552.3 | Pre-App authorization |

App writer authorization then took **3,748.3 ms**. Verified writer-ready arrived at **93,858.3 ms** and transport dispatched at **96,328.2 ms**, with **1,266.1 ms** in the SDK-entry lifecycle operation and **1,203.2 ms** from its end to dispatch. The reply SDK returned at **100,042.2 ms**. Capture and completion took **2,545.9 ms** and **11,014.9 ms** respectively, with the same **42 SELECTs, four mutations and five commits** as the earlier sourced and saved-page Build samples. Completion still contains at least about **5.44 s** outside its finer App metrics. The client-setup envelope and the post-acknowledgement gap need their own splits before a cause can be assigned. [Writer owner](../../apps/live_control_server/services/plan_jev_writer.py) · [App metrics](../../src/application_state/storage_observation.py)

The host spent **53,571.1 ms** inside named App windows before writer-ready. Six Jev attempts had **2,751.5 ms** combined dispatch-to-headers time, starting with first dispatch at **2,180.2 ms**. Retained work and host intervals plus Jev headers-to-body covered another **31,830.1 ms** outside App and Jev wire, excluding the runtime dispatch and admission envelopes. **5,705.6 ms** remained outside all those intervals. The trace retained all **53 App rows, 63 work rows, and six Jev attempts**, plus **10 of 63 ordinary spans**. There were two selected-source passes and three materializations. Provider usage reported 97,930 tokens across seven calls and no price. The earlier Build source trace made five Jev calls and recorded a different evidence path. These timings qualify coverage of the new instrumentation. They do not isolate a latency change.

On the separate browser clock from Enter, dispatch occurred at **7.4 ms**, first usable reply at **99,890.9 ms**, saved reply at **115,691.2 ms**, and terminal receipt at **117,730.1 ms**. On the server, the trace started **127.1 ms** after ASGI entry and sampled elapsed time at **113,924 ms**. Final ASGI body handoff occurred at **117,629.0 ms** from ingress, leaving roughly **3.58 s** after the trace elapsed sample. That ceiling covers terminal trace projection and logging, response construction, stream handoff and ASGI send. It leaves their separate costs open. The browser rendered the saved reply about two seconds before receiving the terminal event. The history hydration path still needs a correlation to explain that delivery. [Hosted timing](../../apps/live_control_server/main.py) · [Stream handoff](../../apps/live_control_server/services/build_construction_stream.py) · [Browser delivery](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

#### Shared writer authorization through prompt capture

On `2e76c8bd75`, a source-required Build POST had **2,012.3 ms** between the App writer authorization ending at **103,436.2 ms** and prompt capture starting at **105,448.5 ms**, on the ASGI clock. No retained window crossed that interval. The shared call path prepares the exact writer request view, then the Rules runtime rebinds the current Turn owner and reloads the existing Rules ledger. The source path identifies candidates for the gap. The old capture cannot split their elapsed time. [Joined Build receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5598#issuecomment-7361117184)

The shared native writer measures the interval after App authorizes the writer and before prompt capture. The Rules authorization interval nests inside that window and records the existing App calls and driver counts. Owner binding and ledger reload are timed within Rules authorization. Subtract their union before attributing exclusive Rules time. These log-only marks follow the same production code on Build, Plan and Play, including when no Rules lookup was selected. [Shared writer](../../apps/live_control_server/services/plan_jev_writer.py) · [Rules authorization owner](../../apps/live_control_server/services/plan_jev_rules_runtime.py)

On deployed `a982088036`, the new marks survived on a source-required Build and saved-context Plan and Play. Each Rules envelope recorded **two App connections, four SELECT tags and one explicit commit**. None reported a mutation tag. The elapsed and nested intervals were as follows. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46989813371) · [Joined traces, offsets and work counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5600#issuecomment-7361510826)

| Case | App writer authorization end to prompt capture | Rules authorization | Before owner binding, inside Rules | Owner binding | Ledger reload |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build source | 3,478.0 ms | 3,477.5 ms | 3,067.3 ms | 1.2 ms | 408.7 ms |
| Plan saved Plan | 90.8 ms | 90.4 ms | Below 0.1 ms | 0.7 ms | 89.5 ms |
| Play saved scene | 94.7 ms | 91.6 ms | 3.0 ms | 2.0 ms | 85.9 ms |

The pre-binding portion includes acquiring the moving claim lock. It accounts for nearly all the Build excess over the ledger work. The trace lacks lock wait and holder marks, so the Build sample leaves the cause of this interval open. The older 2.012 s gap also remains unsplit in its own trace. These were different production observations. [Claim-renewal owner](../../apps/live_control_server/services/agent_turn_service.py) · [Joined timing evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5600#issuecomment-7361510826)

The writer now brackets lock acquisition as `writer_rules_claim_lock_wait`. `turn_claim_renewal_lock_hold` is a background App row measured inside that same lock, with the renewal's App counts. On the host clock, the intersection of the two rows measures observed renewal overlap with the writer wait. Attribute that intersection once inside the writer window. Exclude the rest of the background row from foreground coverage. If retention loses a row, or part of the wait has no overlapping renewal, preserve the unmatched time without assigning a holder. [Writer wait](../../apps/live_control_server/services/plan_jev_rules_runtime.py) · [Renewal owner](../../apps/live_control_server/services/agent_turn_service.py)

The Build POST lost its browser at **49.695 s** from ASGI ingress. One exact retry returned an error on the same saved attempt. The original worker reached writer-ready at **101.084 s** and durable completion at **117.005 s**. The reply and supporting citation reopened after reload with the saved page intact. Browser timing was unavailable after recovery. Use the interrupted POST for the failure and recovery ledger, since its final body preceded durable completion. Plan and Play saved at **15.432 s** and **13.538 s** on their browser clocks and reopened with the exact saved-context headings. Their joined POST windows bracketed **94.1%** and **95.7%** respectively. [Failure, recovery and browser receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5600#issuecomment-7361510826)

##### Claim renewal on a completed Build turn

On deployed `56f2f16763`, the same source-required Build question recorded three successful renewal holds of **1,817.8 ms**, **1,906.0 ms**, and **795.7 ms**. The holds together issued six App connections, 20 SELECT tags, five mutation tags and three commits. Writer Rules lock acquisition at **101,070.2 ms** from ASGI ingress was below the **0.1 ms** trace resolution and occurred outside all three holds. The Rules ledger reload took **302.6 ms**. The earlier 3.067 s pre-binding gap did not recur. A local synchronized test independently establishes that the trace can record writer acquisition blocked by a renewal. [Focused contention test and review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5603#issuecomment-7361639530) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46992493324)

The final renewal held the claim lock during the first **794.7 ms** of the **982.3 ms** prompt capture envelope. Prompt capture acquires that lock before storing the request proof. The overlap bounds the potential renewal wait inside that envelope. A direct prompt-capture acquisition mark is still needed to quantify the wait. [Prompt capture owner](../../apps/live_control_server/services/agent_context_trace_collector.py) · [Joined production offsets and App counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5603#issuecomment-7361826104)

The Build reply and citation reopened after reload. The browser saved at **122.043 s** from Send. On the separate ASGI clock, the completed POST bracketed **93.4% of 121.536 s** with renewal rows excluded from foreground coverage. The largest uncovered interval was **2.070 s** from primary log return to nested saved-receipt trace start. Another **782.4 ms** fell between nested trace completion and response dump. The trace kept all 59 App rows, 78 work intervals, six Jev attempts, and seven model calls, plus **9 of 74** ordinary spans in 47,970 bytes. These are measurements from one production turn. [Browser and host receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5603#issuecomment-7361826104)

##### Saved-reply projection timing

The fresh Build, Plan and Play harnesses publish the primary trace, project the completed durable receipt, then dump and validate a fresh delivery response. The POST receipt now brackets durable projection and the fresh dump and validation. Within durable projection it times mixed receipt encoding and validation before the nested receipt trace. After that log it times the stored base or Rules context and the variant response. The Rules context also times its own mixed receipt round trip. The admitted Plan authoring route can read a stored proposal during projection. That existing App read has a separate timed driver record when it runs. Count these intervals once when they nest. Work after an interrupted HTTP request exits may still complete and appear in the durable turn, outside that POST timing record. [Durable projection](../../apps/live_control_server/services/agent_turn_service.py) · [Mixed Rules presentation](../../apps/live_control_server/services/rules_answer_presentation.py) · [POST timing owner](../../apps/live_control_server/services/agent_turn_http_timing.py)

On deployed `ff43d551cb`, a source-required Build turn accounted for **920.0 of 923.5 ms (99.6%)** from primary log return to runtime response-ready. The outer projection span is excluded from this union. Mixed receipt reconstruction and the Plan proposal read were skipped on this Build variant. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46995176547) · [Joined production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5606#issuecomment-7362194203)

| Measured work | Start–end from ASGI ingress, ms | Elapsed, ms |
| --- | ---: | ---: |
| Full saved Turn record validation | 109,335.1–109,701.9 | 366.8 |
| Native identity check and query resolution | 109,702.7–109,898.1 | 195.4 |
| Nested receipt trace | 109,898.4–109,898.8 | 0.4 |
| Base context projection | 109,898.8–110,253.0 | 354.2 |
| Durable response variant construction | 110,253.2–110,255.2 | 2.0 |
| Fresh response dump and validation | 110,257.2–110,258.4 | 1.2 |

The base context projector calls the same full Turn record validator again. Its separate cost inside the **354.2 ms** context projection remains unmeasured. This establishes repeated validation on the ordinary fresh path. The earlier **2.070 s** gap came from a separate turn and remains unsplit in its own trace. [Durable reply and context projector](../../apps/live_control_server/services/agent_turn_service.py) · [Phase offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5606#issuecomment-7362194203)

The reply saved at **110.773 s** from browser Send, then reopened with its supporting citation. Server POST coverage was **95.3% of 110.261 s**, excluding background renewal and the projection umbrella. Only **20.3 ms** remained outside timed windows after durable completion. The largest remaining gap was **1,145.3 ms** between prompt capture and the named SDK-entry App operation. A renewal held the same claim lock during **1,134.0 ms** of that gap. The SDK-entry path acquires the lock before its App timing starts. The exact foreground wait at that boundary remains unmeasured. [Joined server and browser evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5606#issuecomment-7362194203)

##### SDK-entry and prompt-capture claim-lock waits

The shared lifecycle callback brackets claim-lock acquisitions at SDK entry, including the provider checkpoint, claim snapshots, the App lifecycle append and request binding. Prompt capture uses the same observer around its existing lock acquisitions. The trace retains acquisitions at or above **0.1 ms** as `sdk_entry_claim_lock_wait` or `prompt_capture_claim_lock_wait`. These rows record the foreground time up to lock acquisition. A renewal's overlap with those rows identifies time covered by that holder. Unmatched time can include scheduling or another holder. A wait inside an App envelope still contributes once. No wait row can also mean every traced acquisition was shorter than the threshold. Check the existing lifecycle and retention records before drawing that conclusion. [Shared claim and lifecycle owner](../../apps/live_control_server/services/agent_turn_service.py) · [Prompt proof owner](../../apps/live_control_server/services/agent_context_trace_collector.py) · [Bounded trace observer](../../apps/live_control_server/services/agent_turn_trace.py)

On deployed `0e273269450`, the signed-in Build writer request spent **1,442.1 ms** in prepared prompt capture, from **33,014.2 to 34,456.3 ms** on the POST clock. The foreground recorded **1,016.7 ms** waiting for the claim lock. The renewal thread held that lock during **1,016.6 ms** of the wait, accounting for **70.5%** of the capture. The renewal row recorded two Turn decode and validation scopes totaling **554.2 ms**, one mutation taking **313.2 ms**, two connections, six SELECT tags and one commit. Those counters sit inside the renewal envelope. Count the matched wait once on the foreground critical path. [Exact hold and wait rows](evidence/live-build-prompt-capture-renewal-0e273269450.json) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47123726562)

The capture had **425.4 ms** outside the measured wait. Its own storage counters sum to **404.4 ms** and may overlap. The trace leaves a **21.0 ms** lower bound outside the sum of the wait and those counters. It cannot divide that remainder between local file work and other uncaptured work. This establishes one exact instance of renewal delaying writer-ready. It gives no frequency estimate and measures no recovery or latency change. [Same-turn browser and writer marks](evidence/live-build-locked-batch-closure-0e273269450.json)

##### After deleting the extra renewal Turn reconstruction

#5767 keeps the root lock before the database-clock expiry check and validates the Turn once on successful ordinary renewal. The matched source-required Build pair released one background renewal after batch closure, with fixed responses and writer transport stopped. Both arms produced the same **6,746-byte** packet, five Jev calls and one source-batch close. Renewal held the lock for **61.8 / 60.3 ms**, with **2 / 1** Turn decodes, **7 / 5** SELECT tags, **2 / 2** mutations and **1 / 1** commit, parent then candidate. Dispatch to first Jev was **332.1 / 343.9 ms**, to verified writer-ready **1,790.0 / 1,715.8 ms**, and to the local writer transport guard **1,854.0 / 1,782.3 ms**. One pair establishes the work count and parity. It gives no production speed estimate. The separate Stafl pair matched the source ballots, both writer requests, and the reopened excerpt bytes and digest. An earlier pair changed fixture IDs and reversed two excerpts. Pinning World, source identities and Graph head removed that ambiguity. [Matched evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5767#issuecomment-7383814620) · [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5767#issuecomment-7383797960)

On deployed `2f15d7f649f`, ordinary signed-in Build sent the retained Longmont C2 Session 3 recap question from Stafl’s Chronology. The same durable reply reopened after reload. Its first citation displayed the original recap and the quoted words. The saved page showed the same save stamp before and after. The two live renewals held the lock for **644.4 ms** and **1,544.0 ms**. Each performed one Turn decode and one commit, with five and four SELECT tags respectively. The first hold was before writer-ready. The second began after writer dispatch. Neither intersected a retained foreground claim-wait row. All 63 App rows were retained. Seven retrieval-work rows were omitted, so absent overlap has limited coverage. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47143878529) · [Joined renewal receipts](evidence/live-build-claim-renewal-2f15d7f649f.json)

| Boundary or count | Earlier Build recap on `67a238e954a` | Deployed renewal slice |
| --- | ---: | ---: |
| POST ingress to first Jev | 2.202 s | 5.305 s |
| Jev calls and summed dispatch-to-body time | 4 / 4.095 s | 5 / 6.513 s |
| Source materializations / batch closes | 1 / 1 | 2 / 0 |
| Retained foreground App SELECT tags / commits | 701 / 77 | 840 / 90 |
| POST ingress to verified writer-ready | 33.172 s | 61.577 s |
| Browser Send to first usable reply | 39.600 s | 68.623 s |
| Browser Send to saved render | 51.201 s | 80.656 s |

These ordinary samples used independent model decisions and different retrieval paths. The **2.418 s** increase in summed Jev wire time covers only part of the **28.405 s** writer-ready difference, and the first call began **3.103 s** later. The matched test supports the renewal work deletion. The live samples establish a slower observed turn whose cause remains open. Current browser diagnostics also observed **19 active-message requests**, with 11 early refreshes omitted. Multiple full receipt reads ran while the POST was still delivering the turn. Their latency effect requires a controlled comparison. [Earlier Build sample](evidence/live-build-batch-owner-reuse-67a238e954a.json)

On deployed `e306d9d84f`, the ordinary source-required Build turn retained all **78 work and 57 App rows**. The two new scopes recorded zero waits at or above **0.1 ms**. Controlled renewal tests retain waits in both scopes. In the live turn, the separate writer Rules acquisition took **1,057.3 ms** from **101,766.6 to 102,823.9 ms** on the ASGI clock. A renewal held the same lock for **1,057.2 ms** of that interval. It recorded two connections, six SELECT tags, one mutation tag, and one commit. Two Turn decode and validation scopes inside the renewal totaled **492.7 ms**. The older SDK and prompt-capture overlaps remain indirect evidence for their exact wait. [Focused checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5610#issuecomment-7362368650) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46997754498) · [Joined production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5610#issuecomment-7362552908)

On the browser clock the reply saved at **124.057 s** and reopened with its citation. The server POST bracketed **96.1% of 122.876 s** after excluding background renewals and the projection umbrella. Its largest remaining gap was **992.0 ms** from the fifth Jev response body to the named pending selection App operation. No observed renewal held the lock during that gap. [Server and browser timing](https://github.com/Drakosfire/DungeonMindBuddy/pull/5610#issuecomment-7362552908)

In **16** warmed local AB/BA pairs, the observer added a median **2.116 µs per scope** with four uncontended acquisitions and a paired range of **2.065–2.188 µs**. Each arm ran 5,000 scopes against the same lock. The nominal clock resolution was 1 ns. Zero intervals crossed the retention threshold. This measures the common acquisition path and leaves the cost of recording a retained wait and the hosted end-to-end effect open. [Paired component evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5610#issuecomment-7362552908)

##### Controller result through selection settlement

The shared controller records when the SDK returns its decoded result under the same attempt ID as transport dispatch and response-body completion. The body mark comes from the HTTP transport. The interval to SDK result includes SDK processing and any scheduling between those marks. The next work intervals separate response serialization and selection preparation. App response capture has its own storage envelope covering the existing producer-proof append when required and the existing Debug snapshot. Its driver and validation metrics nest inside the envelope, which also includes time spent acquiring the claim lock. Selection preparation covers result decoding, the claim checkpoint, and event and proof construction up to the named selection append. [Shared dispatch and acknowledgement](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Response capture](../../apps/live_control_server/services/agent_context_trace_collector.py)

Use the union of those windows on the turn clock. Preserve any gaps between stages, including outcome accounting between SDK result and serialization. Join the result to its recorded transport attempt. Associate the completed work rows in order when their boundaries and counts agree. Keep missing results and interrupted attempts explicit. The separate Build writer-selection ballot retains its own settlement measurement. [Writer-selection owner](../../apps/live_control_server/services/build_jev_writer_selection.py)

###### Production controller response timings

The first signed-in source-required Build attempt on `784c192131` lost its stream during the successor cutover. The old container retained the first Jev dispatch mark and was removed before terminal trace collection. Its exact retry on the successor returned to recovery with zero Jev dispatches. A fresh Send before the conversation switch settled hit `build_editor_context_changed` before admission with zero Jev dispatches. These outcomes remain in the release evidence. [Initial activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47000588691) · [Failures and trace IDs](https://github.com/Drakosfire/DungeonMindBuddy/pull/5614#issuecomment-7363071172)

The retained ordinary Build sample used the same saved page and Longmont Session 3 question on `c38f6b08fe`, a deployed descendant whose server and dependency files match `784c192131`. Trace `agent-trace-f4645354b8c9` joined the POST and worker to durable turn `d6dc4031-2e1a-49a1-b411-de08d2dbf3b8`. The browser disconnected at **27,176.5 ms** on the ASGI clock. The final body followed at **27,348.3 ms**. The detached worker reached verified writer-ready at **112,445.0 ms** and durable completion at **132,279.7 ms**. The browser recovered the same reply and reopened the supporting full-document citation after reload with the Build page still present. Full POST coverage and Send-to-saved timing remain unavailable for this sample. [Successor activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47001004647) · [Joined browser and worker receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5614#issuecomment-7363071172)

First Jev dispatched at **2,189.8 ms** from ASGI ingress. Six dispatch-to-headers windows totaled **2,269.1 ms**. Calls three through five ran through the shared controller. Each SDK result joined by provider attempt ID. The later work rows matched by count and serial order. Calls one, two and six used separate decision owners. The trace retained all **60 App rows, 84 work intervals, six Jev attempts and seven model calls**, plus **7 of 76 ordinary spans** in **47,854 bytes**. [Exact call and retention ledger](https://github.com/Drakosfire/DungeonMindBuddy/pull/5614#issuecomment-7363071172)

| Call | Body end to selection start | Body end to SDK result | Serialization | App response capture | Selection preparation | App selection after gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 366.6 ms | 3.3 ms | 0.7 ms | 360.7 ms | 1.6 ms | 432.5 ms |
| 4 | 593.5 ms | 3.0 ms | 0.9 ms | 572.9 ms | 16.2 ms | 1,488.8 ms |
| 5 | 1,169.7 ms | 4.1 ms | 0.5 ms | 1,163.0 ms | 1.5 ms | 1,680.8 ms |

In call five the App capture ran from **78,813.2 to 79,976.2 ms** on the bridged ASGI clock, with **0.6 ms** outside named windows in the full body-to-selection gap. The three captures each recorded **two connections, ten SELECT tags and two commits**. The fifth includes **263.7 ms** in connection calls, **632.9 ms** in SELECT-tagged driver work and **110.4 ms** in commits. These timings nest inside the capture. No retained renewal held the claim lock during the gap. The App selection that followed included **393.7 ms** of full Turn decode and validation. This attributes the comparable stage on the successor. The earlier **992.0 ms** remains unsplit in its own trace. The two captures used live provider responses and cannot establish a speedup. [Host intervals and App work counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5614#issuecomment-7363071172)

###### Direct Build decision response boundaries

In the same detached worker, **729.3 ms** elapsed from the last Jev response body at **95,726.6 ms** to the separate Build writer-selection settlement at **96,455.9 ms**. The direct Build decision owner now records SDK result delivery on the admitted transport attempt. `build_controller_usage` brackets usage accounting and its existing App capture. The response serialization and protected proof append use separate `build_controller_response_serialization` and `build_controller_response_capture` windows. The opening-intent commit retains its own App window. The final writer-selection ballot still records its own settlement after these activities. Count each storage and host window once and leave any unmatched time outside them visible. [Detached worker reconciliation](https://github.com/Drakosfire/DungeonMindBuddy/pull/5617#issuecomment-7363131101) · [Direct Build decision owner](../../apps/live_control_server/services/build_jev_harness.py)

The first two live attempts after #5619 lost their terminal records during successive container replacement. The retained ordinary Build turn used the same page and question on `626b4e5d15`, a healthy descendant with the same backend and dependencies. Durable turn `15afebde-b6e5-467f-896a-1c2164b9b1fc` joined to POST and worker `agent-trace-5abaa92a5526`. The browser recovered the saved reply and reopened its supporting citation after reload. The Build page was still present. [Initial activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47004335500) · [Serving activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47005511383) · [Attempts and exact timing receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5619#issuecomment-7363639398)

All six Jev body and SDK result marks joined on exact attempt IDs. Calls one, two and six use the direct Build owner. Their App and work rows matched by serial bounds. Calls three through five use the shared controller. [Joined attempt intervals](https://github.com/Drakosfire/DungeonMindBuddy/pull/5619#issuecomment-7363639398)

| Direct call | Response body end from ASGI ingress | Body to SDK result | App usage | Serialization | App proof capture |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 3,121.7 ms | 4.1 ms | 50.7 ms | 0.1 ms | 45.0 ms |
| 2 | 5,219.4 ms | 1.0 ms | 24.1 ms | 0.1 ms | 86.1 ms |
| 6 | 96,648.4 ms | 1.1 ms | 41.9 ms | 0.1 ms | 327.3 ms |

The sixth response body preceded writer-selection settlement by **370.8 ms**. The named rows account for **370.4 ms** of the gap. Usage issued one connection, four SELECT tags and one commit. Proof capture issued one connection, five SELECT tags and one commit. The subsequent settlement took **5,961.4 ms**, including **5,941.5 ms** in its named App selection. That App envelope includes **943.2 ms** of Turn decode and validation and **632.5 ms** of execution validation. Earlier live provider responses and work differed. The old **729.3 ms** stays unallocated in its original capture. [Driver counts and exact offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5619#issuecomment-7363639398)

The POST disconnected at **125,052.2 ms** and handed off its final ASGI body at **125,181.3 ms**. Durable completion followed at **145,181.2 ms**. The named interval union from ingress to durable completion covers **142,436.2 ms (98.11%)**, excluding background renewal and projection umbrellas. This is worker coverage. The largest remaining gap is **655.9 ms** from writer reply capture to completion start. The trace retained all **66 App rows, 87 work rows, six Jev attempts and seven model calls**, with **zero of 77 ordinary spans** in **47,989 bytes**. The lost spans limit attribution, including around ingress and admission. Completed POST coverage and the browser Send-to-saved interval remain unavailable. [Worker continuation and retention](https://github.com/Drakosfire/DungeonMindBuddy/pull/5619#issuecomment-7363639398)

## Measured cost of encoding trace records

Twenty-four alternating local pairs isolated retention projection and UTF-8 JSON encoding using fixed metadata and the same clock. The retained Build shape encoded **37,202 bytes** in a median **1.009 ms**. A synthetic pressure case repeated the same rows to the App and retrieval count limits and took **106.956 ms**. It retained 72 of 96 App rows, zero of 64 retrieval-work rows, and zero ordinary spans. [Encoding probe and results](https://github.com/Drakosfire/DungeonMindBuddy/pull/5526#issuecomment-7347882040)

After the compact retention change, 12 local alternating pairs per shape compared `599e8c7f77` and checked head `2f309fe8ef` with identical allowlisted inputs. Each arm warmed up three times per shape and used the same process and monotonic clock. The retained #5554 Build shape produced **47,699 and 43,592 bytes** after projection, retaining identical row counts. Median projection and encoding took **1.309 and 1.307 ms**. The paired candidate-minus-base median was **−0.004 ms**, range **−0.036 to +0.029 ms**. The observed spread exceeds the median difference. [Fixed-input component receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551)

The synthetic pressure shape repeated rows up to 96 App, 64 work, and 68 span rows. Median projection and encoding took **137.282 and 130.915 ms**, with a paired change of **−6.084 ms**, range **−6.771 to −4.250 ms**. The base retained 75 App rows and the candidate 85. Both retained six Jev attempts and trimmed all work, span, and model-call rows. This is an encoding and retention-cap stress case with different retained output. The production sink and browser overhead are outside both component measurements. [Exact revisions and pressure shape](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551)

### Local ordinary Build comparison

At `fd3671acc6`, six alternating pairs per case used the ordinary Build HTTP route and harness with a fixed synthetic World, in-memory Core and fixed-response Jev and writer transports. The normal App fixture reset one disposable PostgreSQL clone before each arm. The independent monotonic clock started at the in-process HTTP client request and ended at the terminal response. Both arms retained product settlement, receipts and replay. The enabled arm collected phase, work, App and transport records and encoded them to memory. The disabled arm skipped those diagnostic records and emission. The comparison excludes actual browser input and render, the streaming HTTP route, network timing, log I/O and the visualizer. [Ordinary Build fixture](../../tests/test_surface_native_build_ordinary.py) · [App fixture and reset](../../tests/application_state/database_fixture.py)

Each cell gives the median paired difference in milliseconds, enabled minus disabled, followed by the observed range. The request-start clock reports a nominal 1 ns resolution. Variability between pairs is much larger.

| HTTP request start to | Anchored difference [min, max] | Source-required difference [min, max] |
| --- | ---: | ---: |
| First Jev dispatch | +8.3 [−11.4, +33.7] | −0.7 [−5.0, +31.2] |
| Verified writer-ready | +32.0 [+0.6, +130.9] | +18.1 [−26.0, +316.5] |
| Local writer dispatch | +32.9 [+4.3, +126.3] | +19.3 [−30.7, +312.9] |
| Local writer SDK result | +32.9 [+4.3, +143.0] | +19.3 [−30.6, +312.9] |
| Reply captured by host | +32.2 [+1.3, +140.9] | +21.0 [−32.5, +307.9] |
| Durable writer completion | +31.7 [−3.2, +141.4] | +26.1 [−32.2, +308.2] |
| Terminal HTTP response | +33.1 [−1.2, +142.7] | +34.4 [−24.1, +317.3] |

The enabled arm spent a median **1.407 ms** encoding its approximately 40 KB anchored trace and **8.426 ms** encoding its approximately 48 KB source-required trace. The anchored trace retained all 53 spans. The source trace retained 47 of 59, plus all 39 App and 36 work rows. Both arms made equal counted calls within each pair. Anchored used 363 driver SELECTs, 38 mutation-tagged statements, 66 explicit commits, three Jev calls and one writer call, with none of the four watched source adapter operations. Source-required used 671 SELECTs, 71 mutation-tagged statements, 96 commits, five Jev calls, one writer call and seven watched source adapter calls. These are fixture counts for the entire HTTP route. They include read-only commits and say nothing about database rows scanned.

The paired provider response JSON, saved reply text and segment text matched. Replaying each saved request returned its existing completion and made no further provider calls. Source-required reopened two citations per turn and the ordered excerpt digests matched across arms. The anchored completion matched after accounting for fresh turn identifiers and verifying each completion against its own receipt digest. The source completion still differed in its Graph assertion citations. An earlier probe let the synthetic World identity vary, and the order of two equal-content-set excerpts differed in five of six source pairs. The fixed World resolved that ordering difference in these trials. The remaining Graph binding variation keeps source-required completion parity open.

The encoding comparison isolates part of diagnostic cost. The HTTP deltas include phase collection, in-memory encoding and normal fixture timing variation. Their observed ranges are too wide to resolve a single-digit millisecond HTTP cost or put an upper bound on production overhead.

### Local browser Send and saved render

The local measurement covers the real Build composer, streaming HTTP route, writer preview, verified saved transcript and reload. It used the Buddy application tree at `ff31e997aa`, a production-mode UI bundle with a test-only switch for the Build timing observer, loopback Chrome, fixed Jev and streaming writer responses, synthetic in-memory Core, and one disposable PostgreSQL App clone reset between arms. The browser switch bypassed the diagnostic timing object only. Both arms followed the same submission, streaming, validation, settlement and replay paths. The host switch skipped diagnostic phase and storage spans, transport record collection and diagnostic emission. Required context records and recovery remained enabled. [Browser timing owner](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Ordinary stream owner](../../apps/live_control_server/services/build_construction_stream.py)

Both arms used independent browser click, fetch and DOM observers. A loopback ASGI clock endpoint bracketed the browser-to-host offset with eight same-origin round trips before and eight after each Send. Every trial had an overlapping bound, **0.493–0.763 ms** wide. Aligned server milestones use its midpoint. Browser render measurements use DOM availability before paint. Network conditions, hosted auth, production PostgreSQL and the production log sink require their own verification.

Six alternating pairs per case completed. Values are from the click to each milestone. The paired columns give the median of the on-minus-off differences and the observed range, in milliseconds.

| Send to | Anchored on / off | Anchored paired change [range] | Source-required on / off | Source-required paired change [range] |
| --- | ---: | ---: | ---: | ---: |
| Browser fetch | 55.5 / 55.2 | +0.6 [−0.6, +1.6] | 55.1 / 55.4 | −0.1 [−1.4, +0.7] |
| ASGI ingress | 56.7 / 56.3 | +0.7 [−0.5, +2.0] | 56.2 / 56.6 | −0.1 [−1.5, +0.8] |
| First Jev dispatch | 387.3 / 387.5 | +1.0 [−10.4, +13.0] | 383.8 / 387.4 | −3.4 [−36.2, +32.4] |
| Verified writer-ready | 1,097.3 / 1,074.9 | +22.0 [−1.9, +86.1] | 2,107.9 / 2,101.9 | +10.4 [−18.4, +44.9] |
| Local writer dispatch | 1,160.2 / 1,138.6 | +21.7 [−5.4, +82.2] | 2,177.3 / 2,170.5 | +11.8 [−20.8, +41.7] |
| First usable preview | 1,162.6 / 1,141.1 | +21.7 [−5.4, +441.4] | 2,182.2 / 2,175.3 | +11.8 [−20.6, +41.5] |
| End of HTTP response | 1,349.4 / 1,328.8 | +27.1 [−14.2, +457.6] | 2,423.8 / 2,399.1 | +25.7 [+2.8, +60.4] |
| Saved reply in the DOM | 1,375.8 / 1,355.6 | +29.3 [−15.2, +453.6] | 2,451.2 / 2,424.9 | +25.9 [+4.2, +61.4] |

The source-required case had the most consistent difference from first preview to the end of the response. The median paired increase in that interval was **17.7 ms**, with all six between **11.4 and 23.4 ms**. The main diagnostic record took **16.431 ms** to project and encode, followed by **0.077 ms** to write to a local file sink. It occupied about 47.7 KB and retained 24 of 48 ordinary spans and all 47 App and 41 retrieval-work rows. Anchored took **0.900 ms** to encode and **0.073 ms** to write, at about 23.1 KB with 25 of 25 spans. Projection runs before the response ends and its direct measurement accounts for most of the observed difference in the source tail. Per-span collection and production log I/O remain unquantified. In the anchored case one pair differed by about **359 ms** between writer dispatch and preview despite the same fixture output. The trace leaves that difference unexplained.

Across the six pairs, the 95% paired-mean interval half-width for Send to first Jev was **9 ms anchored** and **26 ms source-required**. For Send to saved render it was **219 ms anchored** and **24 ms source-required**. These describe sampling precision under the paired-mean assumptions. The anchored outlier makes its saved-render estimate particularly unstable.

Both arms received the same fixture-provider response JSON, produced matching completion evidence after normalizing fresh turn identifiers and checking receipt bindings, and reopened the saved reply. Both reopened two exact source citations in each source-required trial. Replay made no further provider calls. Anchored made two Jev calls with zero observed native source adapter calls. Source-required made seven Jev calls and seven observed native source adapter calls. Both made one writer call. Mutation statement counts matched in every pair. Whole-browser SELECT and explicit commit counts varied slightly in both directions. These counts include product reads outside the turn POST and read-only transactions, so the aggregate alone cannot prove identical App work.

Two follow-up pairs per case tagged statements and commits by HTTP request. All four had exact work-count parity inside the turn POST, including **307 SELECTs and 46 commits anchored** and **955 SELECTs and 116 commits source-required**. The differences in the counted Send-to-render interval occurred on the GET routes for conversation history and active messages. The follow-up localizes the variation to those owners in its samples. It leaves the timing and count behavior of the hosted history reads open.

The visualizer was opened after measuring the saved reply. Opening the Trace disclosure took a median **1.1 ms** to display its tabs in both cases. Selecting Execution timeline took **318.4 ms** to display recorded activity on anchored turns (range **315.8–319.6 ms**) and **37.8 ms** on source-required turns (range **32.8–328.5 ms**). Both diagnostics arms rendered the timeline from the required saved context record. Those timings include lazy UI and data access on the visualizer action and are outside Send-to-reply elapsed.

### Current fixed-response pairs

At `50cdec8ea4`, both treatments used the same production-mode UI bundle and ordinary Build streaming route, local operator authentication, a disposable App clone, in-memory Core, and identical Jev and writer responses. The fixture installed the deployed request timing middleware on both arms and disabled its diagnostic observers on the off arm. The browser and host retained product settlement, recovery and ordinary request logging in both arms. Independent click, fetch, and DOM marks were shared. Eight loopback clock readings before Send and eight after saved render gave overlapping browser-to-host bounds **0.557–0.700 ms** wide. Host monotonic resolution was nominally **1 ns**. [Fixed inputs, treatment and individual pairs](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

The first six alternating pairs per case matched provider output, normalized completion and turn POST work. **Eleven of 12** differed in driver counts on active-message and full-history GETs when the counter stopped at saved render. The follow-up stopped admitting new requests at the same saved frame and counted work through completion for every request already admitted. The drain took **36.4–57.7 ms** beyond the measured browser endpoint. All four alternating pairs per case then had matched physical requests, per-route counts, watched Core operations, provider responses, normalized completion, and replay. Both source citations reopened at their recorded digests in each source arm. The 24 initial arms and 16 follow-up arms were retained. Each run used and removed one owned App clone. [Parity and count evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

Each admitted workload included **10 API requests**, with two active-message GETs, two full-history GETs, and one turn POST. Anchored recorded **386 SELECT tags and 72 commits** plus two Jev calls and one writer call. Source recorded **1,034 SELECT tags and 142 commits** plus seven watched Core operations, seven Jev calls and one writer call. The observed mutation tags also matched by route. These are controlled fixture counts, including read-only commits. [Driver and replay evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

The table gives median paired change with the observed range in brackets. Detectable difference uses the observed sample spread, an estimated 80% power, and a two-sided 5% paired test under independent normal differences. The 95% paired-mean intervals include zero for every milestone. Treat these estimates as the experiment's precision limits. [Per-pair samples](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

| From browser Send | Anchored change, ms | Anchored detectable, ms | Source change, ms | Source detectable, ms |
| --- | ---: | ---: | ---: | ---: |
| Request dispatch | −0.5 [−2.5, +0.5] | 2.8 | +1.4 [−1.7, +4.8] | 5.7 |
| First Jev dispatch | −2.1 [−12.1, +4.6] | 14.7 | −7.1 [−13.8, +29.8] | 42.7 |
| Verified writer-ready | +50.6 [+1.4, +320.7] | 315.3 | −5.4 [−309.8, +29.0] | 339.4 |
| First usable reply | +168.5 [−3.6, +457.3] | 487.8 | −2.6 [−308.3, +31.0] | 340.7 |
| Saved reply in the DOM | +173.9 [−3.5, +477.1] | 501.3 | +34.7 [−266.8, +70.0] | 337.8 |

In the matched browser trials, projection and encoding took a median **1.180 ms anchored** and **34.651 ms source**. The source trace retained **22 of 69 ordinary spans**, all **53 App and 72 work rows**, and **47,989–47,992 bytes**. The retention loop discarded 47 spans and triggered **49 whole-record encodes**, including the final encode. Anchored retained all 41 spans and encoded twice. Opening the Trace disclosure took a median **1.0 ms anchored** and **1.1 ms source**. Selecting the execution timeline took **316.3 ms anchored** (66.5–316.9) and **198.0 ms source** (75.8–316.5). Both arms opened the saved trace after the turn. [Retention owner](../../apps/live_control_server/services/agent_turn_trace.py) · [Encode and visualizer samples](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

The immutable Buddy `3ff58cda8d` image ran a separate local component test with the production `json-file` driver and the same rotation settings. Sixteen alternating pairs per shape wrote identical pre-encoded records with the production logger formatter. Extra median logger return time over `/dev/null` was **0.0025 ms anchored** and **0.0095 ms source**. The source range was **−0.0348 to +0.1414 ms**. Separately, the pinned image encoded the same fixed inputs in **1.114 ms anchored** and **45.726 ms source** at the median. The test retained all 32 Docker writes. It measures local logger return with this configuration. Actual production concurrency, sink contention, and hosted browser-to-render overhead remain open. [Image and log-driver evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7360647611)

#### Exact byte-cap remeasurement

The retention change sizes the complete record once and accounts for the encoded bytes of each discarded row. It keeps the existing 48,000-byte cap, discard order, and writer-row priority. All **36** exact byte comparisons passed against `eee3555ff8` on the original fixed inputs and a pressure shape with tighter limits. In **20 alternating pairs** per input, source projection plus final encoding fell from a median **33.113 ms to 1.875 ms** and from **49 whole-record encodes to two**. Anchored took **0.789 ms and 0.788 ms**. The source payload digest and retained rows matched. [Exact byte and timing evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5597#issuecomment-7360798997)

The matched browser rerun completed four alternating pairs per case. All eight pairs matched the physical requests, measured App and Core work, provider output, normalized saved completion and recovery. Each source pair reopened the same two citations at their recorded digests. Anchored median projection and encoding was **1.142 ms** and source median was **2.369 ms**. The source saved-render on-minus-off median was **−5.7 ms**, with a 95% paired-mean interval of **−316.5 to +179.8 ms**. Different fixture sessions supplied the earlier and current encoder timings. The within-session saved-render measurements cannot resolve an end-to-end effect. [Matched browser samples](https://github.com/Drakosfire/DungeonMindBuddy/pull/5598#issuecomment-7361117184)

The reviewed change deployed as `2e76c8bd75`. The signed-in Build source turn saved at **124.088 s** from browser Send. The same reply and full-document citation reopened after reload. The primary trace retained **16 of 70 ordinary spans**, all **55 App operations, 74 retrieval-work intervals, six Jev attempts and seven model calls**, and **47,936 bytes** including the log prefix. Its encoding took **18.3 ms** and synchronous logger return **7.4 ms**. Response construction after logging took **1,496.3 ms** with the nested receipt trace excluded. The server POST bracketed **93.9%** of its **124.055 s**, with **5.775 s** outside timed windows before writer-ready, **0.213 s** from ready to durable completion, and **1.540 s** afterward. The single live sample confirms the changed encoder on the ordinary path. The fixed-input comparisons establish the component savings. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46987106036) · [Joined live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5598#issuecomment-7361117184)

#### Span log projection under byte pressure

The log projection uses **0.1 ms** for span durations and relative offsets, omits null span parents, and keeps wall timestamps and non-null parent links. The HTTP trace and App child interval precision stay with their existing owners. The primary and companion caps remain **80,000** and **16,000 bytes**. Each rounded span value has at most **0.05 ms** rounding error. Duration computed by subtracting rounded endpoints can differ by at most **0.1 ms**. [Projection owner](../../apps/live_control_server/services/agent_turn_trace.py)

An isolated ordinary Build source fixture on serving image `7a1e08b7189` captured the input before projection. One worker used fixed providers, in-memory Core, and a disposable App clone that was removed after the run. Replaying the identical input through both projections recovered **nine spans** and **six work intervals**. The old projection lost the `runtime_dispatch` phase, eight cumulative writer spans, and exact work intervals for Graph catalog and state reads, client close and proof preparation. The new primary retained all **85 spans, 109 work intervals, 60 App rows, six Jev attempts and seven model calls**. Both outputs retained all **175 App child intervals** across the primary and companion. The combined log shrank from **88,166 to 87,046 bytes**. On the retained anchored input the primary shrank from **32,672 to 30,340 bytes** with all rows retained. [Exact input digests, retained counts and omitted labels](evidence/replay-span-log-projection.json)

In 24 alternating local pairs of 12 encodes per arm, source projection and encoding took median **3.166 ms before** and **3.030 ms after**, with a median paired difference of **−0.138 ms**. Anchored medians were **0.907 ms** and **0.893 ms**. The comparison includes companion encoding and ends before the logger writes. [Per-pair component timings](evidence/replay-span-log-projection.json)

For that same fixed source capture, both projections bracketed **13,942.366 of 14,241.4 ms** on the POST timeline when using the original phase times. The recovered exact work intervals lie within already-covered windows. The diagnostic runtime phase is an umbrella and the recovered writer aggregates have no exact relative interval. This gives more detail within named work while leaving the outer union unchanged. Source component pair deltas ranged from **−0.149 to +5.226 ms**. [Fixed-input coverage and timing receipt](evidence/live-build-span-projection-c2d3e428c31.json)

A signed-in Build source turn on deployed `c2d3e428c31` retained all **97 spans, 73 work intervals, 49 App operations, 154 App child intervals, four Jev attempts and five model calls** in one **76,301-byte** primary. All 223 inspected span timing values fit the log resolution. Browser Send to saved DOM was **48.610 s** and verified writer-ready was **30.707 s** on the POST clock. The same durable reply reopened after reload, and the first Full document citation opened its quoted recap support. This ordinary capture qualifies the released projection. The fixed-input comparison supplies the retention and encoding deltas. [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47104162759) · [Joined Build receipt](evidence/live-build-span-projection-c2d3e428c31.json)

#### Before context assembly

The signed-in Build recap capture on `c2d3e428c31` left **184.9 ms** between the end of `committed_plan_resolution` and the start of `context_assembly`. The new startup rows time the existing pending Build World checks separately, with the source pointer observation between them. That observation resolves the source binding and defers the Core head read. A resumed turn instead times reconstruction from the retained receipt. The shared governed Build, Plan, and Play continuity path records the active-conversation App read and times provider segment binding only when the pointer resolves. These boundaries add no product calls. Other orchestration work between the same endpoints remains outside the new rows. The earlier capture cannot assign the 184.9 ms retrospectively. [Turn caller](../../apps/live_control_server/services/agent_turn_service.py) · [Baseline POST endpoints](evidence/live-build-pre-context-baseline-c2d3e428c31.json)

On deployed `6820680e9f8`, a signed-in ordinary Build recap Ask reached first Jev at **2.194 s** and verified writer-ready at **30.757 s** from POST ingress. On the browser clock, dispatch took **6.5 ms**, first usable reply rendered at **34.919 s**, and saved render followed at **45.219 s**. The same durable reply and its first Full document citation reopened after reload. The POST retained all **98 spans, 73 work intervals, 53 App operations, and four Jev attempts**. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47107140981) · [Joined receipt](evidence/live-build-pre-context-authority-6820680e9f8.json)

| Pre-context boundary | POST offsets | Elapsed | Counted App work |
| --- | ---: | ---: | --- |
| First pending Build World access | 265.0–283.1 ms | 18.1 ms | One connection and one SELECT |
| Source binding observation | 283.2–327.7 ms | 44.5 ms | Two connections, eight SELECTs, two other statements and two read-only commits |
| Second pending Build World access | 327.8–351.9 ms | 24.1 ms | One connection and one SELECT |
| Active conversation lookup | 398.0–431.6 ms | 33.6 ms | Two connections, two SELECTs and one read-only commit |
| Provider segment binding | 431.7–432.0 ms | 0.3 ms | Host phase |

These windows were disjoint and account for **120.6 of 167.3 ms** between committed-work resolution and context assembly. The App envelopes contain **90.7 ms** of counted connection calls. Count that time inside App, with driver time including its round trips. The remaining **46.7 ms** includes **46.1 ms** between the second access check and continuity lookup. Named foreground windows cover **99.21%** of the **44.222 s** POST. The largest remaining gap was **129.0 ms** between pending source settlement and Rules restore. The earlier **184.9 ms** bracket came from a different turn, so the new sample establishes coverage rather than a latency delta. [Disjoint POST partition and original receipt hashes](evidence/live-build-pre-context-authority-6820680e9f8.json)

#### After Build source settlement

The live Build receipt above leaves **129.0 ms** between `settle_pending_build_source` and `pending_rules_restore`. The intervening path verifies that the returned Turn contains the same source authority and query, binds the verified contexts, and publishes discovery for a fresh query. Build then constructs its Rules runtime and frozen dialogue, and checks the current Turn for a terminal result. The four host-work rows time the existing handoff, discovery publication, retrieval setup and terminal check. They bracket failures without changing authorization or recovery. A retained query reopens through its existing App owner and skips publication. The earlier gap remains unassigned in that capture. [Build source owner](../../apps/live_control_server/services/build_pending_source.py) · [Build runtime](../../apps/live_control_server/services/build_jev_harness.py)

On deployed `74592964f94`, a signed-in Build recap Ask reached first Jev at **1.925 s** and verified writer-ready at **28.804 s** from POST ingress. Browser dispatch took **4.6 ms**, first usable reply arrived at **33.885 s**, and the saved reply rendered at **43.235 s** from Send. The saved turn and its first Full document citation reopened after reload. The first Send during conversation creation had failed the working-draft pointer check before admission and before provider dispatch. Its trace is retained separately from the successful Send after the conversation settled. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47109138172) · [Joined live and failure receipts](evidence/live-build-source-handoff-74592964f94.json)

| Post-settlement owner | POST offsets | Elapsed |
| --- | ---: | ---: |
| Source receipt verification and context binding | 8,503.8–8,577.6 ms | 73.8 ms |
| Fresh discovery publication | 8,577.8–8,580.9 ms | 3.1 ms |
| Rules construction and frozen dialogue setup | 8,581.2–8,581.5 ms | 0.3 ms |
| Terminal check and pending execution classification | 8,581.6–8,656.0 ms | 74.4 ms |

The four rows cover **151.6 of 152.7 ms**, leaving **1.1 ms** across transitions. The handoff's source owner reconstructs the receipt and execution from JSON before joining the authority and query. The handoff time includes that check and the context installation. The terminal row includes several classification branches and supplies no per-branch allocation. The POST retained all **102 spans, 77 host-work intervals, 53 App rows, four Jev attempts and five model calls**. Named foreground windows covered **99.48%** of the **41.967 s** POST. The largest remaining gap was **40.9 ms** after prepared-prompt capture and before writer lifecycle recording. The initial **129.0 ms** came from another turn. [Source receipt join](../../src/application_state/agent_conversation/build_source_free.py) · [Disjoint timing partition](evidence/live-build-source-handoff-74592964f94.json)

#### Serving-image paired check

The isolated worker used the deployed `1cc1d2b30b` image, the production `json-file` rotation of three 10 MB files, the ordinary Build stream, synthetic operator sign-in, a disposable App clone and in-memory Core. The image's compiled UI carried one fixture-only guard for its timing constructor. Both arms used the same guard and the same independent browser click, fetch and DOM probes and server transport and writer-ready probes. The off arm disabled browser marks, host and App timing, claim-wait samples, HTTP timing receipts and diagnostic log emission. Ordinary request logging, durable product context, recovery and provider telemetry remained active. [Exact image, fixture and treatment](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365294626)

All **six pairs per case** matched the provider response digest, per-route workload, selected evidence, rendered reply, normalized saved completion and replay. Every arm used **10 physical API requests**. Anchored recorded **386 SELECT tags, 72 commits, zero watched Core calls, two Jev calls and one writer call**. Source-required recorded **959 SELECT tags, 131 commits, seven watched Core calls, six Jev calls and one writer call**. All source arms reopened the same **two** citations at their stored digests. Replay used zero further provider calls. The 24 arms ran in **185 s** through one owned clone, whose cleanup was verified. Two earlier fixture setup attempts produced no timing samples. [Work parity, failed setup and raw sample receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365294626)

| From browser Send | Anchored median on minus off | Anchored approximate detectable difference | Source median on minus off | Source approximate detectable difference |
| --- | ---: | ---: | ---: | ---: |
| Request dispatch | +0.7 ms | 3 ms | −0.65 ms | 2 ms |
| First Jev dispatch | +7.5 ms | 37 ms | −7.0 ms | 40 ms |
| Verified writer-ready | −12.5 ms | 264 ms | +9.1 ms | 88 ms |
| First usable reply | −6.35 ms | 350 ms | +6.65 ms | 90 ms |
| Saved reply in the DOM | +1.3 ms | 353 ms | +0.6 ms | 90 ms |

All five 95% paired-mean intervals include zero. For saved render, the intervals are **−188.7 to +342.7 ms** anchored and **−77.3 to +58.9 ms** source-required. The anchored estimate includes one **+586.9 ms** pair. Detectable differences estimate 80% power at a two-sided 5% level using the measured pair variance. The browser-to-host clock bounds were **0.700–1.125 ms** wide across arms and apply to the server milestones. The browser-only deltas use the browser clock. [Individual paired deltas and uncertainty](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365294626)

All **12 primary enabled traces** read back from Docker with complete retention. Anchored traces measured **32,672–32,698 bytes**, with median encode **1.736 ms** and median synchronous logger return **0.066 ms**. Source traces measured **68,606–68,639 bytes** and retained **81 spans, 60 App rows and 90 work intervals**, with median encode **3.419 ms** and logger return **0.113 ms**. Opening the Trace tabs took **1.2 ms** at the median in both cases. Selecting the execution timeline took a median **315.75 ms** anchored and **316.30 ms** source after the saved-render endpoint. [Retention, components and visualizer](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365294626)

The live source-required Build trace on `1cc1d2b30b` spent **36.0 ms** encoding its primary record and **0.4 ms** inside the synchronous logger. The live Play control spent **10.1 ms** and **0.2 ms** in those scopes. These are actual production component measurements. The paired Send-to-render result applies to the isolated worker with local auth and fixed providers. Exclusive browser and pre-emission observer cost, hosted transport and production contention remain unresolved. [Live timings and paired limits](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365294626)

#### Paired components on the production host

Two separate, network-free workers used the exact images serving Buddy at the start of their runs, `c1e866d71cd` and `ba9745e7fe8`, with the same Docker logging configuration. Each ran 24 alternating pairs per trace shape. Both arms replayed the same synthetic phase and counter schedule. The enabled arm recorded it and ran the shipped emitter against a fixed allowlisted trace. Docker read back 24 exact anchored lines at **32,672 bytes** and 24 exact source lines at **68,606 bytes** per run, with complete retention. The scopes exercised the recorder without issuing App or Core work or a provider request. [Exact revisions, method and individual pairs](https://github.com/Drakosfire/DungeonMindBuddy/pull/5647#issuecomment-7366791616)

| Serving-host sample | Trace shape | Median paired component sum | 95% paired-mean interval | Approximate detectable difference |
| --- | --- | ---: | ---: | ---: |
| Initial | Anchored | 9.8 ms | 9.3–11.0 ms | 1.2 ms |
| Initial | Source-shaped | 21.0 ms | 18.8–27.3 ms | 6.0 ms |
| Successor | Anchored | 10.9 ms | 9.8–16.9 ms | 5.0 ms |
| Successor | Source-shaped | 22.0 ms | 20.5–25.9 ms | 3.8 ms |

Source-shaped recording added **5.3–5.9 ms** for host spans, **2.4–2.8 ms** for synthetic App counters, and about **0.05 ms** for Jev and writer marks at the median. Enabled encoding took **11.8–12.3 ms** and synchronous logger return took **0.5–0.8 ms**. The largest source-shaped component sum was **66.7 ms**. The sum combines disjoint replay measurements. Browser work, actual cursor and SQL overhead, trace snapshot construction, and the effect on the live request critical path remain outside this measurement. [Component deltas and sample ranges](https://github.com/Drakosfire/DungeonMindBuddy/pull/5647#issuecomment-7366791616)

A concurrent attempt timed out after **40 s** without a paired report. The Build request dispatched its first Jev before an intervening deployment and had no captured terminal record. A retry of the replay refused the stale image pin. On the successor, **Retry exact saved turn** ended before another Jev dispatch and the UI still showed recovery. Neither completed component replay coincided with a timed live retrieval turn. The timeout cause and production Send-to-render overhead remain open. [Interrupted attempt and hosting receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5647#issuecomment-7366791616)

#### Ordinary fixed-response pairs on the serving host

The pilot ran the worker from the immutable Buddy image serving `43472c882d7` and used its compiled UI bundle with the same diagnostic constructor switch in both arms. The browser drove ordinary Build Send over a private loopback tunnel. The isolated worker used local fixture authentication, one disposable PostgreSQL App clone reset between arms, synthetic Core fixtures and fixed Jev and writer responses. The worker used production Docker log rotation. The serving container stayed healthy at the same image before and after the run. Its logs recorded 20 request receipts and zero turn POST receipts during the pilot window. The owned worker, App clone and tunnel were removed. The setup measures the ordinary app path on the serving host under its ambient load. Live authentication, overlapping production turns, production data contention and variable provider timing remain outside the comparison. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47037425714)

All four pilot replies saved and reopened with identical product records within each pair. The matched source pair preserved the same reads, writes, provider calls and request counts. Each arm recorded **880 SELECT tags and 105 commits on the POST**, **six fixed Jev calls**, **one fixed writer call**, and the same Core work. Tracing-on retained **85 of 85 spans** in **70,015 bytes**. The anchored pair matched the POST work and saved reply, while the on arm issued more overlapping history and retry reads, accounting for **89 additional SELECT tags and 24 commits** across the full browser window. Its saved-render difference is excluded from the matched comparison.

| Pilot pair | Dispatch | First Jev | Verified writer-ready | First usable | Saved render |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matched source, on minus off | +0.5 ms | +168.8 ms | +619.0 ms | +830.2 ms | +726.8 ms |
| Anchored, different browser workload | +271.9 ms | +1,069.6 ms | +4,652.3 ms | +5,437.6 ms | +6,192.4 ms |

The source pair's browser-to-host offset bounds were **44.9–45.7 ms** wide. Its on arm spent **19.9 ms** encoding the primary trace and **0.4 ms** in synchronous emission. Opening the visualizer after saved render exposed the tabs in **1.2 ms** for either arm. The timeline rendered **576.7 ms** after its click with tracing on and **506.6 ms** with tracing off. The pilot has one matched source pair, so sampling variance and the detectable difference remain unestimated.

In the first attempt, a **9 s** browser watchdog expired before saved render on three arms. One anchored off arm saved and reopened. The timeouts and subsequent worker stream failures are preserved outside the qualified sample. The completed pilot used a **40 s** watchdog in both arms. Earlier setup failures involved an occupied loopback port and an omitted pytest isolation plugin.

The four-row pilot sample SHA-256 is `74471b14566dc7e50403978ee6c0d78e03ea7f4d3089a641d7a5b8e19d72d40a`. Its serving-image and cleanup receipt is `a72fe7ebe8eaa974038b64b43478f4dea7f27c943c56ee9b1f5c2f8a410eeffa`.

Three additional alternating pairs per shape completed on the same serving image with the same watchdog. All 12 repeated arms saved and reopened. Together the two completed runs matched all eight POST workloads and their product records. Each anchored POST recorded **307 SELECT tags and 46 commits** with two fixed Jev calls and one fixed writer call. Every source POST retained the pilot's counts. Four pairs differed in full-window reads. The three additional source pairs varied by **−41 to +82 SELECT tags** and **−11 to +22 commits** between on and off. Those differences came from browser GETs. The three repeated anchored pairs matched both POST and whole-window work.

| From browser Send | Three matched anchored pairs, median on minus off | Anchored detectable difference | Matched source pilot |
| --- | ---: | ---: | ---: |
| Dispatch | −6.5 ms | 349 ms | +0.5 ms |
| First Jev | +72.4 ms | 1,919 ms | +168.8 ms |
| Verified writer-ready | −504.0 ms | 1,276 ms | +619.0 ms |
| First usable | −217.9 ms | 685 ms | +830.2 ms |
| Saved render | −139.1 ms | 875 ms | +726.8 ms |

Detectable differences use the paired standard error, the two-sided 95% t critical value, and the normal 80% power term. The anchored saved-render differences ranged from **−541.3 to +32.4 ms** and the paired-mean 95% interval was **−947.5 to +515.5 ms**. The source sample remains one fully matched pair. Browser-to-host offset bounds across all completed arms were **42.9–45.7 ms** wide, separate from sampling variation. Across all eight on arms the recorded medians for encoding and synchronous emission were **9.4 and 0.5 ms** anchored and **17.9 and 0.7 ms** source. Every on arm retained all spans and every off arm suppressed the diagnostic trace. Visualizer tabs opened **1.0–1.2 ms** after disclosure, and the timeline appeared **424.2–585.3 ms** after its click, measured after saved render in both arms.

The serving container stayed healthy at the pinned image during the repeat, with 39 live request receipts and zero live turn POST receipts in that window. Both completed fixture owners verified App clone removal. The repeated sample SHA-256 is `bb27993d5793a0e002a123d5540d1a83bd1b0a4d1d3655f9d70b042786fd1f5d` and its serving-image and cleanup receipt is `5093a0aa21c7e979c95d059b7a6977fa8502e17f22a33e5398eb12282faf83bf`. These samples verify workload parity at the POST boundary and quantify the sensitivity of the anchored end-to-end comparison. Repeated matched source results and the effect of live production contention remain open.

The retained rows also show how the unmatched browser workload moved with source latency. The times below are on minus off from the server POST ingress clock. GET counts are totals across the captured browser window. All four pairs had equal POST work and matching product records. [Retained sample and hosting evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5680)

| Source pair | GET SELECT tags | GET commits | First Jev | Verified writer-ready | Final HTTP body |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | 0 | 0 | +167.3 ms | +617.4 ms | +757.9 ms |
| Repeat 1 | +57 | +15 | −12.3 ms | +3,478.4 ms | +3,534.9 ms |
| Repeat 2 | −41 | −11 | +191.4 ms | −3,343.1 ms | −3,291.2 ms |
| Repeat 3 | +82 | +22 | +79.8 ms | +4,548.2 ms | +5,056.6 ms |

Full conversation, active messages, context trace, and retry-context GETs account for all counted differences. In each unmatched pair, the arm with more GET work also reached writer-ready later. The aggregate records lack per-request start and end times. A longer turn can trigger more polls, and concurrent polls can compete with turn processing. The sign agreement establishes neither direction of causation nor the cost of tracing. For the next source comparison, match the background GET schedule across arms or record each GET relative to POST ingress and preserve separately the pairs with equal request work through saved render. The combined 16-row input used for this breakdown has SHA-256 `97aaf93516f67259323c244d3b289898675f510d022c7e3be6cd681f4c47664f`.

#### When the browser workloads diverged

On the serving image at `b49402da98f`, four more alternating pairs per shape kept the ordinary browser polling schedule. Both arms used the same independent ASGI clock to record each admitted request's route, ingress, headers, final body, exit and counted work. The fixture also disabled `measure_retrieval_interval` in the off arm. It left durable product records, provider responses, browser Send, and reload verification intact. All **16 arms** saved and reopened, with equal product records and POST operation counts within each pair. All enabled source traces retained **85 of 85 spans**. The serving container stayed healthy on the same image. Its logs retained **49 request receipts and zero turn POST receipts** during the repeat. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47044514742)

All eight pairs started the same number of GETs per route before first Jev. Six differed by writer-ready. Only one pair per shape matched full-window request work when matched by route, status, and counted operations. The matched source pair still started one fewer active-message GET before writer-ready in the on arm, so total work equality can hide a different overlap with retrieval. In source pair 0, the only extra GET started **963.0 ms after** writer-ready on the off arm. That request cannot explain the pair's writer-ready delta.

| Source pair | GET starts through writer-ready, on minus off | Full-window GET starts, on minus off | Send to writer-ready delta | Send to saved render delta |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | −1 | −1,248.0 ms | −1,768.0 ms |
| 1 | +4 | +7 | +3,816.7 ms | +4,283.3 ms |
| 2 | −1 | 0 | −314.4 ms | +94.7 ms |
| 3 | +3 | +1 | +1,743.9 ms | +1,787.8 ms |

The matched anchored pair saved **15.1 ms earlier** with diagnostics on. The whole-window matched source pair saved **94.7 ms later** with diagnostics on. The new sample supplies one pair per shape for that comparison, so it cannot estimate sampling variance or a detectable difference. Browser-to-host offset bounds were **45.2–45.8 ms** wide. The median primary encoding and synchronous log times were **8.7 / 0.2 ms** anchored and **23.3 / 2.5 ms** source. The retained sample SHA-256 is `99f120fab5f2d72d29b9ce8d986e5443a4b8dfd601dd44823174907759ecac87`. The serving-image and cleanup receipt is `9ee971c010aae6793e635395c7fe72cb947c907747bc317921dde3b862d10e31`.

#### Matched source pairs with periodic polling held off

Three source pairs on the same serving image used a fixture-only UI bundle that skipped the **3-second pending-history interval** in both arms. Ordinary Send, the streaming POST, explicit refreshes, saved render and browser reload still ran. The compiled serving bundle was never changed. The comparison measures tracing with the periodic poll held at zero. It leaves the interactive effect of tracing during periodic polling and concurrent live turns open.

All six arms saved and reopened. Each admitted window had **10 requests, 959 App SELECT tags, 131 explicit commits, 18 INSERT tags, 61 UPDATE tags, one DELETE tag, seven watched Core calls, six fixed Jev calls, and one fixed writer call**. Product receipt and reopened evidence digests matched within each pair. GET start counts matched by route before first Jev, before writer-ready, and over the full window. The individual request durations could still vary. All enabled traces retained **85 of 85 spans** in **70,398–70,471 bytes**. Off arms emitted no diagnostic trace. The fixed fixture had equal counted reads, writes, commits and provider calls with tracing enabled and disabled.

| From browser Send | Median on minus off | Range | Detectable difference |
| --- | ---: | ---: | ---: |
| Dispatch | −62.8 ms | −63.8 to −5.5 ms | 99 ms |
| First Jev dispatch | −29.5 ms | −281.4 to +170.8 ms | 673 ms |
| Verified writer-ready | −996.3 ms | −1,883.8 to +1,334.9 ms | 4.94 s |
| First usable reply | −963.9 ms | −1,958.7 to +1,988.1 ms | 6.10 s |
| Saved render | −813.3 ms | −2,052.6 to +2,108.9 ms | 6.35 s |

The saved-render paired mean was **−252.3 ms**, with a **95% interval of −5.56 to +5.06 s**. The detectable differences use the same paired standard-error calculation as the anchored study. These six arms cannot resolve a small end-to-end effect. Browser-to-host clock bounds were **43.3–44.0 ms** wide. Primary encoding took a median **16.6 ms** and the synchronous logger call **1.3 ms**. Opening the visualizer after save took **1.1 ms on / 1.2 ms off** to show the tabs and **506.0 / 506.3 ms** from a timeline click to visible activity. The medians describe these three pairs.

The serving container stayed healthy at `b49402da98f`, with **24 live request receipts and zero live turn POST receipts** during the sample. The runner verified App clone removal and the post-run container check found no isolated workers or databases. The sample SHA-256 is `5ad4f311c2fd7a30c83f9c8c553eed1a5f266223f8d2ffba982148386b4f47c3`. The hosting and cleanup receipt is `3e3a50e7ebbf08cd4c123dfaff853e6057e4feb300e9899dbc65c24ad97e4866` and the compiled fixture bundle receipt is `91b2b38fbf722d1909ab1776222e04772f7f423647b67ecee265facd77e384ba`.

#### Serving-host repeat with ordinary polling

On the image serving `a645275b78f`, five alternating pairs per shape kept the browser's ordinary **three-second pending-history poll**. The isolated Build worker used the compiled serving UI with only the diagnostic constructor switch, one disposable App clone reset between arms, fixed Jev and writer responses, and the serving log configuration. Both arms used an independent browser clock and recorded admitted requests from ingress through exit on the same independent server clock. The browser opened the visualizer only after saved render. [Image deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47058326053) · [Per-arm timings and counts](evidence/ordinary-polling-trace-cost-a645275b78f.json)

All **20 arms** saved and reopened. Each pair matched the product digest, including its fixed responses, saved reply, evidence and exact source reopens where applicable. The anchored POST recorded **307 SELECT tags, 46 commits, two Jev calls and one writer call** per arm. The source POST recorded **880 SELECT tags, 105 commits, seven watched Core calls, six Jev calls and one writer call** per arm. Each pair also matched the other counted POST operations. All off arms emitted zero diagnostic trace records. Full-window request work varied on two anchored pairs and four source pairs because their browser GET workloads differed.

| Browser Send to milestone | Anchored, all five pairs | Source, all five pairs | Source, matched requests and checkpoints |
| --- | ---: | ---: | ---: |
| Dispatch | +4.0 ms | +82.8 ms | +13.4 ms |
| First Jev dispatch | −43.7 ms | −73.8 ms | −73.8 ms |
| Verified writer-ready | −12.6 ms | −88.1 ms | −88.1 ms |
| First usable reply | +22.1 ms | −127.7 ms | −127.7 ms |
| Saved render | −130.4 ms | +32.3 ms | +32.3 ms |

Values are median on minus off. The last column is the only source pair with equal request work over the admitted window and equal GET work started before first Jev and writer-ready. Timing of individual GETs still varied. The other source pairs' saved-render differences ranged from **−2.84 to +2.82 s**. Those pairs show what the ordinary polling runs did, with the two effects of tracing and different request work unresolved. A longer turn can trigger more polling, and polling can compete with execution.

Three anchored pairs matched full-window work, giving **−133.4 ms** median saved-render difference and a **754 ms** estimated detectable difference. Two anchored pairs also matched GET work at both checkpoints. Their median was **+51.2 ms**, with a **2.50 s** detectable difference. The single matched source pair supplies no estimate of sampling variance. The all-pairs detectable differences were **2.20 s** anchored and **3.64 s** source, including the variation from different GET work. The linked evidence gives the standard-error estimates and intervals for all five milestones. Browser-to-server offset bounds were **44.6–45.3 ms** wide, separate from sampling variation.

Primary trace encoding and synchronous emission medians were **7.0 / 0.27 ms** anchored and **14.5 / 0.70 ms** source. Visualizer tabs appeared **1.1 ms** after disclosure in both arms and shapes. Median click to visible timeline was **419.5 ms on / 439.4 ms off** anchored and **475.6 ms on / 454.4 ms off** source. The independent end-to-end comparison cannot isolate browser mark creation and host span collection at this sensitivity.

Each enabled source POST retained **85 of 85 spans** and all **60 App rows**, but only **96 of 99 retrieval-work intervals**, in **71,839–71,986 bytes**. The work-row ceiling clipped the trace before the total byte ceiling was reached. Treat these source runs as valid for independent endpoint timing and partial for step accounting. [Work retention owner](../../apps/live_control_server/services/agent_turn_trace.py)

The production container stayed healthy on the same image. During the sample its logs showed **230 request lines and zero turn timing records**. The worker, App clone, and tunnel were removed. This measures the ordinary application path with polling on the serving host under ambient activity. It leaves contention from overlapping live turns and a sensitive matched source estimate open. The two local launch attempts before the successful run stopped before contacting the host because the Python interpreter lacked the PostgreSQL module or repository import path.

#### Matched source pairs with one history refresh

On serving revision `51751128dbe`, five alternating fixed-response source pairs used the ordinary Build Send, stream, saved publication and reopen paths. In the isolated UI fixture, the first eligible tick of the existing three-second loop could trigger one periodic history refresh per arm. Later ticks skipped that refresh. Submit and terminal refreshes and the independent live context-trace reads stayed active. Each arm recorded one eligible tick. This places both arms under a limited dose of real history work. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47068079203) · [Per-arm timings and counts](evidence/one-history-poll-trace-cost-51751128dbe.json)

All ten arms saved and reopened the same fixture reply and exact citations. All five pairs matched product records and POST work, including **880 SELECT tags, 105 commits, seven watched Core calls, six fixed Jev calls, and one fixed writer call**. Pairs 1, 2 and 3 also matched GET work by route, status and counted operations before first Jev, before writer-ready, and over the full admitted window. Each of those arms made **18 requests**, with **1,028 SELECT tags and 150 commits**. The tagged commits include read-only transactions.

| From browser Send | Median on minus off, matched pairs | Matched range | Estimated detectable difference |
| --- | ---: | ---: | ---: |
| Dispatch | −17.9 ms | −70.8 to −10.9 ms | 97 ms |
| First Jev dispatch | +75.6 ms | −123.5 to +129.5 ms | 396 ms |
| Verified writer-ready | +107.9 ms | −729.0 to +201.6 ms | 1.52 s |
| First usable reply | +108.3 ms | −734.7 to +164.4 ms | 1.50 s |
| Saved render | −61.5 ms | −782.7 to +172.4 ms | 1.48 s |

The matched saved-render paired-mean 95% interval was **−1.46 to +1.01 s**. The detectable differences are approximate 80%-power thresholds at a two-sided 5% level. Browser-to-host offset bounds were **44.6–45.1 ms** wide. Exact GET workload matching still allows different start and end times. The saved-render comparison cannot resolve a several-hundred-millisecond effect.

The two unmatched pairs added **one and two context-trace GETs**, respectively, in the enabled arm over the full window. Their saved-render deltas were **+1.34 s** and **+4.65 s**. In pair 0, equal GET work had started through writer-ready. Its extra context-trace GET came later and cannot explain the earlier writer-ready delta. In pair 4, the pre-first-Jev and pre-writer-ready work also differed. The [activity inspection owner](../../apps/live-control-ui/src/planSurface/components/BuddyTurnInspection.tsx) schedules another context-trace read two seconds after each successful read while the turn is running. This loop is independent of the [history refresh](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx). Each fully matched arm issued five context-trace GETs, totaling **35 SELECT tags and ten commits**. The GETs support live activity and ran in both diagnostics arms. They are part of the request workload and are outside the cost of the measurement switches themselves.

All five enabled primary traces retained **85 spans, 60 App rows and 99 work rows** in **74,846–75,163 bytes**. No companion was required. Encoding and synchronous logger return took median **14.7 ms** and **0.98 ms**. Trace tabs appeared after **1.1 ms** in both arms, and median timeline click to visible activity was **473.0 ms on / 478.4 ms off**. Opening the visualizer followed the timed saved frame.

Separately, a network-free Chromium replay used the current browser timing class with the same constructor guard in both treatments. It replayed two Send work intervals, seven marks, and three history refreshes with ten child intervals each. In **24 alternating pairs of 500 iterations**, browser marks and interval recording together added median **21.2 µs per replay** (batch-average paired range **20.4–22.0 µs**). The off arm created zero marks. This isolates the synchronous recorder under that fixed shape. It excludes React rendering, real requests and DOM settlement. [Browser recorder](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts) · [Component samples](evidence/one-history-poll-trace-cost-51751128dbe.json)

The production container remained healthy on the same image and recorded **127 request log lines and zero turn timing lines** in the fixture window. The isolated worker, owned App clone and private tunnel were removed. The natural polling cohort and these one-refresh pairs answer different questions. Live production contention and a sensitive end-to-end estimate remain open.

#### Current serving-image repeat with ordinary polling

On `580b0fd7573`, five alternating Build anchored pairs and five source-required pairs kept the normal history and context-trace polls. All 20 arms passed through Send, delivery and reopen with identical per-pair product digests. The isolated worker used the compiled serving UI with the diagnostic constructor switch, fixed provider responses, one App clone reset between arms, and the serving log configuration. The measured POST work was equal within each pair. Each anchored POST recorded **307 SELECT tags, 46 commits, two Jev calls and one writer call**. Each source POST recorded **880 SELECT tags, 105 commits, seven Core-adapter calls, six Jev calls and one writer call**. The commits include read-only transactions. The off arms emitted no primary diagnostic records. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076926859) · [Per-arm samples](evidence/ordinary-polling-trace-cost-580b0fd7573.json)

| From browser Send | Anchored median on minus off | Source median on minus off |
| --- | ---: | ---: |
| Dispatch | −18.1 ms | −24.6 ms |
| First Jev dispatch | −14.6 ms | −223.9 ms |
| Verified writer-ready | +942.7 ms | −503.2 ms |
| First usable reply | +1,424.8 ms | −501.5 ms |
| Saved render | +1,678.6 ms | −533.2 ms |

These medians include unequal polling workloads. No anchored pair matched full-window request work. One source pair matched full-window work and work started before first Jev, but reached writer-ready with different GET work already started and different GET routes still in flight. No pair matched full-window work and both checkpoints. The matched-before-first-Jev source subset had four pairs and a **−298.8 ms** median. Before writer-ready, two anchored pairs and one source pair matched both started work and the routes in flight. Request durations could still differ. The all-pairs saved-render ranges were **−0.31 to +2.63 s** anchored and **−1.95 to +3.39 s** source. Their estimated detectable differences of **1.89 s** and **3.38 s** include polling variation. No fully matched saved-render detection threshold can be estimated for this run. The browser-to-host clock bounds were **44.7–46.1 ms** wide. The earlier one-refresh comparison retains its **1.48 s** matched saved-render threshold under that controlled workload. [One-refresh comparison](#matched-source-pairs-with-one-history-refresh)

Primary encoding and the synchronous log call took median **7.94 / 0.98 ms** anchored and **15.53 / 1.51 ms** source. All enabled source primary records retained **85 spans, 60 App rows, and 105 work intervals** in **75,484–75,635 bytes**. Opening the visualizer after save took median **1.0 / 1.1 ms** on/off to show anchored tabs and **412 / 434 ms** to show the anchored timeline. Source medians were **1.1 / 1.1 ms** to tabs and **437 / 471 ms** to timeline. These are component observations and exclude live-turn contention. During the fixture window the serving container remained healthy and recorded **45 ordinary request lines and zero live turn timing records**. The isolated worker, App clone and tunnel were removed.

#### Current source pairs with controlled polling

On the same serving image, five alternating fixed-response Build source pairs allowed one eligible periodic history tick and held the recurring two-second activity timers in both fixture arms. Turn lifecycle reads, Send, streaming, terminal refresh, and explicit reopen still used their usual owners. The change applied only to the copied browser bundle. All ten arms saved and reopened with identical per-pair product digests and exact fixture citations. Each arm made **15 requests**, including **two context-trace reads**, with **1,007 SELECT tags, 144 commits, seven watched Core calls, six fixed Jev calls, and one fixed writer call**. The complete request multisets and work started before first Jev and verified writer-ready matched in all five pairs. GET routes still in flight at each checkpoint also matched. [Per-arm timings and work](evidence/controlled-polling-trace-cost-580b0fd7573.json) · [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076926859)

| From browser Send | Median on minus off | Paired range | Estimated detectable difference |
| --- | ---: | ---: | ---: |
| Dispatch | +13.8 ms | −6.9 to +78.7 ms | 54.5 ms |
| First Jev dispatch | +19.8 ms | −311.2 to +1,084.0 ms | 928 ms |
| Verified writer-ready | +5.0 ms | −9,586.1 to +2,376.2 ms | 7.77 s |
| First usable reply | −41.5 ms | −9,727.1 to +2,831.1 ms | 8.00 s |
| Saved render | +182.2 ms | −10,217.9 to +3,073.1 ms | 8.47 s |

The saved-render paired-mean 95% interval was **−7.68 to +5.32 s**. Browser-to-host clock bounds were **43.4–43.9 ms** wide. Pair 4 accounts for the largest difference. Its first-Jev-to-writer-ready interval was **5.77 s on / 15.04 s off**. The in-flight full-history and activity requests did the same counted work but took **0.27 / 2.09 s** and **0.15 / 1.44 s** respectively in the on/off arms. This localizes the difference to a measured interval under equal counted work. It leaves the share attributable to contention and other scheduling variation unresolved. The threshold includes pair 4, and this comparison cannot resolve a small saved-render effect.

Primary encoding and synchronous logging medians were **11.90 / 0.48 ms**. The five enabled primary logs retained **85 spans, 60 App rows and 105 work intervals**, each in **75,457–75,528 bytes**. Off arms emitted no primary diagnostics. After save, visualizer tabs appeared in median **1.0 / 1.1 ms on/off** and the timeline in **433 / 465 ms**. The isolated worker, App clone and tunnel were removed. The production container stayed healthy and recorded **26 ordinary requests and zero live turns** during this fixture, so the sample leaves contention with another live turn unmeasured.

#### Matched anchored and source pairs on the writer-admission release

On serving revision `a3190e11b7d`, one isolated worker ran **six alternating diagnostics-on/off pairs per shape** through the ordinary Build composer, authenticated streaming route, and saved history. The worker used the deployed image, a copy of its UI bundle, one reset App clone, in-memory Core, and fixed Jev and writer responses. Both arms held recurring history and activity timers in the copied UI. Submit, terminal refresh, explicit reads and reload still used their existing product paths. The treatment switched diagnostic recording and emission. Independent browser and server taps measured both arms. [Serving activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47093390825) · [Per-arm measurements and qualification](evidence/matched-trace-cost-a3190e11b7d.json)

All 24 arms saved and reopened. Every pair matched product and fixed provider output digests, watched App and Core work, physical requests, work started before first Jev and writer-ready, and the GET routes still in flight at both checkpoints. Each arm made **10 physical requests**. Anchored arms counted **386 SELECTs, 72 commits, 13 INSERTs, 21 UPDATEs, zero watched Core calls, two Jev calls and one writer call**. Source arms counted **959 SELECTs, 131 commits, 18 INSERTs, 61 UPDATEs, one DELETE, seven watched Core calls, six Jev calls and one writer call**. Each source arm reopened two exact citations. Replaying saved delivery issued zero additional provider calls. During the fixture window the serving host recorded **199 live activity receipts and zero live turn timing records**. The isolated worker, clone and tunnel were removed.

| From browser Send | Anchored paired median delta | Anchored detectable difference | Source paired median delta | Source detectable difference |
| --- | ---: | ---: | ---: | ---: |
| Dispatch | −3.3 ms | 312 ms | −28.0 ms | 64 ms |
| First Jev dispatch | +72.0 ms | 822 ms | +62.2 ms | 296 ms |
| Verified writer-ready | +98.4 ms | 2.604 s | +155.5 ms | 2.179 s |
| First usable reply DOM | +77.0 ms | 2.880 s | +170.0 ms | 2.321 s |
| Saved reply DOM | +216.0 ms | 2.962 s | +161.4 ms | 2.588 s |

Deltas are diagnostics-on minus off. Browser marks have 0.1 ms display precision. First Jev and writer-ready use the midpoint of the browser-to-host clock bounds, with at most **45.1 ms** of additional midpoint uncertainty per paired delta. Detectable differences are estimates at approximately 80% power from the six paired observations per shape. All paired-mean 95% intervals include zero. For saved DOM the intervals are **−1.052 to +3.410 s** anchored and **−1.759 to +2.140 s** source. The **+5.136 s** anchored pair and the **−2.601 s / +3.107 s** source extremes remain in the estimate. Matching request counts and phases leaves live host scheduling and the cost of concurrent work unresolved. This comparison cannot establish a small end-to-end overhead or attribute the outliers to tracing.

Diagnostics-on primary encoding and synchronous emission medians were **7.49 / 0.21 ms** anchored and **16.48 / 0.45 ms** source. After save, tabs appeared at median **1.0 / 1.1 ms** on/off for anchored and **1.2 / 1.1 ms** for source. Timeline panel medians were **419 / 426 ms** anchored and **496 / 491 ms** source. These component times have separate boundaries from Send-to-saved. Anchored primaries retained all 49 spans. Source primaries were **79,721–79,937 bytes**, retained all 60 App rows, omitted eight or nine ordinary spans and six work intervals, and emitted one App child companion per turn. The fixtures therefore measured source trace retention and emission under byte pressure. [Retained pair deltas, component samples and omissions](evidence/matched-trace-cost-a3190e11b7d.json)

#### Paired timing with one competing history read

On serving revision `74592964f94`, alternating diagnostics-on/off arms used normal Build Send, streaming delivery, saved publication and reopen in an isolated copy of the serving worker. Both arms used the same compiled browser bundle overlay, a reset App clone, in-memory Core, fixed provider responses, and existing lifecycle reads. Recurring history and activity timers were held in both arms. The off fixture also bypassed the local Send checkpoint introduced after the earlier pairs. The browser overlay and request scheduler ran only in the fixture.

Each target POST released one authenticated active-message GET on the same worker when its request body arrived. The GET used the real history handler with a one-row limit, which excludes dialogue warmup, and used the same App clone. An in-process request excluded the competing browser and network legs. Retained intervals require the GET to overlap the target POST. The export checks status, counted work, normalized response digest, total and checkpoint request work, fixed provider results, saved reply and citation identity. Work with unresolved differences stays in the evidence and outside the matched estimates.

The first setup stopped before launching a worker because the deployed browser constructor had gained a recovery argument. The successful fixture pinned the exact revised bundle and switched off the added diagnostic checkpoint in the off arm.

All **24 arms** saved and reopened with **11 measured requests** apiece. All **six pairs per shape** matched product and provider digests, total request work, and GET routes in flight at first Jev and writer-ready. Both treatments had equal counted App reads, mutations and commits, Core calls, and provider calls. In each arm the competing read contributed **seven SELECT tags and two read-only commits**, with no writes, Core activity or provider calls. The contender overlapped the POST for **131.8–238.1 ms** anchored and **146.2–224.7 ms** source-required. The read ended before first Jev in every arm. [Serving activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47109138172) · [Per-arm timings, counts and evidence digests](evidence/contended-trace-cost-74592964f94.json)

| From browser Send | Anchored median delta | Anchored detectable difference | Source median delta | Source detectable difference |
| --- | ---: | ---: | ---: | ---: |
| Dispatch | +1.6 ms | 60 ms | +4.7 ms | 65 ms |
| First Jev dispatch | +59.0 ms | 69 ms | −100.4 ms | 708 ms |
| Verified writer-ready | +223.3 ms | 968 ms | +78.1 ms | 2.377 s |
| First usable reply DOM | +217.6 ms | 1.364 s | +81.7 ms | 2.404 s |
| Saved reply DOM | +243.3 ms | 2.981 s | +222.7 ms | 2.497 s |

Deltas are diagnostics-on minus off. Detectable differences estimate 80% power from the observed paired spread. Browser marks have **0.1 ms** display precision. The midpoint join for first Jev and verified writer-ready adds up to **43.5 ms** of clock-bound uncertainty to a paired delta. The anchored first-Jev paired-mean interval on the browser timeline was **+3.8 to +107.6 ms** before that uncertainty. The same comparison on the POST clock had a median **+38.5 ms** and a paired-mean interval of **−26.6 to +103.4 ms**. Saved-DOM mean intervals were **−0.881 to +3.610 s** anchored and **−2.358 to +1.404 s** source-required. The source and anchored samples therefore leave subsecond saved-render overhead unresolved. This comparison measures tracing under a fixed competing read near ingress. It leaves concurrent live turns and contention during terminal encoding and logging unmeasured.

Median primary encoding and synchronous sink time were **9.20 / 0.26 ms** anchored and **20.21 / 0.59 ms** source-required. The subsequent short record had median encoding below **0.24 ms** in both shapes. After save, the visualizer tabs appeared in median **1.05 / 1.00 ms** on/off anchored and **1.10 / 1.10 ms** source-required. Timeline visibility took **437 / 417 ms** and **497 / 491 ms**, respectively. Each source primary kept **87 of 90 spans**, **64 App rows**, and **107 work rows** in **79,787–79,817 bytes**. The production container stayed healthy on the same image and emitted **63** routine request records and zero live turn timing records during the fixture. The fixture worker, owned App clone, and private tunnel were removed. [Component samples and retention counts](evidence/contended-trace-cost-74592964f94.json)

#### Paired timing with a competing terminal history read

On the same serving image, the matched fixture moved its one extra history read to terminal finalization after durable writer completion. In both arms the read ran through the authenticated active-message handler with a one-row limit and a cursor before sequence one. The cursor kept the returned page independent of the newly completed reply. A fixture gate let finalization proceed when the competing request reached its first App SELECT. The read ran in the same worker and App clone. The gate wait is measured separately, and the paired browser and durable-to-body timings include that wait.

The independent worker clock brackets the diagnostic-on encode and emission separately. In the off arm it brackets the ordinary finalize call at the same product boundary. Pair qualification requires overlap in both arms and equal competing response, work, and foreground outcome. This measures tracing with a bounded history competitor. It leaves contention from a second full live turn unmeasured.

All **24 arms** saved and reopened. The six pairs per shape matched the competing reply digest, foreground result, request counts and work, and GET routes in flight at the two earlier checkpoints. Each contender added **seven SELECT tags and two read-only commits** to both treatments. No instrumentation-only App mutation, read, Core call or provider call appeared in the matched work counts. The source-required pairs preserved exact citation reopening. Every diagnostic-on encode and emission interval overlapped the read, and the same finalize call overlapped the read in all off arms. [Same-image deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47109138172) · [Exact POST intervals and cohort evidence](evidence/terminal-contended-trace-cost-74592964f94.json)

| Same-host boundary | Anchored median on minus off | Anchored paired-mean 95% interval | Source median on minus off | Source paired-mean 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Fixture wait for first competing SELECT | −1.20 ms | −13.47 to +3.67 ms | −1.87 ms | −6.81 to +3.89 ms |
| Terminal finalization | +8.44 ms | +6.71 to +10.84 ms | +23.06 ms | +19.21 to +26.94 ms |
| Finalize start to final POST body | +8.28 ms | −0.17 to +18.06 ms | +21.78 ms | +8.34 to +44.52 ms |
| Durable completion to final POST body | +2.60 ms | −9.38 to +17.14 ms | +15.43 ms | +0.75 to +49.05 ms |

For finalization, exclusive of the fixture wait, the sample could detect approximately **2.74 ms** anchored and **5.13 ms** source-required at 80% power. During diagnostics-on finalization, overlapping primary encoding took median **7.48 ms** anchored and **21.45 ms** source-required, and overlapping synchronous emission took **0.66 ms** and **1.03 ms**. Median gate waits in on/off arms were **15.91 / 20.37 ms** anchored and **16.49 / 17.51 ms** source-required. Durable completion to body includes the gate, finalization, and response work. The host had **60** routine live request records and zero live turn timing records during the fixture. It stayed healthy on the same image and the isolated worker, App clone and tunnel were removed.

| From browser Send | Anchored median delta | Anchored detectable difference | Source median delta | Source detectable difference |
| --- | ---: | ---: | ---: | ---: |
| Dispatch | −17.4 ms | 128 ms | +40.7 ms | 68 ms |
| First Jev dispatch | −112.6 ms | 1.475 s | +38.2 ms | 628 ms |
| Verified writer-ready | −12.4 ms | 2.395 s | +101.1 ms | 1.988 s |
| First usable reply DOM | +24.4 ms | 2.565 s | +107.8 ms | 2.013 s |
| Saved reply DOM | +55.3 ms | 2.551 s | +282.7 ms | 2.250 s |

The saved-DOM mean intervals were **−2.155 to +1.689 s** anchored and **−1.474 to +1.916 s** source-required. The direct boundary resolves tracing cost during terminal competition. The saved-render comparison cannot resolve a difference at the scale of the measured finalization cost. [Per-arm browser and worker marks](evidence/terminal-contended-trace-cost-74592964f94.json)

#### Hosted live activity receipts

The ordinary context-trace GET now has a `context_trace_timing` receipt on the existing request log. Successful reads return the opaque `X-Buddy-Context-Trace-Request` header. The log records the authorized durable turn ID, response attempt count and bytes, hosted principal and World access, route access, the App snapshot and response validation. Denied or failed reads keep their timing and outcome without a successful receipt or a logged turn ID. The instrumented route is the context-trace root GET. Prompt, passage and assertion subroutes use their existing paths.

The snapshot breaks out the existing schema readiness check, the SELECT that reconstructs execution, the attempts SELECT, trace decoding and replay projection. SQL tags, connection and transaction metrics may nest inside those phases. Handler return to response headers brackets framework serialization and handoff. The boundary records the work already performed, including reconstruction even when there is no new provider decision. It adds no App, Core or provider calls. [Activity GET route](../../apps/live_control_server/routes/agent.py) · [App read owner](../../src/application_state/agent_conversation/context_trace_store.py)

For a same-host join, use the successful GET's durable turn ID to find the primary trace and its POST `turn_timing` record. Subtract the POST's `request_start_monotonic_ms` from the GET's and add the individual GET offsets. Compare intervals by intersection with the POST and its writer-ready boundary. The common monotonic field is a host clock, with 0.1 ms recording resolution. Browser Send remains on the browser clock. Time spent in adjacent GETs may overlap each other and the POST and does not establish their contention cost.

On `51d76c0e846`, a fresh signed-in Build source turn saved and reopened its citation. First Jev dispatched at **1.962 s**, verified writer-ready was **81.617 s**, and the POST handed off its final ASGI body at **99.852 s**, all from server ingress. The trace joined **23 successful activity GETs** for the same turn, from **3.184 to 97.859 s** including the last GET's exit. All started after first Jev and **20** started before writer-ready. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47073059871) · [Joined receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5711#issuecomment-7373352917) · [Exact activity request intervals](evidence/live-activity-overlap-51d76c0e846.json)

These reads returned **2,221,378 bytes** and recorded **115 connections, 276 SELECT tags, and 69 commits** with zero mutation tags. Median ingress-to-body was **1.989 s**. The union of those request windows covers **47.053 s** of the POST, including **37.133 s** before writer-ready. The App snapshot portion covers **39.183 s** across the POST and **30.756 s** before writer-ready. These are concurrent work windows. The capture does not isolate their effect on the turn.

| Disjoint child work inside the App snapshots | Total across 23 reads |
| --- | ---: |
| Schema readiness | 1.451 s |
| Execution reconstruction SELECT and fetch | 3.016 s |
| Trace attempts SELECT and fetch | 0.299 s |
| Trace payload decoding | 0.031 s |
| Binding checks and replay projection | 32.885 s |
| Outside these five children | 1.501 s |

Binding checks and replay projection accounted for **84%** of the measured snapshot workload. The reconstruction SELECT is a separate timed scope and includes its driver round trip and fetch. The evidence leaves the individual checks inside replay projection, server contention, and browser-to-host offset open for this sample.

#### Production span retention

The work-row collection bound is **128**. The preceding 96-row bound dropped three intervals on all five source arms in the [ordinary-polling comparison](#serving-host-repeat-with-ordinary-polling). A local replay reused one retained source envelope and repeated three known supplemental rows to test the 99-row shape. The old bound encoded **71,986 bytes** with 96 rows. The new bound encoded **72,297 bytes** with 99 rows and the same ordinary spans, App rows, provider attempts and writer milestones. Collection plus encoding increased by a median **0.005 ms** over 48 alternating local pairs, with pair deltas from **−0.037 to +0.038 ms**. The three original discarded rows could not be reconstructed from that log. The existing **80,000-byte** ceiling still applies and can trim longer records. [Retention owner](../../apps/live_control_server/services/agent_turn_trace.py)

The retention change raised the one allowlisted record to **80,000 UTF-8 bytes**. The deployed sink uses `json-file` with three 10 MB files. In 24 local alternating pairs, the anchored event was identical at **28,027 bytes** with both caps. A pressure shape using production App, work and provider rows and comparable spans grew from **47,989 to 71,448 bytes**, retaining all 77 spans. All **48 pressure events** read back exactly through the disposable Docker sink. Median paired synchronous logging return increased **0.0055 ms**, with a range of **−1.4474 to +0.0737 ms**. This measures pre-encoded records on the local sink. [Exact Docker and component evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7363792338)

The first signed-in Build attempt on `2b9c56a7a2` reached Jev and lost its terminal worker record during the next cutover. The browser's history check briefly returned 401 on the successor. Normal sign-in restored the existing session. On the healthy `a8f7a7662e` descendant, whose server and dependencies match `2b9c56a7a2`, the same ordinary recap question completed under `agent-trace-b852732a506e` and durable turn `a9b6a3c7-df46-4546-a0b4-4ae1a482707d`. The saved reply and supporting citation reopened after reload. The protected execution view initially reported unavailable while the browser timing panel remained readable. [Initial activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47008050889) · [Serving activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47008282264) · [Failures and live receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7364089583)

The **72,328-byte** event retained all **19 ordered phase spans, 58 cumulative spans, 67 App operations, 89 work intervals, six Jev attempts and seven model calls**. Offline replay produced identical bytes at the new cap. At the old cap, that same input dropped all ordinary spans and seven work rows, including final selection preparation and authorization intervals. The App and provider rows matched. The same POST ledger gains **450.2 ms** of named coverage from the retained records. In 24 local alternating pairs on the exact metadata, the median projection and encoding delta was **−0.1195 ms** at 80,000 versus 48,000 bytes, with a range of **−0.1851 to −0.1044 ms**. The live primary event spent **87.1 ms** on projection and encoding and **27.5 ms** in the synchronous logger. Production load and diagnostic-on versus diagnostic-off latency remain unmeasured by this cap comparison. [Exact same-input replay and production emission](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7364089583)

On the ASGI clock, the first Jev call started at **2,261.4 ms**. Named foreground App work covered **1,462.6 ms** before dispatch and the broader union covered **1,907.0 ms**, leaving **354.4 ms**. Six dispatch-to-headers intervals totaled **3,028.9 ms**. Writer-ready came at **126,373.5 ms**, durable completion at **149,034.3 ms** and final ASGI handoff at **157,176.4 ms**. The named union brackets **98.52%**, leaving **2,327.4 ms** after excluding background renewals and projection umbrellas. The largest single gap is **370.0 ms** between pending Rules restore and the settled retrieval pass. Terminal enqueue to frame start contributes **300.5 ms** and reply capture to completion start **277.1 ms**. These intervals bracket unresolved work. [Named server intervals and coverage](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7364089583)

The **8,142.1 ms** from durable completion to final body includes **2,493.9 ms** of full Turn validation, **2,605.2 ms** of native identity and query resolution and **2,379.6 ms** of base context projection. On the separate browser clock, dispatch took **8.6 ms** from Send, context-ready arrived at **120,581.0 ms**, first usable DOM at **132,155.0 ms**, saved DOM at **152,724.3 ms**, and terminal receipt and validation at **157,281.8** and **157,283.7 ms**. The active-message GET returned **7.1 ms** before the saved frame and supplied it. Its joined host receipt bracketed **439.7 ms** of route scope and **1,320.4 ms** of App read. A dialogue warmup began after that GET's final body and took another **4,181.2 ms** on the host clock. The next full-history read has no joined browser end or receipt ID. [Browser marks, history join and App counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7364089583)

#### Shared retrieval driver entry

The preceding Build trace left **370.0 ms** between pending Rules restore and settled retrieval. The shared driver now times construction and coroutine preflight, with nested claim snapshot and owner validation timings for pending Build. The owner check serializes and validates the full Turn in memory and looks up its settlement. The prepared query equality check occurs afterward inside preflight. [Build call path](../../apps/live_control_server/services/build_jev_harness.py) · [Shared driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Turn owner validation](../../src/application_state/agent_conversation/build_pending_native.py)

The first signed-in Build attempt on `b0e00af6d5` reached Jev, then lost its stream during a deployment. The capture has no terminal trace for that attempt. The healthy successor `eb175d1483` carries the same server code and dependencies, with navigation UI and documentation changes. A fresh source-required Build turn and saved-context Plan and Play turns completed on that image with full trace retention. All three replies reopened after reload. Build's citation reopened its supporting passage. [Initial deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47011704449) · [Successor deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47011975005) · [Exact joined receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5633#issuecomment-7364627851)

| Case and trace suffix | First Jev from ingress | Verified writer-ready from ingress | Final server body from ingress | Saved DOM from Send |
| --- | ---: | ---: | ---: | ---: |
| Build recap `012d58fc0cd5` | 2,484.0 ms | 117,259.8 ms | 141,249.8 ms | 138,786.3 ms |
| Plan saved title `bbcd2db483da` | 2,293.8 ms | 8,277.7 ms | 12,536.5 ms | 13,546.3 ms |
| Play saved heading `eade762454d8` | 2,109.2 ms | 8,952.0 ms | 13,463.5 ms | 14,001.3 ms |

On Build, the restore-to-pass interval was **282.5 ms**. The shared preflight accounted for **281.5 ms**. Inside it, owner validation took **191.7 ms**, including the full Turn JSON round trip and settlement lookup. Snapshot and driver initialization were below the printed **0.1 ms** resolution. About **1.0 ms** fell between the named windows, including **0.6 ms** from constructor end to preflight start. The first settled pass took **1,218.4 ms**, including **797.7 ms** of offer projection. The earlier 370.0 ms bracket came from a different turn. [Build offsets and overlap](https://github.com/Drakosfire/DungeonMindBuddy/pull/5633#issuecomment-7364627851)

Build recorded **66 App operations, 91 work intervals, six Jev attempts and seven model calls** in **73,287 log bytes**. Foreground App work covered **1,454.9 ms** before the first Jev dispatch. App writer authorization and completion took **10,682.5 ms** and **11,733.9 ms** respectively, including nested work. The union through final body covered **139,317.3 ms**. The largest of the remaining **1,932.5 ms** was **678.5 ms** after reply capture and before completion. Draft capture when required, usage finalization and client close fall inside that transition. Their individual timings remain open. Primary trace encoding took **34.5 ms** and the synchronous logger call **0.4 ms**. [Build timing and retention receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5633#issuecomment-7364627851)

The Plan control returned from preflight before candidate preparation and recorded zero Graph queries and fresh source reads. Its committed revision request consumed **210.6 ms** of the **217.2 ms** Send-to-dispatch window. The Play control asked to use only the saved scene and still ran **504.0 ms** of source authority preparation and a **1,408.6 ms** Graph statement query. Two source preparation App operations committed, with zero fresh source batch closures. The Play skip therefore remains unproven for this request. The guard uses the admitted intent's defer field, which the trace does not record separately. [Play preparation guard](../../apps/live_control_server/services/plan_jev_driver.py) · [Saved-context receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5633#issuecomment-7364627851)

#### Writer capture to completion

The shared writer records separate offsets for the existing draft capture, provider usage capture and client close. Draft and usage scopes capture App operation counts, including durable trace appends when present. An attempted capture can have empty App metrics if the guard or trace capacity stops the append. On the ordinary shared success path, the scopes follow reply capture and precede App writer completion. On failed generation the fallback capture and usage can precede the same client close without a completion interval. Earlier non-shared writer paths can capture the draft before reply capture. Use the union of the three named windows against the outer capture-to-completion interval. The client close window includes any asynchronous wait at that boundary. [Shared writer](../../apps/live_control_server/services/plan_jev_writer.py) · [App context capture](../../apps/live_control_server/services/agent_context_trace_collector.py)

The Plan saved-title request completed on `74b14d64bf`. The first reload returned 502 during deployment. The same saved reply reopened on `1cc1d2b30b`, which retained the exact writer, App and retrieval code. The Play saved-heading and source-required Build turns completed there, and the replies and Build citation reopened after reload. Build's first citation disclosure collapsed during hydration. The second open showed the exact supporting passage. All three primary traces reported complete retention. [Original deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47015178882) · [Successor deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47015426959) · [Exact traces and browser checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365002144)

| Surface and trace suffix | Reply captured to App completion start | Draft capture | Usage capture | Client close | Uncovered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plan `056a07bb4afe` | 191.0 ms | 152.4 ms | 35.7 ms | 0.5 ms | 2.4 ms |
| Play `ea23d2fb58bf` | 106.5 ms | 82.5 ms | 23.1 ms | 0.7 ms | 0.2 ms |
| Build `d838a6d3a26d` | 268.8 ms | 180.1 ms | 88.4 ms | 0.1 ms | 0.2 ms |

In all three cases, each draft capture used one connection, five SELECT tags and one commit. Each usage capture used one connection, four SELECT tags and one commit. Both are durable context observations on the existing reply path. The deployed instrumentation separates their App work from SDK close. Timings are based on the printed **0.1 ms** offsets, on the server clock only. The earlier **678.5 ms** gap was a different turn. [App and transport boundaries](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365002144)

The new Build trace retained **68 App operations, 93 work intervals, six Jev attempts and seven model calls** in **74,294 bytes**. The server ledger named **114,220.2 of 115,272.4 ms**, using the foreground interval union and excluding background renewals and response projection umbrellas. The biggest remaining interval was **222.6 ms** from the end of pending-source App settlement to the start of Rules restoration. On the browser clock the first usable reply appeared at **101.605 s** and the saved reply at **114.941 s**. These live windows measure existing work. The diagnostic-on versus diagnostic-off production effect still requires a paired comparison. [Production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5640#issuecomment-7365002144)

### Production upper bound for terminal trace emission

In the four joined, completed anchored turns below, the host samples the turn trace's `elapsed_ms` before projecting the allowlisted record, encoding it, and calling the logger. The handler or stream worker returns its final response after that call. Final response-body handoff follows. Subtract the trace start offset and recorded elapsed duration from the handoff offset on the joined server clock. The remainder is an upper bound on the blocking time of terminal trace projection, encoding, and the logger call in that sample. It also includes response construction, stream handoff where applicable, and ASGI send. [Trace finalization](../../apps/live_control_server/services/agent_turn_trace.py) · [Build response](../../apps/live_control_server/services/build_jev_harness.py) · [Plan and Play response](../../apps/live_control_server/services/agent_turn_service.py) · [Stream response](../../apps/live_control_server/services/build_construction_stream.py)

| Revision and case | Trace suffix | Trace starts from ASGI entry, ms | Trace elapsed, ms | Final ASGI handoff, ms | Upper bound, ms |
| --- | --- | ---: | ---: | ---: | ---: |
| `36ba65837c` Plan saved page | `6e276a1a4201` | 131.9 | 14,128 | 14,361.9 | 103 |
| `0cbdd576d2` Build saved page | `fddc07677cb8` | 123.5 | 13,283 | 13,471.2 | 65 |
| `0cbdd576d2` Plan saved page | `1c7e32613c64` | 157.9 | 14,814 | 15,096.3 | 125 |
| `0cbdd576d2` Play saved scene | `1e6ef4953384` | 90.0 | 14,373 | 14,546.5 | 84 |

The bound rounds up after allowing 0.1 ms for the two rounded offsets. The trace's integer duration is truncated, which can widen the bound by less than 1 ms. These four samples establish a ceiling of **65–125 ms** for the part of terminal trace emission that could delay the final server body. They leave its exclusive cost, earlier trace collection, asynchronous log handling and contention, and browser delivery unmeasured. The retained slow Build source turn lacks the HTTP join, so this bound does not cover a production trace near the retention limit. The fixed-input on/off estimates above apply to the local fixture. [Plan hosted receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5542#issuecomment-7353520540) · [Shared Send receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933)

The hosted turn receipt now separates trace finalization, the log-only snapshot, retention and JSON encoding, and the synchronous logger call. The primary trace and the additional trace emitted while projecting a saved receipt have separate timings. The runtime response-ready mark bounds remaining response construction after the primary log. Subtract the nested receipt-trace intervals before assigning its exclusive time. The route records the response model dump. On streams, terminal enqueue, event serialization, and the iterator resumption after sending the terminal frame distinguish pending delivery from serialization and handoff. The last ASGI body also has its own send interval. On JSON replies, response rendering and framework work are still bracketed together between the model dump and response start. These marks use the existing server request clock. An interrupted stream can have a terminal delivery start without an end, and work after HTTP exit is absent from that HTTP receipt. Asynchronous sink work and browser receipt still need separate measurement. [Hosted request timing](../../apps/live_control_server/services/agent_turn_http_timing.py) · [Trace emitter](../../apps/live_control_server/services/agent_turn_trace.py) · [Stream handoff](../../apps/live_control_server/services/build_construction_stream.py)

## Cross-surface observations and remaining work

The earlier signed-in run at `815e3d08e9` reached saved render on all six controls. The anchored controls recorded zero fresh source settlements. Each source-required turn closed one read batch and reopened a body citation. Two additional turns interrupted before Jev headers and showed a visible failure in Plan at **15.064 s** and Play at **10.574 s**. Their saved turns remained interrupted. The 24,000-byte trace cap omitted ordinary spans in several source cases. [Signed-in matrix and bindings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209) · [Retention work](https://github.com/Drakosfire/DungeonMindBuddy/pull/5503#issuecomment-7338221979)

| Surface | Anchored Send to saved | Source-required Send to saved |
| --- | ---: | ---: |
| Build | 29.013 s | 53.047 s |
| Plan | 20.788 s | 44.113 s |
| Play | 13.365 s | 24.561 s |

The table below reconciles the eight retained server traces through writer-ready, or through trace end on interruption. `Other measured` is the union of exclusive retained host phases and headers-to-body time outside App and the Jev wire window. It excludes the `runtime_dispatch` and `runtime_to_admission` umbrellas. Named App windows include work performed by callbacks inside those windows. App and the Jev wire windows have zero overlap in these retained cases. Headers-to-body time can overlap App and is counted once. Values are rounded from the server offsets. [Trace IDs and browser outcomes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Case | Server cutoff | First Jev dispatch | Named App | Jev wire | Other measured | Unallocated | Ordinary spans retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Build anchored | 19.097 s | 2.156 s | 13.558 s | 0.867 s | 0.573 s | 4.099 s | 21/21 |
| Build source | 43.583 s | 5.579 s | 29.336 s | 1.734 s | 0.552 s | 11.961 s | 0/33 |
| Plan anchored | 15.682 s | 7.202 s | 8.199 s | 0.913 s | 1.367 s | 5.203 s | 22/22 |
| Plan source | 32.685 s | 4.832 s | 17.713 s | 1.380 s | 0.552 s | 13.040 s | 6/32 |
| Play anchored | 6.384 s | 4.428 s | 2.935 s | 0.282 s | 0.588 s | 2.578 s | 27/27 |
| Play source | 17.503 s | 5.129 s | 7.855 s | 0.748 s | 1.075 s | 7.825 s | 23/35 |
| Plan interrupted | 13.185 s | 4.554 s | 4.046 s | 5.433 s | 0.339 s | 3.367 s | 21/21 |
| Play interrupted | 10.102 s | 4.207 s | 1.863 s | 5.065 s | 0.688 s | 2.486 s | 25/25 |

The interrupted rows use the interval from wire entry to the interruption where no headers arrived. A successful prior attempt also contributes to Plan's wire total. All three anchored traces retained their ordinary spans and still have unallocated time. The source cases have both retention losses and boundaries that lacked individual measurements. [Interrupted turns and trace retention](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

### Bounds from matched browser and server stream events

The browser marks dispatch before fetching and terminal receipt after parsing the terminal result from that same request. The server marks terminal frame delivery start before yielding the frame. On the browser Send clock, server ingress can be no earlier than browser dispatch and no later than browser terminal receipt minus server ingress-to-terminal-start duration. These nominal bounds use the printed 0.1 ms readings and assume the two monotonic clocks advance at the same rate during each sample. That rate agreement was unmeasured. The bounds leave request travel and response travel plus parsing unallocated. Use the terminal stream event for the join since a concurrent history GET can supply the saved DOM earlier. [Browser terminal parser](../../apps/live-control-ui/src/api/buildConstructionStream.ts) · [Server terminal delivery](../../apps/live_control_server/services/build_construction_stream.py)

| Case and trace suffix | Send to dispatch, ms | Send to terminal receipt, ms | Ingress to terminal frame start, ms | Send to ingress bounds, ms | Send to first Jev bounds, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build source `b852732a506e` | 8.6 | 157,281.8 | 157,135.1 | 8.6–146.7 | 2,270.0–2,408.1 |
| Plan source `a36fb3dab456` | 393.1 | 40,462.9 | 39,930.9 | 393.1–532.0 | 3,687.4–3,826.3 |
| Play source `13f69e29614d` | 1.1 | 50,858.0 | 50,806.9 | 1.1–51.1 | 3,327.1–3,377.1 |
| Play anchored `03e238451fb3` | 2.7 | 18,925.5 | 18,821.9 | 2.7–103.6 | 4,098.7–4,199.6 |
| Build source `012d58fc0cd5` | 8.6 | 141,354.1 | 141,249.0 | 8.6–105.1 | 2,492.6–2,589.1 |
| Plan saved title `bbcd2db483da` | 217.2 | 12,893.3 | 12,536.1 | 217.2–357.2 | 2,511.0–2,651.0 |
| Play saved heading `eade762454d8` | 1.9 | 13,555.7 | 13,463.1 | 1.9–92.6 | 2,111.1–2,201.8 |

In all seven samples, time on the host before the first Jev call accounts for most of the Send-to-first-Jev interval. The earlier Plan source sample also spent **393.1 ms** in the browser before dispatch. These are individual observations on different revisions and turns. [Build receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5626#issuecomment-7364089583) · [Plan receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5588#issuecomment-7359984066) · [Play receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7360230941) · [Latest three turns](https://github.com/Drakosfire/DungeonMindBuddy/pull/5633#issuecomment-7364627851)

### Before the first Jev dispatch

Offsets are milliseconds from server trace start. Measured coverage is the union of the named App and retained host intervals clipped to first dispatch, excluding the dispatch and admission envelopes. The remainder is elapsed time without an exclusive attribution. The open windows can contain work observed by an envelope or lost to retention. This clock begins inside the route and does not cover browser preparation or all ingress and authentication. [Trace identities and browser bindings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Case | First dispatch | Measured coverage | Unallocated total | Largest unallocated interval | Interval duration |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build anchored | 2,155.7 | 1,839.8 | 315.9 | 136.5–285.6 | 149.1 |
| Build source | 5,578.5 | 4,233.8 | 1,344.7 | 0.0–923.8 | 923.8 |
| Plan anchored | 7,202.1 | 3,584.6 | 3,617.5 | 1,244.4–4,663.7 | 3,419.3 |
| Plan source | 4,832.3 | 2,629.5 | 2,202.8 | 404.1–2,512.0 | 2,107.9 |
| Play anchored | 4,428.2 | 2,195.0 | 2,233.2 | 453.2–2,649.2 | 2,196.1 |
| Play source | 5,129.3 | 2,663.7 | 2,465.6 | 579.8–2,999.9 | 2,420.1 |
| Plan interrupted | 4,553.8 | 2,170.3 | 2,383.5 | 293.1–2,624.0 | 2,330.9 |
| Play interrupted | 4,207.1 | 2,261.1 | 1,946.0 | 616.6–2,518.1 | 1,901.5 |

On anchored Plan, runtime creation ended at **1,244.4 ms**, the admission envelope opened at **1,443.0 ms**, and the first named App acceptance operation began at **4,663.7 ms**. All 22 ordinary spans survived. The ordinary path creates a policy adapter, conditionally reads canonical conversation history and retained navigation, and enters the Plan harness before acceptance. These are call-path candidates for narrower measurement. The trace gives no per-operation time or evidence of which conditional reads ran in that window. [Plan and Play runtime dispatch](../../apps/live_control_server/services/agent_turn_service.py) · [HTTP route and stream entry](../../apps/live_control_server/routes/agent.py)

On anchored Play, runtime creation ended at **453.2 ms**, native candidate preparation began at **2,649.2 ms**, and App acceptance began at **2,686.7 ms**. All 27 ordinary spans survived. For source-required Build, Plan, and Play, ordinary span retention was 0/33, 6/32, and 23/35 respectively. The gap offsets locate where to inspect the call path across surfaces. They cannot establish that those three source turns spent the time on the same work.

#### App work before first dispatch in production

The nonoverlapping App rows wholly before first Jev include acceptance, claim, authorization, prompt capture where separately recorded, and acknowledgement. Every listed SELECT and commit count is a driver count inside those rows. The mutation column also uses driver tags and is part of the named App time. [Signed-in trace and case identities](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

| Case | Named App, ms | Outside named App, ms | Driver SELECT / mutation / commit | Mutation-tag time, ms |
| --- | ---: | ---: | ---: | ---: |
| Build anchored | 1,351.2 | 804.5 | 61 / 11 / 7 | 881.4 |
| Build source | 4,233.8 | 1,344.7 | 61 / 11 / 7 | 2,628.2 |
| Plan anchored | 2,485.0 | 4,717.1 | 44 / 9 / 9 | 1,563.6 |
| Plan source | 2,262.0 | 2,570.3 | 44 / 9 / 9 | 1,273.9 |
| Play anchored | 1,646.7 | 2,781.5 | 49 / 12 / 9 | 876.2 |
| Play source | 1,896.9 | 3,232.4 | 49 / 12 / 9 | 1,110.2 |
| Plan interrupted | 1,870.4 | 2,683.4 | 44 / 9 / 9 | 1,031.1 |
| Play interrupted | 1,572.8 | 2,634.3 | 49 / 12 / 9 | 1,032.5 |

In each surface, the recorded statement and commit counts are the same across the cases. Build source took **2.883 s** longer than Build anchored inside the named rows, including **1.747 s** more under mutation-tagged statements. Plan anchored was slower than Plan source by **2.370 s** before first dispatch, of which **2.147 s** fell outside named App rows. Time outside the App rows still includes the host work identified above. Input and storage conditions varied, so neither contrast establishes the cost of changing source scope.

#### Local admission call attribution

Six focused local tests at `0aff42d9a4` ran the ordinary admission code with fixed transports and one disposable App clone. Build and Plan used the in-process HTTP route. Play called the same service and harness directly with a saved Run fixture, so its offsets begin at service entry. The controls exercise saved context; the anchored Build fixture carries an explicit Graph reference and still runs a Graph query before first dispatch. The rows below show timings within each case. The request-to-dispatch total uses a different start boundary from the earlier production table. [Build HTTP fixture](../../tests/test_surface_native_build_ordinary.py) · [Plan continuation fixture](../../tests/test_plan_authored_references.py) · [Plan source fixture](../../tests/test_native_plan_assertions.py) · [Play harness fixture](../../tests/test_play_authored_source_references.py)

| Local case | Start to first wire, ms | Runtime created to App acceptance start, ms | App acceptance / claim / first send acknowledgement, ms | Driver SELECTs / explicit commits before wire |
| --- | ---: | ---: | ---: | ---: |
| Build anchored with saved mechanics | 495.4 | 26.1 | 63.5 / 57.4 / 59.6 | 89 / 19 |
| Build source-required | 379.2 | 8.1 | 81.6 / 56.2 / 55.5 | 83 / 19 |
| Plan saved-page continuation | 294.8 | 10.6 | 62.0 / 58.8 / 56.5 | 56 / 13 |
| Plan source-required | 307.0 | 1.2 | 84.3 / 60.6 / 55.2 | 60 / 15 |
| Play saved Run | 352.6 | 17.1 | 65.3 / 58.8 / 56.1 | 96 / 19 |
| Play automatic source selection | 332.4 | 12.9 | 62.4 / 54.4 / 56.6 | 96 / 19 |

The Plan continuation spent **9.65 ms of its 10.55 ms pre-acceptance interval** loading one completed turn, through four SELECTs and one read-only commit. Plan receipt preparation took another **0.69 ms**. In the two listed Play cases, the canonical history read returned zero turns and still took about **6.4–6.5 ms**, with three SELECTs and one read-only commit. Play also prepared the opening candidates before acceptance, within the pre-acceptance interval. The adapter constructor took at most **0.03 ms** per captured case. None exercised the conditional retained-navigation read. The shared history call defaults to up to 50 full turns, with each row reconstructed and decoded. The sample establishes that the shared path can read full history before acceptance. It leaves the cost in the 3.419 s production Plan gap unmeasured. [Shared runtime call path](../../apps/live_control_server/services/agent_turn_service.py) · [App history service](../../src/application_state/agent_conversation/service.py) · [Full-turn page reader](../../src/application_state/agent_conversation/repository.py)

The local span nesting also distinguishes acceptance from first dispatch. Protected prompt storage took **13.0–50.1 ms** across the eight captured turns and was inside the authorization envelope. The two Build controls spent **48.7–52.9 ms** in update and readback inside the first acknowledgement. This stage measures the interval through returned state. The write, reconstruct, decode and validation costs still need their own measurements. Neither interval can be added to its enclosing authorization or acknowledgement. [First-dispatch owner](../../apps/live_control_server/services/agent_turn_service.py) · [App producer outcome](../../src/application_state/agent_conversation/service.py)

### From writer-ready to saved reply

The same six completed traces separate the writer's transport and App settlement. The named App union is clipped to ready through durable completion. It is part of elapsed time and can overlap the writer phases.

| Case | Ready to writer dispatch | Writer dispatch to SDK result | Ready to durable completion | Named App within ready to durable |
| --- | ---: | ---: | ---: | ---: |
| Build anchored | 1.121 s | 2.649 s | 8.490 s | 5.641 s |
| Build source | 0.859 s | 2.247 s | 7.923 s | 0.855 s |
| Plan anchored | 0.569 s | 0.922 s | 3.471 s | 2.380 s |
| Plan source | 2.768 s | 1.595 s | 9.627 s | 6.682 s |
| Play anchored | 0.600 s | 1.562 s | 6.037 s | 3.750 s |
| Play source | 0.636 s | 2.170 s | 6.014 s | 3.673 s |

The Build source trace dropped two App rows after writer-ready, so its 0.855 s is the visible App contribution. Server completion and browser saved render use separate clock origins in this matrix. [Writer correlations and saved-render marks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5502#issuecomment-7337932209)

#### Production reply capture and settlement ledger

Five later signed-in traces retained all named App windows from writer-ready through durable completion. The table uses milliseconds from the server turn trace start. The last column uses the joined ASGI clock and gives elapsed time from durable completion to final response-body handoff. A dash marks a missing observation. [Source-required Build](https://github.com/Drakosfire/DungeonMindBuddy/pull/5528#issuecomment-7352575511) · [Plan HTTP join](https://github.com/Drakosfire/DungeonMindBuddy/pull/5542#issuecomment-7353520540) · [Three anchored controls](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933)

| Revision and case | Trace suffix | Writer-ready | Transport dispatch | First preview | SDK result | Reply captured | Durable completion | Durable to ASGI handoff |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `6eddc28622` Build source | `fd7aa3282778` | 75,794.7 | 77,555.4 | 80,916.4 | 81,695.0 | 86,957.2 | 101,452.8 | — |
| `36ba65837c` Plan saved page | `6e276a1a4201` | 9,599.4 | 10,320.9 | — | 12,419.9 | 13,031.0 | 14,126.9 | 103.1 |
| `0cbdd576d2` Build saved page | `fddc07677cb8` | 9,863.4 | 10,234.8 | 11,621.9 | 12,009.5 | 12,545.8 | 13,281.7 | 66.0 |
| `0cbdd576d2` Plan saved page | `1c7e32613c64` | 10,314.8 | 10,839.6 | — | 12,715.8 | 13,435.3 | 14,812.3 | 126.1 |
| `0cbdd576d2` Play saved scene | `1e6ef4953384` | 10,154.0 | 10,833.3 | — | 12,312.5 | 13,044.2 | 14,372.0 | 84.5 |

The shared writer records SDK entry before dispatch. Build does so through `record_pending_build_writer_lifecycle`. Plan and Play use `record_provider_outcome`. After transport returns, `writer_reply_capture` selects and durably captures the exact reply. `writer_completion` covers claim shutdown and Rules/App completion, including reply validation and settlement. The HTTP record marks final body handoff after the last ASGI send returns. Browser receipt and saved DOM still have separate timestamps. [Writer owner](../../apps/live_control_server/services/plan_jev_writer.py) · [Lifecycle and claim owner](../../apps/live_control_server/services/agent_turn_service.py) · [Rules completion](../../apps/live_control_server/services/native_rules_runtime.py) · [ASGI timing](../../apps/live_control_server/main.py)

Each App cell gives the exact start and end offsets and driver counts in the order SELECT / mutation / commit. Commit counts include read-only transactions. These three envelopes are disjoint in each turn. Within an envelope, SQL, lock, readback, and validation timers can overlap. The last column subtracts the capture and completion envelopes from SDK return through durable completion. The writer also captures the draft and usage and closes the client between those envelopes. Their individual times remain unknown in these samples. [App observation](../../src/application_state/storage_observation.py) · [Writer owner](../../apps/live_control_server/services/plan_jev_writer.py)

| Trace suffix | SDK-entry acknowledgement | Reply capture | Completion | SDK to durable outside capture and completion, ms |
| --- | --- | --- | --- | ---: |
| `fd7aa3282778` | 75,795.2–77,546.5 (13 / 1 / 1) | 81,695.0–86,957.1 (20 / 2 / 3) | 87,432.6–101,452.8 (22 / 2 / 2) | 475.5 |
| `6e276a1a4201` | 9,599.7–10,320.4 (8 / 1 / 1) | 12,420.0–13,030.9 (16 / 2 / 3) | 13,134.5–14,126.9 (17 / 2 / 2) | 103.7 |
| `fddc07677cb8` | 9,864.3–10,234.3 (13 / 1 / 1) | 12,009.6–12,545.7 (20 / 2 / 3) | 12,626.9–13,281.7 (22 / 2 / 2) | 81.3 |
| `1c7e32613c64` | 10,315.0–10,839.1 (8 / 1 / 1) | 12,715.9–13,435.3 (16 / 2 / 3) | 13,547.1–14,812.3 (17 / 2 / 2) | 111.9 |
| `1e6ef4953384` | 10,154.3–10,825.6 (9 / 1 / 1) | 12,312.6–13,044.1 (17 / 2 / 3) | 13,179.6–14,372.0 (17 / 2 / 2) | 135.6 |

Build source and Build saved page recorded identical SELECT, mutation, and commit counts in all three envelopes. Reply capture plus completion took **19.282 s** on the source turn and **1.191 s** on the saved-page turn. Counts alone cannot explain the difference. In the source turn's **14.020 s** completion envelope, the recorded metric durations sum to **3.190 s** before subtracting overlap. At least **10.830 s within completion** is outside those metrics, separate from the residual before writer-ready. The two Build turns have different inputs and revisions, so the observed difference does not isolate an effect of source count or product changes. [Build source receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5528#issuecomment-7352575511) · [Build saved-page receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933)

Shared writer completion now records claim shutdown and Rules completion inside the existing App envelope. Rules completion contains separate intervals for output normalization, answer-context capture, and result acceptance. Acceptance covers the existing App completion call or the Plan authoring callback, including its proposal preparation. The App statement and transaction metrics still belong to the outer envelope. Reconcile elapsed time using interval unions and report any time within Rules completion outside its three child intervals. A stopped claim records a failed shutdown before Rules completion starts. Failed output or acceptance keeps the corresponding failed interval. The retained production examples above predate this split. [Claim shutdown and writer completion](../../apps/live_control_server/services/plan_jev_writer.py) · [Rules completion](../../apps/live_control_server/services/native_rules_runtime.py)

#### Production completion after a browser interruption

Serving revision `926eed967b` ran the same ordinary signed-in Build recap question. The browser reported a connection interruption and offered recovery. The host continued attempt 1 under `agent-trace-bca7b69d040c`. **Check saved request** showed the completed reply after the worker finished. The same durable turn `dc499e2e-b239-454d-83a6-6581a8d8b5b7` reopened after reload without sending a Retry. The full-document citation preview expanded after reload. This capture establishes saved reply delivery and leaves independent source-text verification open. [Signed-in recovery receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5554#issuecomment-7355486715) · [Image publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46944368828) · [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46944808265)

| Completion work | Start–end on turn trace, ms | Elapsed, ms | Within |
| --- | ---: | ---: | --- |
| Completion envelope | 158,109.3–170,409.8 | 12,300.5 | — |
| Claim shutdown | 158,109.3–158,121.9 | 12.6 | Completion |
| Rules completion | 158,122.1–170,409.7 | 12,287.6 | Completion |
| Host output normalization | 158,123.5–161,594.6 | 3,471.1 | Rules completion |
| Answer-context capture | 161,594.9–162,371.8 | 776.9 | Rules completion |
| App result acceptance | 162,372.9–170,368.0 | 7,995.1 | Rules completion |

The top-level children cover all but **0.3 ms** of the envelope. The disjoint Rules children leave **44.5 ms** inside their parent. The App acceptance call includes locked proof and access rechecks, mutations, readback, and commit. The enclosing App metrics recorded **22 SELECTs, two mutations, and two commits**. Their timed categories total **5,878.1 ms** before removing overlap. Even if every recorded storage interval fell inside the **7,995.1 ms** acceptance envelope, at least about **2.12 s** there would remain outside those metrics. Individual storage times lack offsets for an exclusive breakdown. Host output normalization precedes acceptance, and the App path normalizes the locked result again. This capture measures the first pass and brackets the second inside App acceptance. [Host output owner](../../apps/live_control_server/services/native_rules_runtime.py) · [App completion owner](../../src/application_state/agent_conversation/service.py)

The worker trace started **132.8 ms** after ASGI entry. HTTP recorded disconnect at **88,885.3 ms** and final body handoff at **88,885.9 ms**, before writer-ready at **143,200.8 ms** from trace start. Durable completion at **170,409.9 ms** from trace start was **81,657.4 ms** after the ASGI disconnect on the joined server clock. That HTTP body mark closes the interrupted stream. The browser's separate Send clock recorded dispatch at **6.9 ms** and first usable and saved render at **172,068.0 ms**. Terminal receipt and validation were unobserved. [Stream handoff](../../apps/live_control_server/services/build_construction_stream.py) · [HTTP timing](../../apps/live_control_server/main.py)

All **53 App rows**, **six Jev attempts**, and **seven model-call rows** survived. The Jev dispatch-to-headers total was **2,968.8 ms**. Provider usage was **97,800 tokens** with no price. The trace retained **64 of 68 work rows** and **9 of 68 ordinary spans**. All five completion intervals survived. The writer-selection settlement interval is absent, although the corresponding App writer-selection record and the writer-preparation intervals survived. The missing interval prevents full pre-authorization reconciliation on this turn. [Trace retention owner](../../apps/live_control_server/services/agent_turn_trace.py)

The follow-up collector allowed up to 96 work intervals. Compact JSON left more space within the 48,000-byte log bound used at that revision. The selected-evidence settlement interval has the same retention priority as writer preparation and completion. The trace reports losses when collection or encoding reaches a cap. The focused tests exercise up to 87 actual collection intervals alongside App, provider, and span rows. [Retention checks](../../tests/test_agent_turn_trace.py)

#### Production retention of both writer boundaries

The three signed-in turns on `91fe60a3029f` retained both the host normalization and App result acceptance intervals. To bound unmeasured work inside acceptance, subtract the sum of **all** timed App counters in the enclosing completion operation from the narrower acceptance interval. Some counters overlap and some can occur outside acceptance, so the result is a conservative lower bound. Host normalization and answer-context capture precede acceptance. Their values are measured separately and are excluded from this bound.

| Surface | Completion operation | First output normalization | Answer-context capture | App result acceptance | At least this much acceptance falls outside reported App counters |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build `agent-trace-28636b666671` | 8,869.4 ms | 2,886.3 ms | 307.6 ms | 5,672.4 ms | 2,812.6 ms |
| Plan `agent-trace-c927d7fdc69d` | 4,450.5 ms | 505.1 ms | 125.3 ms | 3,816.9 ms | 2,124.0 ms |
| Play `agent-trace-3b66538a8082` | 8,931.2 ms | 3,064.6 ms | 306.1 ms | 5,555.1 ms | 2,690.6 ms |

For base replies, App loads the locked Rules ledger and captured reply, normalizes again against that state, and separately validates and persists the completion binding. The retained counters do not isolate the locked normalization from the other checks. This is the largest identified unassigned product-work interval in each of these acceptance calls. [Host Rules completion](../../apps/live_control_server/services/native_rules_runtime.py) · [App completion](../../src/application_state/agent_conversation/service.py)

The base acceptance path records `native_completion_output_verification` after fetching the captured reply. It includes locked normalization and the comparison to the result offered by the writer. `completion_binding_validation` brackets the existing binding construction and validation before the write. `write_readback` covers the claimed completion update, context-trace close, and returned Turn decode. The root transaction commit has its own driver counter. SQL and decode counters may overlap these inclusive phases. Rejected output can record a failed verification with no binding, write, or commit. Replays that return a stored completion before proof verification skip these counters. The Rules-mixed output verification still has no dedicated counter. [App storage observation](../../src/application_state/storage_observation.py) · [Claimed completion write](../../src/application_state/agent_conversation/repository.py)

#### Locked base-reply acceptance in production

On deployed `0fae9bdd9b4`, ordinary signed-in recap questions ran serially. The three named acceptance phases each occurred once in the retained completion operation. Their call paths are disjoint. The last column subtracts only those three phases from acceptance. It includes other App work such as owner checks, locked loads, Rules and captured-output reads, and commit. Whole-operation driver counts cannot divide that residual because some SQL and decoding are already inside the three named phases. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47053610416)

| Surface and trace | Host normalization before acceptance | App acceptance | Locked output proof | Completion binding validation | Write and readback | Outside the three App phases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Build `agent-trace-844b1e3994d9` | 3,978.2 ms | 10,294.3 ms | 3,960.2 ms | 2,240.3 ms | 1,957.1 ms | 2,136.7 ms |
| Plan `agent-trace-c40a3eefe777` | 1,108.6 ms | 3,198.3 ms | 594.8 ms | 541.6 ms | 1,190.8 ms | 871.1 ms |
| Play `agent-trace-1f6ab044c540` | 1,524.6 ms | 5,367.2 ms | 2,882.3 ms | 1,043.6 ms | 1,059.2 ms | 382.1 ms |

All three replies saved and reopened their citations. Plan and Play retained all rows. Each of their `writer_completion` operations recorded **17 SELECT tags, two mutation tags, and two commits**. One commit belongs to the earlier answer-context capture within that operation. Their statement counts match. The different proof and binding durations do not isolate which input or execution conditions caused the difference.

Build's locked output proof and binding checks together took **6.20 s** of **10.29 s** in App acceptance, after **3.98 s** of earlier host normalization. Its completion operation recorded **22 SELECT tags, two mutation tags, and two commits**. The **237.482 s** server POST had **99.15%** coverage by the named interval union. The **79,753-byte** log retained **91 of 97 spans, 92 of 104 work rows, and all 73 App rows**, including every App acceptance counter above. Coverage and retention are separate from the remaining **2.14 s** outside the three child phases. Existing SQL, decoding and transaction counters overlap the new phases and cannot allocate that remainder exclusively.

The base path separates four more existing parts of acceptance. Pending Build's input validation includes its pre-transaction `TurnResult` JSON round trip. Locked owner validation covers the initial lock, Turn load, access and claim checks, and saved-result replay. The proof-input counter aggregates two separate intervals, the locked Rules owner read and the captured-output read. The pre-write counter covers the final pending access and expiry checks and closure of the unused Rules ledger. A rejected Rules revision leaves one failed proof-input interval and skips output verification and pre-write work. A stored-result replay may finish during owner validation. Connection setup, commit, and any optional work after the claimed Turn write remain outside these counters. [App acceptance owner](../../src/application_state/agent_conversation/service.py) · [Unused Rules closure](../../src/application_state/agent_conversation/rules_authority_store.py)

On `deef7b48aae`, a signed-in Build recap reply saved and reopened its citation. Trace `agent-trace-ea44795633c7` joins durable turn `307f8748-6c8d-4ba0-9760-0f83537fee64` to its **165.498 s** POST. The **79,977-byte** record retained all **75 App rows**, including the acceptance counters, and **87 of 103 spans and 93 of 108 work rows**. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47056167992)

| Disjoint App acceptance work on this Build turn | Calls | Elapsed |
| --- | ---: | ---: |
| Pending `TurnResult` input validation | 1 | 2.4 ms |
| Locked owner validation | 1 | 1,271.2 ms |
| Locked Rules and output capture reads | 2 | 15.0 ms |
| Locked output proof | 1 | 2,142.2 ms |
| Completion binding validation | 1 | 1,743.5 ms |
| Final checks before the Turn write | 1 | 159.5 ms |
| Turn write and readback | 1 | 1,399.5 ms |
| Outside the measured phases | — | 271.9 ms |
| **App acceptance** | — | **7,005.2 ms** |

The four new counters cover **1,448.1 ms** of the **1,720.0 ms** that the previous three counters would leave outside timed phases in this same turn. The initial locked load took **210.3 ms** inside owner validation, which also includes Turn decode and ownership checks. The two completion-operation commits totaled **66.1 ms** across the acceptance and earlier answer-context transactions. That sum does not give the acceptance commit time. The remaining **271.9 ms** includes transaction entry or exit, optional work after the write, and transitions between scopes. The earlier Build trace recorded **230.4 ms** of locked load outside its three named phases. Its **2,136.7 ms** window has no complete breakdown from these new counters. [Transaction owner](../../src/application_state/agent_conversation/service.py)

In **24 alternating local pairs of 5,000 iterations**, the five empty scope invocations for these four counters added a median **3.30 μs** per iteration, with pair averages from **3.27 to 3.36 μs**. This isolates counter recording with the same request-local observer in both arms. The retained component sample SHA-256 is `7fdab553517f44e045c2c7ec9c82d33422685161476fe0935ae40b4509fa4edf`.

In **24 alternating local pairs of 5,000 iterations**, adding the three empty counter scopes inside the same observer cost a median of **2.03 μs** per iteration, with a **2.00–2.09 μs** range over pair averages. This isolates the timing scopes and counter recording. It leaves database, serialization, hosted scheduling and end-to-end effects to the separate comparisons. The retained component sample SHA-256 is `b8602b054cd84e2347e8c917c07c6bf0cc828688d9848095a931beba8c914814`.

The signed-in source-required Build turn on `af4dafa3a3` reopened after reload under durable ID `dc805fb8-a4c6-468e-94ca-0807dde5909a`. The reopened citation displayed the supporting sentence in the document body. The host record `agent-trace-4cd751a1e3ff` retained all **68 work intervals, 53 App operations, six Jev attempts, and seven model-call rows**. It retained **22 of 68 ordinary spans**. The log event including its prefix was **47,891 bytes**. [Signed-in receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551) · [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46948036304)

| Key interval | Start–end on turn trace, ms | Covered and remaining |
| --- | ---: | --- |
| Settled evidence through App writer authorization start | 92,224.8–99,642.9 | **7,409.5 of 7,418.1 ms** in the union of writer preparation. The interval leaves **8.6 ms**. |
| Completion | 113,152.5–122,250.5 | **7,118.5 ms** of App acceptance, **1,779.3 ms** of host output normalization, **196.5 ms** of answer capture, **0.6 ms** of claim shutdown, and **3.1 ms** outside these children. |

Pre-App authorization took **3,778.2 ms** within writer preparation, including **2,040.0 ms** of work commitment. App acceptance still leaves at least about **4.29 s** outside the completion envelope's **2,826.1 ms** of finer storage metrics, even if all those intervals fell inside acceptance. Six Jev attempts spent **2,820.7 ms** from dispatch to headers. Verified writer-ready was **105,003.4 ms**. This capture verifies both writer boundaries on one live route. Provider and evidence differences across the earlier samples leave end-to-end speedup unproven. [Joined host trace and retained counts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551)

Through writer-ready, named App intervals account for **60,276.4 ms**, Jev wire **2,820.7 ms**, and disjoint retained host, work, and Jev headers-to-body intervals **33,066.1 ms** outside those two groups. This leaves **8,840.2 ms** outside retained windows. The largest open interval is **62,708.0–66,363.7 ms**, from `plan_jev_request_preparation` ending to `controller_pre_app_authorization` starting. The next Jev call has yet to dispatch at either end. The shared controller now measures `controller_sdk_preparation` from SDK entry to the authorization callback, including a nested `controller_context_mode_selection` for the existing policy check on the prepared request. A failure before authorization closes the preparation interval and leaves continued stages absent. [Controller dispatch owner](../../apps/live_control_server/services/plan_jev_dispatch.py)

On the browser clock, dispatch from Send was **6.5 ms**, first usable reply **110,475.9 ms**, saved render **124,178.0 ms**, and terminal receipt **124,433.1 ms**. On the joined server clock, **1,863.9 ms** elapsed from the turn's elapsed-time sample to final ASGI body handoff. This bounds synchronous terminal trace emission together with response construction and delivery. The capture still leaves those costs unassigned within that span. [Browser and ASGI timings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551)

#### Production controller preparation and server coverage

#5560 activated as `b946191506`. Its first control saved and reopened a reply and citation in the signed-in browser. A subsequent navigation release removed the original container before host log collection. The repeated control used `ee4cf03fc8`, its healthy serving descendant with identical server and dependency files. A read-only log capture was attached before Send. The reply and supporting full-document citation reopened at durable turn `58aa16d5-a973-4ede-9d69-dc81d11bd627`. The trace `agent-trace-88c9847ab802` retained all **74 work intervals, 55 App operations, six Jev attempts and seven model calls**, with **16 of 70 ordinary spans** at **47,947 bytes** including the log prefix. [Signed-in receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5560#issuecomment-7356686795) · [Original activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46953557675) · [Serving activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46954321330)

| Shared controller round | SDK preparation start–end, ms from trace start | SDK preparation, ms | Context-mode selection, ms | SDK preparation outside selection, ms |
| --- | ---: | ---: | ---: | ---: |
| 1 | 12,119.0–12,298.0 | 179.0 | 175.1 | 3.9 |
| 2 | 41,943.9–42,291.4 | 347.5 | 336.5 | 11.0 |
| 3 | 70,451.7–73,123.1 | 2,671.4 | 2,661.6 | 9.8 |

Round 3 preparation began 0.1 ms after staging and ended 0.1 ms before pre-App authorization. Context-mode selection checks the prepared request, including decoding its body and estimating token counts for the full body and each question. The three shared rounds account for **3,173.2 of 3,197.9 ms** of this preparation within that callback. The older **3,655.7 ms** gap comes from a separate turn. In the new turn first Jev dispatched at **2,814.7 ms**, six dispatch-to-headers intervals totaled **2,766.5 ms**, and verified writer-ready was **107,786.0 ms**. Provider usage was 98,123 tokens with no price. [Controller mode check](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Token estimates](../../apps/live_control_server/services/build_jev_accounting.py)

Server coverage below is the union of explicit ASGI ingress stages and bridge-adjusted App operations, retained monotonic host phases and work intervals, Jev dispatch through response-body consumption, and writer dispatch through SDK result. Whole-route and admission umbrellas are excluded. Each elapsed millisecond contributes once. An interrupted stream whose final body precedes durable completion cannot qualify this denominator. Coverage brackets work within measured windows. App, transport, and settlement envelopes can still contain unresolved work.

| Production observation | Ingress to final ASGI handoff, s | Bracketed, s | Coverage | Outside retained windows, s |
| --- | ---: | ---: | ---: | ---: |
| `0cbdd576d2` Build saved page | 13.471 | 12.001 | 89.1% | 1.470 |
| `0cbdd576d2` Plan saved page | 15.096 | 12.910 | 85.5% | 2.187 |
| `0cbdd576d2` Play saved scene | 14.547 | 13.562 | 93.2% | 0.985 |
| `af4dafa3a3` Build source | 124.332 | 113.182 | 91.0% | 11.150 |
| `ee4cf03fc8` Build source | 125.969 | 118.251 | 93.9% | 7.719 |
| `596d54e791` Build source | 138.802 | 131.560 | 94.8% | 7.242 |
| `d4d636f08a` Build source | 122.285 | 114.186 | 93.4% | 8.099 |
| `26b70367a6` Plan source | 39.932 | 36.582 | 91.6% | 3.350 |
| `6403fa6f20` Play saved scene | 18.824 | 17.625 | 93.6% | 1.199 |
| `6403fa6f20` Play source | 50.808 | 48.947 | 96.3% | 1.861 |

The older three anchored controls retained all ordinary spans and predate the later controller and completion splits. The Plan control failed its grounded-answer check and still qualifies the clock join. The Build source captures have different inputs to the provider and different instrumentation revisions. The table describes coverage in these observations. [Anchored controls](https://github.com/Drakosfire/DungeonMindBuddy/pull/5544#issuecomment-7353746933) · [Writer boundaries](https://github.com/Drakosfire/DungeonMindBuddy/pull/5558#issuecomment-7355862551) · [Controller preparation](https://github.com/Drakosfire/DungeonMindBuddy/pull/5560#issuecomment-7356686795) · [Terminal handoff](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7357418472) · [Browser delivery](https://github.com/Drakosfire/DungeonMindBuddy/pull/5573#issuecomment-7358034478)

The `26b70367a6` Plan source POST retained all **56 ordinary spans, 40 App operations, 34 work intervals, three Jev attempts, and four model calls**. The unbracketed time includes **2,852.3 ms** before writer-ready, **138.7 ms** from ready to durable completion, and **359.3 ms** afterward. The coverage denominator excludes browser work, the standalone revision GET, and the parallel history requests. [Plan source timing receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5588#issuecomment-7359984066)

The `6403fa6f20` Play controls retained every recorded row. The saved-scene POST left **925.6 / 173.3 / 100.4 ms** outside measured windows before writer-ready, from ready to durable save, and after save, respectively. The source POST left **1,029.1 / 544.2 / 287.9 ms** across the same intervals. The largest continuous source gap was **536.2 ms** between reply capture and App completion. These are POST measurements on the joined host clock. [Play POST ledger](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7360230941)

In the `ee4cf03fc8` Build trace **4,781.2 ms** falls outside retained windows before writer-ready, **290.2 ms** between writer-ready and durable save, and **2,647.2 ms** from save to final server handoff. Of the first amount, **4,764.0 ms** is after the turn trace starts. Two intervals of **959.1 ms** and **1,039.9 ms** run from a Jev body being consumed to App selection settlement starting. The **4,910.3 ms** App acceptance interval also has at least **2,669.3 ms** beyond all the finer captured App metrics. This last gap is inside the bracketed percentage. [Retained controller and storage intervals](https://github.com/Drakosfire/DungeonMindBuddy/pull/5560#issuecomment-7356686795)

Browser marks from Send were **7.7 ms** dispatch, **112,826.5 ms** first usable reply, **123,543.6 ms** saved render, and **126,071.7 ms** terminal receipt. Browser-to-server clock alignment, saved-history hydration, and attribution of the server response and log-emission tail are still open. The server coverage percentage cannot yet be extended to browser Send through saved render. [Browser and HTTP receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5560#issuecomment-7356686795)

#### Production terminal handoff

#5568 deployed as `5542e45c34`. A first signed-in Build request reached Jev dispatch and crossed a concurrent release cutover. The original container has no retained terminal trace or HTTP receipt for that request. The browser recovered the saved request. An explicit retry of that exact request returned a terminal error on the same durable attempt, with an ASGI body at **2,419.6 ms** and no runtime response-ready mark. Provider accounting was unknown. The request was kept for later. [Deployment with terminal marks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46958691322) · [Serving replacement](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46959193929) · [Interrupted and resumed request evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7357418472)

The fresh source-required Build control ran on healthy `596d54e791` with the same server and dependency files. It saved and reopened the reply and displayed the supporting sentence after reopening its full-document citation. The browser check did not compare bytes and digests. The primary trace retained all **53 App operations, 74 work intervals, six Jev attempts and seven model calls**, with **19 of 70 ordinary spans** at **47,699 bytes**. The saved-receipt projection emitted a separate trace with zero model calls. [Joined capture and timings](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7357418472)

All offsets in this table are milliseconds from the same ASGI ingress. The two log totals exclude response-trace finalization. The receipt log nests inside runtime response construction, so adding its time again would double count it.

| Server boundary | Start–end, ms | Duration, ms |
| --- | ---: | ---: |
| Durable completion to primary finalize start | 137,156.5–137,168.2 | 11.7 |
| Primary trace finalization | 137,168.2–137,168.4 | 0.2 |
| Primary log snapshot | 137,168.4–137,168.6 | 0.2 |
| Primary log retention and encoding | 137,168.6–137,368.0 | 199.4 |
| Primary synchronous logger call | 137,368.1–137,368.3 | 0.2 |
| Primary logger return to runtime response ready | 137,368.3–138,793.9 | 1,425.6 |
| Saved-receipt trace, nested inside response construction | 138,084.2–138,086.4 | 2.2 |
| Route response model dump | 138,794.0–138,795.9 | 1.9 |
| Stream queue to terminal frame start | 138,795.9–138,797.0 | 1.1 |
| Terminal frame serialization | 138,797.0–138,799.7 | 2.7 |
| Terminal frame send through iterator resumption | 138,799.7–138,799.9 | 0.2 |
| Final ASGI body send | 138,802.1–138,802.2 | 0.1 |

The **1,645.7 ms** from durable completion through final ASGI handoff contains **201.9 ms** of diagnostic log preparation and emission between the two traces. Primary encoding accounts for **199.4 ms**. The synchronous logger calls total **2.0 ms**. Response construction takes **1,423.4 ms** after removing the nested receipt trace phases. The Build harness projects a stored receipt and constructs a validated response here. The ledger leaves the individual product costs inside that interval, **11.7 ms** before trace finalization, and **2.4 ms** between the listed windows unattributed. This capture measures component wall time in a single turn. It leaves asynchronous log sink costs, contention and paired end-to-end overhead unproven. [Build response construction](../../apps/live_control_server/services/build_jev_harness.py) · [Saved-receipt projection](../../apps/live_control_server/services/agent_turn_service.py) · [Retained production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7357418472)

The rest of the server ledger leaves **5,058.2 ms** before writer-ready and **745.5 ms** between writer-ready and durable completion outside named windows. The browser marked dispatch at **7.1 ms** from Send, context-ready receipt at **111,713.3 ms**, first usable reply at **124,717.0 ms**, terminal response at **138,906.6 ms**, validation at **138,907.9 ms**, and saved reply in the DOM at **140,700.0 ms**. The **1,792.1 ms** from validation to the saved DOM mark still needs an owning-browser breakdown. Server and browser clocks remain separate. [Server and browser receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5568#issuecomment-7357418472)

#### Browser history and saved publication

Build, Plan, and Play use one transcript refresh. It can queue a validated active-message page before the full saved receipt finishes loading. Diagnostics ties the first matching saved reply DOM to the snapshot that supplied it, using the existing conversation and saved-turn correlation. It records when that snapshot was queued and when the reply DOM ref ran. The existing pre-paint frame mark remains a separate boundary. A saved reply can reach this path while the original turn response is pending. [Shared refresh and transcript](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

The browser ledger separates the authenticated active-message request, body receipt and JSON decoding together, API validation, transcript projection, pending-request correlation, conditional full receipt read and verification, and assembled-history verification and reconciliation. The full receipt read can include a retry-context request. The timing ledger retains the latest eight refreshes and up to 24 intervals each, with counts for omitted work and all observed active-message read invocations. After the saved or failure DOM mark, it starts no more refresh observations for that Send. Work begun before Send or finishing after the observer is aborted can leave missing marks. Retained history intervals can run alongside the turn POST or past the first saved DOM, so use interval intersections for the critical path. Server history work still needs its own server-clock attribution. [Active message API](../../apps/live-control-ui/src/api/conversationLibraryApi.ts) · [Browser ledger](../../apps/live-control-ui/src/agentInteraction/browserReplyTiming.ts)

##### After skipping full receipts for running turns

#5770 retained lightweight message publication and the exact terminal and explicit receipt reads. The local Build source fixture used three pairs with compiled UIs, fixed responses and a **6.5 s** first Jev pause. Each arm admitted two active-message and two activity requests during that pause. Each parent started one full receipt and one Build retry-context read. Each candidate started zero of each. All six arms matched the **7,204-byte** writer request, seven Jev calls, one source-batch open, the saved reply, and both exact citation reopens. The POST counted **955 SELECT tags and 116 commits** in each arm. The fixture stopped all external model I/O and closed its disposable App clone after each run. [Exact-head independent review and qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/5770#issuecomment-7384388130)

| Pair order | POST to writer-ready, parent / candidate | Send to first usable, parent / candidate | Send to saved render, parent / candidate |
| --- | ---: | ---: | ---: |
| Candidate first | 8.591 / 8.988 s | 8.725 / 9.257 s | 9.003 / 9.562 s |
| Candidate first, repeat | 8.717 / 9.141 s | 8.859 / 9.438 s | 9.152 / 9.733 s |
| Parent first | 8.788 / 8.772 s | 8.932 / 8.915 s | 9.239 / 9.237 s |

The controlled pause verifies the deleted calls with the same running-phase polling. The whole-window request mix and timing varied with order. The pairs give no production latency estimate. [Pair and live evidence](evidence/live-build-lightweight-delivery-6be1fc0be96.json)

On deployed `6be1fc0be96`, the signed-in Build recap turn displayed activity against the same durable turn it later saved and reopened. The host recorded **22 active-message requests and zero full-history or retry-context requests** started between POST ingress and durable completion. The browser observed **24 active-message requests**, retaining eight with request IDs. All eight joined the host. The browser began a terminal full receipt after terminal delivery and lost its end mark. A subsequent terminal reconciliation took **2.288 s** across the full receipt and retry-context fetches, after the saved DOM was already visible. These two later host requests recorded **31 SELECT tags and nine commits** together. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47147937040) · [Browser and host joins](evidence/live-build-lightweight-delivery-6be1fc0be96.json)

From POST ingress, the first Jev dispatched at **3.183 s**, verified writer-ready at **51.868 s**, writer dispatch at **52.869 s**, and durable completion at **65.812 s**. From browser Send, dispatch was **6.3 ms**, first usable reply **55.998 s**, and saved render **66.933 s**. The previous live recap saved at **80.656 s**. The two live turns each issued five Jev calls, two source materializations and **840 foreground App SELECT tags and 90 commits**. They used independent model responses and returned different citations, which limits the comparison to an observed timing difference. The new reply reopened after reload. Its first citation opened the original recap and displayed the quoted words after the transcript settled. The initial citation click during reload did not leave the reader open. [Previous live Build recap](evidence/live-build-claim-renewal-2f15d7f649f.json)

On `d4d636f08a`, the source-required Build reply used the active-message page from refresh 26. The table uses one browser clock, elapsed from Send. Dispatch was **7.1 ms**, context-ready receipt was **97,240.4 ms**, and the first usable reply was **109,691.0 ms**. The browser captured terminal response at **122,382.3 ms**. [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46963750394) · [Joined browser and server receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5573#issuecomment-7358034478)

| Browser boundary | Start–end, ms | Elapsed, ms |
| --- | ---: | ---: |
| Validation to refresh start | 122,383.9–122,386.3 | 2.4 |
| Authenticated active-message request | 122,386.3–124,098.2 | 1,711.9 |
| Request return to queued publication, including JSON, validation and projection | 124,098.2–124,098.5 | 0.3 |
| Publication queue to reply DOM commit | 124,098.5–124,100.4 | 1.9 |
| Reply DOM commit to pre-paint frame mark | 124,100.4–124,108.0 | 7.6 |
| Full receipt read, overlapping and continuing after the frame | 124,098.5–127,568.0 | 3,469.5 |

The active-message round trip occupied **99.3%** of the **1,724.1 ms** browser interval after reply validation. Receipt hydration continued **3,460.0 ms** past the saved frame. The browser observed **26 active-message invocations** and dropped 18 early refresh rows. Six earlier retained refreshes also read exact receipts. Those read envelopes span **19,952.6 ms in total alongside the turn POST**. They show repeated work, with the full count and its effect on turn latency still unknown. The GET envelope covers authentication and transport around the application route. Measure the hosted history route and its App work before assigning a share to storage or assuming the repeated work delayed the answer. [Polling and recovery owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) · [App active-message read](../../src/application_state/agent_conversation/library.py) · [Retained refreshes](https://github.com/Drakosfire/DungeonMindBuddy/pull/5573#issuecomment-7358034478)

The same saved reply reopened after reload. The citation initially collapsed during hydration, then reported its exact section unavailable during a cutover. The same turn and full-document citation reopened on healthy successor `914eb0cbff` with unchanged citation and conversation code. The source endpoint returned **HTTP 200**, and the browser displayed the supporting sentence after its normal binding and hash checks. The timing evidence retains the initial failure and leaves its cause unresolved. The host turn retained all **53 named App operations, 74 work intervals, six Jev attempts and seven model calls**, with **20 of 70 ordinary spans**. Browser and server clocks remain separate. [Successor deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46964523305) · [Reopen evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5573#issuecomment-7358034478)

#### Hosted active-message receipt

The active-message GET now returns an opaque receipt ID in a response header. The browser records it beside the active-message round trip in Diagnostics. Its matching host log separates hosted principal and World checks, route scope, the App read, handler return, response start, and body handoff. The envelope from handler return to response start includes JSON rendering and framework handoff. App counters retain the existing connection, statement and commit observations. Schema readiness, the pointer, message fetch, reference lookup, retry lineage and projection timings can overlap those driver metrics. Do not add the overlaps. [Hosted timing](../../apps/live_control_server/main.py) · [App message projection](../../src/application_state/agent_conversation/library.py) · [Browser read timing](../../apps/live-control-ui/src/api/conversationLibraryApi.ts)

The same server receipt reports the existing background Build dialogue task separately, including when it was skipped, already warm or completed. Its measured relationship to the final ASGI handoff determines any overlap. The browser and host intervals still use separate clocks. Joining by receipt ID allows comparison within a request without assuming synchronized clocks or assigning the browser-to-host residual to a single process. When browser readers share an in-flight response, count that receipt ID once for physical server work. [Active-message route and background task](../../apps/live_control_server/routes/conversation_library.py)

The first Build control on `d9291e94b4` failed during first Jev driver creation. The terminal error reached ASGI at **692.3 ms** with no durable ID or provider dispatch evidence. A subsequent source-required Build turn reached first Jev dispatch and lost its observer during the next cutover. Its terminal host record was absent. Both requests were kept for later. Plan and Play route imports on the old page failed across the cutover. Reload restored Plan. No Play turn was sent. [Original deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46968152568) · [Intervening deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46968924605) · [Retained failed observations](https://github.com/Drakosfire/DungeonMindBuddy/pull/5578#issuecomment-7358705343)

The healthy successor `ff5372e4b4` retained the same history, App and conversation code. A signed-in anchored Plan turn quoted the exact saved line and reopened after reload. Its POST retained all **18 named App operations, 27 work intervals, two Jev attempts, three model calls and 43 ordinary spans**. No fresh acquisition or Graph query was recorded. Named windows covered **91.1%** of the **29.856 s** server window. On the browser clock, dispatch was **647.2 ms**, terminal receipt **30,658.1 ms**, validation **30,659.7 ms**, and the saved DOM frame **31,102.1 ms** from Send. The browser recorded **12 active-message invocations**, with eleven exact server joins from interim and final snapshots. Refresh 11 lacked a response ID and completion mark. Diagnostics opened before the turn completed, so this run cannot isolate visualizer or tracing overhead. [Joined Plan and host receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5578#issuecomment-7358705343)

| Plan history phase | Refresh 12, supplied saved DOM | Refresh 7, slowest observed poll |
| --- | ---: | ---: |
| Browser request to response headers | 433.7 ms | 1,917.8 ms |
| Host ingress to response headers | 374.9 ms | 1,845.5 ms |
| Hosted principal resolution | 66.0 ms | 88.9 ms |
| Hosted World access | 103.2 ms | 578.2 ms |
| Route scope | 67.4 ms | 424.3 ms |
| App page read | 129.9 ms | 713.2 ms |
| App page schema readiness, nested | 35.7 ms | 232.3 ms |
| App message row fetch, nested | 11.5 ms | 63.3 ms |
| App retry lineage, nested | 4.2 ms | 270.7 ms |
| App row projection, nested | 0.9 ms | 0.2 ms |
| Handler return to response headers | 4.6 ms | 25.3 ms |

Refresh 12 returned one row. On the browser clock, publication queued at **31,095.4 ms** and the reply DOM committed at **31,098.0 ms**. The full receipt read began at **31,095.6 ms** and had no observed end when the refresh was retired. Each sample's route-scope and page-read spans together recorded **four connections, ten SELECTs, two other statements and two read-only commits** for a one-row response. Middleware World access is outside those driver counts. Another poll spent **678.4 of 765.6 ms** in the page-read connection calls. The table compares durations within a joined request. Proxy, browser and network costs in the residual remain unallocated. [Detailed request joins and App metrics](https://github.com/Drakosfire/DungeonMindBuddy/pull/5578#issuecomment-7358705343)

A Build active-history GET before Send handed off its final body at **509.3 ms**. The existing dialogue warmup began **2.9 ms later**, ran **2,233.1 ms**, and recorded four connections, six SELECTs, two read-only commits and **1,083.0 ms** in turn decode and validation. Its effect on other requests remains unmeasured. A different Build GET during the interrupted source turn took **1,382.3 ms** to headers and scheduled no warmup. Route scope took **685.6 ms** and the App page read took **462.6 ms** in that sample. These observations place the warmup and the expensive reads on different request paths. [Warmup and Build receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5578#issuecomment-7358705343)

#### Full history and Build retry-context receipts

The full-history and conditional Build retry-context GETs use the same receipt mechanism as the active-message GET. Each response carries its own opaque ID. The full read separates route scope, the stable conversation snapshot, and response projection, including source names and Build draft metadata when requested. The retry read separates scope and the App lookup, including readiness, the owner and pointer checks, full Turn load, and retry projection. The browser records each successful round trip and its JSON timing inside the full-receipt envelope. A failed request can leave a browser interval without the response ID. [History route](../../apps/live_control_server/routes/agent.py) · [Retry owner](../../src/application_state/agent_conversation/retry.py) · [Browser API](../../apps/live-control-ui/src/api/liveApi.ts)

An ordinary signed-in Build source turn on `047a12d151` joined browser durable turn `08c9cc8a-0612-443d-b288-9eb753b27650` to server trace `agent-trace-912e5b5cf90e`. The same saved reply and the supporting document citation reopened after reload through the browser's binding and hash checks. Dispatch happened at **8.8 ms**, context-ready receipt at **100,348.1 ms**, first usable reply at **115,261.8 ms**, and saved DOM at **137,378.9 ms** on the browser clock. The browser briefly reported a fetch failure and recovered through history without a second Send. Its terminal and validation marks are missing. The POST had returned the initial HTTP 200 stream headers. On the host clock it logged durable completion at **133,723.5 ms**, disconnect at **139,985.2 ms**, and final ASGI handoff **0.8 ms** later. The pinned container stayed healthy. The cause of the fetch failure is unresolved. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46973959213) · [Signed-in receipts and timing join](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7359456300)

The browser retained eight of 24 refreshes. Refreshes 17–23 each joined both successful one-row GETs by request ID. Driver counts below include route scope and the named App read. Hosted middleware World access is outside these counts. [Per-request evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7359456300)

| GET | Joined requests | Browser time to headers, total | Host time to headers, total | Connections / SELECTs / commits per read |
| --- | ---: | ---: | ---: | ---: |
| Full history | 7 | 21,197.4 ms | 20,768.9 ms | 10 / 15 / 5 |
| Build retry context | 7 | 14,111.2 ms | 13,348.5 ms | 4 / 12 / 2 |

In refresh 23, the full-history request spent **1,765.1 ms** in the stable App snapshot, including **1,067.3 ms** loading the full Turn, then **1,075.3 ms** projecting the response. The immediately following retry-context request spent **2,397.4 ms** loading the full Turn again, including **2,153.0 ms** of decode and validation. Each request loaded one full Turn. The fourteen requests took **35,308.6 ms on the browser clock** inside the Send-to-saved interval. They ran alongside turn processing. Their overlap with the critical path and any contention cost remain unquantified. [Browser and App receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7359456300)

Refresh 24 supplied the saved DOM from the active-message page. That GET took **2,345.4 ms** to headers in the browser and **2,251.4 ms** from hosted ingress to headers. The following full-history GET began **17.9 ms** before the saved frame and ended **2,583.4 ms** after it without a server ID or retry-context step. The active-message route also ran a **3,728.4 ms** dialogue warmup beginning **13.4 ms** after its body handoff on the host clock. The warmup reported ready and used four connections and six SELECTs, including one **2,230.5 ms** Turn decode and validation. Its effect on concurrent requests remains open. [Saved publication and warmup receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7359456300)

The turn trace retained all **53 App operations, 74 work intervals, six Jev attempts, and seven model calls**, and **20 of 70** ordinary spans. Jev dispatch through headers totaled **2,515.5 ms**. The production trace encoding interval was **1,080.9 ms**, after durable completion. The paired tracing cost, including the hosted log sink and contention, still needs controlled measurement. [Turn and HTTP receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7359456300)

#### Production Play saved delivery

Two ordinary signed-in turns on `6403fa6f20` used the same saved Run. The anchored reply quoted the exact scene heading and reopened after reload. The source-required reply and its supporting document passage also reopened under the same durable turn. The first citation disclosure collapsed during reload hydration. A second open displayed the supporting sentence through the browser's existing binding and digest checks. The Run stayed on the original scene. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46979795789) · [Joined Play receipts and exact offsets](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7360230941)

| Play checkpoint | Saved scene | Source required |
| --- | ---: | ---: |
| Browser Send to dispatch | 2.7 ms | 1.1 ms |
| Host POST ingress to first Jev | 4,096.0 ms | 3,326.0 ms |
| Jev attempts / total dispatch to headers | 2 / 814.4 ms | 3 / 1,169.5 ms |
| Host POST ingress to writer-ready | 13,409.0 ms | 38,744.4 ms |
| Browser Send to validated terminal reply | 18,927.2 ms | 50,859.0 ms |
| Browser Send to first usable and saved DOM | 19,304.2 ms | 51,217.8 ms |

Both turns ran shared source authority and Graph preparation after the first Jev response. The saved-scene request asked Buddy to stay in the current scene and skip outside search. Its **1,677.3 ms** Graph statement query and two App source preparation operations ran with zero fresh materializations and zero native read-batch closures. The source-required turn ran two selected-source passes, four grant-group envelopes, three materializations, and one native read-batch closure. The preparation decision depends on the pending type and admitted intent. Neither trace contains the intent's skip field as a separate observation. [Play deferred preparation](../../apps/live_control_server/services/agent_turn_service.py) · [Play preparation guard](../../apps/live_control_server/services/plan_jev_driver.py) · [Jev and App ledger](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7360230941)

#### Current Play anchored control

On `580b0fd7573`, an ordinary signed-in turn asked for the exact heading and a fact from the saved current scene, with outside search explicitly excluded. It returned the heading and quoted the saved passage. The same turn and excerpt reopened after reload. On the browser clock, dispatch was **3.9 ms**, terminal receipt **13.748 s**, and first usable and saved render both **14.076 s**. The context-ready browser mark was unobserved. On the POST clock, first Jev dispatched at **2.040 s**, verified writer-ready was at **8.436 s**, and final body handoff was at **13.697 s**. Named intervals covered **99.48%** of the POST. The largest uncovered interval was **33.3 ms** between committed resolution and context assembly. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47076926859) · [Joined Play evidence](evidence/live-play-anchored-580b0fd7573.json)

The exact opening request and durable choice establish that Jev selected `read_source`, which decoded to `discover_more`. The old menu included "saved sources" in that action and described discussion in terms of dialogue. The start and settlement App operations took **56.7 ms** and **176.4 ms**, source authority took **521.0 ms**, and the Graph statement query took **1,104.4 ms**. The fully retained timing trace records zero fresh materializations and zero native read-batch closures. On the same route, an admitted `discuss` finishes retrieval without that preparation when no explicit external references need acquisition. The private request bytes verified against the durable authorization. The opening response capture was unavailable, so the choice comes from the accepted App event. [Opening receipt and prior menu](evidence/live-play-saved-scene-opening-580b0fd7573.json) · [Preparation guard](../../apps/live_control_server/services/plan_jev_driver.py)

All **11** captured browser history request IDs matched server receipts. The six active-message reads recorded **24 connections, 58 SELECT tags, and 12 commits** across their timed App scopes. The five full-history reads recorded **50 connections, 75 SELECT tags, and 25 commits**. Refresh six returned the active-message page used for the saved DOM. Both of its GETs began after the POST body was sent on the host clock. The first nine GETs overlapped the POST and are accounted for separately from foreground POST coverage.

The first saved-scene menu revision in #5762 changed the saved-only choice to `discuss` in an isolated Jev contrast. It also changed the explicit recap request to `discuss`, which would skip the external lookup in Buddy. The previous menu selected `read_source` for both. With the revised distinction between evidence scope and reply destination, Jev selected `discuss` for the two saved-scene checks and `read_source` for the named recap and Rules checks. These were eight single opening calls on Jev 1.14.0, with 4,130 reported input and 480 output tokens. The receipt contains no reported dollar cost. The contrast isolates the decision and leaves live retrieval, exact citation reopen and end-to-end timing to ordinary signed-in acceptance. [Exact opening-only contrast](evidence/play-opening-source-scope-contrast.json)

#### Corrected Play intent live acceptance

Two ordinary signed-in Play turns on `b5dc7c45ef2` used the retained questions and the same admitted Run revision and digest. The saved-scene question selected `discuss` and opened no fresh sources. The recap question selected `read_source` and performed two materializations. The browser reopened both saved replies under their original durable turn IDs. The recap citation opened the original full document and displayed the exact quoted sentence after reload. The opening requests matched the corrected isolated comparison by SHA-256. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47138241997) · [Live receipts and provider usage](evidence/live-play-source-scope-b5dc7c45ef2.json)

| Boundary or count | Saved-scene request | External recap request |
| --- | ---: | ---: |
| Browser Send to dispatch | 6.8 ms | 1.7 ms |
| POST ingress to first Jev | 2.718 s | 5.398 s |
| POST ingress to verified writer-ready | 5.519 s | 39.211 s |
| Browser Send to saved render | 10.673 s | 52.112 s |
| Jev calls | 1 | 3 |
| Source and Graph preparation | 0 ms | 4,121.0 ms |
| Source materializations | 0 | 2 |
| Foreground App SELECT tags / commits | 156 / 28 | 508 / 60 |
| Writer request UTF-8 bytes | 9,267 | 161,105 |

The earlier saved-scene turn used two Jev calls, spent **1.859 s** in fresh preparation and reached verified writer-ready in **8.436 s**. The earlier recap repeat used three Jev calls and two materializations and reached writer-ready in **29.307 s**, faster than this live recap sample. First Jev alone started **3.037 s** later in the new recap sample. Preserve these as observed differences across serving revisions and independent model decisions. They demonstrate the preparation skip and retained external acquisition on the corrected routes. A production speed estimate and independent citation byte parity require matched evidence beyond these two browser reopens. [Earlier saved-scene turn](evidence/live-play-anchored-580b0fd7573.json) · [Earlier recap repeat](evidence/live-play-source-ba360d4f6ac.json)

#### Current Play source turns

Two ordinary signed-in turns on `ba360d4f6ac` answered the same Longmont Session 3 recap question while the same saved Play scene was open. Both answers reported partial retrieval. Both durable replies reopened after reload, and the quoted sentence was visible in each linked full document. The first browser Diagnostics panel had no reply timing before reload. The repeat was sent after the new conversation finished switching and retained its browser marks. This sequence records the timing loss without identifying its cause. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47084212160) · [Joined Play-source evidence](evidence/live-play-source-ba360d4f6ac.json)

| Server clock from POST ingress | First capture | Repeat |
| --- | ---: | ---: |
| First Jev dispatch | 3.780 s | 2.361 s |
| Verified writer-ready | 28.216 s | 29.307 s |
| Durable completion | 42.163 s | 41.047 s |
| Final ASGI body | 42.601 s | 41.325 s |
| Named coverage | 99.55% | 99.42% |

Each trace retained all **80 spans, 77 work intervals, 44 App operations and three Jev attempts**. Each POST recorded **506 SELECT tags and 59 commits**. Each ran Play source preparation, selected Graph acquisition, two source materialization intervals, one direct-source grant and one direct-source observation. Neither trace recorded a native read-batch closure. In the repeat the Graph statement query took **1.120 s** and selected Graph materialization took **1.169 s**. Its largest unassigned interval was **89.4 ms** after prompt capture and before the third Jev attempt's App provider-outcome record. The next-largest was **64.1 ms** after native writer authorization. This describes the work actually observed on the source route. The saved-scene control above ran the opening Graph query and skipped the selected source reads.

From browser Send, the repeat dispatched in **3.7 ms**, received the terminal message at **41.544 s**, and rendered both the first usable and saved reply at **41.753 s**. Play has no browser context-ready frame. All **16** visible history IDs joined. Eight active-message reads recorded **80 SELECT tags and 16 commits**, and eight full-history reads recorded **120 SELECT tags and 40 commits**. The earlier four refreshes were omitted by the browser recorder. Refresh 12 published its active-message result before full-history response headers arrived at **43.258 s**. This delivery path did not wait for full-history completion. [Stream route](../../apps/live_control_server/routes/agent.py)

The repeat also joined **11** same-turn activity GETs starting before the POST body, with **132 SELECT tags, 33 commits**, and **14.424 s** of host-clock POST overlap. The first capture had no same-turn activity receipts in that window. The two independent POSTs had different timings and live responses. Equal foreground counts and different activity overlap do not establish the cost of polling.

| Play history boundary | Saved scene | Source required |
| --- | ---: | ---: |
| Active-message requests observed / retained and joined | 8 / 8 | 16 / 8 |
| Browser time to final active-message headers | 370.8 ms | 346.1 ms |
| Host time to final active-message headers | 315.9 ms | 293.7 ms |
| Full-history requests joined | 6 | 8 |
| Joined full-history browser time to headers, summed | 4,215.1 ms | 16,082.3 ms |
| Joined full-history App connections / SELECT tags / commits | 60 / 90 / 30 | 80 / 120 / 40 |
| Last full-history headers after the saved frame | 701.3 ms | 1,360.3 ms |

The active-message page published the first saved DOM in both cases. The anchored turn retired refresh 7 without a captured end or ID for its full-history request. The source turn's slowest joined full-history request took **3,327.1 ms** to browser headers. The hosted App snapshot took **2,114.4 ms** and projection **905.6 ms** inside that request. The browser retained eight of the 16 source refreshes. Both runs recorded zero Build retry-context reads. The summed GET durations overlap the POST, and the final full read in each turn outlasted the saved frame. Their effect on turn latency remains unmeasured. [Browser and host request joins](https://github.com/Drakosfire/DungeonMindBuddy/pull/5582#issuecomment-7360230941)

#### Cross-surface coverage and remaining verification

The [coverage index](evidence/cross-surface-observability-coverage.json) recomputes seven observed turns from their linked ledgers. Completed turns use ingress through final POST body. The interrupted turn uses ingress through durable worker completion, with the browser disconnect kept as a separate boundary. Each window partitions elapsed time into App alone, App overlapping another named POST row, other named POST work alone, and unassigned time. Independent browser GETs stay on their own request timelines. Jev body time sums wire dispatch through consumed body and can overlap App or other work.

| Capture | Host window | Within named App rows | Outside all named rows | Jev attempts / body time | Browser Send to saved DOM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build anchored | 10.981 s | 6.662 s | 234.5 ms | 2 / 1.413 s | 11.427 s |
| Build source required | 99.852 s | 64.299 s | 1,892.4 ms | 6 / 6.507 s | Unobserved in this capture |
| Plan anchored | 23.437 s | 16.695 s | 683.8 ms | 2 / 2.960 s | 24.747 s |
| Plan source required | 31.904 s | 22.458 s | 471.8 ms | 3 / 2.951 s | 33.150 s |
| Play anchored | 13.697 s | 7.349 s | 71.1 ms | 2 / 1.214 s | 14.076 s |
| Play source required | 41.325 s | 29.400 s | 241.2 ms | 3 / 3.212 s | 41.753 s |
| Plan interrupted, through durable completion | 42.326 s | 27.059 s | 943.4 ms | 3 / 2.991 s | Unobserved after reload |

Build's source row uses the six-attempt capture with the full App and activity join. A separate four-attempt Build source turn retained browser marks and saved at **42.724 s**. The two traces qualify different boundaries and stay separate. Across surfaces, these observations identify where time was spent and leave cross-surface speed comparisons uncontrolled. [Build with activity receipts](#reconciliation-on-the-current-source-path) · [Signed-in controls](#saved-context-controls-across-surfaces) · [Current Plan source](#current-plan-source-turn) · [Current Play source](#current-play-source-turns) · [Interrupted Plan](#current-plan-interruption-and-recovery)

An App envelope can still contain substantial unassigned work. Subtracting the sum of potentially overlapping retained metrics gives a conservative lower bound on the time outside those metrics. The largest single bounds in the source cases are:

| Case | App operation | Wall time | At least this much outside the reported metrics |
| --- | --- | ---: | ---: |
| Build source | `record_native_source_progress` | 1,272.8 ms | 1,238.4 ms |
| Plan source | `durable_turn_accept` | 416.1 ms | 90.0 ms |
| Play source | `authorize_native_writer` | 3,974.7 ms | 978.6 ms |

These bounds belong inside the named App totals above. The Build row brackets context observation capture for a source operation. The Play row brackets writer admission in the shared App owner. The traces leave internal work unassigned in both. Inside App generally, connection and SQL timings include their driver round trips. Locked load, decode, execution validation, write/readback and commit can nest. The counters alone cannot divide network wait, database execution and host work into disjoint durations. [Source progress owner](../../apps/live_control_server/services/native_retrieval_activity.py) · [Writer admission owner](../../src/application_state/agent_conversation/service.py)

The source-progress boundary now records claim-lock waits of at least **0.1 ms** and exact child intervals for the existing observation validation, schema readiness, stored trace decoding, updated trace validation and payload projection. These can overlap other measurements, including the driver round trip within schema readiness. Join the children by their App row and use their interval union. The same bounded App companion retains source-progress children when the primary record has insufficient space. A missing child or claim-wait mark must be interpreted with its retention and threshold. SQL statements, writes, and the durable capture limit use the same owners. [Collector](../../apps/live_control_server/services/agent_context_trace_collector.py) · [Append owner](../../src/application_state/agent_conversation/context_trace_store.py)

##### Live source-progress capture

An ordinary signed-in Build recap turn on `725b33c4902` saved at **55.570 s** on the browser Send clock. The same durable reply reopened after reload. Its first Full document citation reopened the recap and contained quoted support. Browser dispatch took **5.6 ms**, context-ready arrived at **37.633 s**, and the first usable reply rendered at **45.285 s**. On the server POST clock, verified writer-ready was **39.325 s** and final body handoff was **54.217 s**. The trace retained all **97 spans, 73 work intervals, 49 App rows, and four Jev attempts**. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47091584679) · [Joined live intake and source-progress evidence](evidence/live-build-source-progress-725b33c4902.json)

| Source-progress append on POST clock | Wall time | Connection | SELECT | Commit | Other named exclusive work | Unassigned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 23,804.894–24,184.245 ms | 379.351 ms | 100.278 ms | 117.884 ms | 147.829 ms | 2.417 ms | 10.943 ms |
| 26,159.710–26,203.496 ms | 43.786 ms | 16.557 ms | 14.491 ms | 1.854 ms | 4.041 ms | 6.843 ms |

Both appends retained all **11 child intervals** in the primary record. Each recorded one connection, four SELECTs, and one commit. Both schema readiness intervals include a SELECT. The table credits that overlap to SELECT and counts the remaining readiness time in other named work alongside observation validation, decode, append validation, and payload projection. No claim-lock wait met the 0.1 ms threshold. The driver scopes accounted for **398.893 ms** of **423.137 ms**. They do not separate network delay, database execution, and other driver work within the named scopes. The **17.786 ms** unassigned belongs to these two appends. The earlier **1,238.4 ms** bound belongs to a different turn without these child timings, so its cause and any between-revision latency effect remain unproven. [Per-operation counts and disjoint interval partitions](evidence/live-build-source-progress-725b33c4902.json)

##### Exact captured prompt proof

[#5774](https://github.com/Drakosfire/DungeonMindBuddy/pull/5774) replaced full context trace reads during protected dispatch proof with one query for the matching observation. The query preserved the Turn's attempt scope and ambiguity check. The caller still compared the captured UTF-8 bytes, digest and provider identity inside the owning transaction. PostgreSQL still examines the observation arrays. The deleted work is transferring and decoding other observations in the app.

| Paired local fixture | Lookups per arm | SQL result bytes, parent / candidate | Verifier elapsed, parent / candidate |
| --- | ---: | ---: | ---: |
| Fixed-response Build, writer off | 12 | 120,874 / 5,209 total | 3.107 / 4.141 ms total |
| Saved-page evidence and citation reopen | 18 | 244,381 / 7,808 total | 4.910 / 6.171 ms total |
| Large synthetic two-attempt trace, 12 alternating pairs | 12 | 1,051,032 / 402 per lookup | 1.522 / 0.200 ms median |

The writer-off replay held the Graph revision, five Jev requests, one source batch close and the exact 6,746-byte writer packet fixed. Dispatch to first Jev was **341.5 / 307.8 ms**, verified writer-ready **1,744.7 / 1,605.4 ms**, and guarded local writer transport **1,809.7 / 1,671.9 ms**. The saved-page pair reopened identical excerpt bytes. The large fixture measured median SQL lookup at **1.005 / 0.185 ms**. These measurements establish smaller result payloads and a faster verifier on the large fixture. The verifier took slightly longer on both small fixtures. The single writer-off pair gives an observed end-to-end difference. Result sizes measure the serialized returned rows. SQL work and on-wire bytes were outside this measurement. [Focused checks, exact-head review and known fixture failure](https://github.com/Drakosfire/DungeonMindBuddy/pull/5774#issuecomment-7384968222)

On deployed `46d98905b32`, ordinary signed-in Build asked the same source-required Longmont C2 Session 3 question as the earlier Stafl’s Chronology turn. It saved with four citations. After reload, the same durable reply opened and the first citation displayed the original recap and quoted words. The turn recorded five Jev calls with **5.065 s** total dispatch-to-SDK-result and two source materializations. The five guarded SDK entries summed to **1.859 s** of App time. Writer-selection authorization and recording summed to **1.574 s**. These seven operations include lock, append and commit work alongside prompt verification. The retained trace includes **all 62 App operations**, with **845 SELECT tags and 91 commit tags**. Seven work intervals and five broader spans are absent from the allowlisted export. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47152048466) · [Paired and production evidence](evidence/live-build-prompt-projection-46d98905b32.json)

| Clock | Observed boundaries |
| --- | --- |
| Browser since Send | Dispatch **5.9 ms**, context-ready receipt **37.371 s**, first usable **45.145 s**, terminal response **54.607 s**, saved render **55.722 s** |
| Server since POST ingress | First Jev dispatch **2.850 s**, verified writer-ready **40.426 s**, writer dispatch **41.287 s**, durable completion **53.267 s** |

The browser context-ready receipt precedes the verified writer-ready boundary in this turn. Each uses its own clock. The earlier live Build turn reached verified writer-ready in **51.868 s** and saved in **66.933 s**. The turns made independent retrieval and writer decisions, and App work counts changed. The live difference does not isolate the prompt read. The larger App cost remains visible after this projection shipped. [Earlier live receipt](evidence/live-build-lightweight-delivery-6be1fc0be96.json)

##### Batched prompt reference and authorization activity

[#5780](https://github.com/Drakosfire/DungeonMindBuddy/pull/5780) committed the required prompt reference and its informational authorization together. The exact dispatch check and the earlier execution grant still govern provider entry. The separate prompt file registration still fences erasure. When only the required reference fits, the collector preserves it and applies the existing incomplete-trace policy to the activity marker. The App test verified exact replay without a trace write, changed-pair refusal and stale-claim refusal before transport. [Independent exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5780#issuecomment-7385647328)

| Fixed-response Build pair | Captures | SELECT tags, parent / candidate | Commits, parent / candidate | Summed capture time, parent / candidate |
| --- | ---: | ---: | ---: | ---: |
| Writer off | 5 | 50 / 30 | 20 / 15 | 128.8 / 123.2 ms |
| Saved-page placement and exact reopen | 8 | 80 / 48 | 32 / 24 | 207.9 / 179.0 ms |

The matched writer-off pair held all five Jev requests, one source batch close and the 6,746-byte writer packet exact. Dispatch to first Jev was **341.8 / 300.9 ms**, verified writer-ready **1,731.6 / 1,603.7 ms**, and guarded local writer transport **1,795.4 / 1,670.8 ms**. The first comparison swapped two writer-selection aliases because the fixture generated random source-event IDs. Its unchanged writer packet alone did not qualify it. The matched rerun pinned those IDs. The saved-page pair held the ordered source ballots, writer requests and reopened excerpt bytes exact. These pairs isolate the deleted App transaction. The elapsed differences are single local observations. [Paired evidence](evidence/live-shared-prompt-activity-75b9c5fae52.json)

On deployed `75b9c5fae52`, ordinary signed-in Build, Plan and Play each answered the same chat-only Longmont C2 Session 3 recap question. Each durable reply reopened after reload. The first citation on each surface opened the original recap and supported the reply. Build and Plan displayed the quoted words. Play paraphrased the supporting sentence. The first citation click after reload did not leave its reader open on any surface. The next click succeeded once the transcript settled. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47156946352) · [Joined browser and host receipts](evidence/live-shared-prompt-activity-75b9c5fae52.json)

| Surface | Browser dispatch / first usable / saved, since Send | First Jev / verified writer-ready, since POST | Jev / native source materializations | Prompt captures / summed elapsed |
| --- | --- | --- | --- | --- |
| Build | 6.1 ms / 53.106 s / 64.040 s | 3.605 s / 48.905 s | 5 / 2 | 5 / 1,324.8 ms |
| Plan | 443.3 ms / 38.884 s / 38.884 s | 2.636 s / 27.205 s | 3 / 3 | 4 / 529.7 ms |
| Play | 7.9 ms / 35.792 s / 35.792 s | 3.307 s / 22.520 s | 3 / 2 | 4 / 849.1 ms |

All 13 captured prompt scopes had one trace schema check, two connections, six SELECT tags and three commits each. The prior Build sample used two trace schema checks, three connections, ten SELECT tags and four commits per capture. The full foreground App totals on the deployed turn were **825 SELECT tags and 86 commits** versus **845 and 91** on the earlier same-question Build. The capture envelope remained about **1.325 s**. Browser saved render rose from **55.722 to 64.040 s**, and verified writer-ready rose from **40.426 to 48.905 s**. Those are observed differences across independent live model outputs and different host work. The trace does not isolate a latency effect for batching. [Earlier Build](evidence/live-build-prompt-projection-46d98905b32.json)

##### Start the shared checkpoint at Build opening

[#5784](https://github.com/Drakosfire/DungeonMindBuddy/pull/5784) starts the shared suffix checkpoint in the transaction that commits the first ordinary Build provider authorization and prompt reference. Before this change the source-required path rewrote the inline execution before starting its retrieval checkpoint. The existing suffix appends now carry opening authorization, SDK entry and outcome. The one-shot dispatch proof and separate outcome commit remain. Writer admission and interruption still settle the checkpoint. A real App test rolled back the prompt reference, authorization and marker together after an injected trace failure. Another recovered the committed source observation and reused it without a second read. [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5784#issuecomment-7386178860)

| Ordinary Build writer-off pair | First Jev, parent / candidate | Verified writer-ready, parent / candidate | Local writer transport, parent / candidate | SELECT / mutation / commit tags, parent → candidate |
| --- | ---: | ---: | ---: | ---: |
| Source required | 335.4 / 206.0 ms | 1,860.2 / 842.8 ms | 1,925.4 / 909.7 ms | 604 / 56 / 68 → 732 / 70 / 68 |
| Anchored clarification | 323.8 / 218.2 ms | 713.1 / 391.2 ms | 782.6 / 452.8 ms | 168 / 20 / 23 → 231 / 28 / 23 |

The source pair held five Jev requests, one source batch close and a 6,746-byte writer packet exact. The anchor pair held one Jev request, zero source preparation and a 4,990-byte writer packet exact. The Stafl saved-page replay retained the same source ballots, writer requests and reopened excerpt bytes. The source fixture dropped from 16 full inline append calls to two after writer settlement. The suffix path increased statement counts without adding commits. These are single local parent-first pairs.

The deployed source-required Build turn saved four citations and reopened the original recap and quoted words from the first citation after reload. The anchored turn named the current page after reload, preserved its save stamp, and performed zero fresh preparation and zero source materializations. It still made a second Jev decision on source scope. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47160742266) · [Matched and live receipts](evidence/live-build-opening-checkpoint-40a1ce26907.json)

| Signed-in Build route | Browser dispatch / first usable / saved, since Send | First Jev / verified writer-ready, since POST | Jev attempts / source materializations |
| --- | --- | --- | --- |
| Source required | 6.0 ms / 51.197 s / 62.798 s | 4.020 s / 46.283 s | 5 / 2 |
| Anchored title | 4.5 ms / 9.000 s / 10.750 s | 1.575 s / 4.711 s | 2 / 0 |

The deployed source turn's first two outcome scopes each recorded two suffix SQL mutation tags, totaling **3.1 and 9.3 ms** respectively. The earlier same-question trace recorded one inline mutation each at **215.1 and 280.4 ms**. The source turn recorded **917 SELECT tags and 86 commits** versus the earlier **825 and 86**. Its first Jev was **415 ms later**, verified writer-ready was **2.622 s earlier**, and saved render was **1.242 s earlier**. Both runs made five Jev calls and two source materializations, with independently generated model outputs. The local pairs establish the write-path change. The live trace verifies that the path ran and gives observed wall-time differences. [Earlier same-question trace](evidence/live-shared-prompt-activity-75b9c5fae52.json)

##### Reuse the locked writer-selection prefix

[#5787](https://github.com/Drakosfire/DungeonMindBuddy/pull/5787) reuses the App-admitted prefix within each ordinary Build writer-selection transaction. The strict suffix validator checks the new authorization or receipt against that prefix. The two transactions still enforce the claim, access and separate prepared-request and response proofs. An open callback can mutate the prefix, so it still takes full validation. The App tests compare both suffixes with the full codec, exercise that mutable-callback refusal and preserve interruption recovery. [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5787#issuecomment-7386615901)

| Fixed-input Build pair | Full prospective codecs | App SELECT / commit tags | Summed selection App time | Dispatch to verified writer-ready |
| --- | ---: | ---: | ---: | ---: |
| Source required, parent → candidate | 2 → 0 | 732 / 68 → 730 / 68 | 34.3 → 29.2 ms | 1,163.4 → 831.9 ms |
| Anchored clarification, parent → candidate | 1 → 0 | 231 / 23 → 230 / 23 | 12.5 → 13.4 ms | 385.5 → 385.2 ms |

The source pair held five Jev requests, one source batch close and a 6,746-byte writer packet exact. Dispatch to first Jev was **236.3 / 207.0 ms** and guarded local writer transport **1,229.2 / 897.5 ms**. The anchor preserved one exact Jev request, a 4,990-byte writer packet and zero fresh preparation. Its guarded transport was **448.7 / 448.7 ms**. The saved-page replay held exact ordered source ballots, writer requests and reopened excerpt bytes. In the source pair, prospective validation inside the selection scopes totaled **2.6 / 1.3 ms**. The recorded 331.5 ms writer-ready difference is a single parent-first observation. It exceeds the measured 5.1 ms difference in those scopes and cannot be attributed to the reuse.

The first signed-in source turn survived a browser session failure during a separate Build editor release. It reopened the same durable reply and the original recap with the quoted words. The old container had been replaced by the time of collection, and the browser timing panel did not survive recovery. A subsequent source check on `07eaa0f0a66` saved three citations and reopened the first against the original recap after reload. This successor differs from the retrieval release only in a Build editor component and its test. The anchored turn also recovered the saved response after session restoration. Its server trace recorded two Jev calls and zero fresh preparation or source materialization. [Retrieval deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47163837727) · [Backend-equivalent successor](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47164706555) · [Retained failures and receipts](evidence/live-build-writer-selection-prefix-07eaa0f0a66.json)

The successor source check dispatched from the browser in **13.4 ms**, first rendered usable text at **89.643 s**, and saved at **108.696 s** from Send. On the server clock it reached first Jev in **1.490 s** and verified writer-ready in **81.648 s**. The anchored check reached those server milestones in **1.824 s** and **10.314 s** and committed its reply at **15.162 s**. Its browser timing was unobserved. [Joined production measurements](evidence/live-build-writer-selection-prefix-07eaa0f0a66.json)

| Disjoint host interval, source-required Build | Earlier run | Successor |
| --- | ---: | ---: |
| POST ingress to writer-selection authorization | 35.309 s | 60.694 s |
| Selection authorization | 1.853 s | 2.431 s |
| After authorization through start of recording | 1.844 s | 6.865 s |
| Selection recording | 1.912 s | 2.666 s |
| After recording through verified writer-ready | 5.365 s | 8.993 s |

The test was **35.365 s** slower to writer-ready. **25.384 s** of that difference occurred before selection authorization. Both runs made five Jev calls and two source materializations, with independent inputs to the selection, independent model output and different host timings. Inside the two affected App operations, prospective validation was **422.7 → 350.4 ms** and SELECT tags were **49 → 47**. Summed SQL SELECT time was **538.6 → 1,467.0 ms** and locked Turn decode was **692.8 → 1,023.1 ms**. These counters are nested within their enclosing operations. The matched checks establish the work removal. The observed production slowdown remains, and the comparison does not isolate a causal regression from this change. [Earlier trace](evidence/live-build-opening-checkpoint-40a1ce26907.json)

##### Native retrieval admission before writer selection

The retained Build trace on `07eaa0f0a66` spent **8,745.5 ms** inside the two native retrieval authorization and two selection recording operations before the first writer-selection authorization. The same four operation types took **2,468.7 ms** in the earlier source trace. The four windows are disjoint within each run. Each operation recorded a locked Turn decode and one commit. These captures include different Jev outputs and host conditions. Their difference locates work for inspection, and the removable portion needs a matched comparison. [Exact operation windows](evidence/live-build-writer-selection-prefix-07eaa0f0a66.json) · [App admission owner](../../src/application_state/agent_conversation/service.py) · [Queued memory handoff](../Roadmaps/ROADMAP-shared-retrieval.md#high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory)

###### After reusing the locked ballot owner

The signed-in `eb5a2e99663` test repeated the earlier source request in a fresh Build conversation on the same page. All four citations reopened the original recap after reload. The anchored control kept the visible draft heading and skipped both fresh preparation and source materialization. Its answer reported that it could not confirm the saved page title from the admitted evidence. The fixed-response checks compared exact Jev and writer request bytes, the removed codecs and exact citation content. [Runtime change and matched checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5792) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47169779621) · [Correlated production receipts](evidence/live-build-locked-ballot-binding-eb5a2e99663.json)

| Ordinary Build turn | Send → dispatch | POST → first Jev | POST → verified writer-ready | Send → usable / saved DOM | Jev calls | Source preparation / materializations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Same recap request, earlier `07eaa0f0a66` | 13.4 ms | 1.490 s | 81.648 s | 89.643 / 108.696 s | 5 | 1 / 2 |
| Same recap request, deployed `eb5a2e99663` | 6.6 ms | 3.593 s | 41.668 s | 46.623 / 57.692 s | 5 | 1 / 2 |
| Anchored title question, deployed `eb5a2e99663` | 4.9 ms | 1.789 s | 5.044 s | 8.753 / 11.120 s | 2 | 0 / 0 |

The deployed source run took **2.043 s** across the same four admission operations. It still recorded **16 connection opens** inside those windows, **385.1 ms** summed, and four durable commits. The previous run also had 16 opens, with **2,540.7 ms** summed. The connection scopes sit inside the App windows. Current code can account for four connection callers on the hosted-owner path. The schema check opens one connection before the locked transaction opens its own, and the two current-World access checks each read the owner on a separate connection. These production rows have no per-caller label. Plan and Play's common execution append already checks schema on its transaction. Use that narrow boundary to test the extra schema connection before inferring a gain from broader connection changes. [Shared transaction and pending App callers](../../src/application_state/agent_conversation/service.py) · [Hosted access owner](../../apps/live_control_server/services/hosted_native_graph_access.py)

The source replay used five Jev calls and one real writer call. It returned four citations versus three in the earlier reply. The timetables show observed elapsed changes with different runtime work and host conditions. The matched local replay measured **1.68 ms** of redundant binding on its source input. The production comparison cannot attribute the observed **39.980 s** writer-ready improvement to that deletion. The source trace retained every App operation and Jev attempt, with seven missing work intervals and three missing ordinary spans. Keep the cohort gate open.

###### After moving the schema guard onto the write connection

On `0fa349969ba`, the same signed-in Build questions exercised the changed source path and the anchored control. The four native ballot operations opened **three connections each**, down from four each in the prior recap capture. Each still recorded one commit. The four windows took **1,892.4 ms** in total, including **291.6 ms** of connection timings and **387.8 ms** for four locked Turn decodes. The fixed-input source pair isolated one fewer connection per operation and kept the same SELECT, mutation and commit counts, five Jev requests and 6,746-byte writer packet. [Runtime PR and matched checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/5795)

| Build witness | POST → first Jev | POST → verified writer-ready | Send → first usable / saved render | Jev / materializations / batch closures | Foreground SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recap, prior `eb5a2e99663` | 3.593 s | 41.668 s | 46.623 / 57.692 s | 5 / 2 / 0 | 915 / 86 |
| Recap, deployed `0fa349969ba` | 1.990 s | 37.727 s | 41.720 / 54.306 s | 5 / 1 / 1 | 938 / 87 |
| Anchored title, deployed `0fa349969ba` | 1.687 s | 4.726 s | 8.077 / 10.110 s | 2 / 0 / 0 | 387 / 37 |

The source turn reopened all four displayed citations to the original recap after reload. The anchored control skipped fresh source and Graph preparation and could only confirm the visible draft heading. In the live recap, the first Jev started earlier and the selected acquisition sequence changed, so the observed writer-ready difference cannot be assigned to the schema connection removal. Both traces retained all App rows and Jev attempts. The source lost twelve work intervals and thirteen broader spans. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47174523361) · [Correlated production receipt](evidence/live-build-ballot-schema-0fa349969ba.json)

The next memory slice should start with the full prefix reconstruction still visible inside each pending ballot operation. The existing Plan session checks a locked storage image and matches the active checkpoint revision, attempt and counts. The suffix table prevents updates or deletes while its checkpoint is active. Trace that proof through Build's existing claim and checkpoint owners before choosing the first handoff to carry in memory. Compare reconstruction and transfer savings with the cost of the remaining storage equality and access checks. [Plan session guard](../../src/application_state/agent_conversation/native_plan_session.py) · [Append-only suffix](../../src/application_state/migrations/versions/20261122_0186_active_plan_events.py) · [Queued handoff](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)

###### After carrying the committed response into selection

On deployed `a0dc7a26ccf`, the same signed-in Build recap used the guarded handoff twice. Selection recording performed **zero full Turn decodes** and **21 SELECT tags per recording**, versus one decode and 23 SELECT tags per recording in the previous recap. It still committed once per recording. The two selection scopes totaled **1,251.3 ms**, versus **1,248.6 ms** on the parent live turn. Five controller outcome App rows recorded separate commits. All five source citations reopened the original recap after reload. The anchored title control returned the heading and skipped fresh preparation and materialization. [Runtime PR and fixed-response evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5797) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47178665503) · [Production receipts](evidence/live-build-committed-ballot-prefix-a0dc7a26ccf.json)

| Build witness | POST → first Jev | POST → verified writer-ready | Send → first usable / saved DOM | Jev / source materializations / batch closures | SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior recap, `0fa349969ba` | 1.990 s | 37.727 s | 41.720 / 54.306 s | 5 / 1 / 1 | 938 / 87 |
| Deployed recap, `a0dc7a26ccf` | 4.169 s | 68.693 s | 75.497 / 91.232 s | 5 / 1 / 1 | 938 / 88 |
| Deployed anchored title | 1.344 s | 3.981 s | 6.752 / 9.417 s | 2 / 0 / 0 | 387 / 37 |

The recap took **30.97 s longer to writer-ready**, with **2.180 s** already accumulated by first Jev, before the new handoff. The two selection recordings differed by **2.7 ms** in total. All five current controller outcome App rows together took **3.248 s**. Those and the selection windows bound the direct time inside the changed operations, including other work within them. Live inputs to later stages and provider outputs varied. The earlier host receipt lacks equivalent response-stage timing and the full interval union. It remains the faster comparison sample. The fixed pairs establish the reduced transfer and decode work, and leave the observed live slowdown unattributed across the two turns.

Clipping the source trace at verified writer-ready gives **42.268 s App only**, **3.133 s Jev dispatch-to-SDK-result only**, **3.248 s in both**, **19.699 s outside both after trace start** and **0.346 s before the trace clock**. Count overlap once. Outside both includes other measured host work and unassigned time. Exclude background renewals from the App union. All 64 App rows and five Jev attempts were retained, with twelve work rows and fifteen ordinary spans missing. [Intervals and partition method](evidence/live-build-committed-ballot-prefix-a0dc7a26ccf.json)

The largest measured App operation was pending writer admission at **8.551 s**. Its App companion retained all 46 child intervals. Packet verification used **6.302 s** with no overlapping SQL, connection or commit intervals. The verifier consumes the final request, sealed Rules declaration and selected native evidence. The same transaction also calls `packet_input_records` to create the Rules authorization and inclusion events before the verifier calls it again. Verify which inputs changed, isolate repeated decoding, native evidence proof and output-format construction with the exact packet fixed, and remove only proven duplication. The whole **6.302 s** measures the verification envelope on this turn. [Writer admission owner](../../src/application_state/agent_conversation/rules_authority_store.py) · [Shared packet proof](../../src/application_state/agent_conversation/rules_authority_plan_packet.py)

###### After reusing the writer work proof

On serving revision `0bc55039751`, App reused the receipt and prefix binding established by work projection when projecting evidence. The fixed writer-off Build source pair held the ordered Jev requests, 6,746-byte writer packet, five Jev calls, one source batch and 68 commit tags exact. Native writer verification went from **three to two full binding passes** and **6.912 to 5.348 ms**. The anchored fixture kept its exact 4,990-byte packet and skipped fresh preparation. Its total dispatch-to-ready time moved from 375.7 to 408.0 ms, while the source pair moved from 998.4 to 812.2 ms. Both whole-turn differences exceed the cost of the removed binding pass. The Stafl fixture used **15 to 10** binding passes across five verifier invocations and reopened the same exact citation. [Runtime PR and review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5800) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47183272456) · [Fixed pairs and live receipts](evidence/live-writer-evidence-prefix-0bc55039751.json)

| Signed-in witness | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / source grant groups / materializations | App SELECT / commit tags | Writer admission / packet verification |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build recap | 2.064 / 43.932 s | 49.930 / 60.847 s | 5 / 2 / 2 | 911 / 86 | 3,082.729 / 1,251.123 ms |
| Build saved page | 1.474 / 4.212 s | 6.410 / 8.176 s | 2 / 0 / 0 | 387 / 37 | 389.976 / 16.510 ms |
| Play recap | 2.281 / 14.204 s | 22.208 / 22.208 s | 3 / 2 / 2 | 450 / 52 | 972.440 / 256.290 ms |
| Plan saved scene | 2.438 / 8.321 s | 13.130 / 13.130 s | 2 / 0 / 0 | 205 / 35 | 589.544 / 174.376 ms |

All five Build recap citations and all four Play recap citations reopened the original session document with the supporting words after reload. The Build anchor returned the saved-page title, and the Plan anchor reopened the exact committed scene heading. Both anchored turns skipped fresh source and Graph preparation. The writer admission rows retained every child interval. The packet verification windows have no recorded overlap with SQL, connection or commit work. POST and browser Send use separate clocks. App tags include read-only commits.

The latest Build recap reached verified writer-ready between the earlier **37.727 s** and **68.693 s** observations. It used two source grant groups and two materializations. The immediate predecessor used one materialization and recorded a final-batch closure. Input tokens across all model calls fell from **50,704 to 30,891**. The packet verifier's **6.302 s to 1.251 s** observed difference includes different inputs and earlier work. The fixed pair isolates the repeated binding pass, and the production difference remains unattributed. Keep profiling the remaining native proof on fixed larger inputs before choosing what to carry across a transaction. The final writer-off cohort and useful second hop remain open.

###### After binding the complete writer execution once

On serving revision `bfac9acea46`, App uses the same checked prospective execution for packet verification and persistence. In the fixed ordinary Build arms, complete execution binding went from **two passes to one**. The separate prefix binding remained. The 89,836-byte writer request, five Jev requests, one source batch, 69 route commit tags, and exact request bytes matched. Each writer admission recorded 23 SELECTs, three mutations and one commit. The saved-page fixture skipped preparation, and the Stafl replay reopened the same citation. [Runtime PR and review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5802) · [Release attempt 2](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47187778323/attempts/2) · [Fixed pairs and joined receipts](evidence/live-writer-single-binding-bfac9acea46.json)

The two larger fixed arms reached writer-ready at **840.646 → 846.847 ms** and **856.821 → 1,147.492 ms**. The latter reversed arm order, and **258.2 ms** of the **290.7 ms** increase fell inside writer client setup before App admission. After preloading SDK imports evenly, the reversed pair reached writer-ready at **867.880 → 972.142 ms**, with **84.646 ms** of that difference in client setup. Its locked admission took **79.923 → 78.004 ms**, including **11.3 → 8.8 ms** of packet verification. The cold setup effect and observed foreground differences remain part of the evidence.

| Signed-in witness | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / source grant groups / materializations | App SELECT / commit tags | Writer admission / packet verification |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build recap | 1.906 / 40.339 s | 45.769 / 56.653 s | 5 / 2 / 2 | 911 / 86 | 3,663.142 / 1,170.861 ms |
| Build saved page | 1.601 / 4.351 s | 6.808 / 8.477 s | 2 / 0 / 0 | 387 / 37 | 331.078 / 13.919 ms |
| Plan saved scene | 2.108 / 12.664 s | 18.041 / 18.041 s | 2 / 0 / 0 | 205 / 35 | 925.659 / 167.310 ms |
| Play recap | 2.103 / 16.084 s | 25.367 / 25.367 s | 3 / 2 / 2 | 492 / 56 | 1,073.512 / 246.077 ms |

All four Build and three Play citations reopened the original recap with their supporting text after reload. Build and Plan saved-context controls returned the saved headings and skipped fresh preparation and materialization. All writer admission child intervals survived. Packet verification had zero overlap with recorded connection, SQL or commit work.

The successor Build recap kept **30,891 total model input tokens**, two source grant groups and both App counts from the immediate serving parent. It reached writer-ready **3.593 s sooner**, while full writer admission took **580.413 ms longer** and packet verification took **80.262 ms less**. The signed-in Plan and Play writer-ready timings increased in these samples. The live comparisons identify differences in observed wait. The fixed packets and proof counts establish the code-level removal.

The Build recap spent **580.8 ms** in `writer_work_commitment` after packet composition and before App admission. The predecessor spent **533.2 ms** at the same mark. Build's semantic writer recomputes `model_work_frame` there for the authorization digest. First compare handing forward the already composed work frame under the same attempt and execution prefix. App's own locked Turn decode and write are separate spans. A subsequent cross-transaction reuse needs a checkpoint from the last committed selection or observation. The earlier controller-response image is consumed at selection and cannot cover later evidence changes. [Writer composition and authorization](../../apps/live_control_server/services/plan_jev_writer.py) · [Working queue](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)

The initial deployment hit full disk during image unpack. The parent stayed healthy. Reclaiming two unreferenced, registry-backed preflight cache images let the same immutable candidate activate on retry. [Release capacity incident](https://github.com/Drakosfire/DungeonMindBuddy/issues/3560#issuecomment-7390291813)

###### After carrying the composed writer work

On serving revision `30a51c0ee48`, the ordinary Build writer carries the digest of the work it already composed. The source-required turn's `writer_work_commitment` span took **0.1 ms**, at the trace's 0.1 ms precision, compared with **580.8 ms** on the immediate predecessor. Work projection still ran inside packet composition and App still verified the exact packet under lock. In fixed replays, the 89,836-byte packet, ordered Jev requests, source batch, and 69 commit tags stayed exact. One host projection at authorization disappeared. The larger commitment span went from **4.287 ms to 0.007 ms** in the forward fixture and **4.258 ms to 0.011 ms** in the reverse fixture. The reverse candidate ran first and took 303.920 ms longer to writer-ready, with 266.481 ms of the difference in client setup before authorization. Each arm's App checked the digest against its own locked record. [Runtime PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/5804) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47192435100) · [Fixed and live receipts](evidence/live-composed-writer-work-30a51c0ee48.json)

| Signed-in Build witness | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / source grant groups / materializations / batch closures | App SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: |
| Source recap | 2.179 / 49.335 s | 54.516 / 65.601 s | 5 / 2 / 2 / 1 | 988 / 91 |
| Saved-page control | 1.565 / 4.609 s | 6.362 / 8.162 s | 2 / 0 / 0 / 0 | 387 / 37 |

The source reply reopened all four recap citations after reload. The saved-page control returned the saved title and skipped fresh preparation and materialization. All 45 writer-admission child intervals survived on each turn. POST and Send belong to separate clocks. App tags include read-only commits.

The source turn reached writer-ready **8.996 s later** than the immediate predecessor. The disjoint partition assigns **7.521 s** more to the interval before packet composition and **3.471 s** more to writer client setup. Writer commitment was **580.7 ms shorter**, writer admission was **1.633 s shorter**, and the remaining adjacent spans together added **0.217 s**. The successor used 29,725 model input tokens versus 30,891 and took a different final-batch path. This comparison locates the difference in live wait. The fixed runs establish the deleted projection.

Both live controls ended their pre-writer App sequence with `record_pending_build_writer_selection`. The next App operation locked the Turn for writer admission. Its full decode and validation took **208.428 ms** on the source turn and **5.308 ms** on the saved-page control. Compare carrying an acknowledged checkpoint out of that final selection with reconstructing the committed Turn again at admission. Reuse the checkpoint equality guard and keep Rules ledger admission independent. A lease advance can preserve the host work digest while invalidating the stored checkpoint image. [Writer selection and admission](../../src/application_state/agent_conversation/service.py) · [Checkpoint guard](../../src/application_state/agent_conversation/repository.py) · [Work queue](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)

###### After guarding the committed writer selection

Deployed #5807 at `9e9e8e8657c`. Writer admission reused the committed final-selection checkpoint in the saved-page control and the second recap. Both admissions recorded **22 SELECTs, zero full Turn decodes, three mutations and one commit**. The previous hosted source and anchor each used 25 SELECTs and one full decode. The first recap on #5807 renewed its claim between final selection and writer admission. It used 25 SELECTs and decoded once in **423.159 ms**, the expected durable fallback. All 41 guarded and 45 fallback child intervals survived in each applicable trace, including the companion records. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47197188883) · [Paired and signed-in evidence](evidence/live-guarded-writer-selection-9e9e8e8657c.json)

| Signed-in Build witness | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / source grant groups / materializations / batch closures | Retained App SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: |
| Recap, lease advanced before admission | 6.638 / 71.721 s | 77.765 / 91.416 s | 5 / 2 / 2 / 0 | 916 / 87 |
| Saved-page control, guarded | 1.593 / 4.780 s | 7.306 / 9.306 s | 2 / 0 / 0 / 0 | 384 / 37 |
| Recap, guarded | 1.547 / 40.827 s | 44.733 / 54.316 s | 5 / 2 / 2 / 0 | 910 / 86 |

The saved-page answer reopened as **Stafl’s Chronology**, with zero fresh preparation or materialization. The recap replies reopened **6/6** and **3/3** citations with the supporting words in the original document. The browser Context ready frame is a separate mark from verified writer-ready in the POST trace. App tags include read-only commits. The live writer ran in all three controls.

In the matched 89,836-byte writer-off arms, one full decode and three SELECTs disappeared. In the forward pair, admission transferred **131,489 → 13,392** bytes of SELECT values and selection plus admission took **96.291 → 90.877 ms**. In the reverse pair, it transferred **131,493 → 13,392** bytes and the two scopes took **93.003 → 91.121 ms**. The pairs kept five Jev calls, one source batch, the exact packet, and 69 commit tags. Writer-ready was **870.561 → 877.732 ms** and **857.351 → 864.285 ms**. Both candidate runs were already **13–16 ms later** at work commitment, before the changed admission. The comparisons establish component work savings. A total speedup remains unproven.

On the same deployed image the recaps differed by **30.895 s** to verified writer-ready. First Jev alone differed by **5.091 s**. Total recorded Jev wire-to-result interval union was **5.074 and 5.512 s**. The two recaps spent **43.892 and 24.377 s** in recorded App scopes outside Jev. The additional App and Jev overlap was **2.277 and 3.504 s**, counted once. The packet verifier still took **1.784 and 1.375 s** under App admission. The source traces dropped some host spans. The interval union leaves **2.202 and 0.495 s** outside the retained scopes with the owning work unresolved. [Exact interval partitions](evidence/live-guarded-writer-selection-9e9e8e8657c.json)

The next handoff to qualify is direct-source grant to durable observation. Total source selection took **11.033 and 7.709 s**, of which the four grant and observation calls for the direct-source and body-search groups took **6.467 and 5.843 s**. Those App spans are nested in source selection. Direct-source observation alone took **1.456 and 0.951 s**. Trace the grant, progress capture, Core I/O and observation at their existing owner. Compare the exact committed prefix before removing the observation reload. Keep both commits around Core I/O and keep Plan's guarded session. [Source grant and observation owner](../../apps/live_control_server/services/corpus_source_navigation.py) · [Implementation queue](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)

###### After carrying the direct-source grant into observation

Deployed #5809 at `6e28104c612`. In the ordinary Build recap, App guarded the direct-source grant at observation and used **21 SELECTs and zero full Turn decodes**. The two earlier Build recaps used 23 SELECTs and one full decode each. The grant and observation each kept one commit, with Core I/O between them. The Plan source call retained its guarded session and used 15 SELECTs with zero full decode at observation. Play reached the same producer through its ordinary locked append, with 18 SELECTs and one full decode. All source grant and observation child intervals survived for these witnesses. [Deployed image, fixed comparisons, and signed-in receipts](evidence/live-direct-source-observation-6e28104c612.json) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47202013950/attempts/3)

| Signed-in witness | POST → first Jev / verified writer-ready | Send → dispatch / first usable / saved DOM | Jev / grant group scopes / materializations / closure operations | App SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: |
| Build recap | 1.855 / 47.343 s | 7.0 ms / 53.054 / 70.688 s | 5 / 2 / 2 / 0 | 906 / 86 |
| Build saved page | 2.296 / 7.585 s | 4.6 ms / 9.488 / 11.821 s | 2 / 0 / 0 / 0 | 384 / 37 |
| Plan recap | 2.174 / 25.580 s | 250.8 ms / 38.295 / 38.295 s | 3 / 4 / 3 / 1 | 376 / 58 |
| Play recap | 2.042 / 14.823 s | 15.2 ms / 23.947 / 23.947 s | 3 / 2 / 2 / 0 | 492 / 56 |

All **3 Build, 3 Plan and 4 Play** citations reopened the original recap after reload with supporting words. The saved-page answer persisted and skipped acquisition. These are ordinary signed-in turns with the writer enabled. App counts include read-only commit tags. Group scopes are recorded navigation work and can outnumber physical materializations. In the Build recap, App and Jev overlapped for **2.389 s** and App outside Jev covered **25.692 s** through writer-ready. The detailed union counts nested work once and leaves a **1.040 s** residual outside retained intervals.

The comparable fixed writer-off Build arms preserved the exact **89,836-byte** packet, five Jev requests, ordered Core reads, one closure and 69 commit tags. The observation returned **29,804 → 7,465 bytes** of SELECT values, excluding framing, and took **17.631 → 11.972 ms**. Reverse order gave **29,804 → 7,464 bytes** and **17.254 → 12.269 ms**. Grant staging took 0.260 and 1.082 ms more in the corresponding pairs. The larger writer-ready pairs were 891.9 → 880.7 and 863.7 → 855.7 ms. The smaller fixture took 78 and 31 ms longer to writer-ready even as the changed scope fell about 5 ms. Both injected renewals kept the ordinary storage load and removed the repeated owner passes. The local Plan lexical fixture failed on the exact parent before reaching direct-source observation. The ordinary signed-in Plan proof exercised the changed producer.

Live Build direct-source observation took **388.570 ms**, after **951.250 and 1,456.240 ms** on the preceding release's two samples. The new recap took **6.516 s longer** to writer-ready than the quicker parent sample. Plan observation took **518.779 ms** and Play **231.592 ms** in their own turns. These observations establish the active route and work counts. The live timings vary by turn, and the fixed-input component comparison isolates the removed work.

Build's direct-source **grant** still took **1,882.455 ms**, including nested owner, selection and authority scopes of about **784 ms** in total. First compare those three proofs against the already admitted owner in the same locked transaction. Keep the ordered group verification, durable grant, live access and expiry, and replay refusal. Plan and Play reached the same grant producer, with much smaller owner costs in these samples. [Shared grant and source observer](../../src/application_state/agent_conversation/native_reads.py) · [Serial queue](https://github.com/Drakosfire/DungeonMindBuddy/issues/5778)

The first two deployment attempts ran out of disk during image unpack. Evicting **114 MiB** of regenerable APT index cache lifted free space from 445 to 559 MiB and let the unchanged image activate on attempt three. After verification, the shared filesystem had **185 MiB** free. The next release needs a capacity recovery. [Release capacity record](https://github.com/Drakosfire/DungeonMindBuddy/issues/3560#issuecomment-7392382122)

###### After binding the direct-source grant once

[#5812](https://github.com/Drakosfire/DungeonMindBuddy/pull/5812) removed three full JSON owner passes at the Build grant. The first image activated at `8e544aeb8b8`. The three signed-in witnesses ran on its successor `68ddebf7099`. The intervening change touched only the Build draft title prompt and its UI test. The source producer and App admission code were identical. [First activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47209561110) · [Witness activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47210247660) · [Signed-in and fixed evidence](evidence/live-direct-source-owner-68ddebf7099.json)

| Signed-in recap | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Source grant / observation | App SELECT / commit tags |
| --- | ---: | ---: | ---: | ---: |
| Build | 1.611 / 34.520 s | 39.625 / 50.374 s | 405.213 / 531.369 ms | 909 / 86 |
| Plan | 2.401 / 20.240 s | 29.423 / 29.423 s | 86.635 / 73.363 ms | 372 / 57 |
| Play | 2.010 / 13.730 s | Unobserved | 272.705 / 272.073 ms | 492 / 56 |

The ordinary replies reopened **3 Build, 3 Plan and 4 Play** recap citations. Every direct grant and observation kept one commit. Build grant and observation used 23 and 21 SELECTs, Plan 15 and 15, and Play 17 and 18. Build granted with one full storage decode, and observation used the guarded prefix. Plan kept the guarded session and Play kept the ordinary locked append. All source-operation child intervals survived. Play browser reply timing was unavailable, while the saved reply and all four citation reopens were verified.

Build's live grant owner, selection and authority child scopes went from about **784 ms to 0.1 ms** in the respective live samples. The pre-producer execution validation went from **155.9 to 0.03 ms**. These scopes nest under the grant, which went from **1,882.455 to 405.213 ms**. The remaining grant scope includes stored Turn admission, access checks and the durable append. The whole live Build turn reached writer-ready **12.822 s earlier** with different model inputs and upstream intervals. Treat the isolated work removal as the attributable result.

The fixed large writer-off pairs preserved the exact **89,836-byte** packet, five Jev requests, ordered reads, one closure and 69 commit tags. The grant fell from **15.279 to 13.087 ms** and from **16.324 to 11.907 ms**. Smaller and anchored totals varied in both directions. The matched pairs hold SELECT counts, durable writes and the existing renewal fallback fixed. [Historical work-removal ledger](REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins)

###### After reusing the decoded writer prefix

[#5815](https://github.com/Drakosfire/DungeonMindBuddy/pull/5815) removed the standalone execution JSON round trip before the shared writer verifier's prefix binding. Live Build and Play reached that verifier through pending Build and shared App admission respectively. Plan already skipped the round trip and now consumes the same bound pair. The full prospective authorization binding, producing prefix binding, surface work, exact wire and evidence checks, and App and Rules commit remain. [Independent review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5815#issuecomment-7393719017) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47214275794) · [Fixed and live measurements](evidence/live-decoded-writer-prefix-5f1604d0a9a.json)

| Signed-in recap | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / grant groups / materializations / closes | App SELECT / commit tags | Exact reopens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | 1.989 / 36.603 s | 42.097 / 54.030 s | 5 / 2 / 2 / 0 | 909 / 86 | 3/3 |
| Plan | 2.131 / 23.960 s | 34.734 / 34.734 s | 3 / 4 / 3 / 1 | 372 / 57 | 6/6 |
| Play | 2.130 / 15.586 s | 24.282 / 24.282 s | 3 / 2 / 2 / 0 | 492 / 56 | 4/4 |

All three live POST-to-ready values increased, by **2.082 s**, **3.719 s** and **1.856 s** respectively. The live requests exercised real Jev and Writer and could select different evidence. Record the change as an observed difference. Packet verification occupied **420.2**, **230.0** and **194.6 ms**, within writer admission envelopes of **1,272.795**, **1,107.140** and **977.827 ms**. Count those nested spans once. Browser dispatch took **17.7**, **225.4** and **2.0 ms** on its separate clock. Live request byte counts were unavailable in these receipts. [Previous live witnesses](evidence/live-direct-source-owner-68ddebf7099.json)

With the writer off and decisions fixed, the large ordinary Build arm removed one **113,531-byte** JSON encode and decode. Both arms kept the exact **89,836-byte** writer and five Jev request payloads, one source closure and 69 commit tags. The writer transaction kept 20 SELECTs, three mutations and one commit. Packet verification took **7.6 → 6.1 ms**, and dispatch to verified writer-ready took **1,037.4 → 825.5 ms**. The local transport guard fired at **1,108.0 → 893.3 ms** with no external writer transport. First Jev was already **43.9 ms** earlier in the candidate. The count is attributable to the deletion and the wider time difference includes unrelated scopes. A matched Stafl replay reopened the same passage and removed one round trip in each of its two writer admissions.

Build's first live Send was refused at the draft capture boundary when the conversation pointer changed. The trace recorded zero model calls and no durable Turn. Sending after the new conversation finished loading reached the writer. Keep that refusal in the receipt. [Draft capture guard](../../apps/live_control_server/services/build_jev_driver.py)

###### After reusing the bound Build work projection

[#5817](https://github.com/Drakosfire/DungeonMindBuddy/pull/5817) removed a full execution JSON round trip from Build work composition and another from the App packet verifier. The connected-page reader projects from its freshly decoded producing slice. Standalone work and proposal citation readers retain their decode. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47218298457) · [Fixed and live receipts](evidence/live-bound-build-work-69c9b02f21d.json)

In the fixed large Build capture, each removed codec serialized **113,531 bytes**. Both arms kept the same **89,836-byte** packet, five exact Jev requests, one source closure and 69 commit tags. App writer admission kept 20 SELECTs, three mutations and one commit. Packet verification took **6.3 → 4.2 ms**. Dispatch to writer-ready took **1,155.2 → 824.4 ms** and the local transport guard fired at **1,226.0 → 890.2 ms**. Client setup accounted for **246.1 ms** of the wider difference. The anchored pair kept its **4,990-byte** packet, skipped fresh acquisition, and reached writer-ready at **391.4 → 387.1 ms**. Stafl reopened the same exact passage. Current ordinary connected-origin and proposal tests both reopened their evidence. Two older fixtures denied source inspection at startup for a missing GM principal, before entering work projection.

Serving Build `69c9b02f21d` dispatched at **5.7 ms** from Send, showed the first usable reply at **35.278 s**, and saved at **45.026 s**. From POST, first Jev was **1.504 s** and verified writer-ready was **28.660 s**. The turn made five Jev calls, two source grant groups and two materializations, had no separate source close and reopened **4/4** recap citations after reload. The trace recorded 905 SELECT tags and 86 commits across App. Writer admission took **1,484.449 ms**, including **341.8 ms** packet verification, with 22 SELECTs, three mutations and one commit.

The prior live Build witness reached writer-ready at **36.603 s** and saved at **54.030 s**. Host work-frame composition grew from **386.3 to 544.5 ms** even as the new turn reached writer-ready sooner. The new evidence-frame scope was **345.9 ms**. Those two scopes are within the **1,124.3 ms** packet composition envelope. Both host projections currently bind the same receipt and prefix separately. Test reuse of one bound pair at the shared composer before assigning a saving to either full envelope. [Prior Build witness](evidence/live-decoded-writer-prefix-5f1604d0a9a.json) · [Shared writer composition](../../apps/live_control_server/services/plan_jev_writer.py)

###### After binding the shared writer composition once

[#5819](https://github.com/Drakosfire/DungeonMindBuddy/pull/5819) removed the second host binding of the same receipt and execution during composition for Build, Plan and Play. The two projections consume the one detached pair. The exact App packet verification and atomic writer grant remain independent. [Exact-head review](https://github.com/Drakosfire/DungeonMindBuddy/pull/5819#issuecomment-7394597990) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47220903288) · [Matched and live receipts](evidence/live-shared-composition-binding-6f1b14d149f.json)

| Signed-in recap | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / grants / materializations / closes | App SELECT / commit tags | Exact reopens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | 1.716 / 36.291 s | 41.583 / 52.143 s | 5 / 2 / 2 / 0 | 906 / 86 | 6/6 |
| Plan | 2.193 / 21.312 s | 30.773 / 30.773 s | 3 / 4 / 3 / 1 | 372 / 57 | 3/3 |
| Play | 2.039 / 14.690 s | 23.548 / 23.548 s | 3 / 2 / 2 / 0 | 492 / 56 | 4/4 |

Browser dispatch took **18.6**, **247.3**, and **1.7 ms** respectively. The host evidence and work spans were **174.0 + 127.3 ms** for Build, **145.0 + 16.4 ms** for Plan, and **297.1 + 17.2 ms** for Play. Each pair sits inside its total composition envelope of **448.5**, **365.3**, and **429.0 ms**. Build previously spent **1,124.3 ms** in composition and reached writer-ready **7.631 s earlier**. Plan and Play reached ready **2.648 s** and **0.895 s** earlier than their previous surface-specific witnesses. The production arms made their own model choices. These are observed differences.

The fixed Build source and anchor pairs preserved exact **89,836-byte** and **4,990-byte** SDK requests with their commits, source work, and Jev calls unchanged. Source composition binding cost **2.850 → 1.389 ms** and dispatch to verified ready was **952.8 → 808.6 ms**. Local writer transport guard timing was **1,017.8 → 874.6 ms**. Client setup accounted for **81.7 ms** of the ready difference, and first Jev was already **24.8 ms** earlier in the candidate. The anchored arm skipped fresh preparation and moved from **369.4 to 371.1 ms** to ready with one fewer bind. Matched Stafl reopened the same exact passage. The Plan and Play comparisons held the ordinary producing prefixes and Rules frame fixed and matched all composed frames, messages and schema. They separately exercised exact saved citation reopening through a fixed local writer. Whole-turn and raw SDK byte pairing were measured on Build.

The next larger Build candidate is source navigation. In the signed-in trace, two disjoint `settled_retrieval_offer_projection` intervals occupied **1,343.8 ms** and **2,726.0 ms**. Between them, `native_source_selection` occupied **5,951.1 ms**, including **1,365.0 ms** of selection validation. The selection validation is part of the selection envelope. Compare the source owner and catalog work in `offered()`, `examined()`, and current eligibility validation against the same locked source state. Retain fresh checks after committed evidence changes and current authority at actual read boundaries. [Shared retrieval driver](../../apps/live_control_server/services/plan_jev_driver.py) · [Shared source navigation](../../apps/live_control_server/services/corpus_source_navigation.py)

###### After reusing the source navigation view

[#5821](https://github.com/Drakosfire/DungeonMindBuddy/pull/5821) removed repeated Turn bindings and event and extent scans within one source ballot and within selection validation. Fixed large Build preserved the exact **89,836-byte** writer packet, all five Jev requests, one source closure and 69 commit tags. Offer projection used **3 → 1 bindings** and took **3.5 → 1.3 ms**. Selection validation used **2 → 1 bindings** and took **1.7 → 1.0 ms**. Verified writer-ready was **961.8 → 833.7 ms**, with first Jev already **24.3 ms** earlier. The fixed anchored packet stayed at 4,990 bytes and skipped source preparation. Its ready time moved **375.1 → 388.9 ms**. Stafl reopened the same exact passage with projection bindings **5 → 2** and eligibility bindings **4 → 2** across two operations each. [Reviewed removal and fixture corrections](https://github.com/Drakosfire/DungeonMindBuddy/pull/5821#issuecomment-7395129831) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47224868397) · [Receipts](evidence/live-source-navigation-view-9c18c9dd122.json)

| Signed-in recap | POST → first Jev / verified writer-ready | Send → first usable / saved DOM | Jev / grants / materializations / closes | App SELECT / commit tags | Exact reopens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | Unavailable | 88.474 / 106.872 s | Unavailable | Unavailable | 4/4 |
| Plan | 4.129 / 56.235 s | 74.708 / 74.708 s | 3 / 4 / 3 / 1 | 380 / 59 | 3/3 |
| Play | 5.185 / 47.854 s | 60.688 / 60.688 s | 3 / 2 / 2 / 0 | 497 / 57 | 4/4 |

Build ran on `9c18c9dd122`. Its first Send failed before Jev with a stale Build draft pointer. The settled resend completed and its four citations reopened in the saved transcript. Browser dispatch took **19.0 ms**, and the browser's context-ready event arrived at **78.892 s**. The original container was replaced by `a352e4b9903` after the Build reply saved and before the Plan and Play witnesses. The old Build POST and host trace were unavailable after replacement. Git shows only UI and documentation changes between these images, with identical retrieval server and dependencies. A later frontend cutover also occurred after the witnesses. [First frontend successor](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47225810594) · [Later cutover](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47227045503)

Plan and Play reached verified writer-ready **34.923 s** and **33.164 s** later. Their source-selection validation scopes were **15.6 ms** and **15.3 ms**, versus **11.8 ms** and **5.0 ms** previously. The named App union before ready increased **14.203 → 27.702 s** on Plan and **8.986 → 24.801 s** on Play. Materialization spans totaled **1.351 → 3.893 s** on Plan and **1.009 → 9.624 s** on Play, and Jev dispatch through SDK result totaled **2.775 → 3.285 s** and **2.098 → 3.798 s**. These spans can overlap App and each other. The Play materialization sum contains a **3.123 s** direct source and **6.502 s** lexical capture, in distinct intervals. The live variation is concentrated outside the changed validation scope. The exact share of slower App and Core work caused by release conditions remains unresolved. The source-view deletion is established by the fixed route and reproduced healthy citations on all three live routes. [Previous signed-in witnesses](evidence/live-shared-composition-binding-6f1b14d149f.json)

The next lookup is the lexical source-capture owner and its actual catalog, authority and body reads. Confirm whether the earlier batching and metadata reuse apply to the ordinary captured lexical group before porting anything. The open selected-body batching PR targets a different physical read boundary. [Core capture caller](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py) · [Earlier selected-body work](https://github.com/Drakosfire/DungeonMindBuddy/pull/5523)

###### After sharing the pinned Core source catalog

[#5828](https://github.com/Drakosfire/DungeonMindBuddy/pull/5828) removed one Core catalog enumeration when lexical capture and source offers consume the same prepared context. The prepared Graph revision and source epoch pin the catalog. App labels still resolve at each consumer's original boundary so a title change or a recovered optional lookup can be visible. Selected reads and citation reopening still use current access and exact body proofs. [Decision](../Design/DECISION-action-and-retrieval.md#evidence-selection-acquisition-and-recovery) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47229650581) · [Fixed and live receipts](evidence/live-pinned-source-catalog-7241378f29.json)

The fixed Build lexical pair made **7 → 6 catalog enumerations** and kept all seven Jev requests and the **89,836-byte** writer request byte-for-byte. The two source observations, 948 App SELECT tags and 90 commit tags matched. The same three-source Core fixture spent **2.58 → 2.01 ms** in its catalog calls. Dispatch to verified ready was **1.209 → 1.119 s**. The anchored turn kept its exact **4,990-byte** packet, one Jev call and zero catalog loads. Fixed local latencies have order and setup effects. The component count establishes the deletion, and a catalog enumeration at this scale cannot account for the previous **6.502 s** Play lexical capture.

| Signed-in recap | POST → first Jev / verified writer-ready | Send → dispatch / first usable / saved DOM | Jev / source materializations / closes | Exact reopens |
| --- | ---: | ---: | ---: | ---: |
| Build | 2.570 / 59.638 s | 13.7 ms / 64.817 s / 77.650 s | 5 / 2 / unavailable | 6/6 |
| Plan | 4.320 / 43.611 s | 920.7 ms / 59.702 s / 59.702 s | 3 / 3 / 1 | 6/6 |
| Play | Unavailable | Unavailable after cutover | 3 / unavailable / unavailable | 3/3 after retry |

All three requests were sent before the next cutover. Build's POST and writer fragment share the trace ID. Timestamp-linked chunks preserve the transport and materialization spans, while interleaved log output prevented a complete host record and App count. Browser context-ready arrived at **57.283 s** on its own clock. Use the server writer-ready mark for comparison. Plan logged **376 SELECT tags and 58 commit tags**. Its POST-to-ready was **12.623 s** earlier than the preceding signed-in Plan recap. The lexical capture interval was **2.725 → 1.008 s**, while Jev dispatch-to-result sums were **3.285 → 6.028 s**. The production turns use real model choices and host timing. These observed changes cannot isolate the effect of removing the catalog enumeration. [Prior witnesses](evidence/live-source-navigation-view-9c18c9dd122.json)

The Play reply had saved when the browser recovered on frontend successor `321ba9d6734`. Its saved timeline reports a **43.8 s** trace window, Jev preparations at **1.1, 14.3, and 26.6 s**, and writer preparation at **38.2 s**. Those rounded trace points cannot substitute for the missing browser and POST clocks. The original container's Play logs were unavailable after replacement. The first original-source reopen briefly reported unavailable and succeeded on retry, without another model call. All 15 links across the three surfaces reopened the same full recap. These are link integrity checks. Corpus coverage and a productive second hop remain open. [Frontend successor activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47230950845)

###### After restoring one construction per source member

[#5837](https://github.com/Drakosfire/DungeonMindBuddy/pull/5837) restored the #5326 removal on `main`. Shared source acquisition verifies the detached body and exact UTF-8 interval against the typed provenance revision before reading optional labels. It constructs the full canonical member once, with those labels in place. This preserves the early body-failure boundary that a direct port of the historical patch would have moved. The prior locked observation and selected read still own their respective durable and live checks. [Prior release branch](https://github.com/Drakosfire/DungeonMindBuddy/pull/5326) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47233192200) · [Fixed and live receipts](evidence/live-single-source-member-f52de951bf.json)

Fixed Build lexical replay produced the same six member digests and **89,836-byte** writer request. All seven Jev inputs, two source observations, 948 App SELECT tags, and 90 commit tags matched. Artifact parses fell **12 → 6** and revision parses **18 → 6** across the six members. Their construction envelopes totaled **1.709 → 1.597 ms** and verified writer-ready was **1.376 → 1.088 s**. Anchored construction remained zero with the exact **4,990-byte** packet and a **0.385 → 0.376 s** ready time. The count reduction and byte parity are causal under the fixed inputs. The broad timing difference includes other work.

Build's first Send was refused on the pre-provider editor context guard. The second produced a saved reply and reopened the first of four recap links on the successor image. Its saved trace window was **69.2 s**, with five Jev preparations and writer preparation at **55.4 s**. An independent cutover disrupted history loading and replaced the original container before collection. The recovered timeline is on the trace clock. The original POST and browser timing join is missing. The successor changed retrieval neighborhood trace sampling and preserved the exact member producer, verifier, and dependency pins. Its Plan and Play ordinary runs test the retained behavior. [Successor activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47233708549)

| Signed-in recap | POST → first Jev / verified writer-ready | Send → dispatch / saved DOM | Jev / materializations / closes | App SELECT / commit tags | Exact sampled reopens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | Unavailable after cutover | Unavailable after cutover | 5 / unavailable / unavailable | Unavailable | 1/1 of 4 links |
| Plan | 3.461 / 29.745 s | 240.7 ms / 42.963 s | 3 / 3 / 1 | 376 / 58 | 1/1 of 5 links |
| Play | 3.573 / 19.751 s | Browser panel unavailable | 3 / 2 / 0 | 492 / 56 | 1/1 of 4 links |

Plan reached verified ready **13.866 s** earlier than the prior Plan sample. Play reached ready at **19.751 s** versus **47.854 s** in the earlier joined sample after #5821. The traces have independent Jev responses, host conditions, and different neighborhood sampling code. These live differences do not quantify the constructor's contribution. The exact fixed packets and reduced parse count are the basis for keeping the change. [Prior Plan](evidence/live-pinned-source-catalog-7241378f29.json) · [Prior joined Play](evidence/live-source-navigation-view-9c18c9dd122.json)

###### After restoring typed Graph assertion validation

[#5841](https://github.com/Drakosfire/DungeonMindBuddy/pull/5841) restored #5323 on `main`. App revalidates the detached full assertion and its nested proof as typed data, then validates the final compact locator. It no longer encodes and decodes an intermediate JSON representation. The retained bytes and reopen checks still require the exact supporting revision. Ordinary pending Build can retain full V1 Graph observations. Its explicit authored-reference route uses the compact owner. [Decision](../Design/DECISION-action-and-retrieval.md#evidence-selection-acquisition-and-recovery) · [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47236247517) · [Fixed and live receipts](evidence/live-typed-assertion-compaction-6602ade9c0.json)

The fixed writer-off Plan run kept two admitted assertion reads, one successful settlement, all four Jev requests and the exact **4,150-byte** writer request. Ten compact payloads matched, including calls made by refusal probes. The parent compactor encoded **17,390 bytes** of intermediate JSON across those calls. The candidate encoded zero. Compaction took **0.770 → 0.664 ms**. Dispatch to verified ready was **1.882 → 1.777 s**, with first Jev already **55.5 ms** earlier in the candidate. The local SDK guard fired at **1.944 → 1.842 s**. Both arms logged 484 SELECT tags and 67 commit tags. One ordered pair establishes the exact output and codec removal. It supplies no reliable production latency effect size.

The signed-in runs attached the same reviewed Graph event using the ordinary reference picker, asked for one supported fact, and reopened the one offered Graph citation after reload. Plan and Play ran on `6602ade9c0`. Build's initial attempt to load the picker hit an HTML error during the next cutover, before sending any question. Build sent on `9d6c71df8bf`, which changed frontend trace inspection and kept identical server code and dependency pins. Plan and Play performed both authored and selected Graph observation. Build used authored Graph observation. [Frontend successor activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47237235788)

| Signed-in assertion | POST → first Jev / verified writer-ready | Pre-first-Jev named App union | Jev / source materializations / batch closes | App SELECT / commit tags | Exact reopens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build | 32.990 / 67.260 s | 18.097 s | 2 / 0 / 0 | 257 / 44 | 1/1 |
| Plan | 10.847 / 47.426 s | 5.130 s | 2 / 5 / 1 | 369 / 55 | 1/1 |
| Play | 9.932 / 51.869 s | 5.324 s | 3 / 21 / 1 | 594 / 83 | 1/1 |

All three browsers reported an invalid Graph-context receipt while loading the exact reply details. The saved messages remained visible and their original supporting text reopened. Build dispatched at **14.9 ms** from Send, showed the first usable reply at **72.445 s** and saved at **81.662 s**. Its separate context-ready event arrived at **63.298 s** and the browser did not record reply validation. Plan and Play browser clocks were unavailable. `readExactMessageTurn` uses the same message for shape and digest failures in the history result. Reopening and fixed byte parity establish the assertion boundary. The first rejected receipt field and whether the warning also occurs on the parent remain unresolved. The smallest follow-up is an exact failing history response and a parent projection of the same turn through the two browser checks. [Browser receipt owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)

The three signed-in turns varied in scope, selected evidence, and provider responses. Play materialized 21 source groups for the same one-fact request that used five on Plan. These trace counts are observations on the two turns. They do not identify the best route or establish redundant batches. Build spent **3.236 s** reading opening dialogue inside the **18.097 s** App union. Its current reader projects relevant completed-turn dialogue into the opening prompt and already has a cached projection keyed by exact stored rows and references. This trace lacks the row, cache-hit and decode split needed to decide which dialogue work can go. The pending Build selected Graph path had a more direct reuse opportunity. The follow-up fixed replay found four full bindings of the locked owner, including the selection lookup. [Follow-up](#after-reusing-the-locked-graph-observation-owner) [Dialogue caller](../../apps/live_control_server/services/build_jev_driver.py) · [Graph settlement](../../src/application_state/agent_conversation/native_reads.py)

###### After reusing the locked Graph observation owner

[#5846](https://github.com/Drakosfire/DungeonMindBuddy/pull/5846) reuses the admitted Turn for selected Graph observation inside the same pending Build App transaction. The observation resolves the selection and exact retained grant on that execution. Build, Plan and Play construct the typed observation with the same function. Build still reloads after Core I/O, checks current World access and claim, validates the suffix and persists by compare-and-set. A generic callback that can change the Turn retains detached validation. An identical saved result replays and a changed one refuses. [Design](../Design/DECISION-action-and-retrieval.md#reuse-the-locked-owner-for-selected-graph-observation) · [Exact image activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47239316657) · [Fixed and live receipts](evidence/live-locked-graph-observation-69a4b86ec1.json)

The fixed ordinary writer-off Build comparison kept three ordered assertion reads, four exact Jev requests, the **7,262-byte** writer packet, one batch closure, 640 SELECT tags and 59 commit tags. At one selected Graph observation, extra full Turn codecs went from **four to zero**. The binding scopes totalled **3.716 → 0.003 ms** within observation envelopes of **16.229 → 12.720 ms**. Dispatch to first Jev was **242.2 → 211.3 ms**, dispatch to verified writer-ready **1,036.0 → 747.2 ms**, and dispatch to the local writer transport guard **1,103.5 → 819.9 ms**. The single parent-first pair isolates the work removed. The difference in whole-turn time includes other work. The ordinary database check reopens the Graph citation and also verifies current-access refusal. Focused checks cover exact replay, changed grants, a mutable callback changing the prefix, and Plan and Play observation.

The first signed-in Build question asked for a Graph fact. It saved a recap-supported reply after choosing two Jev calls and no selected Graph observation. The browser dispatched **10.3 ms** after Send, rendered the first usable reply at **12.540 s**, and rendered the saved reply at **15.409 s**. On the server POST clock, first Jev was **2.212 s** and verified writer-ready was **8.168 s**. The recap citation displayed its original text after reload. This is a route control and provides no measurement of selected Graph settlement.

The first chronology question disconnected **317.0 s** after POST, with no terminal frame. Reload initially returned 502 during the subsequent release. The request appeared in history on the healthy successor, with progress marked “Read selected Graph assertions.” That label alone does not establish App settlement. Exact retry ended during durable reconciliation with zero Jev calls and zero retained App operations. The original stream disconnected before that deployment was dispatched. The cause of the retry failure remains unresolved. [Successor deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47240559732)

The retained Stafl prompt on the healthy successor `2a7d17859ea` completed one selected Graph grant and observation. The intervening release changed Build UI and left the server, App and dependency pins identical. Relative to POST, the grant ran at **42.693–43.667 s** and the observation at **46.178–48.161 s**. The observation's **1,982.8 ms** includes one stored Turn decode, two execution-validation tags, two access checks and one commit. Its nested counters cannot be added to the envelope. The earlier **1,564.9 ms** observation used a different Graph workload. This receipt confirms the deployed operation and supplies no causal latency comparison. [Retained prompt](../Experiments/FIXTURE-Stafl-retrieval-continuation.md) · [Earlier selected-Graph baseline](#selected-graph-grant-to-observation)

The turn reached first Jev at **12.425 s** and verified writer-ready at **116.753 s** from POST. It made seven Jev calls, 11 materializations and zero batch closes. All 91 App rows and seven Jev attempts survived. Seven work intervals and 85 broader spans were omitted. On the browser clock dispatch took **13.8 ms**, the already saved reply appeared at **143.150 s**, and terminal delivery and validation arrived at **147.142 s** and **147.146 s**. The reply cited six recaps and all six source bodies reopened after reload. The writer offered no Graph citation in this turn. Exact Graph citation reopening remains covered by the fixed ordinary test. [Joined recovery and live evidence](evidence/live-locked-graph-observation-69a4b86ec1.json)

##### Writer admission timing

Writer admission now retains exact App child intervals for native execution binding, Rules ledger load and preparation, Play owner verification, packet proof verification, Rules persistence, and Turn persistence. The shared and pending Build App operation rows use the existing bounded interval export. Plan's session calls the shared admission owner. A rejected packet retains the failed verification phase and skips both persistence phases. SELECTs and mutations can nest within the owner intervals, and the commit remains its own scope. Use the interval union for coverage and keep unassigned time explicit. [App admission owner](../../src/application_state/agent_conversation/service.py) · [Rules proof owner](../../src/application_state/agent_conversation/rules_authority_store.py)

In a signed-in Play source turn on `a3190e11b7d`, the reply rendered and saved at **41.648 s** from browser Send. Dispatch took **4.8 ms** and the terminal frame arrived at **41.393 s**. The same durable reply reopened after reload, and the first Full document citation showed the quoted support in the recap. On the POST clock, verified writer-ready was **26.763 s** and the final body handoff was **41.299 s**. The trace retained all **86 spans, 86 work intervals, 49 App rows, and three Jev attempts**. [Production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47093390825) · [Joined Play writer-admission evidence](evidence/live-play-writer-admission-a3190e11b7d.json)

The `authorize_native_writer` row ran from **23,747.436 to 26,152.114 ms** on the POST clock and retained all **39** child intervals in the primary record. The table credits nested SELECT, mutation, locking and readback intervals to their owning phase once. In particular, **709.232 ms** of write and readback timing was entirely within Turn persistence. The row recorded **one connection, 21 SELECTs, three mutations and one commit**. Packet verification had no nested driver interval and includes the current Rules and native input proof and the output-format comparison. Its internal cost split remains unmeasured. [Exact interval partitions and counts](evidence/live-play-writer-admission-a3190e11b7d.json) · [Packet verifier](../../src/application_state/agent_conversation/rules_authority_plan_packet.py)

| Part of writer admission | Time |
| --- | ---: |
| Packet verification | 1,085.233 ms |
| Turn persistence | 727.701 ms |
| Native execution binding | 179.236 ms |
| Turn decode and validation | 141.876 ms |
| Commit | 110.755 ms |
| Other named work outside those phases | 143.049 ms |
| Unassigned | 16.828 ms |
| Total | 2,404.678 ms |

The **978.6 ms** lower bound in the coverage index belongs to an older Play turn without these phases. This capture locates the cost on the deployed path, with no controlled estimate of a latency change across revisions. [Earlier source turns](#current-play-source-turns)

#### Observability gate status

| Requirement | Verified evidence and limits |
| --- | --- |
| Ordinary routes and recovery | All six surface and input controls saved and reopened on deployed revisions. The interrupted Plan capture on `3f5a64a2c3e` joins six pre-reload Send steps, browser dispatch and page exit to the original POST, detached worker, 11 identified history GETs and the recovered reply at **55.457 s** from Send. An earlier full-history request in that run lost its browser end and ID. The historical missing timing panel remains in the evidence. |
| Original Build gap | The original **15.497 s** lay outside the named App rows of a different five-attempt turn. Later captures timed comparable operations under different decision and source paths. The original interval still lacks sufficient retained detail for an exact partition. |
| Same-input overhead | The serving image matched six pairs per shape with one overlapping history read near ingress and six more per shape with a read overlapping terminal finalization. The latter resolves **8.44 ms anchored** and **23.06 ms source-required** median finalization cost. Estimated saved-render sensitivity in that cohort was **2.551 s anchored** and **2.250 s source-required**. The earlier isolated image reached **353 ms** and **90 ms** in its controlled workload. Concurrent full live turns remain unmeasured. |
| Components and tracing-only work | Fixed browser marks, host span collection, encoding, synchronous emission and opening the visualizer have separate measurements. The fixed-input encoder change reduced median source encoding from **33.113 to 1.875 ms** with identical retained bytes. Controlled arms match the counted App/Core operations, writes and provider calls. Product activity and history reads remain separate workloads. |
| Exit status | Open. Some elapsed time remains unassigned inside and outside product operations, and cross-clock recovery and concurrent tracing uncertainty remain. |

[Earlier serving-image pairs](#serving-image-paired-check) · [Ordinary polling](#current-serving-image-repeat-with-ordinary-polling) · [Matched pairs on the current image](#matched-anchored-and-source-pairs-on-the-writer-admission-release) · [Exact byte-cap remeasurement](#exact-byte-cap-remeasurement)

#### Remaining delivery measurements

1. **Writer packet preparation.** In the retained Build source trace `agent-trace-fd7aa3282778`, the largest continuous interval outside retained App, retrieval-work, and host-phase windows runs **63,102.2–70,296.1 ms**. It begins after writer evidence selection settlement and ends when App writer authorization begins. On that image, client-setup and SDK preparation timing required a local observer and 17 ordinary spans were omitted. Treat the 7.194 s as unallocated in that capture. The shared writer now records packet composition, client setup, SDK preparation to the authorization callback, wire validation, and native pre-App authorization. Evidence frame, work frame, and output-schema construction nest inside composition. Input accounting and work commitment nest inside pre-App authorization. The App authorization is a separate storage envelope. Reconcile with a union to avoid double counting and retain any uncovered transitions. Count and byte limits favor writer preparation over other retrieval-work intervals within the same budget and still report omitted records. The [live measurement above](#shared-writer-preparation-in-production) accounts for the corresponding interval on #5547 and identifies the client-setup and post-acknowledgement splits still needed. [Earlier Build receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/5528#issuecomment-7352575511) · [Shared writer](../../apps/live_control_server/services/plan_jev_writer.py)
2. **Browser preparation and delivery.** Reconcile the unmatched final history request and missing terminal receipt in the interrupted Build sample. The Plan source and Play saved-scene samples lost one full-history observation at refresh retirement. The [matched stream events](#bounds-from-matched-browser-and-server-stream-events) bound time to ingress and first Jev for seven completed turns. The individual transport legs and clock agreement remain unmeasured. Preserve unmatched work and browser-to-host residuals as explicitly unallocated. [Hosted timing](../../apps/live_control_server/main.py) · [Conversation send and recovery owner](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx)
3. **Cost of tracing.** The [paired verification above](#observability-gate-status) records the sensitivity of each workload. Both controlled cohorts matched request work. The terminal cohort resolves the finalization cost with a bounded competing App read, with seconds of variation in saved rendering. Full live turns overlapping one another remain outside that measured workload. [Ingress competitor](#paired-timing-with-one-competing-history-read) · [Terminal competitor](#paired-timing-with-a-competing-terminal-history-read) · [Byte-cap remeasurement](#exact-byte-cap-remeasurement)
4. **Production qualification.** Use the [coverage index](#cross-surface-coverage-and-remaining-verification) to select remaining boundaries. Later receipts measured source-progress capture and writer admission on deployed images. The joined Plan reload now preserves Send preparation, dispatch and page exit as well as final recovery publication. Historical omissions stay with their captures. Prior-page history refreshes and individual transport legs still lack complete measurement. [Pre-reload evidence](#pre-reload-browser-timing-in-production)
