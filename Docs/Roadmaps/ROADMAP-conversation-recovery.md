# Automatic conversation recovery

**Closed · 2026-12-14 · D10–D12 verified · D1–D9 evidence retained** · [Roadmap index](README.md) · [Earlier recovery acceptance](ROADMAP-conversation-experience.md#cross-surface-recovery-acceptance) · [World-first authoring](ROADMAP-world-first-authoring.md)

A GM refreshes while Buddy is researching. The original question is visible when they return. An active reply resumes showing progress, a saved answer appears once, and an interrupted question is available to continue. The GM can keep drafting throughout. Nobody has to click **Check reply**, clear browser storage or guess whether a change committed.

## Goal

Ship one recovery path for World questions, draft and saved Build, Adventure Prep and Run. During a deployment, finish the original turn once or recover it automatically from verified progress. After abrupt worker loss, resume only work proven safe. Never repeat an uncertain provider call or a committed edit. Show what happened, preserve the draft and keep the conversation usable.

## Recovery goal

Once Buddy knows the current conversation, an older unresolved request must never disable **New conversation**, the composer, or a valid answer to a newer question. One deliberate click starts one conversation. A choice or custom answer reaches its exact question once. Preserve drafts and uncertain requests across reloads, switches and deployments. Resolve them automatically without replaying uncertain work, changing the selected conversation or requiring manual cleanup. Prove both actions independently in signed-in Buddy before closing.

### Elderwyld incident · December 14

The links below refer to the code before D10 and D11.

Turn 3 (“Do it”) expired with no confirmed writer result. Turns 4 and 5 completed on the same Build document at revision 6. The server recorded a new conversation at pointer revision 1019, deletion at 1020 and reopening of the original at 1021. The screenshot and tooltip do not identify the browser command ID. Do not assume it matches any particular receipt or replay it.

- **Plus disabled, reproduced.** [Build and Adventure](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L8499) treat any parsed pending New Conversation command for the World as a veto. [The click handler](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L4608) independently refuses it. The tooltip identifies this branch. Reload restores the command. [Status verification](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L4389) depends on a manual action. The [existing test](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx#L5395) expects the veto.
- **Checking notice, reproduced.** A [retained request](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L3931) can restart observation on mount. [History settlement](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L2391) excludes unconfirmed turns. [Recovery](https://github.com/Drakosfire/DungeonMindBuddy/blob/30b9d21085fe835a2652022e83f226a41cc4b72a/apps/live-control-ui/src/agentInteraction/useConversationRecovery.ts#L153) checks only the newest row for that state. A later answer leaves the earlier copy in the checking list. The notice does not determine the plus tooltip.
- **Reply lock, initial investigation.** A temporary mounted Build test on c5da277f23e used five synthetic turns, an unconfirmed third turn, and a structured fifth question. With only the retained turn, the notice appeared and the plus worked. Adding a saved New Conversation command based on revision 1018 with current revision 1021 reproduced the exact disabled tooltip. A custom answer still dispatched once to turn 5 at revision 1021 through a mock. This does not prove live delivery. Capture the actual disabled reason or rejected submission, current document and question binding, and pending operation identities without recording user text. Test the choice buttons and typed reply separately.

### Serial delivery from main

| Slice | Change | Required evidence |
| --- | --- | --- |
| [D10](https://github.com/Drakosfire/DungeonMindBuddy/pull/7109) · Deployed | Remove the World-wide command veto from rendering and dispatch. Reuse [receipt lookup and atomic resolution](../../src/application_state/agent_conversation/service.py#L1029). Correlate account, World, command ID, fingerprint and original pointer. Reconcile committed, retired, stale and never-received commands without sending them again. Isolate malformed or conflicting records. | Drop acknowledgements before and after commit. Reopen a different chat, reload and click plus once. Verify exactly one new receipt and one pointer advance for that click. A late original, duplicate click, second tab or stale resolution cannot move the pointer again or clear a different record. |
| [D11](https://github.com/Drakosfire/DungeonMindBuddy/pull/7110) · Deployed | After D10, separate historical observation from current work. Keep only the current eligible request resumable. Preserve older copies for inspection and stop polling settled or superseded items. Remove global busy checks for old work in both UI and handlers. Keep authorization, active sends, question identity and revision checks. | Reproduce and explain the reported reply failure. Mount the five turns with each pending record alone and both together. Hold history reads open, fail them and deliver them out of order. On separate runs answer turn 5 by choice and free text, then send ordinary prose. Verify exact bindings, one durable result per action, intact drafts and zero turn 3 retries. Reject superseded questions and foreign targets. |
| D12 · Verified | After D11, prove recovery on World chat, blank and saved Build, Adventure Prep and GM Run. Remove obsolete mandatory recovery controls and update the action catalog, tests and release evidence as each slice lands. | In disposable signed-in chats demonstrate both actions from the same starting state on independent runs, including hard refresh, surface changes, reconnect and deployment. Check saved history after reload, command and effect counts, no duplicate provider work, no unexpected navigation and no recurring checking banner. Retain D1–D9 safety gates, verify fixture cleanup and record any unresolved failures. |

An offline client may retain a draft and report unavailable service. Never infer success from missing evidence. Historical uncertainty alone cannot require a status click, storage reset, or waiting out a timer. Do not mutate the original Elderwyld conversation to prove recovery.

### D10 implementation evidence

The shared dock no longer gates creation or Prep on pending commands. Each new command records its account and uses a per-command browser lock during dispatch. Background resolution uses the original binding and the current server pointer. A saved resolution gets exact readback. Older ownerless commands get read-only checks. Conflicts and inaccessible records remain isolated. No historical result selects a conversation or resends a start.

Focused mounted tests cover lost responses, fresh clicks, pointer changes, replacement bytes, account isolation, lost resolution readback and storage failures. D12 records signed-in receipt counts below.

### D11 reply investigation

The initial history load published the current question before finishing exact receipt reads for older requests. Holding the fourth receipt open in the five-turn fixture left the composer editable, but Send and the answer field disabled with history still loading. This is a reproduced failure mechanism. The original browser network trace is unavailable.

Use the highest saved sequence in either page order. Correlate prior requests to earlier rows, preserve their bytes, omit their automatic detail reads and stop observing them. World question admission and the peer check both exclude superseded instances. Current request receipt checks and question target checks remain in force.

Mounted Build checks cover the old command and copies separately and together. With detail reads held indefinitely, no historical detail was requested. The choice and typed answer each dispatched once against the fifth question at pointer 1021. Plain text carried no choice. Plus dispatched one new start. No old request was repeated. These are mocked dispatch checks. D12 pairs these with independent durable and browser checks.

### D12 release evidence · December 14

[Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49399858700) and [deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49401008506) used revision `5c4187035576`. The first workflow timed out connecting before activation. The operator fallback required interactive authentication and made no change. A fresh workflow staged and activated the same pins. The live receipt and healthy host matched image `300bdd23ae77` at 21:48 UTC. Public readiness and signed-out authentication passed.

- [D10 checks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49397760083) and [D11 checks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49399578672) passed after independent review. Local verification included 43 D10 checks, 48 D11 checks and 30 World delivery tests with some overlap, plus TypeScript and the production bundle.
- Long chats can omit an old turn from the current page. A nonblocking lock probe distinguishes an unowned World copy from a live sender before admission. A failed optional page load leaves the draft and current actions usable. Authorization failures still block access.
- Six [PostgreSQL command checks](../../tests/application_state/test_agent_conversation_postgres.py) passed, including concurrent starts and both orderings of retirement against delayed delivery. Eight [Build checks](../../tests/test_build_retained_conversation.py#L1189) passed. For both option and written replies, repeating the same HTTP request left two durable turns including the original question. A new ID targeting the answered question returned 409 without extra decision or writer calls.
- Signed-in checks used six disposable chats in [TEST] Graph Corpus Roadmap. Blank Build answered from the World without saving a page. Its follow-up survived switching to Prep. Prep and GM Run both found Moon Bridge. Run history carried back into Build. Two starts interrupted by reload resolved as confirmed at pointer revisions 103 and 105. Six distinct starts advanced the pointer from 100 through 106.
- In Build, Fog and Sun choices and a typed light-rain answer each saved once after reload. The typed answer preserved an independent unsent draft through refresh. On a separate turn, plus remained available beside the visible checking notice and opened one new chat. The previous turn ended interrupted once. A current history load briefly disabled controls on reconnect, then cleared automatically. The notice never required a status click. The exact indefinitely stalled five-turn incident was tested mounted, without modifying Elderwyld.
- During [replacement](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49404146909), the request started at 22:03:51 UTC, staging began at 22:04:01, the answer committed at 22:04:05 and the replacement went live at 22:04:27. One attempt and one writer authorization. Reloaded Build and GM Run each showed one request and one answer with plus enabled and no checking notice. This proves continuity across staging. D9 covers loss during execution.
- Across 17 turns, 16 completed and one interrupted. No turn exceeded one attempt or one writer authorization. Cleanup covered only D12 Choice, World, Prep, Run, Typed and Reconnected. The library reported six permanent deletions with no failures or skips. Exact ID queries returned zero conversations and zero turns. **Delete selected permanently** executes immediately. Obtain any required browser confirmation before that click.

## Why we reopened

A Build follow-up on 2026-12-13 UTC was accepted at 02:52:11. [Production replacement](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49058458984) began at 02:52:20. The writer recorded SDK entry at 02:52:25. The old container was gone by 02:52:31. No response or completion was recorded. The claim expired at 02:54:12. Replacement is the likely interruption. The ledger cannot establish what the external provider received.

This predates D1–D4. After release the same identity still yielded expired by the [delivery predicate](../../src/application_state/agent_conversation/repository.py#L1198) and running in [history](../../src/application_state/agent_conversation/library.py#L375). The earlier tests proved browser recovery while a worker survived. Sharing timers left separate decisions about who could finish a turn.

## Delivery plan

Land serially from main. Each slice depends on its predecessor. Remove superseded code in the owning PR. Record its PR, deployed revision, focused tests, observed results, remaining gaps and deleted paths here before advancing.

| Slice | Outcome and demolition | Proof required |
| --- | --- | --- |
| D5 · Shipped | Derive execution and effect state once on the server. Use it for status, history, saved outcomes, diagnostics and composer readiness. Remove raw running projections and competing expiry rules. Preserve the execution ledger. | Compare all reads for the same identity across renewal, contention, expiry, late completion and uncertain effects. An old expired turn opens truthfully in a fresh browser without local storage, writes or replay. |
| D6 · Deployed | Give one fenced server owner responsibility for continuation. Reuse durable results and exact operation receipts. Resume only missing safe steps. Keep editor generation, document revision, World access, audience and session edition checks at their owners. | Race two observers, a late worker and a retry. One owner wins. Changed authority or target prevents application. SDK entry without a result remains unresolved unless the provider can reconcile it. |
| D7 · Deployed | Route every surface through one browser coordinator. Delete independent World and saved-work settlement loops, error-type recovery gates, local-copy verdicts and manual status checks. Keep request-specific validation. | Disconnect, reload, change tabs and open fresh history across all surfaces. Preserve drafts and show each answer once. A stale turn cannot block Send. Measure healthy sends against baseline with no extra status, history or retrieval work. |
| D8 · Verified | Drain the retiring worker during planned cutover. Stop assigning it new work, bound the wait and hand unfinished work to the same recovery mechanism. Update the deployment runbook. | Exercise real replacement with an active turn and new arrivals. Prove readiness, bounded drain, forced termination fallback and safe recovery on the replacement. |
| D9 · Verified | Qualify the shipped path and remove any remaining bypasses. | Publish the evidence below, verify production signed in, clean up only owned test conversations and verify every recorded ID is absent. |

### D5 · [Server and browser delivery status](https://github.com/Drakosfire/DungeonMindBuddy/pull/6984)

The Build regression reproduced an expired status alongside running history. [Delivery SQL](../../src/application_state/agent_conversation/repository.py) now supplies the lease and opening decision for message previews, full history, saved outcomes and the live reply guard. Display expired or abandoned work as `unconfirmed`. The existing `interrupted` state can expose a fresh request action, so the wire change and browser guards ship together. An unresolved Graph operation retains its original root. The operation status read keeps the reason. Only the execution owner can grant a retry.

History checks apparent interruptions in one short lock read against the exact revisions. A locked or replaced revision yields `checking` for that row. A fresh tab observes the active page again even without a local request. Healthy message pages still take one connection and never load execution bodies. The ledger remains unchanged.

28 focused backend tests passed locally, including the [Build and Prep parity cases](../../tests/test_plan_jev_harness.py), renewal, contention, stale completion, Graph ownership and page bounds. 31 focused frontend cases passed for Build, Prep and Run previews and full details, fresh-tab observation and draft retention. [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49164126359) of `1aacd4c4a7c9` passed after a connection timeout before staging. In signed-in Build the original interrupted turn opened as unconfirmed and stayed that way across reload. The composer was available and no retry was offered. Diagnostics retained attempt one and the unknown provider outcome. At 390 px the notice wrapped without horizontal overflow. The dock required vertical scrolling. No historical request was sent.

### D6 · Fenced continuation

[D6a](https://github.com/Drakosfire/DungeonMindBuddy/pull/6987) merged at `a45eafee2435` with 16 focused tests including signed-in authorization and a conversation switch during prepared Build image and proposal completion. The existing turn endpoint accepts the original request plus the observed conversation, turn and revision. A missing receipt cannot become a new send. Authorization, submitted intent and baseline use the normal execution boundary. Recheck the active conversation tail and lease under the claim lock. Reuse settled evidence only at the existing pre-writer checkpoints. Recover acknowledged Build proposals with their owners. For Graph, query the original operation before claiming. A missing or prepared operation cannot trigger a write through continuation.

Local coverage includes concurrent observers, stale completion, mismatched identity and revision, committed Graph response loss and Build and Prep writer handoffs with one retrieval and one writer call each. D6b, D7 and D9 cover the remaining boundaries.

[D6b](https://github.com/Drakosfire/DungeonMindBuddy/pull/6989) merged at `77042831c8b1`. Twelve focused cases passed, including refusal after authorization recorded only in the retrieval checkpoint and rejection of retired worker renewal and append. D6b covers a World question lost after acceptance or after claim, before the first retrieval decision. Only an empty execution with a pending World query qualifies. The original late first claim stays blocked. A fenced continuation reacquires a private checkpoint. Build and Prep each exercise both windows, replay the exact receipt, and ask a follow-up. See D9 for release evidence.

Fresh ordinary World Sends commit acceptance, the first worker lease and the
empty opening checkpoint in one transaction. A loss before commit leaves no
receipt. The original client key can submit again. A loss after commit leaves a
running turn that follows the existing continuation fence after its lease
expires. Retained accepted-only turns still use the earlier recovery path.

### D7 · Browser coordination

[D7a](https://github.com/Drakosfire/DungeonMindBuddy/pull/6992) merged at `5f41a435a0c1`. It moves World and saved history observation into [one hook](../../apps/live-control-ui/src/agentInteraction/useConversationRecovery.ts). An exact World check replaces matching page polling. Separate saved requests still advance on the same schedule. No concurrent history fetch while one is busy. Transport exception classes no longer decide whether to observe a lost reply. Two stale Build tests failed on main and now check exact retained bytes, a newer draft and the absence of an immediate retry prompt after remount. 39 focused browser component and delivery tests passed. Both TypeScript projects passed.

[D7b](https://github.com/Drakosfire/DungeonMindBuddy/pull/6996) merged at `7e8ac036e69a`. It uses [one delivery observer](../../apps/live-control-ui/src/agentInteraction/turnDelivery.ts) for matching local envelopes. Only an interrupted status can offer continuation. The server reads the frozen ledger under lock and checks the exact request again on POST. For a draft, restore the originally admitted excerpt before comparing intent. Never read today's editor or apply an old proposal to it. After a lost acknowledgement, read the same identity again. Saved work still requires its full receipt to retire local bytes. An expired provider attempt does not populate the composer with a new send. A busy owner or a lost continuation response keeps the request available for another read. A permanent refusal cannot authorize another write. Focused validation covered 12 backend cases plus the overlapping nine-case lock and Build selection, 46 UI cases and 26 delivery cases with overlap. Both TypeScript projects passed.

[D7c](https://github.com/Drakosfire/DungeonMindBuddy/pull/6999) merged at `095b9ff8084e`. It removes the retained-envelope and Graph resend controls and their dispatch branches. The retained bytes support inspection and editing a copy with a duplicate-work warning. Only the server can continue the original turn. A second tab that already preserved identical bytes can release the first tab’s pending slot. A collision still preserves both copies. 87 focused tests passed across delivery, conversation and lightweight history, including receipt recovery after a lost continuation acknowledgement with one original submission and both Graph links. Review exposed a transient lookup being treated as a refusal. A temporary failure to verify publication preserves the original operation for another read. An unfinished preparation releases Send without retrying the mutation. Five focused backend cases passed, including two inconclusive reads followed by a verified receipt with one execution. See D9 for signed-in observations.

### D8 · Planned replacement

The [release helper](../../deploy/production/activate-buddy-release) sets the same 120-second container shutdown budget for cutover and rollback. Uvicorn stops admission and drains HTTP. [Hosted shutdown](../../apps/live_control_server/hosted_worker.py) waits for detached streamed turns before application cleanup. The outer container deadline still applies if a turn hangs. Recovery after that deadline belongs to the same durable turn and effect owners.

Seven focused shutdown and activation tests passed. The pytest deployment check now runs the maintained shell fixture, including invalid revisions, image mismatch, repeat activation, rollback and readiness. The older double failed during lock validation before reaching activation. See the [production procedure](../Runbooks/RUNBOOK-buddy-production-deployment.md). [D8](https://github.com/Drakosfire/DungeonMindBuddy/pull/7002) merged at `72eaf4737d76`. The [image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49169659266) and [baseline deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49169932675) succeeded after one pre-staging SSH timeout. The worker started at 22:05:13 UTC.

After the [operator installation](../Runbooks/RUNBOOK-buddy-actions-cutover.md) at 23:02:41 UTC, all five installed helper hashes matched `72eaf4737d76`. The root-owned activator (SHA-256 `7901c0968d0b43d5d03d6ba72bf1b7d1394bade60b3da9680d32ece149c3725f`) passes `--timeout 120` on both cutover and rollback. The serving container remained healthy. The new deadline applies on the next replacement.

### D9 · Worker replacement proof

[D9a](https://github.com/Drakosfire/DungeonMindBuddy/pull/7004) merged at `be752d6c1444`. The [forced losses](../../tests/turn_worker_loss.py) use the real streaming route, disposable APP PostgreSQL and synthetic provider transports. A Linux worker receives SIGKILL at the named boundary. The supervisor advances only that claim to expiry. The writer handoff keeps attempt 1 and advances the fenced revision. The Graph case acquires attempt 2 to attach the receipt. Every query counts all turn statuses. Counts come from a separate append-only transport log. Twelve Build and Prep checks passed including uninterrupted and prior checkpoint controls.

| Cut point per surface | Retrieval entries | Decision calls | Writer calls | Original turn after read |
|---|---:|---:|---:|---|
| After the search read, before handing back hits | 1 | 1 | 0 | Unconfirmed, continuation refused |
| Writer transport entered | 1 | 2 | 1 | Unconfirmed, continuation refused |
| Before writer dispatch at verified handoff | 1 | 2 | 1 | Completed on replacement |
| After durable answer before delivery | 1 | 2 | 1 | Completed, original answer restored |

The [Graph loss check](../../tests/test_graph_worker_loss.py) keeps a synthetic Graph authority and PostgreSQL operation journal alive. The supervisor kills the HTTP worker after the owner commits and before it acknowledges the mutation. Two continuations returned one root, one committed operation, one node, one edge, one matching receipt and one completed turn. Redispatch, preparation and confirmation are forbidden on recovery.

Signed-in control in the disposable Graph Corpus Roadmap World on 2026-12-13 used one chat, `2e2e025c-4247-4a76-bbcc-96bfbb533d30`. First visible status within 283 ms. Build control and Build reload completed in 12.11 s and 10.50 s. Prep reload completed in 8.51 s. Each had attempt 1, four distinct provider attempts across different steps, one writer authorization and one completion. Build and Prep showed the same turn identities once after reload. The browser was reloaded during live retrieval in both cases. Prep restored the submitted question to the composer with Send enabled.

D9b removes Prep’s unconditional draft restoration after a lost reply. Only a verified pre-dispatch refusal can restore the submitted text after the call, and the draft generation and conversation still have to match. The captured envelope remains available to the recovery coordinator. A focused regression failed on the prior code. All 17 cases passed after the change, including a replacement draft containing identical text, and both TypeScript projects passed. [D9b](https://github.com/Drakosfire/DungeonMindBuddy/pull/7005) [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49171613444) at `0de826128e4a`. On reload during retrieval, Prep restored turn 4 once with an empty composer (10.33 s). On turn 5 a newer unsent draft survived reload with Send available (7.15 s).

#### Signed-in replacement · 2026-12-13 UTC

During [production cutover to b30698f356a0](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49172002792/attempts/3), Build submitted turn 6 (`0b13c91e-7bbc-487d-976e-5dd3755df177`) once. Database timestamps and Docker events agree on the order.

| UTC | Observation |
| --- | --- |
| 22:25:16.729945 | Accepted on the retiring release |
| 22:25:18.456874 | Container `c6456026e5ce` received SIGTERM |
| 22:25:23.112172 | Answer committed 4.66 s into shutdown |
| 22:25:23.961893 | Old container exited 143 without SIGKILL |
| 22:25:24.370498 | Docker reported start of `47445e5d7f8d`, subsequently healthy |

A reload during the gap returned HTTP 502. After readiness, reloading Build and opening a fresh Adventure Prep tab showed the original answer once each, with no resend. The writer declined to answer for lack of evidence despite the cited controls. This proves recovery of an abstention. Availability during replacement and citation quality remain separate issues. This deployment preceded the D8 host update. The turn finished within the old shutdown window, so the live test did not exercise a drain longer than ten seconds.

On a blank Build page, turn 7 showed status within 301 ms and completed in 8.38 s. Refresh during turn 8 showed automatic recovery and one cited answer (9.60 s). No page save was needed. Run turn 9 completed in 3.53 s. The Moon Bridge remained current. Reloading Run and Prep showed the same nine distinct IDs in order and empty composers. The restored scene quote exposed a raw `dmb-playable-element` marker.

All nine rows had attempt 1, one writer authorization and one completion binding each. SDK entries per turn were 4, 4, 4, 4, 4, 2, 4, 4, 2 with a matching response for each distinct attempt within each turn. These are application observations. The independent transport counts above come from isolated fault tests. Authorization events named `jev-1.14.0` and `gpt-6-luna`. Steps reporting actual usage accounted for 90,165 input and 17,995 output tokens. Complete usage and cost were unavailable.

Cleanup selected only `[TEST] D9 Cobalt 2207`. The toolbar deleted it immediately without a second dialog. History reported one deletion, zero failed and zero skipped. PostgreSQL returned zero conversations and zero turns for the recorded ID.

## Closure gates

- Reproduce the timing above with disposable data. Start a real turn before a planned deployment, record old and new worker identities and cutover times, and recover the original answer once without another Send. Verify in signed-in Build and Adventure after reload and in a fresh tab.
- Separately kill an isolated worker during retrieval, after writer SDK entry, and after a mutation commits before acknowledgement. Include a recoverable saved result and an ambiguous external call. Exercise the deployed worker and database contracts. Never kill production to inject a fault.
- For each case correlate the original turn, claim attempts, provider dispatches per step, operation IDs, receipts, durable effects and rendered answers. Compare with an uninterrupted control. Count dispatches independently at the provider boundary in fault tests. Duplicate work hidden by UI deduplication fails.
- Require one logical turn, no repeated completed step, no blind retry, one effect per intended operation and one visible copy of each verified answer. Prove an expired worker cannot commit. An uncertain call must surface an honest interruption with preserved input and no false success. That case alone cannot satisfy the successful recovery gate.
- Read historical user turns without replaying them. Keep test fixtures separate. Report failures and missing evidence explicitly. Leave the roadmap open until both planned and abrupt replacement pass.

## Original D1–D4 scope

At `4f44157921d`, a temporary variant of the [delayed-answer test](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx#L4345) simulated a dropped response, remount and two running reads. After 3.5 seconds, history displayed the saved answer while the pending notice and local record remained. A manual check cleared both without resending. D1 reproduced this failure. D2 replaced the manual step with automatic settlement.

Two failures can look identical. The reproduction proves stale browser state. Separately, the [outcome projection](../../src/application_state/agent_conversation/saved_outcome.py#L199) reports stored status while the [live reply check](../../src/application_state/agent_conversation/repository.py#L1241) considers claim expiry for running turns. An abandoned worker is a risk, not a confirmed diagnosis of the reported production incident. Polling the same status faster cannot settle both cases.

Keep the [stream worker](../../apps/live_control_server/services/build_construction_stream.py#L244), durable turns, access checks, claim fencing, original request identity, exact receipt validation and Graph idempotency. Preserve [unified retrieval](archive/ROADMAP-shared-retrieval.md#world-first-retrieval-and-execution), first-save continuity and Play authority. Defer Live Activity redesign and cross-document edits.

## Target ownership

The server determines whether work can still finish and which effects are verified. One browser coordinator reconciles delivery across Build and Adventure. The editor alone decides whether a proposal still matches its target and generation.

~~~mermaid
flowchart TD
  Send --> Turn[Durable turn and execution claim]
  Turn --> Stream[Live reply]
  Turn --> History[Saved history and receipts]
  Turn --> Status[Authorized status by original request ID]
  Stream --> Owner[Shared recovery coordinator]
  History --> Owner
  Reload[Reload, reconnect or tab change] --> Owner
  Owner -->|Only while uncertain| Status
  Status --> Owner
  Owner -->|Live| Progress[Show original question and progress]
  Owner -->|Verified complete| Answer[Show once and retire matching record]
  Owner -->|Interrupted| Draft[Offer original text and allow continuation]
  Owner -->|Effect uncertain| Receipt[Check original operation before retry]
  Owner -->|Offline or unknown| Offline[Keep drafts and reconnect automatically]
~~~

## D1–D4 delivery record

The four PRs landed serially after independent review. [PR #3816](https://github.com/Drakosfire/DungeonMindBuddy/pull/3816) separately proposes hiding saved-work options based on the last displayed turn. That row alone cannot establish whether a worker owns the request. This release leaves those exceptional controls with their existing owner.

### D1 · Establish authoritative status · [#6948](https://github.com/Drakosfire/DungeonMindBuddy/pull/6948) · `30fd042672d`

**Browser baseline on `339023b052b`.** Repeated the remount experiment with one mocked Send, two outcome reads and two history reads. The answer was visible with one retained request and the pending banner still present 3,505 ms later. A third read via Check reply cleared it. These are component measurements. No production worker failure was inferred.

**Server contract.** Use `view=status` on the authorized turn outcome read. A successful observation carries identity, revision, surface, Graph ownership and status. No transcript, evidence or retry projection is needed. Lock contention is inconclusive. An absent row is unseen. Neither permits resubmission. A terminal answer still requires exact history or receipt validation.

An unclaimed World discussion gets 60 seconds from database insertion to first claim, matching the default claim window. The same database predicate fences a late first claim, reports abandonment and releases the live-reply guard. An expired running claim cannot renew or commit under the old lease. Observing expiry leaves the durable record untouched for owner-controlled recovery. A Graph operation with uncertain effects stays with its original operation owner. Permanent deletion retires only fenced, unclaimed discussions inside its deletion transaction. The browser changes followed in D2.

**Focused evidence.** [Outcome and Graph tests](../../tests/test_saved_turn_recovery.py) cover access loss, pointer changes, lock contention, uncertain effects and exact receipts. [World discussion cases](../../tests/test_plan_jev_harness.py) inject loss before claim and before writer dispatch on both surfaces. They check late-worker exclusion, active deletion refusal, direct deletion and Trash followed by deletion after abandonment. The [claim race](../../tests/application_state/test_agent_conversation_postgres.py) covers renewal waiting through expiry and late completion after reclaim.

### D2 · Reconcile automatically · [#6950](https://github.com/Drakosfire/DungeonMindBuddy/pull/6950) · `abae7840597`

**Before release.** In signed-in Elderwyld Build, the ordinary founding question rendered first prose at 12,024.5 ms and a saved answer at 14,393 ms. One active-message refresh took 150.7 ms. Reloading the follow-up after 2.875 s left the old banner visible even when the conversation library displayed the completed answer. Manual Check reply showed that answer within 486 ms. No first-render mark survived that reload.

**Observer.** The existing composer notice stays above the message box in Build and Prep, hidden by default, wrapping at narrow widths without taking focus. Routine manual checks are removed. A matching saved message can retire delivery using the exact World key, conversation, originating surface, instance and message. Graph actions still need a saved receipt. A lost stream or remount checks lightweight status, with at most twelve consecutive checks without progress, starting after 750 ms and capped at 15 s between attempts. Offline or hidden pages pause. Connectivity, visibility and relevant storage changes resume observation. Only a deliberate Graph retry can re-enter the command owner.

**Focused checks.** The [remount case](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx#L4345) now settles from history with two running observations and one Send. Immediate and delayed receipts, [bounded offline recovery and late account responses](../../apps/live-control-ui/src/agentInteraction/worldQuestionDelivery.test.ts) and the [hosted selector](../../apps/live-control-ui/src/api/liveApi.conversationLibraryAuth.test.ts) are covered.

### D3 · Limit blocking to the affected operation · [#6953](https://github.com/Drakosfire/DungeonMindBuddy/pull/6953) · `6cff17e664e`

**Implementation.** Replace the single World slot with one record per account, World and client turn. Match the active conversation, or the exact empty pointer revision before first acceptance. After assignment, use the originating turn instance in history. Read outstanding v1 records in place and remove only matching bytes. Never retain working text. The short World lock serializes storage changes. A separate turn lock signals when a sending tab finishes or disappears. A suspended tab cannot prevent status observation past two minutes.

**Availability.** An uncertain question blocks Send in its own conversation. The GM can draft and switch conversations. An abandoned or interrupted question releases Send, leaves the text visible and restores it into an untouched composer. A verified Graph retry stays with the original conversation. Unreadable copies remain recoverable without blocking another Send.

**Evidence.** Focused delivery and mounted tests cover separate outstanding questions, first assignment, peer departure, recovery from the previous format on both surfaces, switching away from a Graph retry and returning, both saved links and preservation of newer input. Editor controls cover stale targets, empty insertion, selection and undo.

### D4 · Remove remaining duplication and qualify · [#6955](https://github.com/Drakosfire/DungeonMindBuddy/pull/6955) · `ccdb6a7ce99`

**Shared observation.** [One scheduler](../../apps/live-control-ui/src/agentInteraction/recoverySchedule.ts) replaces the unconditional three-second interval, independent history timeout loop and separate World status backoff. A healthy stream needs no recovery timer. Interrupted saved work shares a history refresh across pending operations. Automatic checks pause offline, when hidden or after twelve attempts without verified progress. A higher server revision renews the observation budget without increasing the polling rate, so worker loss after a lease renewal is covered. Focus, visibility and reconnection resume them. The manual history check and its focus transfer are removed.

**Boundaries.** Saved Build work, Prep edits and Run turns retain their distinct request records and exact basis checks. Their retry authority depends on document revision, authored references or admitted session edition and audience. A World discussion can settle by exact message correlation. A Graph command must still prove the original operation. Neither observation route posts a message or edits a page.

**Terminal cleanup.** Twelve older cases failed with the previous timers as well. The checks now exercise automatic retention after disconnect and the actual retry copy. Verified successful replies remove the matching copy under the existing lock. Wrong content, scene, edition, conversation or overwritten bytes cannot authorize removal. Failed turns retain their original text.

**Remount comparison.** With the same two running reads, two history reads and one Send as the baseline, a fresh question could be submitted 21 ms after the saved answer was observed. After 3.5 s no pending record, banner or extra request appeared. This mounted measurement includes entering the next question. The original still required a manual check at 3.5 s.

**Controls.** 108 focused frontend cases and both TypeScript projects passed. 55 targeted backend cases passed on an isolated database, including ordinary governed discussion, anchored and first-save actions, Graph delivery and exact session edition checks. The owned database was removed. Some mounted cases emitted React test timing warnings. All assertions passed.

**Graph commitment.** Four [native Graph checks](../../tests/test_native_graph_explorer.py#L1760) passed with disposable data. The test deliberately discarded the successful commit response. Re-entering with the original operation returned the exact receipt, one new node and one relationship. A further replay left the Graph unchanged. A stale connection left no orphan. Mounted Build and Prep controls verified both links and held retry authority in the original conversation. No production Graph edits were needed. D1 covers process loss and claim fencing separately.

## Production qualification · 2026-12-13

[Published image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49141344610) · [Deployment and readiness](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49141598685/attempts/3) · `ccdb6a7ce99`. Two runners timed out connecting before staging. The third activated the same pinned image. Public readiness and signed-out authentication passed.

### Browser measurements

Signed-in Elderwyld, one ordinary founding-airship question per row. Browser marks are milliseconds from Send to DOM render before paint. Each run showed one answer and one active-message refresh.

| Surface | First prose | Validated | Saved | Refresh | Validation to saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build before | 12,024.5 | 14,238 | 14,393 | 150.7 | 155 |
| Build after | 15,376 | 18,086.5 | 18,326.2 | 235.4 | 239.7 |
| Prep after | 12,122 | 14,751.5 | 14,944.8 | 189.7 | 193.3 |

The Build sample was 3.35 s slower to first prose. Context readiness also moved from 9.41 s to 12.10 s. Single live samples do not isolate the cause. The controls showed zero recovery status calls on healthy sends. The browser report does not expose every transport read or a precise composer-unlock mark across reload. The matched remount test above measures Send availability directly.

### Interrupted conversations

- **Build.** Repeated the original follow-up about the buried temple and crystal. Reloaded 3.36 s after Send. While the answer was pending, typed another idea. By 24.3 s from Send the cited answer was present once, the notice was gone and Send was enabled with the new draft intact. No manual check.
- **Adventure Prep.** Sent from a blank Plan. A second Build tab received the same answer. Reloaded the next turn 9.24 s into delivery while only part of the second paragraph was visible. By 16 s the finished answer appeared once with three citations and a usable composer. The page stayed blank.
- **Cross-surface.** Returned to Build in the Prep conversation. Reloaded during visible Graph traversal at 4.25 s. Typed a new idea while recovering, switched to the other test chat and verified Send was available. Returned to the saved answer. After another reload both surfaces showed exactly three questions and three answers. The opened evidence matched the founding and council passages in *The City of Mirathorn*. The citation control identified the full document.
- **Play.** Start Play was disabled on the blank Plan and enabled on a saved test Plan. Returned to the blank Plan without starting or mutating a shared Run. Focused Run controls exercised the original edition, changed scene, wrong edition, interrupted turns and authorized history. Four [player refusal checks](../../tests/test_agent_build_surface_context.py#L131) also passed for transcript, trace and recovery access. No live worker was killed.
- **Layout.** At 1,366 and 390 CSS pixels the input and Send were distinct and legible. The narrow recovery notice fit above the focused draft without covering it. On a long narrow transcript the composer could sit below the viewport until focused. Reset the browser viewport after the check.

### Trace limits and follow-up

Each released turn had one final provider response and one validated reply in the trace. No automatic resend or duplicate answer was observed. The separate governance question took 71.5 s to validation, with 94,306 input tokens in the final provider call. Inspect this separately from delivery recovery. Retrieval policy, Live Activity and cross-document editing are unchanged.

Reported provider input/output tokens across stages were 38,062/8,368 and 35,044/7,829 before release. After release Build used 38,024/8,591 and 34,728/7,831. Prep used 38,091/8,525 and 36,256/8,438. The cross-surface governance turn used 126,981/7,391. Costs were unavailable.

**Cleanup.** Permanently deleted the three Elderwyld test conversations from this run (D1 Build 0959, D4 Build 1040 and D4 Prep 1043), covering seven turns. Buddy reported three deleted, zero failed and zero skipped. After reloading the signed-in workspace, none of the three appeared in Recent or Trash. No other conversations, pages, Runs or Graph records were selected.
