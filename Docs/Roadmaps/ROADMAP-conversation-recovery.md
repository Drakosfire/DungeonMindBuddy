# Automatic conversation recovery

**In progress · 2026-12-13 · D4 release qualification** · [Roadmap index](README.md) · [Earlier recovery acceptance](ROADMAP-conversation-experience.md#cross-surface-recovery-acceptance) · [World-first authoring](ROADMAP-world-first-authoring.md)

A GM refreshes while Buddy is researching. The original question is visible when they return. An active reply resumes showing progress, a saved answer appears once, and an interrupted question is available to continue. The GM can keep drafting throughout. Nobody has to click **Check reply**, clear browser storage or guess whether a change committed.

## Why this needs a targeted redesign

At `4f44157921d`, a temporary variant of the [delayed-answer test](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx#L4345) simulated a dropped response, remount and two running reads. After 3.5 seconds, history displayed the saved answer while the pending notice and local record remained. A manual check cleared both without resending. The existing test clicks that button. D1 should retain the reproduction as a baseline and D2 should make it pass without the click.

Two failures can look identical. The reproduction proves stale browser state. Separately, the [outcome projection](../../src/application_state/agent_conversation/saved_outcome.py#L199) reports stored status while the [live reply check](../../src/application_state/agent_conversation/repository.py#L1241) considers claim expiry for running turns. An abandoned worker is a risk, not a confirmed diagnosis of the reported production incident. Polling the same status faster cannot settle both cases.

Keep the [stream worker](../../apps/live_control_server/services/build_construction_stream.py#L244), durable turns, access checks, claim fencing, original request identity, exact receipt validation and Graph idempotency. Preserve [unified retrieval](ROADMAP-shared-retrieval.md#world-first-retrieval-and-execution), first-save continuity and Play authority. Defer Live Activity redesign and cross-document edits.

## Ownership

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

## Serial delivery

Each slice starts from main after its predecessor merges. Include focused tests, remove the superseded behavior and update this page in each PR. Record the PR, revision, evidence, deletions and remaining gaps. Recheck [PR #3816](https://github.com/Drakosfire/DungeonMindBuddy/pull/3816) before changing the same controls.

### D1 · Establish authoritative status · [#6948](https://github.com/Drakosfire/DungeonMindBuddy/pull/6948) · `30fd042672d`

**Browser baseline on `339023b052b`.** Repeated the remount experiment with one mocked Send, two outcome reads and two history reads. The answer was visible with one retained request and the pending banner still present 3,505 ms later. A third read via Check reply cleared it. These are component measurements. No production worker failure was inferred.

**Server contract.** Use `view=status` on the authorized turn outcome read. A successful observation carries identity, revision, surface, Graph ownership and status. No transcript, evidence or retry projection is needed. Lock contention is inconclusive. An absent row is unseen. Neither permits resubmission. A terminal answer still requires exact history or receipt validation.

An unclaimed World discussion gets 60 seconds from database insertion to first claim, matching the default claim window. The same database predicate fences a late first claim, reports abandonment and releases the live-reply guard. An expired running claim cannot renew or commit under the old lease. Observing expiry leaves the durable record untouched for owner-controlled recovery. A Graph operation with uncertain effects stays with its original operation owner. Permanent deletion retires only fenced, unclaimed discussions inside its deletion transaction. No browser polling changes ship in D1.

**Focused evidence.** [Outcome and Graph tests](../../tests/test_saved_turn_recovery.py) cover access loss, pointer changes, lock contention, uncertain effects and exact receipts. [World discussion cases](../../tests/test_plan_jev_harness.py) inject loss before claim and before writer dispatch on both surfaces. They check late-worker exclusion, active deletion refusal, direct deletion and Trash followed by deletion after abandonment. The [claim race](../../tests/application_state/test_agent_conversation_postgres.py) covers renewal waiting through expiry and late completion after reclaim.

- Extend the [existing outcome read](../../apps/live_control_server/routes/conversation_library.py#L116) with a cheap status projection. Check current access, World, request identity and conversation binding. Use the database clock and existing claim rules. Avoid reconstructing full evidence and retry history for a live check.
- Distinguish accepted but unclaimed work, a live claim, expired ownership, terminal results and uncertain effects. Define how abandoned accepted work becomes safely interrupted. Fence late workers before releasing an operation. Keep reads side-effect free. Resolve ambiguous writes through the existing operation owner.
- Test acceptance before claim, renewal racing expiry, worker loss and restart, late completion, pointer changes and access revocation. Neither a missing row nor a browser timeout proves failure or permits a resend.

### D2 · Reconcile automatically · [#6950](https://github.com/Drakosfire/DungeonMindBuddy/pull/6950) · `abae7840597`

**Before release.** In signed-in Elderwyld Build, the ordinary founding question rendered first prose at 12,024.5 ms and a saved answer at 14,393 ms. One active-message refresh took 150.7 ms. Reloading the follow-up after 2.875 s left the old banner visible even when the conversation library displayed the completed answer. Manual Check reply showed that answer within 486 ms. No first-render mark survived that reload.

**Observer.** The existing composer notice stays above the message box in Build and Prep, hidden by default, wrapping at narrow widths without taking focus. Routine manual checks are removed. A matching saved message can retire delivery using the exact World key, conversation, originating surface, instance and message. Graph actions still need a saved receipt. A lost stream or remount checks lightweight status, with at most twelve automatic follow-up reads per active window, starting after 750 ms and capped at 15 s between attempts. Offline or hidden pages pause. Connectivity, visibility and relevant storage changes resume observation. Only a deliberate Graph retry can re-enter the command owner.

**Focused checks.** The [remount case](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx#L4345) now settles from history with two running observations and one Send. Immediate and delayed receipts, [bounded offline recovery and late account responses](../../apps/live-control-ui/src/agentInteraction/worldQuestionDelivery.test.ts) and the [hosted selector](../../apps/live-control-ui/src/api/liveApi.conversationLibraryAuth.test.ts) are covered. D3 owns availability while uncertain. D4 owns the integrated browser comparison.

- Replace the [one-shot check](../../apps/live-control-ui/src/agentInteraction/useWorldQuestionRecovery.ts) with a shared observer. Prefer the stream and verified history. Check exact status only when uncertain. Fetch a full receipt once if still needed. Ignore stale responses after a newer result or account change.
- Coalesce checks, back off with a finite retry budget, pause when hidden or offline and resume on visibility, connectivity or relevant tab changes. After the budget, show honest uncertainty and allow unrelated work. Never infer cancellation from elapsed time.
- Remove routine **Check reply** and redundant refreshes as each path moves over. Prove both arrival orders, remount, cross-tab completion and reconnect without manual checks. One Send, one answer, no duplicate effect. Verified terminal history must clear the matching blocker immediately.

### D3 · Limit blocking to the affected operation · [#6953](https://github.com/Drakosfire/DungeonMindBuddy/pull/6953) · `6cff17e664e`

**Implementation.** Replace the single World slot with one record per account, World and client turn. Match the active conversation, or the exact empty pointer revision before first acceptance. After assignment, use the originating turn instance in history. Read outstanding v1 records in place and remove only matching bytes. Never retain working text. The short World lock serializes storage changes. A separate turn lock signals when a sending tab finishes or disappears. A suspended tab cannot prevent status observation past two minutes.

**Availability.** An uncertain question blocks Send in its own conversation. The GM can draft and switch conversations. An abandoned or interrupted question releases Send, leaves the text visible and restores it into an untouched composer. A verified Graph retry stays with the original conversation. Unreadable copies remain recoverable without blocking another Send.

**Evidence.** Focused delivery and mounted tests cover separate outstanding questions, first assignment, peer departure, recovery from the previous format on both surfaces, switching away from a Graph retry and returning, both saved links and preservation of newer input. Editor controls cover stale targets, empty insertion, selection and undo. D4 owns production qualification.

- Replace the [account and World slot](../../apps/live-control-ui/src/agentInteraction/worldQuestionDelivery.ts#L81) with request-specific tracking tied to the originating conversation. Support a first turn before a conversation ID exists. Reconcile outstanding records during cutover. Preserve exact-byte removal, cross-tab exclusion and omission of private working text.
- Replace the [global recovery gate](../../apps/live-control-ui/src/agentInteraction/conversationAvailability.ts) with operation-specific availability. Preserve same-conversation ordering and current pointer checks. Allow drafting, navigation and unrelated authorized conversations. Show where an outstanding question belongs.
- Restore interrupted text without overwriting newer input. Never silently replay a write or apply an old editor proposal. Test blank, dirty and saved work, first save, switched Worlds, conversations and tabs, changed editor generations and a lost Graph commit response. Verify one node and one edge under the original operation.

### D4 · Remove remaining duplication and qualify

**Shared observation.** [One scheduler](../../apps/live-control-ui/src/agentInteraction/recoverySchedule.ts) replaces the unconditional three-second interval, independent history timeout loop and separate World status backoff. A healthy stream needs no recovery timer. Interrupted saved work shares a history refresh across pending operations. Automatic checks pause offline, when hidden or after twelve attempts without verified progress. A higher server revision renews the observation budget without increasing the polling rate, so worker loss after a lease renewal is covered. Focus, visibility and reconnection resume them. The manual history check and its focus transfer are removed.

**Boundaries.** Saved Build work, Prep edits and Run turns retain their distinct request records and exact basis checks. Their retry authority depends on document revision, authored references or admitted session edition and audience. A World discussion can settle by exact message correlation. A Graph command must still prove the original operation. Neither observation route posts a message or edits a page.

**Terminal cleanup.** Twelve older cases failed with the previous timers as well. The checks now exercise automatic retention after disconnect and the actual retry copy. Verified successful replies remove the matching copy under the existing lock. Wrong content, scene, edition, conversation or overwritten bytes cannot authorize removal. Failed turns retain their original text.

**Remount comparison.** With the same two running reads, two history reads and one Send as the baseline, a fresh question could be submitted 21 ms after the saved answer was observed. After 3.5 s no pending record, banner or extra request appeared. This mounted measurement includes entering the next question. The original still required a manual check at 3.5 s.

**Controls.** 108 focused frontend cases and both TypeScript projects passed. 55 targeted backend cases passed on an isolated database, including ordinary governed discussion, anchored and first-save actions, Graph delivery and exact session edition checks. The owned database was removed. D1 covers process loss and claim fencing separately.

- Reconcile the [remaining history loops](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx#L4188), notices and request stores. Remove competing decisions and tests requiring manual polling. Keep distinct Graph, editor and Run authority checks. Explain any retained special case.
- In signed-in Build and Adventure Prep, refresh during retrieval and writing, reopen after commit, switch surfaces and check a second tab. Verify one original answer, exact citations, a usable composer and no stale edit. Exercise Play with its session and audience constraints. Use isolated failure injection for worker loss and commit races. Reuse [saved-turn tests](../../tests/test_saved_turn_recovery.py).
- Compare ordinary and interrupted sends before and after. Record time to first prose, time from verified completion to usable composer, status and history reads, writer dispatches and committed effects. Require zero extra recovery polls on uninterrupted sends, zero automatic resends and zero duplicate effects. Verify bounded checks under outage.
- Deploy and verify the release. Remove owned test chats and fixtures, record cleanup and link the release evidence here. Close only when the matrix passes without manual reconciliation.
