# When Buddy may retrieve

The [retrieval rebuild and regression audit](../Reports/REPORT-retrieval-rebuilds.md) traces the measured Plan baseline, shared surface migration and production release lineage.

**Design authority for Build, Plan and Play.** This decision governs when a turn may acquire evidence, how acquisition finishes, and which work can be deleted. It describes the target architecture. The [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) owns action availability and fulfillment evidence. The [context compilation decision](DECISION-agent-context-compilation.md) owns model-facing context. A change to a decision below belongs in this document and its affected benchmark contrast before a handoff relies on it.

## The ordinary path

```mermaid
flowchart TD
    A[User sends a message or activates a control] --> B{Bound operator control?}
    B -->|Yes| X[Existing action or recovery owner]
    B -->|No| I[Choose intended action using only supplied context]
    I -->|Clarification needed to proceed| Q[Ask and wait]
    I -->|Capability unavailable| H[Explain or offer supported handoff]
    I -->|Inputs sufficient| F[Fulfill the chosen action]
    I -->|Needs external evidence| G[Identify missing support and allowed source scope]
    G -->|Exact source known| R[Acquire selected passage or batch]
    G -->|Discovery necessary| D[Discover within scope and select]
    D --> R
    R -->|Sufficient or useful partial answer| F
    R -->|Specific unresolved gap and useful next step| G
    R -->|Exhausted or unavailable| U[Report gap or ask for missing input]
    F -->|Review required| V[Stage proposal and await operator decision]
```

1. **Bound controls dispatch to their owner.** Confirm, Apply, Save, recorded roll and explicit Generate each retain their own permission, target, revision, effect and replay contract. Confirming a reviewed page requires zero Jev calls, writer calls and fresh evidence acquisitions. Generate may use its image provider. Retry of a question starts a fresh attempt on the same entry. Recovery of a mutation with an uncertain outcome checks its receipt before considering another effect.
2. **Intent selection has no acquisition capability.** Use the utterance and relevant admitted surface, selection, conversation and outstanding work available at Send. A short “do that” can require earlier dialogue. Resolving that reference grants neither search nor confirmation. An absent action capability yields a supported handoff. A missing preference may require a question. If the user asks for research or an answer in chat, paragraph placement is immaterial. When only an optional later write is ambiguous, complete the requested answer first. If they ask to insert at an ambiguous anchor and placement blocks the edit, clarify first.
3. **Sufficient inputs go straight to fulfillment.** Discussion, a chat draft, a staged edit, an image direction or a supported direct action each has its own destination. Loading authorized retained dialogue or resolving an exact target may be necessary. Preserve the full conversation's usable evidence, including earlier passages outside the recent-turn window. Conversation claims can support a conversation-based draft; source-attributed claims need admitted evidence with reopenable citations. Drafting grants no permission to save, publish, generate or place. Opening a tool and completing its action are separately observable.
4. **Only a concrete evidence need enables acquisition.** The decision to acquire is distinct from choosing the user's action. No combined intent-and-read ballot, catalog preload, Graph preparation, lexical inspection or speculative read before this boundary. This imposes no mandatory second model call: a bound explicit request to read a known saved source can go directly to its reader. A requested different source or current revision must be honored even when retained evidence is topically sufficient. Use the narrowest eligible owner, including the distinct public Rules and World owners when both are requested. Contradictory optional read votes cannot override anchored scope.
5. **Each round has an exit.** Honor Jev's prospective finish when the selected batch settles successfully. A partial, unavailable or conflicting result cannot satisfy a required witness. Continue only for a specific outstanding need with a new eligible acquisition. A repeated selection without progress, exhausted scope or spent budget yields a qualified answer, a focused question or a reported gap as appropriate. No automatic widening of scope. This permits genuine second hops without rewarding repeated review of identical offers.

The host enforces the chosen scope at the acquisition entry points, including calls made during request preparation. Mentioning a named entity, opening a surface or selecting an edit action supplies no read grant. Keep action, evidence scope and permission to mutate independent through retries. Use the same contracts across unseen subjects and surfaces.

## One acquisition implementation

Surface adapters bind the principal, World, conversation, target, revision and capability. Source owners continue to authorize and return exact passages. One committed retrieval coordinator serves every surface and returns admitted evidence to the chosen action owner. The writer receives relevant passages, dialogue and citation aliases once. Host identifiers, grants, timings and receipts stay outside serialized provider input.

- Reuse retained evidence after verifying current access and the requested freshness. Deduplicate exact authorized source revisions and spans within the turn. A catalog match, a previous model assertion or a text mention cannot stand in for a passage.
- Commit the selected batch grant before source I/O. Release App row locks during acquisition. Commit outcomes under the current principal, target, claim, revision and access fences; preserve exact per-source successes and failures. Revoked or stale results cannot reach the consumer. Each ordinary batch has one grant commit and one outcome commit. Independently governed external operations retain their own recovery contracts.
- Validate the new events against their authorized predecessor and advance the ordered checkpoint atomically. Keep full reconstruction for recovery, historical inspection and integrity verification. Exact retries resolve once; a partially acknowledged batch cannot be silently replayed. Preserve citation revision, span, conflicts and gaps through review and reload.
- Keep the existing readers, measured batch acquisition and explicit final-batch closure. Delete duplicate pending admissions, drivers, writers of retrieval state, fallback dispatch, repeated full-history validation on append and unused catalog construction. Introduce no replacement event ledger, global evidence cache, ranking service or surface-specific retrieval loop. Historical codecs remain readable while retained records require them. Retirement concerns App retrieval execution; Graph publication remains with its owner.

### Intent before placement and source preparation

Resolve the requested action before requiring an edit destination or paragraph placement. Editor state supplies context and candidate targets. Apply the placement requirement only when an intended edit depends on it. A question or chat draft can proceed without an edit destination.

The surface owns intent, target and access policy, including Build's page-only scope and saved-page coverage decision. When admitted evidence is sufficient, exit before Core source resolution or Graph preparation. When lookup is authorized, pass the admitted World, scope, requested revision and evidence need to one shared preparation owner. That owner resolves and verifies the source and Graph bindings, prepares or reopens the query, and binds it to the turn. Reuse the recorded decision and verified immutable bindings wherever their identity and scope are proven. Enforce current access and claim checks at the acquisition and commit boundaries.

