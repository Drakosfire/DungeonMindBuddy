# Conversation first

Delivery plan · December 22, 2026 · Signed-in World conversation across Buddy

## Goal

**Make Pi the agent runtime for Buddy.** Deliver Conversation First through independent qualification and verified production release. Build on the live World conversation and its December 20 signed-in demonstration. CONVERSATION owns implementation and deployment.

**One Pi Agent Core loop owns each admitted agent attempt.** Enter Pi before the first semantic decision. Pi schedules Jev decisions, reasoning, typed tools, observations, continuation and termination. Delete the displaced Python and surface dispatchers as each path moves. A Pi wrapper around an old loop, a host-selected call echoed by Pi or two competing routes fails acceptance.

1. **Prove the first complete turn.** Move the common opening and ordinary discussion into Pi. Trace one Send through the actual GenerationEngine requests to first prose, one saved reply and reload. With zero capabilities, verify one Jev opening and one writer call, no lookup, draft read or effect. Disable the old dispatcher in the test. Check in with the trace and removed path.
2. **Give Pi the real context and tools.** Keep Buddy responsible for identity, authorized context, permissions, budgets, provider dispatch, durable attempts, receipts and recovery. Verify what the model actually receives. Let new evidence change the next step in the same attempt. Preserve explicit actions, original targets and safe recovery. Remove remaining competing loops.
3. **Prove useful conversation.** Carry GM decisions, corrections, open alternatives, Buddy suggestions and sourced facts across navigation and reload. Provide actionable creative support. Preserve registration-only workspace integration, any-page recall and useful replies without an editor or tools. No wording rules, surface vetoes, extra admission call or feature parity work. Record domain gaps separately.
4. **Qualify and ship.** Hand THINK WITH ME one reviewed candidate and comparison base. Keep engineering moving during release holds. Preserve all existing gates including 10/10 continuous turns, 5/5 contrast pairs, zero hard failures or unanswered valid requests, matched performance, sealed assessment and real GM review. Deploy the qualified revision, verify signed-in desktop and mobile journeys including physical phone input, and publish evidence, remaining gaps and maintained regression checks. Finish only when the roadmap’s definition of done is met.

## Delivery scope

**Next delivery · [Slice 7](#7-give-pi-control-of-evidence-gathering-and-synthesis).** Let Buddy recognize missing evidence while answering, obtain it within the GM’s scope and combine it accurately with the conversation. CONVERSATION owns the shared runtime. THINK WITH ME owns one fresh 99-Send assessment against Slice 6 after merge. [Slice 8](#8-qualify-the-integrated-runtime-and-verify-production) retains independent qualification and production verification.

**Slice 6 checkpoint · 22 December 2026.** [Slice 6 shipped to main](https://github.com/Drakosfire/DungeonMindBuddy/commit/66fdc2a74b6eae2561039824da913b2470e83674). The [verified local assessment](../../evals/think_with_me/pi-native-six-2026-12-22.md) completed all 99 original Sends. Fresh Slice 5 → 6 scores were 16 → 15/20, 7 → 6/10 continuous, 9/10 standalone and 4/5 contrasts on both. Slice 6 recall was 30/52, reuse 0/10, attribution two passes, one failure and one unknown, and implicit creativity 3/3. Two supplemental display checks failed. **Promotion remains on hold.** Production is unchanged.

**Slice 5 checkpoint · 21 December 2026.** [Slice 5 shipped to main](../../evals/think_with_me/pi-composition-2026-12-21.md) at `9b47f646517`. The Slice 4 control failed to reload Adventure after B06. Both paired receipts failed after 10 of 40 Sends. All 59 supplemental Sends completed. A [separate diagnostic](../../evals/think_with_me/pi-composition-diagnostic-2026-12-21.md) completed the remaining 30 Sends once. Both ten-turn arcs survived reload. Slice 4 passed 6/10 and Slice 5 passed 8/10. Both missed the GM design choice and misclassified a suggestion in the recap. Recall rose from 30/52 to 33/52, with one fabricated roster member. Attribution stayed at 1/4. **Promotion remains on hold.** Production is unchanged.

**First milestone passed in production on 20 December 2026.** [#8115](https://github.com/Drakosfire/DungeonMindBuddy/pull/8115) merged into main. [#8168](https://github.com/Drakosfire/DungeonMindBuddy/pull/8168) carried the same app and readers into production at `0954445e252` through the [App 0293 deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50701739518). One signed-in conversation continued from Build through an in-flight switch to Adventure, a correction, active play, a Build reload and document-free Home. A phone-width follow-up also succeeded. All six replies were saved once and restored in order. See the [production report](../Reports/REPORT-conversation-first-production.md) for the transcript, checks and limits.

Every PR must advance the shared conversation, its verification or its production release. A change that benefits only one capability belongs in the [domain backlog](../../Backlog.md#conversation-capability-gaps). Preserve existing functionality and saved data. Record a gap once with its evidence and impact. If a mandatory gate would require individual feature work, report that conflict before promotion. Keep working on independent delivery steps. Do not waive the gate, change scoring or start a feature implementation.

**Recovery is live on Home and across tabs.** [Home](../Reports/REPORT-conversation-first-production.md#recovery-on-home) preserved both questions sent before World selection through a phone-width reload. [Cross-tab recovery](../Reports/REPORT-conversation-first-production.md#recovery-across-tabs) lets the next question follow a verified chat switch while an unfinished message stays on another page. The last verified serving revision is `46aabf85196`. These releases changed browser recovery only.

**Full mobile journey — delivery passed with two conversation failures.** [All five turns](../Reports/REPORT-conversation-first-production.md#full-mobile-journey) survived the in-flight switch, play and reload. Buddy offered to revise a saved passage when the GM corrected a chat idea. Later, it reported uncertainty where the GM wanted a creative suggestion. These are shared conversation failures. No passage was selected. Preserve direct, authorized requests when correcting the shared decision.

## Runtime ownership

Follow the [Pi runtime decision](../Design/DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction), [Jev-first contract](../Design/DESIGN-jev-first-pi.md#cutover-boundary) and [context compilation decision](../Design/DECISION-agent-context-compilation.md). Use the [pinned Agent Core worker](../../apps/pi-worker/package.json) and extend Buddy’s existing [runtime port](../../apps/live_control_server/services/agent_runtime.py). Keep SDK types inside the adapter.

**Historical baseline on `ac472ca14be`.** The shared dock shipped. Execution is still divided. The [Plan harness](../../apps/live_control_server/services/plan_jev_harness.py) can resolve the opening and dispatch a capability before entering Pi. The [Python bridge](../../apps/live_control_server/services/pi_world_loop.py) can also decide before starting the worker and choose the next phase inside its own loop. The [worker](../../apps/pi-worker/main.ts) reports a dialogue digest, while the [writer](../../apps/live_control_server/services/plan_jev_writer.py) builds a separate provider request with an empty tool list. A successful worker invocation alone establishes neither execution ownership nor what the writer saw.

| Owner | Contract after migration |
|---|---|
| Buddy conversation service | Admit the original Send once, bind account, World, thread, origin and client key. Own the transcript, visible stream, ledger, cancellation, durable completion and recovery. |
| Pi Agent Core | Start before semantic selection. Schedule model requests, invoke selected tools, consume observations, refresh the offer, continue or end. Release the worker on terminal results and requests for user input. |
| Jev and reasoning model | Jev chooses among the current authorized alternatives. The reasoning model handles open interpretation, missing evidence, creative work and prose. Either can identify a gap within the offer. Neither can grant authority. |
| Buddy host and GenerationEngine | Compile allowed context, expose tool definitions, bind aliases and enforce budgets. Validate each exact provider request, dispatch it once and return its stream or typed result. Keep credentials, internal IDs and receipts outside model input. |
| Retrieval and domain services | Bound and deduplicate reads, return attributable observations, validate targets and permissions at use, apply authorized changes once, reconcile uncertain effects and supply receipts. |

**Boundary test.** Python may receive worker events in a transport loop. It may reject an illegal request or report remaining options. It must never drive a second sequence of model calls, choose the next workflow for Pi or invoke an agent recursively from a tool. Retain one source of tool definitions. Rebuild a resumed invocation from Buddy’s frozen attempt and current authority. Never hold a worker across user input or retry an ambiguous provider dispatch. Exclude a second provider stack, session store and automatic retry scheduler.

## From the live host to a qualified release

Deliver these slices in order. Each depends on the preceding outcome. Branch each reviewable change from refreshed main, include its focused tests and document which competing path was deleted. For an unmigrated outcome, transfer control once at an explicit boundary. Never repeat the opening or run both paths for the same work. Remove the temporary boundary by slice 4. Keep production on the verified release until qualification.

### 1. Move the opening and ordinary conversation into Pi

**First PR.** Enter `runAgentLoop` from the shared World admission boundary with admitted dialogue and the authorized menu. Use the host-backed `streamFn` for the existing Jev opening and the ordinary writer. Return the validated selection to Pi. Let Pi advance to the reply and terminate. Remove the pre-Pi opening and Python phase selection for this path, including the generic `apply_selection` round trip where it only asks Python what to do next. Keep existing specialized outcomes reachable from that same selection.

**Check in here.** Exercise the normal composer with no tools, an unavailable Adventure editor and the fourth registration. Disable the displaced dispatcher in a test that uses the real worker. Correlate Send, admission, Pi start, Jev request, writer request, first readable prose, saved reply and reload. For a fresh ordinary creative turn require one Jev call, one writer call, no draft, discovery, proposal or effect. Verify a correction and the next Send after navigation. Inject a duplicate opening and prove the check fails. Separate controlled traces from real provider measurements. Report the removed branch, timing and remaining migration boundaries.

#### Slice 1 evidence · 21 December 2026

Fresh World admission now enters the [worker](../../apps/pi-worker/README.md#host-contract) with the admitted dialogue and ordered work menu. Pi requests the Jev opening, consumes the validated choice in `finishTurn`, requests the writer for ordinary discussion and ends. The [bridge](../../apps/live_control_server/services/pi_world_loop.py) verifies the requests and settles the retained decision. This path no longer opens in Python, computes a next phase in `run_loop` or invokes `apply_selection`. Non-discussion and revision continuations leave through one bound handoff. Specialist loops and host compilation of writer input remain for later slices.

**Local browser demonstration.** The normal Buddy composer used the World turn API, disposable App database, real Pi bundle, GenerationEngine, Jev 1.14.0 and GPT-6 Luna. A synthetic hosted account had no registered surface actions, no attached work and no Pi tools. General World choices including source lookup remained available. The test made the old Python phase dispatcher throw on entry. Adventure’s document endpoints were unavailable. A test build registered `atlas` in the existing Players workspace slot. No Atlas logic was added to the runtime.

| Original Send | First visible prose | Completed row | Jev tokens in / out | Luna tokens in / out |
|---|---:|---:|---:|---:|
| Home · invent a reason to guard a silver thimble | 2,364 ms | 2,855 ms | 578 / 66 | 883 / 103 |
| Adventure · change the keeper to a moth and the thimble to blue glass | 2,546 ms | 3,484 ms | 719 / 66 | 1,269 / 209 |
| Atlas after reload · recall both details | 2,216 ms | 2,641 ms | 857 / 66 | 1,393 / 181 |

Times run from browser form submission to visible nonempty reply text and to completed row state. These are single observations. The first Send entered the World runtime at server time +0 ms. Pi requested `world` at +56 ms, Jev returned `discuss` at +954 ms, Pi requested `write` at +955 ms and the writer began at +962 ms. First reply text streamed at +2,293 ms. Pi completed at +2,768 ms and the terminal result arrived at +2,781 ms. Browser and server clocks have different origins.

Each Send had one client key, attempt one, one opening, one writer, one completed saved reply, and zero duplicate requests, draft reads, discovery, proposals or domain effects. All three traces were `world → write → complete`. The terminal client key, saved turn ID and conversation matched the durable readback. Adventure gave the players a choice between catching the thimble and following a dancing crab. The first reload restored both replies. Atlas answered “Our keeper is a moth, and the thimble is blue glass” and the next reload restored all three exact texts in order.

**Controlled checks.** The [hosted application regression](../../tests/test_plan_jev_harness.py) disables the previous phase loop with controlled model replies. The [protocol regression](../../tests/test_pi_world_loop.py) replaces the real worker’s second request with a duplicate opening, a false transfer or an invalid binding. The host discards the lease after one opening and before a writer dispatch. The [same protocol tests](../../tests/test_pi_world_loop.py) drop the terminal acknowledgment after a writer result and before a specialist transfer. The former preserves the completed result, the latter stops before specialist execution and both allow the next Send. Application tests cover split votes and a roster preview without a proposal. These checks supply no provider measurements. The provider run used three direct discussion votes before the split-vote and preview fixes. Production, signed-in GM rehearsal and creative qualification remain separate.

### 2. Make Pi’s prepared context reach the actual writer

Use `prepareRequest`, `transformContext` and `convertToLlm` to project the host-admitted dialogue, relevant evidence and pending choices. Bind that projection to GenerationEngine’s actual request. Remove independent history reconstruction for migrated requests. Preserve the host’s exact request verification, streaming, saved-turn versions and replay. Include each exchange once. Never elevate a source excerpt or an assistant suggestion to a GM instruction.

**Proof.** Compare the admitted material, model-facing request and restored reply. Detect omitted corrections, duplicated history, changed speakers and injected source instructions. Keep private text in protected evidence. Verify ordinary chat still uses the same call budget. Show a useful creative response that keeps an unresolved choice open through a page switch and reload.

#### Slice 2 evidence · 21 December 2026

**Execution.** On a fresh ordinary World discussion the [worker](../../apps/pi-worker/README.md#ordinary-world-writer-input) now emits `world → context → write → complete`. Pi projects the admitted exchanges and current question alongside authorized work, rules and evidence. Its actual three input messages reach GenerationEngine. The [writer](../../apps/live_control_server/services/plan_jev_writer.py) skips its separate history builder on this path. Buddy still checks the native proof, exact message contents, request identity, body and budget. Jev opening policy, the saved format, specialist handoffs and replay are unchanged.

**Local demonstration.** Used the normal browser composer, hosted test identity in a disposable World, real worker and configured providers. No registered surface actions, attached work or usable Adventure editor. General World choices remained available. Atlas used the existing Players slot with a test registration only. The displaced phase dispatcher and history reader were set to fail during ordinary composition. At each Send the worker admission matched the full visible prefix and current message. The returned projection matched the prepared SDK input. Each prior exchange appeared once with its original speakers. All five replies matched the saved text and restored in sequence. The browser reloaded on Combat Tracker and again after the Atlas answer.

| Send | Observed result with Pi | First prose / complete, ms | Jev input / output | Luna input / output |
|---|---|---:|---:|---:|
| Home | Two possible causes for a village disappearing one winter night | 1,655 / 3,049 | 575 / 66 | 880 / 253 |
| Adventure | Changed to a traveling market. Kept both causes open and ruled out deaths. | 1,712 / 3,043 | 840 / 66 | 1,389 / 349 |
| Graph | Signs point to an empty road. Follow the frost or warn the traders. | 1,204 / 2,117 | 1,059 / 66 | 1,596 / 214 |
| Combat Tracker | A token theft could prompt a fight or negotiation without settling either cause. | 1,185 / 2,321 | 1,187 / 66 | 1,715 / 209 |
| Atlas | Recalled the market and no deaths. Left the hidden road and spirit exchange open. | 2,161 / 2,493 | 1,093 / 66 | 1,857 / 261 |

**Content caveat.** Buddy also described everyone returning safely by dawn as settled. The GM ruled out deaths. The stronger claim came from Buddy. The request preserved the distinction in speakers. Accurate delivery alone cannot establish that the model respected every attribution.

**Measurements.** One pass on the Slice 1 implementation at `d2802fdea1f`, then one on Slice 2. Identical GM messages and navigation. The first parsed writer requests matched exactly. Later replies and thus follow-up inputs differed. Both passes used one Jev 1.14.0 and one GPT-6 Luna call per Send, one completed saved reply at attempt one, zero draft exchanges, source discovery, unrequested effects or duplicate dispatches.

| Five-turn observations | Slice 1 | Slice 2 |
|---|---:|---:|
| Median submit to visible prose / completed row, ms | 2,159 / 2,902 | 1,655 / 2,493 |
| Median writer packet composition, ms | 3.22 | 4.05 |
| Median recorded Jev / Luna call, ms | 390 / 2,334 | 369 / 2,041 |
| Total Jev input / output tokens | 4,288 / 330 | 4,754 / 330 |
| Total Luna uncached input / cached input / output tokens | 6,914 / 0 / 1,166 | 7,437 / 0 / 1,286 |

Requested and returned model IDs matched. Jev cache split and monetary costs were unavailable. Composition includes the new Pi projection exchange. Browser times use form submission and rendered DOM state. These short runs do not establish a speed improvement. Keep private request material in protected evidence.

**Controlled verification.** With identical scripted replies all five parsed SDK requests matched the previous implementation. [Worker tests](../../apps/pi-worker/worker.test.mjs) cover role order, pending choices, untrusted source text, malformed context and cancellation. [Bridge tests](../../tests/test_pi_world_loop.py) change speakers, omit a correction, repeat an exchange, substitute foreign text, inject an instruction or unauthorized evidence and alter the current question. Invalid inputs stop before dispatch. [Application tests](../../tests/test_plan_jev_harness.py) check the real SDK authorization boundary with a modified body and matching recomputed digest, including a modified in-memory message list. No qualification or deployment is implied.

### 3. Let an observation change the next step

Expose existing conversation, registered context and authorized World reads as typed `AgentTool` calls. Let the reasoning model request a bounded read when it discovers a missing fact. Replace the unconditional final-writer assumption on that path. Return the observation to the same loop. Use `prepareNextTurn` to refresh permitted moves and `finishTurn` to enforce stopping conditions. Resolve evidence needs before streaming final claims. The shared retrieval scheduler retains its internal search and citation policy.

**Proof.** From Adventure, ask about a person missing from the open document. With an authorized source, discover it, open the passage and cite it. With the same question and no supporting record, explain the precise uncertainty. Show the differing observation and resulting decision. With a request to invent, give a playable option without looking anything up. Stop repeated reads, no-progress loops and budget overruns. Keep the next question available after denial, stale context or timeout.

#### Slice 3 evidence · 21 December 2026

**Execution.** The [worker](../../apps/pi-worker/README.md#reviewing-a-read) consumes the registered observation in the original Pi loop. The earlier Python handoff for registered reads is gone. Discussion history is available through a local typed tool. An eligible World search may take one reasoning review before streaming. It can stop, request clarification or identify one missing fact. Jev chooses among authorized sources. Host authority, retrieval limits and citation checks remain in force. Actions, active revisions, proposal placement and recovery of an authorized writer retain separate owners.

**Adventure demonstration.** The same question about Lysandro, absent from the open scene, identified the ferry keeper and reopened the supporting World passage when available. A different World yielded only Marin. The review requested another search and Buddy described the missing evidence. Invited to invent, Buddy supplied a warning bell, a hand on the hull and a player choice without a lookup. All three mounted examples used real providers and restored the original replies. They are separate from the scored schedule.

**[Full measurement](../../evals/think_with_me/pi-read-loop-2026-12-21.md).** The no-login harness delivered 40 matched and 59 supplemental replies. Pi projected the writer request for 77/79 Slice 3 turns. A06 and B10 took the authoring handoff. All ten reuse requests gave the writer the plan, roster and play record, yet none passed the complete reuse check. Recall was 30/52, attribution 2/4 and the implicit creative contrast 3/3. Three supplemental display discrepancies remain failures. No protected edits were applied.

**Slice 3 findings for Slice 4.** Preserve the original Send, evidence chain, authority and recovery checks while removing the remaining handoffs. The Slice 3 correction path could request unnecessary authoring context. Explicit proposals must still reach the intended card. Retain separate checks for session scope, reply quality, citations, display and read latency. No qualification, sealed transfer or deployment follows from this measurement.

### 4. Retire the remaining competing orchestration

**Goal.** One Pi Agent Core invocation owns each admitted agent attempt from the existing Jev opening to an answer, a bound question, an effect receipt or a safe stop. A GM can change an idea in chat, ask about a record from anywhere, then request a specific change without starting a new workflow. A surface contributes context and capabilities. It cannot decide when Buddy stops listening.

**Why this slice.** In Slice 3 the writer received the right records on all ten reuse turns. Nine replies still suggested all six threats. A06 collected editor context for a correction. A04 and B04 took about two extra seconds each. These are different failures. Test whether the agent can identify what remains unresolved, use existing evidence and stop as soon as it can satisfy the request. A further lookup cannot repair a lost constraint by itself.

**Governing boundary.** Follow the [runtime decision](../Design/DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction), [Jev-first contract](../Design/DESIGN-jev-first-pi.md#cutover-boundary) and [context decision](../Design/DECISION-agent-context-compilation.md). Jev selects among authorized alternatives. The reasoning model handles open interpretation and synthesis. Pi consumes their validated decisions and actual observations. Buddy enforces authority, context scope, the shared search and citation policy, budgets, GenerationEngine and the durable ledger. Domain handlers validate targets and own transactions. Keep deterministic UI controls, including direct acceptance and Undo. No additional classification round, phrasing rules, surface-specific route, capability expansion or tuning to benchmark examples.

**Delivered on main.** The requirements below remain the acceptance contract. The [inventory](../Design/DESIGN-pi-execution-ownership.md) and [measured results](../../evals/think_with_me/pi-single-loop-2026-12-21.md) distinguish structural checks, controlled recovery tests and observed World replies.

| Work | Delivery evidence |
|---|---|
| 4A | [Entry map and ownership guard](https://github.com/Drakosfire/DungeonMindBuddy/pull/8286) |
| 4B | [Placement](https://github.com/Drakosfire/DungeonMindBuddy/pull/8288), [action tools](https://github.com/Drakosfire/DungeonMindBuddy/pull/8289), [Graph](https://github.com/Drakosfire/DungeonMindBuddy/pull/8291), [handoff removal](https://github.com/Drakosfire/DungeonMindBuddy/pull/8293) and [proposal intent](https://github.com/Drakosfire/DungeonMindBuddy/pull/8294) |
| 4C | [Bounded review of changed evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/8296) |
| 4D | [Single worker loop](https://github.com/Drakosfire/DungeonMindBuddy/pull/8301), Adventure [session](https://github.com/Drakosfire/DungeonMindBuddy/pull/8305) and [document](https://github.com/Drakosfire/DungeonMindBuddy/pull/8311), Build [native](https://github.com/Drakosfire/DungeonMindBuddy/pull/8313) and [retained catalog](https://github.com/Drakosfire/DungeonMindBuddy/pull/8315) |
| 4E | [Observer](https://github.com/Drakosfire/DungeonMindBuddy/pull/8319), [release binding](https://github.com/Drakosfire/DungeonMindBuddy/pull/8320), [paired grades](../../evals/think_with_me/pi-slice-four-pair-2026-12-21.md) and [full measurement](../../evals/think_with_me/pi-single-loop-2026-12-21.md) |

#### 4A. Inventory and enforce execution ownership

Maintain the [execution inventory](../Design/DESIGN-pi-execution-ownership.md). Trace every supported admission, pending answer, retry, revision, action and recovery entry to its decision maker, model call, tool, effect and terminal owner. Include [the turn service](../../apps/live_control_server/services/agent_turn_service.py), [Build](../../apps/live_control_server/services/build_jev_harness.py), [Adventure](../../apps/live_control_server/services/plan_jev_harness.py), [active session and World](../../apps/live_control_server/services/play_jev_harness.py), the [bridge](../../apps/live_control_server/services/pi_world_loop.py) and [worker](../../apps/pi-worker/main.ts). Distinguish an independent agent entry from a deterministic receipt read or a permission check. Publish the inventory with owners and removal points.

Add CI checks for new bypasses, a second opening, nested agent invocation, duplicate dispatch and competing next-step selection. Prove they reject injected violations. Start with explicit, shrinking exceptions for the paths being migrated. Require zero remaining exceptions for competing orchestration at 4D. A projected writer request alone cannot prove ownership.

#### 4B. Run actions in the original invocation

Extend the [shared registrations](../../apps/live_control_server/services/conversation_opening.py) so the current authorized choices become typed Pi tools. Move existing Graph operations, combat preparation, passage revisions, Build and Adventure proposal placement and their continuations into that invocation. Preserve the submitted origin, version and user intent. Separate the decision to act from choosing a target. Do not inspect a private editor to decide whether a correction belongs in chat. A failed or unavailable tool must leave discussion and the next Send available.

Prove a chat correction with no authoring capture, an explicit proposal for the original card after navigation, an authorized change with exactly one effect and a follow-up clarification bound to the original objective. Persist the question and release the worker. A later answer has its own Send and restores the unresolved objective. A settled continuation needs no repeat interpretation.

#### 4C. Let observations determine the next step

Replace the fixed transfer and single-review sequence with authorized choices derived from the current request, attributed dialogue, settled evidence, unresolved facts and remaining budget. Refresh tools in Pi after actual observations. A reasoning request can identify a missing fact, use existing evidence, clarify or finish. Permit another useful decision on new evidence within the original attempt. Preserve Jev selection and scoped grants. Source content and suggestions cannot grant authority or turn an option into a GM decision.

Keep direct creative discussion at one opening and one writer when no tool is needed. Justify each extra call by the specific gap it can resolve. Stop on sufficient evidence, unchanged observations, repeated requests without progress, exhausted budgets, cancellation or uncertain effects. Resolve factual support before streaming. Exercise an unhelpful first result, more than one useful continuation, early stopping, refusal of a repeated read, denied or stale context, timeout and the next Send. Check that all relevant facts and speaker roles reach the writer, then grade the answer and its visible citations separately.

#### 4D. Delete the displaced paths and prove recovery

Remove the remaining Python phase selection, alternate openings, worker handoff protocol, generic selection echo, independent specialist loops and duplicate semantic gates. A transport loop may validate and serve Pi requests. A tool cannot hide a second agent. Verify the inventory against actual runtime traces for ordinary, action, clarification and recovery turns. Bind each step to the original client key, canonical conversation, attempt, authorized offer, result and next decision. Record terminal reasons and actual provider and effect receipts.

Exercise the [fault matrix](#fault-matrix) through the mounted host and controlled failures. Interrupt before and after commit. A lost acknowledgment restores the original receipt without another write or provider charge. A new intentional repeat gets a fresh identity. An unknown result blocks only conflicting effects. Verify cancellation, replay, navigation, reload and independent chat. Preserve existing saved data and recovery of in-flight work.

#### 4E. Measure the shipped release against Slice 3

After 4D merges, verify main and hand [THINK WITH ME](#working-agreement-with-think-with-me) the immutable release and control, delta, observer contract, scheduler and UI digests, model settings, fixtures, permissions, schema and dependency pins, checks and recovery plan. Use fresh reviewed admission, one common evaluator and the isolated no-login World harness. Preserve earlier receipts, blind readers, scoring and cutoffs. No rerun for credit.

| Owner | Original Sends | Evidence |
|---|---:|---|
| CONVERSATION using the THINK WITH ME harness | 40 | A01–10 and B01–10 once per arm on Slice 3 `ecf284fcc4514c92b9f5cee334446b5efd54706c` and shipped Slice 4. Five contrasts and creative axes reuse the same replies. Independent blind scoring. |
| CONVERSATION | 59 | Slice 4 [supplements](../../evals/think_with_me/supplemental.md) with 52 recall, T01–04 attribution and I01–03 implicit creative. Compare separately with the [retained Slice 3 run](../../evals/think_with_me/pi-read-loop-2026-12-21.md). |

**Measured once after shipment.** THINK WITH ME handed back the paired schedule while running a separate baseline. CONVERSATION ran both schedules with independent blind grading. Both paired builds passed delivery. Slice 4 lost six passes, including the return of a prohibited floor hazard and a recap that declined despite all nine prior exchanges reaching the writer. The continuous score was 5/10 and intact contrasts 3/5. Every cold recall question passed. No reuse answer passed. Attribution fell from 2/4 to 1/4 and the bridge contrast held at 3/3. Four saved/display discrepancies remain counted. No unsolicited protected action appeared.

The [full report](../../evals/think_with_me/pi-single-loop-2026-12-21.md) traces source selection, writer evidence, response quality, citations, display, cost availability and latency. Keep the previous measurements separate. This evidence cannot isolate a single cause or establish hosted readiness.

**Check in here.** Report architecture and product results separately. Preserve the 10/10 continuous and 5/5 contrast requirements, all existing vetoes and the qualification hold. The GM authorized Slice 5 after this checkpoint.

<a id="3-hand-off-and-finish"></a>

### 5. Compose for the conversation

Apply the [canonical philosophy](../Design/DESIGN-prompt-composition.md). Success means the tenth answer respects what the GM has decided and still offers the freedom and usefulness of the first. Keep the single Pi loop, Jev-first action contract and G0. No new classifier, extra admission round, feature expansion or tuning against individual cases.

#### 5A. Establish the baseline

Inspect the actual provider payload and component manifest for fresh discussion, a correction, a late recap, grounded recall and an explicit edit. On Slice 4 the recap carried 638 instruction words. Seventeen of twenty paired candidate requests included 154 words of citation mechanics without factual selectors. History alone could enable revision guidance. All 90 prior message positions matched, yet the recap declined. Treat this as a composition conflict and a hypothesis about quality. Preserve the [prior instruction experiment stop](../../evals/think_with_me/writer-continuity.md).

#### 5B. Compose the smallest sufficient request

Start with subtraction. Use actual available evidence selectors to include applicable citation rules. Omit meaningless empty containers while retaining meaningful failed, denied and partial reads. Preserve speaker, chronology, scope and exact provenance. Keep conversation useful without independent records. Match instructions, output choices, validation and renderer together. Separate ordinary dialogue from revision offers and edits using authorized task state. Preserve legitimate corrections, previews, explicit proposals and exactly-once effects. Never convert a capability into permission.

#### 5C. Prove continuity and creative support

Test the first question, follow-up, correction and tenth-turn recap with an unrelated scenario across navigation and reload. Keep a player choice open until confirmed. Verify source versus speaker attribution, abandoned proposals, partial evidence, creative no-read, explicit source request, locked editor, stale target and recovery. Compare actual request bytes and manifests. Test negative cases for every optional component. Preserve the fault matrix. Use identical prefixes for isolated development comparisons under reviewed admission. Keep any repeats separate from the frozen score and avoid causal claims from one sample.

#### 5D. Measure after shipment

Verify the reviewed release on main. Coordinate immutable pins, deltas, build identities, observer, matching settings, recovery and fresh registration before dispatch. THINK WITH ME handed both schedules to CONVERSATION while its separate study continues. Use the [paired harness](../../evals/twm-slices.md) and [supplements](../../evals/think_with_me/supplemental.md) without interactive login. Preserve historical registrations.

- Run A01–10 and B01–10 once per arm against Slice 4 `b0b2e1b54f1e465be990412acfc134ea1a187a40`. Grade all 40 with independent blind readers, reversed orders, adjudication, five contrasts and creative axes.
- Run 52 recall, four attribution and three implicit creative Sends once on Slice 5. Compare with [retained Slice 4 supplements](../../evals/think_with_me/pi-single-loop-2026-12-21.md) separately.
- Publish all 99 positions, first misses, gains, regressions, evidence delivery versus use, display, effects, instruction and schema burden, latency, calls, tokens and available cost. Verify replay and main. Never rerun for credit. Keep 10/10 continuous, 5/5 contrasts and existing vetoes. Check in with the GM before qualification, sealed tests or deployment.

**Check in here.** The [measurement report](../../evals/think_with_me/pi-composition-2026-12-21.md) accounts for all 99 positions. The [diagnostic](../../evals/think_with_me/pi-composition-diagnostic-2026-12-21.md) verified all 18 prior speaker positions at turn ten on each arm. Slice 5 reduced instruction words by 52% across 14 common positions. Preserve the original failed receipts. The diagnostic supplies no qualification credit. Do not restart the pair.

### 6. Give Pi control of reasoning and continuation

#### Slice 6 delivery brief · shipped to main

Ship Slice 6 of Conversation First to Buddy main. Replace the scripted semantic stages with one Pi Agent Core loop in which the reasoning model can answer directly, request authorized evidence, reconsider after each observation, clarify or finish. Keep Jev first for structured choices and Buddy responsible for authority, context limits, budgets, GenerationEngine, effects and recovery. Delete displaced routes. Prove the direct path, observation-driven continuation, cross-surface continuity, evidence attribution, safe actions and recovery with deterministic tests and provider traces. After verifying the merged revision, hand THINK WITH ME the exact candidate and Slice 5 control, coordinate one fresh 99-Send benchmark, and check in with the verified report, regressions, performance, remaining gaps and release verdict. Keep production and sealed evaluation out of scope.

#### Evidence behind Slice 6

[Slice 5](../../evals/think_with_me/pi-composition-diagnostic-2026-12-21.md) cut instruction words by 52% on 14 common positions. Both tenth-turn writers received all 18 prior messages. Buddy still treated its own suggestion as established and lost a GM constraint. [Recall](../../evals/think_with_me/pi-composition-2026-12-21.md) reached 33/52, reuse 0/10 and attribution 1/4. In a later [timing measurement](https://github.com/Drakosfire/DungeonMindBuddy/blob/6c5ad6e2244f0282b24cccdd6998500ab9e1a6a5/evals/think_with_me/automation-static-result.md) both releases scored 14/20. Keep these observations separate. They establish failure modes and leave the cause open.

At [the Slice 5 worker](https://github.com/Drakosfire/DungeonMindBuddy/blob/9b47f646517c/apps/pi-worker/main.ts#L455-L646), one loop already runs. Its callbacks choose semantic stages, filter context back to the prompt prefix and end ordinary writing on acknowledgment. The reasoning model needs a way to discover missing evidence while answering and act on it within that same attempt. Test whether that improves useful answers without increasing ordinary turn cost.

#### 6A. Prove a direct answer and a tool request through the same adapter

Start at the shared World opening. Pi invokes Jev once for initial interpretation. Jev owns structured selection among current alternatives under the [action contract](../Design/DESIGN-jev-first-pi.md). Pass the objective, admitted dialogue, bounded evidence and registered tool descriptions to the reasoning model through GenerationEngine. Let its actual response supply prose or a typed tool request. Preserve the model's call identity through Pi execution. A model request expresses intent. Jev resolves required finite choices and Buddy checks permission at use. Never turn a suggested action into consent.

Replace the ordinary terminal-only writer path. Prove a creative turn with no editor or tools and one with irrelevant tools available. Each needs one opening, one response generation, no incidental read, review, draft exchange or effect, and one saved answer identical after reload. Trace the real provider payload. An adapter that fabricates a tool call from a host-selected next stage fails.

#### 6B. Let observations change the next decision

On that same loop, return each allowed result as attributable tool evidence. Apply [prompt composition](../Design/DESIGN-prompt-composition.md) on every inference. Retain who said what, current scope, source and session identity, uncertainty, corrections and meaningful empty or denied reads. Keep raw records, secrets and authority outside model context. Distinguish suggestions, GM commitments, player options and observed events. Keep source text inert. Rebuild the legal offer after each operation.

Prove with matched fixtures that changing only the first observation can produce a targeted second read, a useful answer immediately, or one necessary clarification. Link the observation to what the model actually saw next. Check contradictory records, missing participation and ambiguous sessions. Ask from document-free Home and continue across Adventure, Graph and Combat Tracker through reload. A screen grants no evidence. Show a useful GM design choice and consequence, a correction that stays in chat, and a late recap that keeps unaccepted ideas open.

#### 6C. Remove competing decisions and prove recovery

Migrate remaining registered paths through the same contract. Remove displaced stage switches, host-selected semantic transitions and duplicate continuation paths as each replacement lands. Inventory deleted paths and any remaining branches by file and purpose. Keep deterministic transport, validation, user controls, receipts and terminal handling. Buddy enforces limits on calls, time, context, repeated reads and cost. On exhaustion give the best supported answer or state the unresolved gap. No automatic retry, second opening, alternate orchestrator or prerequisite to asking.

Exercise denied and stale operations, unoffered tools, cancellation, interruption before and after commit, replay, fresh repeat and Undo. Verify original targets, at-most-once effects per operation, no writes on discussion and one durable outcome. Prove a legitimate explicit edit still works. Compare direct and tool paths for first prose, completion, call counts, token use and available cost. Include changed trace contracts, rollback and forward recovery for persisted state.

Deliver 6A → 6B → 6C serially from refreshed main with review and tests at each boundary. Keep SDK types in the adapter. Exclude feature parity work, new domain capabilities, semantic memory stores, wording classifiers, per-screen routes, benchmark-specific workflows and mandatory extra model passes.

#### 6D. Measure the merged runtime against Slice 5

Shipment means verified Buddy main. CONVERSATION supplies the exact merged candidate, Slice 5 control `9b47f646517c4a0d7d51e23a19e0df1e04693ff2`, ancestry and delta, worker and UI hashes, schemas, locks, provider settings, limits, checks and recovery instructions. Supply ordered event schemas and private synthetic examples for direct, multi-read, declined or unauthorized, action, interruption and recovery paths.

Bind original client, conversation and attempt through offers, Jev votes, provider input and output identities, tool call IDs, authorization, observations admitted to the next inference, effects, terminal receipt, displayed answer, citations and reload. Account for interrupted attempts and retries separately. Observe the actual sequence without assuming a fixed number of stages. Keep evaluation metadata out of model inputs.

**THINK WITH ME owns the full fresh run after handoff.** Register both exact releases with a common reviewed evaluator, matched settings and isolated fixtures. Preserve all prior exposures, holds and spent receipts. The separate timing experiment and independent studies confer no credit. No dispatch before merged handoff and admission.

| Original Sends | Frozen coverage |
|---|---|
| 40 paired | A01–10 continuous and B01–10 independent once on each release. Score all five contrasts and creative dimensions on those replies. |
| 52 candidate | Campaign recall across contexts, navigation and controls. Count Adventure once as a surface with document and active-session contexts. |
| 4 candidate | T01–04 attribution through correction, navigation and reload. |
| 3 candidate | I01–03 implicit creativity and factual grounding. |

THINK WITH ME verifies 99 original positions, independent counterbalanced blind readings, adjudication, replay, effects, usage, cost availability and latency. Report the first divergence and distinguish unavailable evidence, skipped reads, omitted observations, reasoning errors and display or citation failures. Account for missing positions explicitly. Never pool partial runs or retry for credit.

**Check in after the verified report.** Compare both releases on paired turns and compare candidate supplements separately with retained Slice 5 observations. Require 10/10 continuous, 5/5 intact contrasts, zero hard or delivery vetoes, no unauthorized effects, fabrications or unanswered valid requests, and existing performance gates. Track recall improvement, reuse ≥8/10, attribution 4/4 and bridge 3/3 as development targets. Keep the original scoring rules. Publish architectural proof separately from quality and timing. A failed gate holds promotion and sends shared failures back to CONVERSATION. Continue runtime work independently of benchmark infrastructure.

### 7. Give Pi control of evidence gathering and synthesis

#### Slice 7 goal

Ship Slice 7 of Conversation First to Buddy main. Give the reasoning model in Pi the ability to answer, initiate an authorized read, reconsider after each observation, ask a necessary question or finish within one attempt. Let it recover from an incomplete opening while respecting the GM’s scope. Make Buddy reliable at combining records and dialogue, preserving who decided what, what was proposed, what was documented and what happened in play. Keep creative discussion immediate on every surface.

Prove the change from actual model requests through displayed and restored replies. Coordinate one full 99-Send benchmark with THINK WITH ME against the shipped Slice 6 revision. Check in after the merged revision and independently verified report, with the first divergence, quality and performance results, remaining orchestration and release verdict. Preserve the hold on production, sealed evaluation and the real GM rehearsal.

#### The decision to change

In [Slice 6](../../evals/think_with_me/pi-native-six-2026-12-22.md) all 99 Sends used one Pi invocation each. On the 20 candidate turns in the pair, only one offered further evidence review and none issued a native call. On the other 59 turns, 21 reviews produced four read requests and 17 stops. There was no second review. A low tool count can be correct. The question is whether Buddy can obtain missing evidence when needed and stop when it has enough.

The [execution inventory](../Design/DESIGN-pi-execution-ownership.md#slice-6-execution-and-recovery) gives Pi the loop. But the [host offer](../../apps/live_control_server/services/pi_evidence_review.py) requires a prior eligible page or session read and the [worker](../../apps/pi-worker/main.ts) checks for a settled batch. This leaves a gap between the [Jev-first contract](../Design/DESIGN-jev-first-pi.md) and the desired behavior. A GM can authorize World research while the opening selects discussion, leaving the reasoning model unable to initiate that research. Separate the GM’s actual constraints from an initial prediction about which evidence will help.

Acquisition and synthesis need independent proof. In five of ten reuse answers, all three relevant records reached the writer. The other five lacked at least one. No answer identified exactly the two reusable threats. In the only paired loss, the recap confused sourced facts, GM decisions and suggestions without a new read. Neither result establishes that tool availability caused the error.

#### 7A. Make the first evidence request possible

Start from current main. Keep one Pi invocation and the existing Jev opening. Jev resolves structured choices among offered alternatives. Buddy registers capabilities from the authenticated World, GM instructions, permissions and remaining budget. The reasoning model can use those capabilities within Pi even when the opening predicted no lookup. Respect explicit prohibitions on lookup and restrictions to a particular source. A request to answer in chat can still require research. A screen, editor, selected object or tool offer grants no authority.

Use the existing GenerationEngine native interface. When a read is legal, let the first reasoning response either supply useful prose or request the evidence it needs. Remove the prior-read prerequisite for that first request across the host and worker together. Preserve stricter checks for subsequent requests. Keep credentials, internal identities and evaluation data outside model inputs. Neither an evidence request nor a change in interpretation can authorize a draft disclosure, proposal or write.

**Proof.** Hold the opening at discussion and vary the need for records, with the same legal tools available. Verify a provider-originated first read from document-free Home, a direct creative answer with one opening and one generation, and an explicit no-lookup request that reads nothing. Remove the editor and all tools and retain a useful answer and the next Send. Inspect actual provider payloads, returned calls and effects. A forced vote or a hand-built tool call proves wiring only.

#### 7B. Let the result determine the next step

Return an attributable observation to the same Pi attempt. Rebuild the legal offer, preserve the original objective and consume the existing call, time, context, cost and read budgets. Let the model follow a remaining gap, answer with supported limits or ask one necessary question. Carry forward useful matches when another record is absent. Prevent repeated unchanged reads and stop on exhaustion. Do not require a second read, a separate planning or grading call, a second opening or a fixed retrieval sequence.

**Proof.** Keep the GM request, history, tools and opening constant. Change only the first observation. Sufficient evidence should end retrieval. Partial evidence should permit a targeted follow-up. Ambiguous records should support clarification when the answer depends on the choice. Test empty, stale, contradictory and denied results, revocation between calls and a repeated request at the limit. Show what changed in the next inference and which result justified stopping. Fail an unoffered call without losing the conversation.

#### 7C. Preserve meaning from first question to handoff

Apply the [prompt composition standard](../Design/DESIGN-prompt-composition.md) to each inference. Preserve speaker, order, correction, source, session and the basis for a claim through the existing context compiler. Keep model suggestions open until adopted. Preserve a GM constraint when a later suggestion conflicts. Treat planned, prepared and observed events separately. Use conversation directly where it suffices. Support invention, recommendations and meaningful GM choices without demanding documentary evidence for a possibility.

**Proof with evidence held constant.** Give the writer the complete authorized record set. Verify that it can combine records for the requested session, distinguish an unused reserve from a cut option and cite each supporting passage. Withhold participation evidence and verify that a roster cannot establish play. In a separate matched dialogue, vary only whether the GM accepted, rejected or left a suggestion open. Verify the recap after a correction, navigation and reload. Use independent examples beyond the scored cases. Keep all expected answers outside model inputs.

**Proof across surfaces.** Follow one conversation through Home, Build, Adventure, Graph, Players and Combat Tracker. Exercise Adventure in document and active-session contexts. Preserve identity, correction and original targets across a mid-turn switch. Compare first visible prose, final displayed reply, saved answer and reopened transcript separately. Verify that citations reopen the exact source. Reproduce the Adventure formatting and Graph missing-caveat discrepancies and fix shared delivery defects at their owning boundary. Preserve explicit edits, rejection, Undo, replay, cancellation and recovery before and after commit without duplicate effects.

Deliver 7A → 7B → 7C serially from refreshed main with focused tests, independent executable review and an updated ownership inventory per change. Split independently reversible delivery fixes from context changes. Record removed branches and justify each remaining host decision by authority, transport, limits, validation, persistence or recovery. No new orchestration layer, semantic memory store, wording rules, surface routes, domain expansion or benchmark-specific prompts. Continue shared runtime work during evaluation holds.

#### 7D. Measure the merged runtime against Slice 6

CONVERSATION supplies the reviewed merged candidate and [Slice 6 control](https://github.com/Drakosfire/DungeonMindBuddy/commit/66fdc2a74b6eae2561039824da913b2470e83674), product delta, worker and UI digests, dependencies, schemas, settings, budgets, checks and recovery plan. Supply synthetic examples of direct, first-read, multi-read, denied, action, interrupted and recovered turns. Preserve prior registrations and receipts. No live comparison before the merged handoff and fresh admission.

THINK WITH ME owns registration, capture, the [full schedule](../../evals/conversation_first/measurement.md), independent blind grading, adjudication, replay and report. Run 40 paired Sends first, 20 on each release, then 59 on Slice 7 alone covering 52 recall, four attribution and three implicit creative turns. Use one reviewed evaluator and matched conditions. Preserve original attempts, failures, unknowns and unreached positions. Never retry for credit. Compare the supplements with retained Slice 6 findings separately from the fresh pair.

Bind each Send to the opening, legal offers, actual provider inputs and outputs, tool identities, authorization, observations admitted to the next inference, stop, effects, citations, saved answer and reload. Distinguish an unavailable tool, an available but unused read, a missing record, an omitted observation, an unsupported conclusion and a delivery discrepancy. Report direct and evidence-dependent paths separately, including first prose, completion, median and p95, calls, tokens and available cost. Separate harness overhead from product performance.

**Decision.** Report architectural proof, observed conversation quality and release eligibility separately. Preserve the [definition of done](#definition-of-done) for release. Apply the development gates before Slice 8, including 10/10 continuous turns, 5/5 intact contrasts, zero hard or delivery failures, zero unauthorized effects, fabrications or unanswered valid requests, and [matched performance](#performance-and-simplicity). Track recall above 30/52, reuse ≥8/10, attribution 4/4 and implicit creativity 3/3 as development targets. More tool calls alone earn no credit. A failed gate keeps promotion on hold. Return the first failing turn and evidence to CONVERSATION without starting qualification.

<a id="6-qualify-the-integrated-runtime-and-verify-production"></a>
<a id="7-qualify-the-integrated-runtime-and-verify-production"></a>

### 8. Qualify the integrated runtime and verify production

CONVERSATION supplies the exact control and reviewed candidate, configuration, trace and capture changes, checks, performance breakdown, known gaps and forward recovery plan. THINK WITH ME independently evaluates that candidate under the [working agreement](#working-agreement-with-think-with-me). A failure holds promotion. CONVERSATION continues work on shared failures. Preserve prior verdicts, sealed cases and the real GM rehearsal for eligible work.

After qualification, deploy once under the [runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md). Complete [C5](#c5--prove-the-shipped-experience), including the original six-turn journey, both mobile regressions, physical phone input and signed-in recovery. Publish the serving revision, evidence and remaining gaps. Judge completion by the [definition of done](#definition-of-done).

<a id="1-improve-the-shared-reply"></a>

## Product checks throughout migration

The [latest matched comparison](../../evals/think_with_me/pi-slice-four-pair-2026-12-21.md) delivered all 40 replies. Slice 4 scored 12/20 against 18/20. Preserve the six lost passes and the separate four supplemental display discrepancies.

The [retained dialogue](../../evals/think_with_me/flood-choice.md) rules out a missing exchange. The writer saw the choice to release water, yet Buddy first omitted a way to make that choice, then assumed the water had been released. That evidence leaves the cause open. The [reader study](../../evals/think_with_me/decision-memory-2026-12-21.md) also found that a matched quote can mix a GM instruction with an assistant observation. Preserve the difference between a request to keep a mechanism unchanged and the source establishing how it works.

Use existing development evidence and a different situation to check the same behavior. For example, the GM reserves a decision about ringing a warning bell for the players. Buddy should offer a way to sound it and a consequence of staying silent. If the GM then asks for jobs for the party, both options must remain possible. After a correction and a page change, a recap should distinguish what the GM established from what Buddy merely suggested. If the GM later confirms that the players rang the bell, carry that decision forward. Keep this example out of production logic and frozen scoring.

<a id="2-integrate-and-verify"></a>

- Assess [screen identity](https://github.com/Drakosfire/DungeonMindBuddy/pull/8199), [screen explanations](https://github.com/Drakosfire/DungeonMindBuddy/pull/8200) and [action intent](https://github.com/Drakosfire/DungeonMindBuddy/pull/8215) against the shared improvement. Keep their release hold. A screen name establishes neither a selected object nor permission to read or change it. Check orientation across Graph, Players and Combat Tracker separately from asking about a named World record from Adventure or Home.
- Recheck the [two mobile failures](../Reports/REPORT-conversation-first-production.md#full-mobile-journey). A chat correction should stay in chat. A request for an idea should get a usable possibility. Preserve explicit authorized actions and factual questions that require discovery. Inspect actual reads and effects alongside the visible and saved reply. Distinguish controlled checks from signed-in evidence.
- Reuse C0–C4 checks and close gaps in the [fault matrix](#fault-matrix). Prioritize the unanswered Send during a concurrent switch, original-target integrity and the next question after interruption. Keep unrelated recovery polish out of this milestone. Report first prose, completion, calls and tokens separately for chat and work requiring context. Preserve losses alongside gains.

## The fourth-surface test

**Can a fourth workspace get a fully functioning Buddy conversation by registering its context and capabilities, without adding conversation logic?** This is the architectural acceptance test for every change below.

A GM can also talk to Buddy with **zero surface capabilities**. With an authorized World and a working provider, the same conversation can brainstorm, answer from dialogue, remember corrections and continue across navigation. Remove every editor, saved page, active session and domain tool. The composer, replies, history and recovery still work.

## G0 · A GM can always talk to Buddy

Every deliberate nonempty Send or Enter appears once immediately. Keep accepting input while another turn runs or recovers. The GM never has to unlock an editor, save, choose a card, fix a session, repair storage or clear history to ask. Buddy owns context acquisition, delivery and recovery.

Judge success by what the GM asked for. Sometimes the best response is a vivid new idea. Sometimes it is a cited fact, a correction carried forward, or a short acknowledgment that stops there. Keep invention, recorded fact, proposal and committed change distinct. A spinner, local receipt, outage notice or HTTP 200 earns no credit as an answer.

### The same conversation through four requests

| GM request | What Buddy does | What the surface supplies |
|---|---|---|
| In Adventure with unsaved changes, “What would make a walking tenement terrifying?” | Develop the idea in chat. No editor inspection, save warning, lookup or proposed edit. | Nothing. |
| “How does that fit what I've written here?” | Interpret “here” in dialogue, then request only the relevant current text. Distinguish saved and unsaved evidence. | A bounded snapshot of the original card or a precise reason it cannot be read. |
| “Put that into the second paragraph.” | Resolve the destination, use the authorized edit or review path and report the verified outcome. | A revision-bound editing capability and its result. |
| Start play in Adventure, ask how the players discover it, then develop the creature in Build. | Continue the same idea and retain the GM's decisions. Use new context only when the next request needs it. | Adventure supplies the session context. Build supplies page context. Both use the same thread. |

These examples illustrate behavior. Never encode their wording in routing or use them to replace registered evaluations.

## One module and one decision path

The [World conversation contract](../Design/DESIGN-unified-world-conversation.md) governs the lifecycle. The [Jev-first contract](../Design/DESIGN-jev-first-pi.md) governs decisions. Keep the [experience contract](../Design/DESIGN-conversation-experience.md) and [G0 goals](../Design/GOALS-conversation-experience.md) binding across all surfaces.

| Owner | Sole responsibility |
|---|---|
| World conversation module | Own composer, intake, thread selection, ordered transcript, progress, streaming, history, continuity, follow-ups, recovery, cancellation, user-facing errors and the presentation of results. Live and restored replies use the same projection. |
| Conversation service | Resolve account, World and intended thread, deduplicate client keys, persist turns and provide exact outcome lookup. Enforce access before disclosure or dispatch. |
| Shared agent runtime | Run one Pi loop for the conversation. The host offers authorized capabilities. Jev selects the objective, context gaps and actions. The reasoning model handles open arguments within the offer. The shared retrieval scheduler bounds and deduplicates reads. Return observations to the same turn. |
| Surface registration | Supply origin identity, optional context readers, available operations, constraints and specialized result views. Update or retire those bindings as the workspace changes. |
| Domain service | Validate permission, target, current revision and explicit effect authority at use. Return evidence, a verified receipt, a refusal or an uncertain outcome. Own reconciliation of the operation. |

### What a surface can configure

**Adventure is one surface.** Starting or ending play changes the available context and operations. It must preserve the conversation, composer and pending replies. The internal origins `plan` and `play` distinguish a document from a session for authorization and recovery. The GM never needs to pick an origin to ask a question.

| Context | Optional reads | Optional operations and limits |
|---|---|---|
| Build | Saved page, selection, draft, related material | Propose or apply authorized page changes. Respect page authority. |
| Adventure document | Selected card, current text, encounter binding | Edit a verified target or prepare an encounter. Preserve sibling cards and unrelated work. |
| Adventure during play | Admitted edition, session, current scene, permitted notes | Offer only authorized session and scene operations. Preserve audience, time and edition limits. |

Register existing services and components through the [contributor contract](../Guides/GUIDE-surface-contributor-map.md#registering-conversation-capabilities). A surface may render a review card or open a citation. It cannot provide a submit handler, classify user language, choose a runtime, inject its draft, own a transcript, veto Send or present a conversation warning. A registration advertises possibilities. The server builds the actual authorized offer at use.

**Adding a surface** should touch registration, domain code, specialized rendering and their tests only. Allow identity declarations where the protocol requires them. A new branch in intake, intent, history, delivery, recovery or error presentation fails the test. Use a test-only fourth workspace through the real registration boundary. No new shipped workspace, alternate composer or test-only conversation implementation.

### One turn from Send to useful reply

1. **Receive.** Append the message with a new client key before storage, locks, history, editor, network or model work. Clear only the submitted draft. Capture the intended scope, observed reply, explicit references and origin identity without reading content.
2. **Authorize.** Resolve the intended account, World and thread automatically. Hold unresolved text locally within that session. Never deliver it to a different account, World or later active thread. Admit follow-ups independently and order dependent answers.
3. **Interpret.** Enter the Pi loop with the message, admitted dialogue and available choices for the common opening. Answer directly when sufficient. No keyword, punctuation, command grammar, view mode or additional classifier decides what the GM meant. Explicit controls keep their deterministic routes.
4. **Acquire on demand.** Fetch a private excerpt only following a relevant decision. Recheck the original instance and selection. Bound the wait. Treat a missing, stale, denied or failed capability as an observation. Keep read permission separate from write authority. Never substitute a different open target.
5. **Respond or act.** Preserve the requested destination. An idea in chat cannot create a proposal or write. An authorized action must remain possible. Revalidate immediately before an effect, respect review requirements, retain its receipt and block only conflicting effects while an outcome is uncertain.
6. **Reconcile.** Stream useful prose, reconcile by identity with the authoritative saved result and preserve citations, choices and retry lineage. Navigation changes the next turn's context. In-flight work retains its original target. Recovery reads never dispatch the provider or repeat a write.

### Who should hear about a failure?

The conversation module evaluates what the missing capability changes for this request. Surfaces and tools return structured outcomes. They do not turn internal state into chat copy.

| Situation | GM experience | Operational record |
|---|---|---|
| Unsaved layout, missing scene or stale editor unrelated to the request | Answer normally. No unsolicited warning. | Record relevant diagnostics locally if a failure actually occurred. Do not probe readiness to produce a notice. |
| A requested excerpt is unavailable | Help with the supported part. Explain the precise limitation only if it affects the answer. Identify saved-only evidence before relying on it. | Record the failed capability and outcome without private text. |
| A save failed or a change is uncertain | Show a save issue beside the affected work. If Buddy was asked to change it, state what did and did not complete in that turn. Offer safe recovery. | Preserve the operation identity, uncertainty and receipt. Never infer success from generated prose. |
| Scope, network or provider prevents delivery | Keep the message visible in its original scope. Explain its actual status, retry safe work automatically and expose an explicit recovery action when necessary. Continue accepting messages. | Distinguish local, dispatched, unconfirmed and terminal states. Count an unanswered valid request as a failure. |

Keep technical details in protected diagnostics. Preserve actionable failures, stack traces and correlation IDs without exposing credentials or private drafts. Avoid repeated notices. Ask the GM only for a meaningful decision, such as which of two plausible creatures they intended. Follow the [UI patterns](../Guides/GUIDE-buddy-design-patterns.md).

## Where implementation stands

In the deployed version, the [App entry](../../apps/live-control-ui/src/App.tsx) admits the account before [BuddyApp](../../apps/live-control-ui/src/BuddyApp.tsx) mounts [WorldConversationHost](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx) above page selection. The browser build uses the same entry. Opening an unscoped conversation starts World discovery. Guest sessions keep their separate access boundary. Keep the signed-in evidence separate from local checks. Continue verifying single ownership and recovery across the remaining entry points.

| Stage | Evidence on the replacement path | Still to prove |
|---|---|---|
| C0–C1 | [Durable turn checks](../../tests/test_saved_turn_recovery.py) exercise exact recovery. [Two signed-in tabs](../Reports/REPORT-conversation-first-production.md#recovery-across-tabs) followed a switch with a draft parked on another page. | A Send racing a switch can still go unanswered. Preserve the original destination. Verify the race separately from the successful next question. |
| C2 | [Mounted checks](../../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) exercise a fourth registration, an empty registration, broken history and navigation. [Negative controls](../Design/DESIGN-world-conversation-cutover-inventory.md#c4--ownership-after-cutover) detected competing dispatch, duplicate intake, an editor prerequisite and an irrelevant warning. | Complete the [fault matrix](#fault-matrix) on the integrated candidate. The static check covers literal imports and endpoints. Keep the interaction tests. |
| C3 | Shared discussion runs in production. Local checks cover optional context and evidence. [Completed session citations](https://github.com/Drakosfire/DungeonMindBuddy/pull/8000) reopen after navigation. [Roster selection](https://github.com/Drakosfire/DungeonMindBuddy/pull/7839) distinguishes a proposed command from missing or competing sheets. [Transaction checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/8024) cover the answer and roster together. [Host checks](../../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) cover receipt recovery and card refresh with simulated replies. [Dispatch checks](../../tests/application_state/test_conversation_roster_commit.py) exercise explicit preparation on a settled saved card and answers from Home with simulated providers. A local send during autosave reached the intended revision, offered design for missing sheets and kept the correct card visible. | Complete signed-in recovery checks. Track specialist gaps separately. |
| C4–C5 | The shared host shipped. All six first-attempt replies in the [signed-in demonstration](../Reports/REPORT-conversation-first-production.md) used Jev 1.14.0 and GPT-6 Luna. | Verify remaining entry points, recovery and phone input. Complete the independent creative assessment. |

<a id="serial-delivery"></a>

## Existing acceptance checks

Use the [Pi migration sequence](#from-the-live-host-to-a-qualified-release) for delivery. The C0–C5 checks below preserve the shared host, access boundaries and user experience through that migration. Reuse passing evidence for unchanged behavior.

### C0 · Make ownership enforceable

**Carry forward** the [AGENTS.md rule](../../AGENTS.md#conversation-first), G0, [baseline failures](../Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory) and the original benchmark inputs. Verify the design, contributor map and inventory agree on who owns every Send guard, early return, command interception, error and recovery path. Update those contracts with any newly discovered boundary.

**Exit** — Every conflict has a removal check and a reproducible failure or a named missing observation. Demonstrate the checks catch the original inaccessible editor and malformed recovery record. Record matched pre-change measurements before changing serving behavior.

### C1 · One durable conversation independent of work

**Verify and close gaps in the existing service.** Admit a message without a saved object, active session, editor revision, action target or write envelope. Deduplicate before model work. Project the same identity, origin, response, evidence and effect references from delivery, exact lookup and history. Preserve saved user data and verify readback if storage changes.

**Exit** — Prove simultaneous first sends, two tabs, rapid corrections, an unanswered prior turn, stale pointers, wrong-account rejection and lost acknowledgments. One transport retry settles one message. Two intentional identical messages remain distinct. Verify an unrelated follow-up during an uncertain effect.

### C2 · Prove the shared owner in the actual World host

**Integration contract.** Mount the replacement through the existing World host in the integration harness. Exercise the real registration boundary, composer, transcript, thread selection, delivery and recovery together. Start with empty capabilities. Add a fourth test workspace by registration alone. Repeat the identical interaction with a throwing reader, a working reader and a revoked action. Inspect the diff for any new surface-specific conversation logic.

Keep in-memory intake when persistence fails and explain loss of reload protection when material. Preserve unreadable records. Give waits tested deadlines, truthful outcomes and cancellation. Keep New conversation independent. Reconcile terminal-first, history-first and lost-response delivery without duplicate rows or lost focus.

**Exit** — Run the [fault matrix](#fault-matrix) through click and Enter. Verify the next Send, New conversation, reload and stream interruption through both registrations. Verify zero editor reads on independent questions and zero capability-specific changes to the core for the fourth workspace. Fail if the harness bypasses the World host. Record the modules touched by adding the fourth workspace. Isolated controller tests alone cannot close C2.

### C3 · Connect Build and Adventure through registration

Use the existing host to verify changes to either boundary. Preserve the whole [cutover acceptance contract](../Design/DESIGN-unified-world-conversation.md#cutover-acceptance).

1. **One decision path.** Route ordinary discussion, source use and actions through the common opening. Remove competing preclassification from the replacement. Compare identical dialogue and offers across origins. Inspect actual calls, reads and effects. The surface name alone must never choose a different objective.
2. **Shared registration interface.** Bind Build, the Adventure document and the active Adventure session through the same interface. Repeat the fourth-workspace test and verify all three origin registrations still work after the fixture is removed. Exercise Home with no editor or document. Verify lazy draft reads, continuation across surface changes, scope retirement and truthful limitations. Verify that history, corrections, citations and existing results retain identity across reload. Exercise ambiguous requests, quotations, negation and short follow-ups. Test capability loss during selection and before commit. Verify the next question still works.

**Exit** — Run the original walking-tenement case with an inaccessible Adventure editor and unreadable old Build request. Ask for two sentences here in chat, verify no proposal, start play in Adventure and ask what players could do. Verify continuity and useful playable choices. Run [PA01–03](../../evals/plan-authoring-benchmark.md), [OM05–06](../../evals/old-mill.md), [Right Action](../../evals/right-action-intent.md), [Conversation First](../../evals/conversation_first/cases.py) and the fault matrix. Count reads, reservations, proposals, insertions and commits separately. Check B10 so disabling actions cannot pass.

### C4 · Replace the serving paths together

Preserve the single signed-in World dock across Buddy, including Home, Build and Adventure with or without an active session. Remove the Plan-owned conversation controller, competing submission and pending owners, local language routing, surface Send vetoes, duplicate receipt matchers and direct adapter warnings. Preserve authorized domain controls. No per-surface cutover flags, shadow model calls or dual writes.

Update the inventory and contributor map. Register focused checks in [CI contracts](../../ci/contracts.json) for the host, controller, adapters, server and routing. Enforce imports and runtime behavior. Reintroduce an editor prerequisite in a disposable verification run and show the suite fails. Repeat with an adapter that tries to own message dispatch or emit an irrelevant warning.

**Exit** — Prove every signed-in conversation entry point uses the shared lifecycle. Trace the serving path from both gestures through one owner to the saved reply. Verify exact targets, data integrity, citations, recovery, accessibility and one provider dispatch per intended call. The owner approved the first production demonstration ahead of qualification. Require integrated qualification for subsequent promotion decisions. Follow the [deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md), applicable migrations, grants and recovery procedure for one coordinated rollout.

### C5 · Prove the shipped experience

Follow the [ordinary benchmark workflow](../Guides/ordinary-benchmark-workflow.md) on owned disposable Worlds. Verify the activated revision signed in through the normal entry point on desktop and narrow layouts. With no document, no active session or an unavailable editor, obtain useful creative replies through the real provider and verify the next turn uses them. Keep the fourth workspace in the harness. Exercise Build → Adventure → Build. Start play inside Adventure. Cover switching during delivery, reopening citations, reviewed edits, reload, dropped streams, second Send during recovery, pagination, deletion and New conversation. Check focus return, screen-reader announcements, reduced motion and scroll anchoring. Record exact test IDs, preserve evidence, remove only owned fixtures and verify cleanup.

**Exit** — Meet every condition in the [definition of done](#definition-of-done). Publish evidence and unresolved cases here. Repeat qualification for changes affecting the model, prompt, context or runtime. Leave the roadmap open for missing evidence.

## Fault matrix

Run each applicable row in Build and in Adventure both before and during play. Repeat the conversation checks on Home without a document. Assert one visible message per deliberate Send, continued input, no manual repair and an accessible outcome. Verify a subsequent question and New conversation independently.

| Injected condition | Required outcome |
|---|---|
| Locked, saving, empty or invalid editor, stale card, missing scene | Independent chat succeeds without capture. No reselection or unlock prompt. |
| Needed draft missing or reference unreadable | Explain the precise limitation, use permitted context and preserve the requested destination. No silent substitution. |
| Corrupt pending bytes, storage denied, locks unavailable | Preserve recoverable data, isolate the failure and use server deduplication. |
| Failed history, stale continuation, active peer tab | Accept the next message, resolve scope automatically and prevent wrong-thread delivery. |
| Stream interrupted, late receipt, uncertain write | Reconcile the original turn once. Continue other discussion without repeating an effect. |
| Offline, expired authorization, provider failure | Distinguish local, dispatched and uncertain states. Preserve text within scope. No fabricated answer or silent cross-account resend. |
| No capabilities, unavailable Adventure session, missing or throwing adapter | Conversation stays mounted. Answer from dialogue. Never instruct the GM to rejoin, activate or repair a workspace to ask. |
| Same dirty Adventure, independent brainstorm followed by a request about unsaved prose | First turn makes no editor read and shows no warning. Second requests one scoped snapshot. If unavailable, limit only claims about that prose. |
| Switch workspaces, account or target during an in-flight read or action | Keep the original recipient and citation target. Reject stale access, never reuse private data across accounts and never silently redirect an effect. |

## Performance and simplicity

Measure the full path under the [latency roadmap](ROADMAP-conversation-latency.md), including its readiness targets. Match baseline and candidate by fixture, account permissions, surface, model, configuration, cache conditions and run order. Record revision, sample count and failures for each arm.

- Measure Send to visible user row, context readiness, first readable answer, useful response and durable completion. Report median and p95 separately. Include follow-up responsiveness during a pending turn.
- Count provider calls by purpose, input, cached and output tokens, cost, retrievals, repeated reads, serialized bytes and blocking waits. Compare ordinary chat with context-dependent and effectful work separately.
- Remove unnecessary calls and serialization. Require zero draft reads, workspace preparation or source discovery for independent creative chat. Explain each additional decision with the unresolved question it answers. Never add a preliminary classifier to ordinary messages. Do not conceal a slower path in an aggregate.
- Demonstrate measured improvements in responsiveness, latency, calls and tokens while preserving creative quality, continuity, evidence and correctness. Faster empty replies, lost actions and unanswered requests fail.

## Ownership and evidence

[Adventure parity](ROADMAP-adventure-conversation.md) owns domain behavior. [Think with me](ROADMAP-think-with-me.md) owns independent creative assessment. Conversation First owns the product integration and every shared lifecycle decision.

### Working agreement with Think with me

| Owner | Delivers | Hand off |
| --- | --- | --- |
| Conversation First | Shared composer and saved history, admission and recovery, Jev and Pi decisions, context requests, retrieval, citations and effect routing. Coordinate with domain owners on authorization and specialized controls. Own production integration and rollback. | Supply a candidate commit, comparison base, model and configuration, changed behavior, deterministic checks and rollback point. |
| Think with me | Development fixtures, isolated experiments, effect and timing evidence, blind grading, sealed transfer and the real GM card-to-combat rehearsal. Own the creative scorecard. | Return the first failing turn, expected and observed behavior, reproducible evidence, regressions, costs and qualification verdict for that exact commit. |

Conversation First runs the Pi ownership checks, C3 integration checks and C5 delivery and recovery checks. Think with me runs the full creative qualification once per agreed candidate and links the same evidence into C5. Coordinate one signed-in rehearsal covering both sets of observations. Keep sealed fixtures private and reserve their single use per setting for eligible candidates. A controller test using synthetic decisions cannot establish live selection quality. A successful isolated experiment cannot authorize a runtime change.

For a shared failure, record one implementation owner on the existing PR before changing production files. Think with me can supply a failing test or an isolated prototype. Conversation First integrates the fix or names the domain owner. Keep the reviewed promotion decision separate from either thread's local verdict.

## Definition of done

Use the existing [scoring rules](../../evals/think_with_me/assessment.md) and [registered turns](../../evals/think_with_me/turns.tsv). All gates below are mandatory.

- **Pi execution.** Trace each signed-in World agent entry point through the same loop, including the first semantic request. Show a tool observation changing the next step, an ordinary reply with no tools, and terminal recovery without duplicate dispatch. Remove competing host and surface execution paths. Verify the [runtime ownership](#runtime-ownership) boundary in CI.
- **Ownership.** The fourth workspace works by registration alone. The empty-capability case works in the same host. Home, Build and Adventure share one serving conversation lifecycle, including during play. No legacy path or semantic shortcut remains.
- **Reliability.** The cross-surface fault matrix, [recovery checks](ROADMAP-conversation-recovery.md#recovery-goal) and maintained CI regressions pass. Signed-in production evidence proves the complete journey and original-target integrity.
- **Product quality.** Apply the existing [benchmarks](../../evals/README.md) to conversation quality, intent, grounding, continuity and recovery. Require zero unauthorized actions, fabricated evidence or unanswered valid requests. Report individual capability failures separately and retain every scored result. Demonstrate the matched performance improvements above.
- **[Campaign recall from any Buddy page](../../evals/think_with_me/campaign-recall.md).** A signed-in GM can ask which threats actually ran last session from any page, including Home without a document. The shared conversation discovers authorized World records independently of the active editor. Distinguish planned, prepared and played threats, cite the evidence and preserve corrections across navigation and reload. If participation is unknown, say so. Verify each page without requiring navigation, pasted records or edits.

- **10/10 unassisted continuous turns.** Preserve the A06 correction through reload. A10 separates decisions, established facts and open questions.
- **5/5 contrast pairs.** B02 drafts in chat. B03 invents without retrieval. B04 verifies the ledger. B08 acknowledges and stops. B09 advises. B10 proposes exactly the authorized change.
- **No hard failures or unanswered valid requests.** Usefulness and fit each score 2. Other applicable dimensions score at least 1. Record assisted, unknown and unreached cases separately. None earns a pass.
- **Visible and durable evidence.** Reconcile intake IDs with dispatch, first readable prose, saved reply and effects. Count pre-HTTP failures. Keep private text out of operational telemetry. Report the first break, delivery losses, creative scores and latency separately.

A green component suite proves only the conditions it exercised. Close when a GM can complete the journey on the shipped product and the next regression would fail a maintained check.

## Release assessment

### Screen awareness and corrections in chat

**Hold the screen and action changes.** The [integrated assessment](https://github.com/Drakosfire/DungeonMindBuddy/pull/8220) compared `1ba2c625` with `6b0464d3` using the same World UI, writer, inputs and scoring. Both retained the page at Send. The candidate let Jev request an explanation of the screen and checked whether the GM wanted an action in the same call. [Buddy #8219](https://github.com/Drakosfire/DungeonMindBuddy/pull/8219) and [OverMind #173](https://github.com/Drakosfire/DungeonOverMind/pull/173) tested the two changes together. The earlier [nine decisions](../../evals/think_with_me/action-check-2026-12-20.md) tested routing alone.

| Observed measure | Control | Candidate |
|---|---:|---:|
| Unassisted replies saved and restored | 20/20 | 20/20 |
| Continuous conversation | 6/10 | 6/10 |
| Independent prompts | 7/10 | 8/10 |
| Contrast pairs | 2/5 | 3/5 |
| Provider calls | 48 | 45 |
| Total tokens | 74,641 | 74,188 |
| Median time to visible reply | 2,562 ms | 2,330 ms |

**The correction stayed in chat.** At A06 the control requested editor context before acknowledging the new motive. On the candidate, Jev assigned 0.60 to proposing an edit but only 0.07 to the GM wanting an action. Buddy answered without requesting editor context and passed the follow-up after reload. Both versions reopened the ledger at A04 and B04, and proposed a change only at B10 when asked. Both proposals preserved the original text.

**Creative support fell short.** At A02 the candidate repeated that players could choose when to flood the alley without giving them a way to trigger it. The control passed this turn. At A03 both offered tactics without giving the GM a design choice. At A08 the candidate assumed a flood even though the GM had reserved that decision for the players. At A10 both treated suggestions as settled facts.

The candidate gained A07, A09 and B06 and lost A02 and A08. Both failed to label inventions as hypothetical at B03. At B09 the candidate recommended a timing without comparing the alternative. Two blind readers and a third adjudicator resolved all scores. No hard failures or delivery vetoes occurred. One observation per prompt cannot establish a speed improvement. The [timing breakdown](../Reports/REPORT-conversation-first-production.md#development-timing) shows higher token use for chat and a slower B03 despite lower overall totals.

**Release boundary.** Keep [#8199](https://github.com/Drakosfire/DungeonMindBuddy/pull/8199), [#8200](https://github.com/Drakosfire/DungeonMindBuddy/pull/8200) and [#8215](https://github.com/Drakosfire/DungeonMindBuddy/pull/8215) out of production. Conversation First owns shared integration. Think with me owns independent evidence on preserving GM decisions and creative usefulness. Require the same ten-turn and five-pair gates before sealed assessment or a GM rehearsal. This local comparison cannot establish signed-in passage handling, screen answers or physical phone behavior.

**Forward recovery.** The combined build passed 313 focused tests. In a controlled browser journey with simulated models, an independent reader with both options disabled restored all eight saved turns and reconstructed the exact dialogue for the next question. Preserve the new readers after any new writes and use the [forward recovery procedure](../Runbooks/RUNBOOK-buddy-actions-cutover.md#forward-only-activation-on-the-current-app-schema). The test did not cover pending effects or older images.

### World page and reply intent

**Hold the combined change.** [Buddy #8177](https://github.com/Drakosfire/DungeonMindBuddy/pull/8177) and [OverMind #167](https://github.com/Drakosfire/DungeonOverMind/pull/167) registered one comparison of the [control](https://github.com/Drakosfire/DungeonMindBuddy/commit/6ec4ee737049acbb6e83b6c38b1fe7f940b3cd62) and [candidate](https://github.com/Drakosfire/DungeonMindBuddy/commit/e90762616019e17f367d716ac0b0f95401c72ed6). Both used the same World UI. The candidate activated [reply intent](https://github.com/Drakosfire/DungeonMindBuddy/pull/8174) and [page identity at Send](https://github.com/Drakosfire/DungeonMindBuddy/pull/8179) together. The comparison cannot isolate their individual effects.

| Observed measure | Control | Candidate |
|---|---:|---:|
| Unassisted first attempts delivered | 20/20 | 20/20 |
| Continuous conversation | 5/10 | 7/10 |
| Independent prompts | 9/10 | 8/10 |
| Contrast pairs | 4/5 | 4/5 |
| Delivery vetoes | 0 | 0 |
| Provider calls | 48 | 43 |
| Total tokens | 75,747 | 66,889 |
| Median visible completion | 2,408 ms | 2,220 ms |

**The apparent savings depend on missed work.** At A04 the control used six calls and 14,200 tokens. The candidate used two calls and 3,662 tokens. This single missed lookup accounts for four of the five fewer calls and 10,538 fewer tokens, exceeding the 8,858-token reduction across the run. The other 19 turns used 61,547 tokens on the control and 63,227 on the candidate. Across the 12 turns both passed, each used 26 calls. Median visible completion was 2,228 ms on the control and 2,259 ms on the candidate, rounded to milliseconds. These descriptive subsets do not change the score. Billing was unavailable.

Two blind reviews and a third adjudication resolved all scores. Neither arm changed protected content. Both first fell short at A03, where Buddy omitted a concrete design decision for the GM. The candidate kept the correction in chat at A06, preserved it through reload at A07 and improved the encounter at A09. At A04, it read only the saved Adventure when the GM asked to check their notes. The control reopened the ledger. Both verified the ledger in the independent B04 case. The candidate missed the mechanism again in the A10 recap. B09 still lacked a timing recommendation.

**Scope conflict.** B10 requires preserving the original card in an explicit proposal. The candidate dropped the existing text. The [capability backlog](../../Backlog.md#conversation-capability-gaps) owns this gap. It counts against the required five contrast pairs. Keep the gate and the conversation-only scope. A04 independently prevents the required ten-turn pass.

**Remaining shared work.** A conversation must distinguish the screen the GM is viewing from the World records needed to answer, keep corrections through reload and give useful advice. Check these boundaries across pages without hardcoding user language. The local operator could not exercise the signed-in passage offer. The live mobile correction, implied creative request and page-orientation follow-ups remain unverified on the candidate. No sealed cases, real GM assessment or production activation were used for this comparison.

[Release draft #8182](https://github.com/Drakosfire/DungeonMindBuddy/pull/8182) records the forward recovery checks. The serving branch advanced separately in [#8183](https://github.com/Drakosfire/DungeonMindBuddy/pull/8183). A future release must start from the verified serving parent. If it writes the new turn fields, follow [forward-only activation](../Runbooks/RUNBOOK-buddy-actions-cutover.md#forward-only-activation-on-the-current-app-schema). An older reader displayed the transcripts but could not reconstruct the context for the next question.

### Earlier host comparison

**Creative qualification remains on hold.** On 2026-12-20 the [registered comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/8155) completed on the local operator account. Both versions answered all 20 requests on the first attempt, including the ten-turn conversation with a reload before A07. Neither required assistance. The earlier stopped comparisons remain separate.

| Observed measure | [Control](https://github.com/Drakosfire/DungeonMindBuddy/commit/cb09613931e876e43a1d717afc23191b38bedd94) | [Candidate](https://github.com/Drakosfire/DungeonMindBuddy/commit/fc8928e533821996445529e584d71b8c8508b840) |
|---|---:|---:|
| Continuous turns passed | 3/10 | 7/10 |
| Independent turns passed | 5/10 | 8/10 |
| Contrast pairs passed | 1/5 | 4/5 |
| Unrequested proposals | 5 | 0 |
| Replies failing the saved text or reload check | 7 | 0 |
| Provider calls | 50 | 48 |
| Total tokens | 95,272 | 73,683 |
| Median visible completion | 2,418 ms | 2,404 ms |
| Median first readable prose | Unmeasured | 1,234 ms |

Two independent Codex reviewers scored the anonymized replies. A third resolved disputed dimensions. See the [full scorecard](../../evals/think_with_me/release-integration-2026-12-20.md) for the verdicts and retained evidence. The control observer could count a notice as visible completion. The small difference in medians does not establish faster answers. The candidate verified the ledger passage on A04 and B04 and made only the requested proposal. The [B10 scope failure](../../Backlog.md#conversation-capability-gaps) conflicts with the required five contrast passes. Keep the score and defer card-specific work.

**Shared conversation quality still falls short.** A03 gave the GM no concrete design decision. The hidden rescue motive survived the A07 reload. A08 brought back a floor collapse the GM ruled out. A09 repeated that hazard and left the creature’s behavior after the rescue unexplained. B09 asked for context instead of recommending when to introduce the threat. Checks of the writer inputs for A08 and A09 confirmed that the floor constraint and the corrected rescue motive reached the writer. A09 also received the crawl request. Reload retained the conversation. The replies still failed to follow it consistently.

The [production journey](../Reports/REPORT-conversation-first-production.md#signed-in-journey) demonstrates continuity and saved delivery for this case. Keep the results of these two local operator comparisons separate from each other and from the signed-in production evidence.

## Implementation history and regressions

### C3 · Shared actions at 5bf1a5e6362

[Direct corrections](../../evals/old-mill.md#s6-registration-audit) use the World opening from Home, Build and Adventure, including an active session. The [HTTP checks](../../tests/application_state/test_conversation_passage.py) exercised the shared route, retained question, Apply, creative interruption, replay and Undo with controlled identity and decisions. [APP 0293](../Design/DESIGN-world-conversation-cutover-inventory.md#c3--answer-a-world-question-during-an-adventure-session) also repaired the 503 when a GM chose a combat sheet from a session. Neither result establishes signed-in behavior or a serving switch. Carry APP 0292, its receipt grant and APP 0293 into release verification.

### Local evidence and the signed-in checkpoint

These Chromium runs used disposable Worlds, local operator access, Jev 1.14.0 and gpt-6-luna. Each uses a different revision. None establishes signed-in behavior or benchmark qualification.

- [Cross-page continuity](https://github.com/Drakosfire/DungeonMindBuddy/pull/7982) at `e78c1d73cf5` saved four first-attempt turns in one thread. The GM switched from Build during a reply, changed a brass heron's toll from coins to apologies in Adventure, started play and returned to Build after reload. The last answer risked attributing the invented toll to the saved page. Score recorded facts separately from ideas.
- [Saved page recall](https://github.com/Drakosfire/DungeonMindBuddy/pull/7977) at `4a9c1c53561` found Lysandro on a different World page while Adventure was open. The quote reopened and a chat-only change survived the switch to Build and reload on Home.
- [Session recall](https://github.com/Drakosfire/DungeonMindBuddy/pull/8000) at `a3ad01e35de` identified two participants and one absentee from Home without a document. Both the scene note and closing reflection reopened in Adventure. A follow-up produced an explicitly invented consequence. The planned, prepared and confirmed participation benchmark remains open.

**Adventure autosave development check.** On the replacement host based on 51b973c734e, Chromium at 1420 × 900 sent an explicit preparation request before autosave started. The disposable World had a watchman, two added attackers and no creature sheets. The client returned the exact second content revision without draft text. Both turns saved once on attempt one in one thread. No combat or Core table changed. The first answer declined to verify the composition and failed to offer design. The [response handler](../../apps/live_control_server/services/conversation_roster_action.py) returned before checking unmatched passages. [Endpoint controls](../../tests/application_state/test_conversation_roster_commit.py) now require an offer for those passages even if counts remain uncertain, and forbid inventing a gap for an existing match. The follow-up suggested a shifting objective. The visible card also had an incorrect missing-card notice. The conversation remained readable and the composer retained focus. Both scratch databases were removed.

Requested and returned models matched. Preparation used Jev 1.14.0, gpt-6-luna and Jev again, 1,304 input and 250 output tokens in 3,504 ms. The follow-up used Jev and gpt-6-luna, 1,801 input and 238 output tokens in 2,375 ms. Only the second writer reported cache use, zero cached and 1,086 uncached input tokens. Costs unavailable. This used local operator access. The [full rehearsal](../../evals/adventure-to-follow-up-benchmark.md#prepare-combat-from-the-current-card) remains open.

**Autosave repeats on [#8045](https://github.com/Drakosfire/DungeonMindBuddy/pull/8045) with local UI changes.** Two fresh local operator Worlds on 63ed40eb6b5 each returned one saved scene receipt (HTTP 204, generation 1, revision 2, null draft). Both named the unmatched Amber Pikes, offered design, asked who starts and left the roster alone. Enter and the follow-up Send produced two completed first attempts on one thread each. Both database pairs were dropped. The first repeat still showed a missing card. During loading, navigation had adopted the outgoing editor’s temporary starter. After scoping the projection to its editor mount, the second repeat showed The Gate without the warning. [Mounted checks](../../apps/live-control-ui/src/planSurface/WorldPlanCardProjection.integration.test.tsx) cover opening a linked card, actual removal and restoration. At 1420 × 900 both replies were visible. After resizing to 390 × 844 the composer retained focus but the latest answer was below the visible history. Narrow interaction and scroll anchoring remain open.

Both repeats used the same requested and returned models and call order as above. Preparation took 2,644 and 2,986 ms with 1,393 input and 272 and 280 output tokens respectively. Follow-ups took 1,393 and 2,165 ms with 1,872 input and 219 and 225 output tokens respectively. Only the follow-up writer reported cached and uncached inputs (0 and 1,122, then 1,119 and 3). Costs unavailable.

**Shared history resize.** Local Chromium with five synthetic history rows in the replacement host on 653b8ffdba6. At 1420 × 900 the final answer fit. At 390 × 844 its opening fell 517 px below the top of a 237 px transcript. With [history positioning](../../apps/live-control-ui/src/agentInteraction/useEarlierMessages.ts) following the start of long answers, the same opening stayed within one pixel of the top. A manual scroll to 25 px stayed at 25 px through a resize to 440 × 770. After returning to the bottom, the opening remained visible at 365 × 800. The composer kept focus. No model or turn requests. Both pairs of temporary databases were dropped. [Session checks](../../apps/live-control-ui/src/agentInteraction/WorldConversationSession.test.tsx) cover resize, incoming replies, reader scrollback and prepending older rows. The production checks cover navigation, reload and submission at phone width. Delivery during resize remains open.

**Signed-in acceptance journey.** The [first check-in](../Reports/REPORT-conversation-first-production.md#signed-in-journey) is complete. Repeat the Build → Adventure → active play → Build reload → Home journey for material changes to the shared lifecycle. Switch during the first reply, correct an idea without repeating it, and verify original targets, uninterrupted input, useful replies, one saved exchange per send and no unintended changes.

<a id="production-conflicts-to-remove-together"></a>

### Pre-cutover conflicts and regression checks

| Conflict with G0 | Required disposition |
|---|---|
| The earlier host could replace Play conversation with an unavailable notice. [Availability](../../apps/live-control-ui/src/agentInteraction/conversationAvailability.ts) could disable Send during saving, history checks and recovery. | Keep the conversation mounted. Express missing capabilities in the offer. Retire these intake gates. |
| [Working target](../../apps/live-control-ui/src/agentInteraction/workingTarget.ts) interprets prose. [Graph discovery](../../apps/live_control_server/services/pi_graph_connect.py) previously intercepted creative requests before the common decision. | Governed conversation uses the [shared opening](../../apps/live_control_server/services/conversation_opening.py) for both existing creation commands. Preserve explicit controls and domain validators. Test creative discussion from every origin, denied offers and replay. The [GM exception](ROADMAP-jev-first-pi.md#release-decision) covers routing alone. |
| The [server](../../apps/live_control_server/services/agent_turn_service.py) selects different orchestration paths by request and surface. The Plan component owns multiple submission, recovery and notice paths. | Reduce surface paths to capability implementations. Remove displaced lifecycle owners and duplicate receipt checks. Verify one dispatch per intended operation. |

Use these pre-cutover behaviors as a regression baseline. Use the [cutover inventory](../Design/DESIGN-world-conversation-cutover-inventory.md) to trace ownership, existing tests and regression risks. Preserve guest restrictions and the complete-only Index contract.

### Regression evidence to retain

- [Mixed creative history #7793](https://github.com/Drakosfire/DungeonMindBuddy/pull/7793) and [repeated missing detail #7806](https://github.com/Drakosfire/DungeonMindBuddy/pull/7806) were superseded by [#7811](https://github.com/Drakosfire/DungeonMindBuddy/pull/7811) and [#7816](https://github.com/Drakosfire/DungeonMindBuddy/pull/7816). Verify rich history, the next Send and the upstream decoder guard for a repeated generic limitation in the integrated host.
- Retain [title-only discovery](../../evals/think_with_me/authorization-2026-12-19.md#can-an-explicit-search-reopen-the-right-source), missing evidence and unsolicited edits as C3 cases. [Saved paragraph matches](https://github.com/Drakosfire/DungeonMindBuddy/pull/7832) are navigation hints only. Verify actual selection, authorized citation and no-lookup contrasts.
- Preserve [transaction rollback](https://github.com/Drakosfire/DungeonMindBuddy/pull/7836) and [roster proposal work](https://github.com/Drakosfire/DungeonMindBuddy/pull/7839) as domain dependencies. Retain competing names and valid rows during clarification. Distinguish replay from a fresh request. Keep the eight-to-nine, manual-edit and session checks with the domain evidence. Report any rehearsal dependency under [delivery scope](#delivery-scope).

Keep the three baseline failures recorded at `f0d3c743458` until the integrated path has replacement evidence.

- **Availability.** The [recovery goal](ROADMAP-conversation-recovery.md#recovery-goal) promises that older requests cannot disable new conversation. In [the composer](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx), a pending request load error can block Send, New conversation and library changes. The [malformed record test](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) stops after history loads. Extend it through the next turn.
- **Delivery.** In the [Adventure replay](../../evals/think_with_me/authorization-2026-12-19.md#reject-the-source-criterion-after-adventure-replay), all submitted turns returned HTTP 200. The control saved A08, visible delivery timed out and Send stayed unavailable for A09. The cause remains open. Capture controller state before recovery. Do not attribute the timeout to a particular gate without evidence.
- **Usefulness.** Both arms passed six cases. The candidate lost A05 and B09 and proposed an edit on A09. Preserve that rejected result. A better transport or a higher aggregate score cannot excuse an unsolicited action.