### What every successor must preserve

After intent and access are settled, the coordinator owns offer construction, selection, acquisition, progress and the handoff to the writer. A surface supplies its authorized scope and constraints. Given the same question, scope, source revisions and prior evidence, all three surfaces must produce equivalent eligible passages and apply the same progress and finish rules. A difference required by page access, scene visibility or requested source scope belongs at that boundary. Verify the first ordinary ballot and the final writer packet on each affected surface. Calling the same loop did not ensure either property in the previous migration.

Count progress in newly usable evidence. Once the writer has an exact passage, remove it from subsequent offers, including lexical matches. A newly eligible subsection of a previously explored document can still add support. Keep exploration and writer admission distinct. If a passage policy replaces whole-recap admission, demonstrate how the bounded writer packet preserves the required evidence. Exact reopening of everything selected proves integrity; coverage also depends on what the system offered and what Jev chose.

### How a change earns adoption

Use the existing harness, manifests and traces. Compare the release candidate with both its serving parent and the last implementation qualified for the behavior being changed. Identify the ordinary entry point, surface, source revision, model, budget and clock boundaries for each comparison. Where those differ, record the observed difference and use a matched comparison before assigning a cause.

- **Evidence.** Trace a lost witness from authorized source through offer, selection, committed observation and writer packet. Fix the first boundary where it disappears. A paragraph absent from every ballot requires a nomination change. A passage offered ten times without selection requires examining the information Jev actually saw. After a repeated miss, locate that boundary before another full cohort or ranking experiment. Keep Gold local and verify the general change on unseen cases.
- **Speed.** Preserve six seconds as the optimization target. For the registered 15-question cohort require 15 writer-ready contexts, all 72 required items, exact reopening of every offered citation and median dispatch-to-writer-ready ≤6.54 s. Keep the productive second hop and report the slowest case. Pair this ordinary measurement with a fixed-selection replay to distinguish cost per batch from number of batches. Record Jev calls, selected batches, grant and outcome commits, packet size and writer-ready latency. A component saving qualifies that component only. The historical 5.85 s Plan result is evidence for Plan; Build and Play require their own ordinary-route proof.
- **Critical path.** Report dispatch-to-writer-ready wall time and distinguish exclusive host work, provider waits and unaccounted time. Mark nested and overlapping spans. Measure source preparation by policy lookup, identity resolution, source verification, Graph preparation and App settlement. Separate locked load, codec and validation, write and commit inside settlement. Count necessary model calls and any extra calls caused by repeated offers or decisions. Support a bottleneck claim with measured critical-path time on an ordinary route. Use the [Buddy handoff](../Plans/HANDOFF-RETRIEVAL-buddy-event-passage-consumer.md#intent-order-and-preparation-timing) for the focused preparation checks.
- **Serving and retirement.** Inspect the candidate's actual caller and writer proof against the qualified source. Verify that validated-prefix reuse, work-binding reuse, batch acquisition and final-batch closure are reached on fresh turns. Preserve saved user data and forward recovery for current and interrupted turns. Verify older-image readers when explicitly required. Remove superseded fresh producers as their last callers move. Record the deployed revision and signed-in route evidence separately from branch merges and isolated qualification. A dogfood release with an open gate carries that gap forward alongside the last qualified baseline.

The [regression ledger and release map](../Reports/REPORT-retrieval-rebuilds.md#regression-ledger) record the failures behind these requirements. Keep the [qualified performance wins](../Reports/REPORT-retrieval-rebuilds.md#qualified-retrieval-performance-wins) current as work is batched, reused or made concurrent. Record which work disappeared, the measured boundary and the exact output and recovery checks. Retrieval experiments stop at the verified writer-ready packet with writer transport off. Amend this decision and the affected benchmark contrast before adopting a successor that needs a different invariant.

## Trace the whole turn from Send to visible reply

The [shared retrieval execution roadmap](../Roadmaps/ROADMAP-shared-retrieval.md) captures the goal, the observability gate, and the evidence required before moving to the next slice.

The Send-to-saved-reply study records the traced boundaries, unallocated time, and the qualification evidence still needed. It links the deployed images, joined Build, Plan and Play traces, and the paired diagnostics measurements with their uncertainty. [Findings and corrective order](../Reports/REPORT-send-to-saved-reply-observability.md#findings) · [Cross-surface coverage and remaining verification](../Reports/REPORT-send-to-saved-reply-observability.md#cross-surface-coverage-and-remaining-verification) · [Production matrix](../Reports/REPORT-send-to-saved-reply-observability.md#current-signed-in-matrix) · [Ordered turn ledger](../Reports/REPORT-send-to-saved-reply-observability.md#ordered-production-turn-ledger) · [Build ledger with activity GETs](../Reports/REPORT-send-to-saved-reply-observability.md#reconciliation-on-the-current-source-path) · [Paired diagnostics with ordinary polling](../Reports/REPORT-send-to-saved-reply-observability.md#current-serving-image-repeat-with-ordinary-polling) · [Paired diagnostics with controlled polling](../Reports/REPORT-send-to-saved-reply-observability.md#current-source-pairs-with-controlled-polling) · [Tracing cost with terminal contention](../Reports/REPORT-send-to-saved-reply-observability.md#paired-timing-with-a-competing-terminal-history-read)

Use the ordinary signed-in Build, Plan and Play routes. Trace one correlated turn and attempt across the browser, server, App, Core and provider boundaries. Keep two distinct measurements. Retrieval experiments stop at the verified writer-ready packet with writer transport off. Product delivery evidence follows the real response through rendering and a saved transcript. Keep the retrieval clock and six-second target separate from Send-to-visible timings.

| Boundary | Record |
| --- | --- |
| Browser Send to request | Send gesture or submit-handler entry, with the available boundary labeled. Record request assembly, local draft reservation and identity checks, waiting on browser work, and request dispatch. Include a correlated terminal outcome when a submitted request is blocked before dispatch. |
| Request to first model call | Record server ingress, authentication, durable acceptance and claim, intent-input preparation, App authorization and actual transport entry. Record the first response capture separately. A policy decision, attempt authorization and outbound network entry are distinct events. |
| Intent through retrieval | For every decision, record its purpose, transport entry, response capture and acknowledged result. Identify intervening work by owner, including placement, scope, source and Graph preparation, catalog scans, selected source reads and settlement. Split App time into connection or pool wait, locked load and row transfer, codec and validation, SQL write, acknowledgement and commit. Record calls, physical reads, grants, outcomes, SQL and durable commits separately. |
| Writer-ready through delivery | Record verified packet readiness, writer transport, first usable answer fragment produced, terminal response outcome and durable reply settlement on the server. On the browser, record first usable fragment received, first reply DOM update observed at a frame, terminal payload received and verified reply rendered from the saved transcript. Use the route's actual streaming or terminal-only behavior. Progress frames, response headers and a pre-paint callback measure different events. |
| Failure and recovery | Preserve the last reached milestone and classify cancellation, failed admission, failed or interrupted stream, timeout, retry and recovery. Record the visible failure or recovery state and correlate later attempts separately. A missing event is unknown. A route that deliberately skips a stage records it as skipped. |

Use monotonic elapsed time within each process. Join browser and server capture through the existing request, turn and attempt identities. Use measured clock alignment and report its uncertainty when attributing time across processes. Keep separate intervals where alignment is unavailable. Compare ordered milestones against wall time. Attribute exclusive work, overlapping spans, provider waits and unexplained time; retain gaps and name the next probe needed for the largest one. Report every repeated operation as a count and a duration at the owning boundary, including its purpose when it changes a latency claim.

Reuse the current browser marks, agent trace and [latency waterfall](../../evals/README.md#latency-waterfall). Send only allowlisted timing and outcome metadata through existing host diagnostics. Keep prompts, responses, Gold and source text in their existing owners. The measurement itself must add zero App or Core reads, durable writes and provider calls to an ordinary turn. Keep capture bounded and attach it to existing turn artifacts.

The host trace's `jev_transport` rows use the durable provider attempt ID and offsets from the server trace start. Dispatch marks entry to the wire transport. Response headers mark the transport return, acknowledgement marks the existing App callback's success, and body completion marks consumption by the existing SDK reader. The headers-to-body interval on a streamed response includes the acknowledgement wait. An interruption can leave later milestones absent. The retention count records when the bounded log omits attempts.

The shared writer records `writer_timing` offsets from that same server trace clock. `ready` follows exact SDK request authorization and matches the writer-off stop boundary. Wire entry, response headers, the first usable Build preview, SDK result, accepted reply capture and durable completion each have their own mark. A terminal-only reply first becomes usable after completion. The browser's Build context-ready notification occurs before SDK authorization and measures the delivery signal. Use the server ready mark for the verified packet. Keep the last completed milestone visible when the writer fails.

The host trace's `app_storage` rows cover foreground admission and claim, fenced settlement, prepared-prompt capture, writer reply capture and writer completion. Each operation has a wall interval and the counts and elapsed times observed on the existing App connections in that scope. SQL categories come from driver result tags. An `executemany` is counted as a batch, and a `SELECT` tag can include a function or a data-modifying CTE. Count successful top-level commits and rollbacks by their returned PostgreSQL command tags. Locked load, Turn decoding and validation, execution validation, and write/readback are inclusive owner spans that may contain SQL or one another. The Build source materialization callback has its own inclusive span within settlement. It runs between the App transactions and includes external preparation. The scope excludes background lease renewal and App work outside these operations. The primary allowlisted log record carries up to 80,000 UTF-8 bytes in the rotating `json-file` sink. If the direct-source child intervals exceed the primary budget, one companion record can carry up to 16,000 UTF-8 bytes in the same sink. Join by trace ID and verify the durable turn and attempt where present. Match the zero-based App row index, operation, and parent offsets before accounting for the child intervals. Use both records' original counts to identify omissions and report any residual explicitly.

Qualify one ordinary anchored control and one source-required turn per surface through both browser entry and the correct terminal UI state. Use existing controlled transports to verify milestone ordering, scope and attempt correlation, streaming and terminal-only replies, cancellation, failure and supersession without paying for a retrieval benchmark writer. Keep a real signed-in production observation separate. Report Send→first usable reply and Send→saved transcript render, plus the dispatch→writer-ready subset, for comparable successful turns. For failures, report Send→visible failure and the last confirmed stage. A server or benchmark-only trace cannot qualify a user-visible latency claim. See the [current observability gaps](../Reports/REPORT-retrieval-rebuilds.md#send-to-reply-observability-gaps).

## Justify every step after Send

Once the ordinary route has correlated Send-to-reply observability, begin the review assuming every step after Send is needless latency. This applies to first-time work as well as repeated work, including browser staging, admission, model calls, retrieval, writing, settlement and rendering. An existing contract or implementation is a starting point for tracing the step's purpose. The burden of proof stays with retaining the step on the critical path.

For each step, record its owner, what it contributes to the verified context package or delivery, and its exclusive wait and operation counts. Show what changes when it is bypassed in a controlled comparison. Context work must improve usable evidence, exact citation support or packet construction. An authority or durability check must enforce a specific invariant at the boundary that owns it. Delivery work must advance the requested visible or saved result. If a step is necessary, show why it must run at that moment and what the cheapest equivalent proof or result is.

Delete work with no demonstrated contribution. Reuse a proof that still holds. Combine or overlap required steps when their dependencies permit it. Require runtime evidence for the resulting path, with the same authorized scope, required evidence, exact citation reopening and recovery. Choose the fastest measured path that meets those requirements. When evidence quality differs, show the change in usable evidence and exact citation support alongside the latency change. Preserve failures and unknown spans. When instrumentation is missing, close the measurement gap before claiming a step is cheap or a removal is a win.

### Move required work off the critical path

- **Warm resources and reuse known context.** Use existing clients, verified immutable artifacts and previously authorized material relevant to the known context. Key reusable evidence to its exact source revision and extent. Recheck current scope, access and requested freshness at use. Allow resource warmup and work already authorized by the current view before Send. New evidence acquisition still requires a concrete need.
- **Use the client and background delivery where they own the work.** The browser can stage already-visible context or prepare an exact selection. The host verifies it through the existing owners before admitting evidence or committing an effect. Overlap independent work or defer work that the current result can safely omit. Keep persistence and settlement on the path when they are necessary for recovery or for the product's saved state. Measure the moved work, wasted warmups, misses, invalidation and foreground contention alongside the critical-path gain.

## Do each proof at its owning boundary

For any repeated proof, name the new fact, its owner and the change that can
invalidate the earlier proof. Reuse or delete a repeated operation when the
earlier proof still holds.

- **Validation and reads.** Reuse decoded immutable revision and binding proofs, verified body bytes and derived catalogs within their proven scope. Read only selected exact identities and extents. Resolve original membership once per batch. Refresh mutable access where it can change, invalidate cached membership when its authority epoch changes, and fence settlement against current access. Avoid rescanning the same catalog for each selected article, parsing the same body twice, or rereading already covered bytes.
- **Settlement.** Keep one durable grant and one outcome commit per ordinary selected batch, with individual exact results. Fold observations and acknowledgements into those boundaries when one owner can prove ordering and recovery. Require a distinct external effect, newly acquired fact or recovery boundary for any extra commit. Report actual SQL and commit counts. Event counts do not establish either.
- **Offers and decisions.** Each post-intent ballot needs a decision that changes the next action. Reuse acknowledged choices. One verified source or sufficient retained evidence should avoid a new vote. End a successful final batch without a redundant finish ballot. Require a specific uncovered evidence need before another round.
- **Concurrency.** First eliminate repeated work, then overlap independent reads that remain. Bound in-flight work within one granted batch. Use isolated read contexts, preserve deterministic result order, enforce current access and preserve completed observations if a sibling fails. Record wall time and work counts before claiming a gain.

The six-second gate applies to the ordinary writer-off path. Use a fixed replay to locate waste before making more model calls. Each PR should remove a measured operation or an identified bypass and retain its before/after evidence in the performance record.

### Locked selected-source batch closure

In the signed-in source-required Build trace, locked closure took **1,409.1 ms**. Disjoint Turn decode, two execution validation scopes, and producer owner binding took **871.3 ms**. The second owner binding took **243.6 ms** of that time. This is one measured turn. Use matched writer-off runs to measure the effect of deletion. [Production interval partition](../Reports/evidence/live-build-locked-batch-closure-0e273269450.json)

| Step and owner | Decision and reason |
| --- | --- |
| Host preflight in `native_retrieval_runtime.conclude_final_batch` | **Retain for now.** The controller uses a negative result to continue a partially settled batch, including on recovery. Removing it requires the locked owner to distinguish an incomplete batch from invalid or revoked evidence. |
| App's locked Turn admission in `_pending_native_read_operation` | **Retain one admitted prefix.** The current pointer, Turn revision, attempt and claim fence govern the append. A moved pointer or an expired claim can make the host snapshot stale. Reuse the verified receipt and execution only in this transaction with the same prefix. A new transaction or changed receipt, execution, pointer, revision, attempt or claim requires fresh admission. |
| Pending closure producer in `native_batch_completion` | **Delete the second full Turn round trip.** The producer consumes the App-admitted receipt and execution under the same lock. Keep the selected-read proof, which binds the exact selection to its successful grants and observations. A missing excerpt, unresolved grant or changed replay identity can fail here even when the prefix is valid. Generic Plan and Play admission continues to use the surface owner and the same closure proof. |
| Current access, claim checks and Rules gate in App | **Retain at admission and append.** The immutable prefix does not prove current access or lease expiry. An unresolved Rules read prevents closure. Access can be revoked while the proof runs. |
| App suffix validation and commit | **Retain one closure append.** The codec verifies the new event against the admitted prefix. The committed event lets recovery resume after already-completed reads and a same-event replay return without a second append. Source grants and observations retain their own ordering around actual source I/O. |

The regression check is one pending owner validation per close with the same ordered evidence, verified writer packet and citation reopens. Exercise a fresh close, exact replay and refusal after stale state, revoked access or incomplete proof. [Shared producer](../../src/application_state/agent_conversation/native_batch_completion.py) · [Locked App path](../../src/application_state/agent_conversation/service.py)

The deletion shipped in #5753. A fixed-response writer-off pair produced identical 6,746-byte requests with five Jev calls. The separate Stafl pair reopened identical citation content and excerpt digest. Production recorded one close with zero second owner bindings and the same 24 SELECT tags, two mutation tags and one commit as the earlier live witness. Recovery checks passed after both grant and observation. [Matched and production evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-removing-the-second-locked-owner-proof)

### Jev retrieval ballot admission and recording

The two native authorizations and two selection recordings on the retained source-required Build turn took **8.746 s** in disjoint App windows. Each recorded one locked Turn decode and one commit. The additional ballot owner round trip ran inside the enclosing operation without a separate timer. The whole window is the upper bound, and fixed replies isolate the removal. [Operation windows and exact counts](../Reports/REPORT-send-to-saved-reply-observability.md#native-retrieval-admission-before-writer-selection)

| Step and ordinary path | Decision and reason |
| --- | --- |
| `PlanJevDispatch.authorize` and `acknowledge` route pending Build through `authorize_pending_native_retrieval` and `record_pending_native_selection`. Plan and Play use `authorize_plan_jev_provider` and `record_plan_jev_retrieval_selection`. | **Keep one input proof and an exact result proof at App admission.** The request proof binds the bytes to the current action, source and Graph pins and authorized controller. The result proof joins the new response to the current authorization, one-shot SDK outcome and protected response capture. A later ballot, fabricated choice or changed response must refuse. At recording, the original input is checked against the current binding. Removing that replay needs a narrower proof of equality to the admitted request. |
| App locks the World pointer, active conversation and Turn for pending Build before the native ballot owner reads its source settlement. | **Reuse the locked Turn for that binding.** The storage codec already joined the receipt, execution and source settlement. Repeating the full JSON codec proves the same facts while the ordinary access owner keeps the Turn private. An open callback can mutate the Turn before the proof and still needs the strict round trip. Crossing the SDK call starts a new admission under the new lock. |
| App validates the new event, checks access and the claim, and appends the suffix. | **Keep distinct recovery points around transport.** Authorization must be durable before provider entry. After the response, commit the selected choice before granting evidence reads. A claim can expire or access be revoked during proof. Exact replay must not append again. |

Check identical requests, source grants, observations, writer packet and citation reopens. Count the removed ballot owner codecs separately from the remaining locked Turn decodes. Exercise stale claim, revoked access, substituted bytes and interruption after a source observation. [Shared ballot proof](../../src/application_state/agent_conversation/native_retrieval.py) · [Ordinary dispatch](../../apps/live_control_server/services/plan_jev_dispatch.py) · [Locked App admission](../../src/application_state/agent_conversation/service.py)

The local fixed-response source pair removed **two full ballot owner codecs** with five identical Jev requests, one batch and the same 6,746-byte writer packet. The saved-page pair removed four codecs and reopened the same exact excerpt. SQL, mutation and commit counts matched in each pair. The anchored control took neither native ballot path and skipped preparation in both arms. Ballot binding accounted for 1.68 ms in the first parent run and 10.38 ms in the saved-page parent run. The observed 339 ms reduction to writer-ready on the single source pair exceeds the measured component saving and has no isolated causal estimate. The additional connection for the live schema check is still present in the pending path. It can be tested against the shared in-transaction check. [Deployed checks and remaining App work](../Reports/REPORT-send-to-saved-reply-observability.md#after-reusing-the-locked-ballot-owner)

### Saved-scene Play answers

The retained ordinary Play question asked to use only the saved current scene and excluded outside search. Its exact opening menu described `read_source` as consulting Rules or saved sources. The durable opening chose `read_source` and ran source authority and Graph preparation with the start and settlement appends. These operations spent **1.859 s** before any fresh materialization. That turn performed zero fresh materializations. [Trace and timing](../Reports/REPORT-send-to-saved-reply-observability.md#current-play-anchored-control)

| Step and owner | Decision and reason |
| --- | --- |
| Resolve the saved Run context in the Play work owner | **Retain.** The writer needs the text and selectors of the exact current moment and its saved Scene note. A changed Run revision or target invalidates those bytes. The approved frame is the source of evidence and citation identity for this reply. |
| Opening intent in the shared action catalog and Play controller | **Retain one decision.** The opening sees the user request and dialogue. Its existing `discuss` action covers an answer from the admitted current scene. `read_source` covers permitted lookup beyond that context. An outside Rules or recap question about the current scene can still require acquisition. The controller uses the choice before planning reads. |
| Fresh source authority, Graph query and preparation appends in the shared driver | **Skip on saved-scene discussion.** The loaded work is sufficient for that scope, so the opening can finish retrieval. Keep preparation for the admitted `read_source` decision. A fresh source lookup requires current authority, and its settlement gives the next ballot and recovery an exact acquisition basis. |
| Explicit human references and prepared writer packet | **Retain their current owners.** A selected external reference can need its own exact open even when the answer is delivered in chat. The writer still verifies the admitted Run and reopens the same cited scene or selected source after save. |

Qualify the saved-scene request through ordinary Play with zero World preparation, one admitted intent and exact scene reopening. Also qualify a fresh recap lookup and an explicit reference control. [Play menu](../../src/application_state/agent_conversation/surface_action_catalog.py) · [Shared acquisition driver](../../apps/live_control_server/services/plan_jev_driver.py)

Treat evidence scope and reply destination as independent. An explicit request to consult a named recap or Rules still requires source acquisition when the user asks for the reply in chat and leaves the scene unchanged. The first menu revision handled the saved-scene control but misclassified the recap in the isolated provider check. Keep both sides of the contrast in route and live qualification. [Exact opening-only contrast](../Reports/evidence/play-opening-source-scope-contrast.json)

On deployed #5764, the same saved-scene question selected discussion, skipped both preparation owners and reopened the saved excerpt. The named recap question selected source lookup, performed two materializations and reopened the quoted sentence from the full recap after reload. These two live controls qualify the route and preserve the broader writer-off cohort gate. [Live acceptance](../Reports/REPORT-send-to-saved-reply-observability.md#corrected-play-intent-live-acceptance)

### Lease renewal during a live turn

The shared claim renewer held the foreground lock for **1,016.6 ms** while a source-required Build turn waited to capture its writer request. The hold included two full Turn decode and validation scopes totaling **554.2 ms**. These component times are inside the measured wait. Short turns that finish before the renewal tick incur no renewal read. [Joined Build hold and wait](../Reports/evidence/live-build-prompt-capture-renewal-0e273269450.json)

| Step and owner | Decision and reason |
| --- | --- |
| Pre-update App load in the shared claim service | **Delete the first full Turn reconstruction on success.** Lock the exact World, conversation and turn and decode only the existing timestamps the update replaces. The root lock must precede the expiry check. A row lock held by another worker can outlast a live lease without changing the row. The Turn's evidence, provenance and Rules state are validated on readback inside the transaction. Use the full classifier only after a refused update on the owned root. |
| App claim update and commit | **Retain one fenced update and readback.** Status, revision and database-clock expiry decide whether this worker can extend the lease. A stale or expired worker cannot renew. The commit moves the live fence and any checkpoint to the same revision, so a foreground append or later recovery has one current owner. Invalid readback rolls both writes back. |
| Active Plan checkpoint session | **Retain its locked image check.** The session holds an admitted execution prefix and requires proof that renewal did not change that image. An unexpected mutation seals the session. The ordinary claim service's readback has no admitted prefix to preserve. |

Verify one full Turn readback on successful ordinary renewal, exact checkpoint suffix preservation and expiry after a lock wait. Keep the lease duration and tick schedule fixed in timing comparisons. Compare foreground overlap separately from the renewal hold.

The deletion shipped in #5767. The fixed-response pair kept the exact writer packet and citation reopen and removed one Turn decode and two SELECT tags per renewal. Both live Build renewals kept one decode and one commit. The live turn took longer overall with different Jev decisions and acquisition. [Matched and live results](../Reports/REPORT-send-to-saved-reply-observability.md#after-deleting-the-extra-renewal-turn-reconstruction)

### Reply delivery and recovery reads

The signed-in Build recap turn observed **19** active-message requests. The retained history included repeated exact receipt reads during the POST, with one taking **4.08 s** including its dependent work. These reads overlap the turn. Their summed durations do not measure foreground contention. [Production delivery evidence](../Reports/REPORT-send-to-saved-reply-observability.md#after-deleting-the-extra-renewal-turn-reconstruction)

| Step and owner | Decision and reason |
| --- | --- |
| Active-message refresh in the shared Build, Plan and Play conversation | **Retain the lightweight read.** Before the first admitted row, the client request UUID cannot identify a saved turn. The active page joins World, conversation, request correlation, user text, surface and work target to a unique durable ID for activity. It also publishes saved replies when the stream terminates or disconnects. Changed conversation pointer or row revision invalidates the previous projection. |
| Full exact receipt and Build retry-context reads on pending refresh | **Skip for accepted and running rows, including after disconnect.** The lightweight row supplies current activity identity and a running status cannot settle recovery. Before this change Build and Play hydrated a full receipt and Build also loaded retry context for matching running rows. Plan skipped the full read only while the local request owned dispatch. |
| Exact terminal reconciliation and explicit details or retry | **Retain on demand.** A lightweight terminal row can render a reply. Releasing an unresolved request needs the correlated full receipt and original work basis. A wrong revision, source or conversation must keep the request unresolved. Opening details or retry needs the specific saved receipt. Refresh never resends a request. |

Verify admitted activity keeps its durable ID with zero automatic full reads for accepted or running rows. Exercise a lost stream followed by its exact terminal result, preserve same-text and foreign-source refusals, and reopen the saved reply and citations. Compare first usable and saved render with identical provider responses and report concurrent read counts separately.

The deletion shipped in #5770. Three fixed-response Build pairs removed the same two requests in the running phase with exact output parity. The live Build witness kept the same admitted turn through render and reload. The host recorded no full-history or retry-context requests before durable completion. [Matched pairs and live receipt](../Reports/REPORT-send-to-saved-reply-observability.md#after-skipping-full-receipts-for-running-turns)

### App proof of captured dispatch bytes

In an earlier Build recap, five guarded controller SDK entries totaled **2.660 s** inside the foreground App scope. Its writer-selection settlement took **1.641 s**. Both use the captured prompt-reference proof. These totals include lock, commit and append work. They do not isolate the prompt read. [Production trace](../Reports/evidence/live-build-lightweight-delivery-6be1fc0be96.json)

| Step and owner | Decision and reason |
| --- | --- |
| Protected prompt-reference lookup by the App trace store | **Project only the matching references in SQL.** The caller consumes one typed reference and fails on a second match. Transferring and decoding complete traces also moved source passages and unrelated model observations. Scan the same Turn's attempts because a new attempt can depend on its original opening reference. Two distinct captures for the same provider attempt make the proof ambiguous. |
| Locked request-byte proof at pending work and SDK entry | **Retain.** Match UTF-8 size and digest plus the provider attempt, model, API mode and serializer to the recorded authorization. A changed SDK body or missing or conflicting capture must refuse before transport. Keep this lookup inside the caller's claim and authorization transaction. Do not reuse a projected reference across calls. |
| Capture used to prove selected evidence and the protected controller response | **Retain the separate projection for its consumer.** Writer selection verifies which acquired evidence was offered and the exact response supporting the settled selection. A single prompt reference cannot supply these observations. |

Verify one projection query, a valid reference retained across an attempt change, duplicate and malformed capture refusal, and exact prepared request parity through the writer-off stop. Compare projected payload size and local query time with the old read and preserve the latest signed-in trace.

#5774 shipped this projection. The fixed Build pair moved 120,874 → 5,209 result bytes with identical requests and writer packet. The small pair's verifier took 3.107 → 4.141 ms in total. The large synthetic trace verifier took 1.522 → 0.200 ms median. The live route still had 845 foreground App SELECT tags and 91 commit tags. [Paired and live measurements](../Reports/REPORT-send-to-saved-reply-observability.md#exact-captured-prompt-proof)

### Capture the prepared request and its authorization activity together

The shared native dispatch adapter records a required exact prompt reference and an informational authorization marker before controller or writer transport. The deployed Build trace recorded both appends for each of five captures, totaling ten schema checks and **1.325 s** across the five capture scopes. Each scope also covers prompt blob storage and claim-lock wait. [Production trace](../Reports/evidence/live-build-prompt-projection-46d98905b32.json)

| Step and owner | Decision and reason |
| --- | --- |
| Exact prompt evidence and App trace admission | **Retain.** A missing or wrong request capture must prevent dispatch. Match the captured bytes against the durable authorization under the current claim. The required prompt reference must survive when the trace has room for only one record. |
| Authorization activity from the same native dispatch | **Batch.** The activity shows which admitted request is waiting on transport. Derive it from the same provider attempt, provider and model and append it directly after the prompt reference in one trace transaction. It adds no dispatch authority. A known capacity refusal can preserve the standalone required prompt. Propagate stale claims and indeterminate commits. |

Verify ordered observations before transport, one append and schema check per usual pair, exact replay and changed-pair refusal, and the prompt-only capacity case. Keep the paired writer-ready packet and citation reopening exact. Callers with a separate activity publisher continue to record their own event.

#5780 shipped this batch. The matched writer-off Build pair removed five trace appends, five commits and 20 SELECT tags with all Jev requests and the writer packet exact. All 13 retained prompt captures across deployed Build, Plan and Play used one trace schema check. The live Build saved reply took 64.040 s versus 55.722 s in the earlier independent run. Capture elapsed was about 1.325 s in both. [Matched pairs and shipped evidence](../Reports/REPORT-send-to-saved-reply-observability.md#batched-prompt-reference-and-authorization-activity)

### Reuse the locked prefix for writer selection

In the deployed Build recap at `40a1ce26907`, App took **1,853.0 ms** to authorize the writer-selection request and **1,911.9 ms** to record its actual response. The operation counters included **167.2 and 255.5 ms** in prospective execution validation after a locked Turn decode in each operation. [Production trace](../Reports/evidence/live-build-opening-checkpoint-40a1ce26907.json)

| Step and owner | Decision and reason |
| --- | --- |
| App admission and exact selection proof | **Retain before and after transport.** The authorization binds the exact prepared request to all admitted evidence. The later receipt binds the actual response, terminal decision and evidence closure used by the writer. A changed claim, authority, evidence set or response invalidates the earlier proof. A saved-only turn with empty evidence records its deterministic closure without a provider vote. |
| Prospective execution validated before checkpoint append | **Reuse within the transaction.** For shared pending Build with its exact World access owner, the locked prefix has already passed the full codec and stays private to App. Strictly decode the new authorization or receipt and validate its relationship to the prefix. Open access callbacks can mutate the Turn and retain the full validation path. The historical receipt family retains its admission path. |

Compare the suffix against the full codec, preserve exact writer requests and citation reopening, and exercise a callback that changes the prefix after proof. The projection of selection trace data and construction of its evidence catalog remain separate measured candidates.

#5787 shipped this reuse. The matched source-required pair used two fewer full prospective codecs and SELECTs with an exact writer packet. The backend-equivalent live replay recorded 72.3 ms less prospective validation across the two scopes and took 35.365 s longer to verified writer-ready, with 25.384 s of that difference before selection authorization. [Matched and deployed evidence](../Reports/REPORT-send-to-saved-reply-observability.md#reuse-the-locked-writer-selection-prefix)

## Keep durable append work proportional to the new events

Every ordinary Build, Plan and Play retrieval route uses the same append owner.
Changing the surface, intent flow or read adapter must preserve the qualified
append path. A fallback for historical records or interrupted turns needs a
named trigger and a targeted test. A fresh ordinary turn must demonstrate that
it does not take that fallback.

Carry the validated live retrieval state through Jev decisions, source reads and writer preparation while the active owner can prove that state is current. Persist the events that establish recovery and the final result. At each handoff that reloads or materializes accumulated state, name the guarantee requiring it and measure the load, decode, validation, write and commit separately. The original Plan session reused admitted state and its durable checkpoints stored the suffix. Build later detached before writer preparation, reconstructed the frontier and transferred a median 1.53 MB outbound. The Plan checkpoint change was 109 ms slower at the paired median, so each surface needs ordinary-route latency and recovery evidence. [Original session and checkpoint qualification](../Reports/REPORT-retrieval-rebuilds.md#reconstruction) · [Build transfer and paired measurements](../Reports/REPORT-retrieval-rebuilds.md#measurements-and-evidence-inventory)

### Keep the admitted prefix in memory between steps

The shared execution owner carries one typed, validated prefix for the active attempt. Reuse that prefix when constructing the next Jev ballot, admitting the recorded result, or handing evidence to the writer. Serialize only the bytes required at provider, persistence and delivery boundaries. Stage each new suffix separately and advance the in-memory prefix only after App confirms the checkpoint commit. Discard a rolled-back suffix. Release the lock and connection before Jev or source I/O.

At the next admission, verify current access and claim expiry and prove the retained prefix still matches the exact committed execution checkpoint for the same World, conversation, turn and attempt. A changed checkpoint requires re-admission from durable state unless the lock proves only the fence advanced and the execution is identical. A lost claim or revoked access refuses the operation. Worker loss or uncertain commit recovers from the last durable checkpoint. Keep exact request and response binding, source grant before I/O, and a separate durable observation after I/O. Reconstruct for recovery and at boundaries that cannot prove equality.

After removing redundant work at the candidate boundary, carry state across **one measured handoff per PR**. Reuse the guarded Plan session and shared suffix writer where they establish the needed proof. Checkpoint writes limit what is persisted, and #5787 limits prospective validation inside two Build writer-selection transactions. The remaining question is where the active owner loses the admitted prefix between transactions. [Plan session precedent](https://github.com/Drakosfire/DungeonMindBuddy/pull/2304) · [Deployed writer-selection change](../Reports/REPORT-send-to-saved-reply-observability.md#reuse-the-locked-writer-selection-prefix) · [Priority and acceptance](../Roadmaps/ROADMAP-shared-retrieval.md#high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory)

### Use the shared checkpoint from ordinary Build's opening authorization

In the deployed Build recap turn, the first two controller outcome mutations rewrote the inline execution in **215.1 and 280.4 ms**. Later checkpoint outcome mutations each took **4.9–5.2 ms**. The later calls ran at different phases with different prefixes. Compare the same request, packet and source reads across the change before attributing elapsed savings. [Production trace](../Reports/evidence/live-shared-prompt-activity-75b9c5fae52.json)

| Step and owner | Decision and reason |
| --- | --- |
| Opening authorization and exact prompt capture | **Retain one atomic commit.** A crash before it must leave neither a grant nor a trace witness. A crash after it must leave both, bound to the same attempt. Start the shared suffix checkpoint in this transaction for the ordinary Build owner that keeps its locked Turn private. An older receipt or an open callback lacks that reuse proof and follows its existing admission path. |
| SDK entry and observed response | **Store the suffix.** The entry consumes the one-shot grant and the later outcome records whether the request returned or became uncertain. Recovery can distinguish them without rewriting the prior events. Keep separate commits around actual transport. Preserve exact prepared bytes, access, claim expiry and sequence checks. |
| Checkpoint read and terminal materialization | **Retain at the owning boundary.** The current admission still requires a reconstructed, validated prefix under its lock. Lease renewal advances the marker revision. The writer frontier, failure or reclaim settles the prefix before the marker is retired, so saved and recovered readers see the same events. An anchored turn may use this storage path with zero fresh source preparation. |

Verify ordinary source and anchored turns with fixed provider responses, exact request and writer packet parity and citation reopening. Test a failure between writing the authorization and saving its prompt, plus interruption after provider entry. Count inline versus suffix mutations, reads and total waits through writer-ready to detect a cost shifted into checkpoint checks or settlement.

On the matched local source-required replay, verified writer-ready was **1.860 / 0.843 s** with five identical Jev requests and an identical 6,746-byte writer packet. The anchored pair was **0.713 / 0.391 s** with one Jev request and zero source preparation in both arms. The source replay recorded **604 / 732 SELECT tags**, **56 / 70 mutation tags**, and **68 commits** per arm. The shared append adds marker and storage-image checks while reducing whole-execution writes. Earlier activation still reconstructs the prefix on later admissions. These local times compare one pair per path.

The deployed source-required Build turn recorded the two early outcome mutations at **12.4 ms combined**, versus **495.5 ms** in the earlier same-question trace. The signed-in anchored control saved with zero fresh preparation. [Production and matched comparisons](../Reports/REPORT-send-to-saved-reply-observability.md#start-the-shared-checkpoint-at-build-opening)

- **Delete redundant history work.** Reuse the validated prefix while its
  transaction or guarded session proves current storage equality. Decode and
  validate the new suffix strictly. Run checks that depend on history against
  that exact prefix. Remove full-turn copies, serialization, decoding,
  reconstruction and revalidation when the result is already owned and proven.
  Keep full reconstruction for initial admission where required, recovery,
  historical inspection, and final settlement when its exact proof requires it.
- **Remove redundant storage work inside each commit.** Inspect repeated
  checkpoint reads, row locks, database round trips, transfers of unchanged
  root, provenance and Rules payloads, and post-write readback. Reuse the
  checkpoint read under the correct lock when it proves the same state. Prefer
  an exact database-side post-write comparison and a compact acknowledgement
  over transferring the whole image to compare again. Preserve the byte-level
  proof, including SQL NULL versus JSON null, and keep any fallback needed
  when the compact proof cannot establish equality. Keep suffix-only ordinary
  writes and compact terminal transfer where already qualified.
- **Preserve recovery semantics.** The grant commits before source I/O and
  its observation commits separately. Keep every per-read checkpoint, event
  order, fresh access check, World/conversation/turn/attempt/revision fence,
  expiry check, atomic rollback, and recovery from the last committed
  observation. A shortcut must fail closed on changed storage, revoked access,
  a stale or expired claim, or an unresolved or partially acknowledged batch.
  Verify exact packet bytes and citation reopening after retry.

Treat the following as a regression when it reappears on an ordinary route
without a new correctness requirement: rewriting the entire execution to
append a suffix, reconstructing or decoding an already validated prefix,
re-reading a locked checkpoint without a new observation to establish,
or returning a full storage image when an exact compact acknowledgement
suffices. For each such step, delete it or name the invariant it uniquely
proves, the work it performs, and the narrower proof considered.

For any change to append ownership or routing, record the exact build and
ordinary Build, Plan and Play routes exercised. Use the existing harness and
matched retained inputs. Compare a fixed grant and observation batch against
short and long valid prefixes. Record commit and SQL statement counts,
full-turn load and codec counts, bytes transferred in each direction,
lock wait, validation, SQL write and acknowledgement, commit time and
dispatch-to-writer-ready. Identify overlapping spans and missing measurements.
Compare to the last qualified append implementation as well as the current
parent, so a regression already present on the parent cannot become the new
baseline. A focused failure blocks the affected boundary. Do not claim a cohort
speedup until ordinary writer-off evidence demonstrates it.

## Evidence that can falsify the design

| Decision under test | Owning benchmark and required observation |
| --- | --- |
| Choose an action before acquiring anything | [Right Action](../../evals/right-action-decision-benchmarks.md) separates utterance-only choice, context effects and anchored enforcement. Keep paired short continuations, supplied edits with contradictory optional votes, and an edit requiring an exact external lookup. These three protocols are registered and unrun at adoption. |
| Skip unnecessary reads without suppressing necessary ones | [Negative retrieval](../../evals/negative_retrieval/README.md) covers Shepherd, early-context reuse, partial answers and different-source controls. From Send count attempts, including speculative, failed and cancelled work, at every acquisition owner. An observed forbidden read fails. An incomplete journal leaves zero unproven. Report retained-context loading, target validation, and evaluator citation reopening separately. |
| Fulfill the action with exactly the requested effects | [LONG-CHAT-PAGE-1](../../evals/README.md#long-chat-page-creation) and [AW10](../../evals/plan-authoring-benchmark.md#aw10--maelthor-from-the-conversation) check draft, review, confirm, reload and retained citations. Long-chat probes currently cover part of acquisition. [Conversation to image](../../evals/README.md#conversation-to-image) distinguishes direction, generation and placement. Use the catalog's operator controls for receipt replay, stale targets, unavailable actions and absence of premature effects. |
| Preserve multi-hop speed and evidence | The [ordinary retrieval cohort](../../evals/README.md#ordinary-retrieval-benchmarks) measured **6.541 s median dispatch to writer-ready, 15/15 contexts, 72/72 evidence items**. Use it as the reference, with six seconds the optimization target. Keep the case requiring round two. Report median, slowest case, per-case timing, calls, package size and exact reopened support. The historical [combined opening ballot](../Plans/HANDOFF-RETRIEVAL-opening-batch.md) performed lexical discovery even on writing requests. Its timing qualifies the reference; its eager admission is retired by this design. |
| Detect host cost and user-visible regressions | Replay identical selected reads at short and long execution prefixes. Separate connection, lock wait, row transfer, validation, materialization, write/readback and commit using the [latency waterfall](../../evals/README.md#latency-waterfall). Report uncovered wall time and overlapping spans. Exercise the [Stafl trace](../Experiments/FIXTURE-Stafl-retrieval-continuation.md) and unseen contrasts with ordinary Jev and real source owners. Capture writer-ready and visible completion separately. |

## Delivery and deletion

Deliver serially. First qualify fenced batch acquisition on one existing committed owner with matched evidence, crash/retry, revoked access and short/long-prefix timings. Then adopt it on ordinary Build, Plan and Play with the no-retrieval exits above, removing each superseded producer as its callers move. Verify current, concurrent and rollback readers against retained records. Account for outstanding grants before disabling the last pending producer. Retain only compatibility justified by stored or in-flight state.

A routing or speed claim requires ordinary, unscripted evidence and the affected held-out contrasts. A controlled replay isolates costs. A signed-in smoke on the deployed candidate establishes what the user can do. For this migration, verify a no-retrieval action, a long-chat reviewed creation and an actual multi-hop request through the app. Preserve the one-clone evaluation protocol. Record measured regressions and missing owner observations against the existing benchmark. Any exception to the acquisition boundary requires a reviewed change to this decision with a counterexample and an acceptance case.
