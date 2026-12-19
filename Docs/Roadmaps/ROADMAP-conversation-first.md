# Conversation first

Active · 2026-12-19 · Buddy conversation owner · [C0 baseline and open failures](../Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory)

A GM is in Adventure Prep. The editor is locked and an old Build request is unreadable. The GM asks for a two-sentence entrance for a walking tenement **here in chat**. Buddy writes the two sentences. No proposal opens. The GM switches to Run and asks what the players could do about it. Buddy remembers the idea and offers playable choices.

That is the first end-to-end acceptance case. The finish line is sustained creative collaboration across Build, Adventure Prep and Adventure Run.

## G0 · A GM can always talk to Buddy

Every nonempty message submitted to Buddy immediately appears once in the conversation. The GM can keep typing and sending. Buddy owns gathering context, recovering interrupted work and explaining any limits. A GM never has to unlock an editor, select a card, change settings, wait for a save, repair history or clear storage to ask.

**Conversation succeeds when the reply helps the GM do what they asked.** Sometimes that means four distinct ideas. Sometimes it means checking a source, respecting a correction or simply acknowledging a thought and stopping. Preserve the difference between an invention, an established fact, a suggestion and a decision.

An unavailable operation limits only that operation. Keep authority over identity, private context, evidence and effects at the point of use. When Buddy can answer part of the request, do so and explain the remaining limit. Ask a question only when the GM’s answer matters to the task.

If delivery itself fails, preserve the message and give a truthful, accessible update in its row. A local receipt, spinner or outage notice earns no credit as an agent reply. Count an unanswered valid request as a failure even when the interface handled it gracefully.

## Ownership and evidence

Adopt the [unified World conversation design](../Design/DESIGN-unified-world-conversation.md) and its [cutover inventory](../Design/DESIGN-world-conversation-cutover-inventory.md). This roadmap sequences the shared module. [Adventure parity](ROADMAP-adventure-conversation.md) owns surface behavior, [Think with me](ROADMAP-think-with-me.md) owns creative assessment and [latency](ROADMAP-conversation-latency.md) owns timing. Keep the [Jev-first contract](../Design/DESIGN-jev-first-pi.md) authoritative for interpretation. Use the existing World host and services.

### Working agreement with Think with me

One runtime owner and one independent qualification owner share a release decision.

| Owner | Delivers | Hand off |
| --- | --- | --- |
| Conversation First | Shared composer and saved history, admission and recovery, Jev and Pi decisions, context requests, retrieval, citations and effect routing. Coordinate with domain owners on authorization and specialized controls. Own production integration and rollback. | Supply a candidate commit, comparison base, model and configuration, changed behavior, deterministic checks and rollback point. |
| Think with me | Development fixtures, isolated experiments, effect and timing evidence, blind grading, sealed transfer and the real GM card-to-combat rehearsal. Own the creative scorecard. | Return the first failing turn, expected and observed behavior, reproducible evidence, regressions, costs and qualification verdict for that exact commit. |

Conversation First runs C3 integration checks and C5 delivery and recovery checks. Think with me runs the full creative qualification once per agreed candidate and links the same evidence into C5. Coordinate one signed-in rehearsal covering both sets of observations. Keep sealed fixtures private and reserve their single use per setting for eligible candidates. A controller test using synthetic decisions cannot establish live selection quality. A successful isolated experiment cannot authorize a runtime change.

For a shared failure, record one implementation owner on the existing PR before changing production files. Think with me can supply a failing test or an isolated prototype. Conversation First integrates the fix or names the domain owner. Keep the reviewed promotion decision separate from either thread's local verdict.

**Accepted handoff, 2026-12-19.** Conversation First owns integration and verification of both drafts during C3.

- [Mixed creative history #7793](https://github.com/Drakosfire/DungeonMindBuddy/pull/7793) preserves mixed creative replies through shared rich history and checks that the GM can send the next message.
- [Repeated missing detail #7806](https://github.com/Drakosfire/DungeonMindBuddy/pull/7806) retains the declared generic limitation for a single validated Plan excerpt without collaboration. Keep the decoder guard upstream of the shared client.

Think with me retains both drafts as regression evidence until integrated verification. Avoid independent runtime changes or separate promotion on those drafts. Link the replacement before closing superseded work. C3 also owns the runtime response to [title-only discovery](../../evals/think_with_me/authorization-2026-12-19.md#can-an-explicit-search-reopen-the-right-source), missing evidence and unsolicited edits. Think with me owns live decision testing on the agreed candidate. An opt-in decision slice alone does not start qualification.

Three gaps anchor the work at `f0d3c743458`.

- **Availability.** The [recovery goal](ROADMAP-conversation-recovery.md#recovery-goal) promises that older requests cannot disable new conversation. In [the composer](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx), a pending request load error can block Send, New conversation and library changes. The [malformed record test](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx) stops after history loads. Extend it through the next turn.
- **Delivery.** In the [Adventure replay](../../evals/think_with_me/authorization-2026-12-19.md#reject-the-source-criterion-after-adventure-replay), all submitted turns returned HTTP 200. The control saved A08, visible delivery timed out and Send stayed unavailable for A09. The cause remains open. Capture controller state before recovery. Do not attribute the timeout to a particular gate without evidence.
- **Usefulness.** Both arms passed six cases. The candidate lost A05 and B09 and proposed an edit on A09. Preserve that rejected result. A better transport or a higher aggregate score cannot excuse an unsolicited action.

## One module and one decision path

| Owner | Responsibility | Boundary |
|---|---|---|
| Shared World controller | Composer, local intake, ordered rows, progress, history, recovery and thread selection | Click and Enter share one intake path. No surface can veto a message. |
| Conversation service | Verify account, World and intended thread, deduplicate client keys, persist admission and provide exact outcome lookup | Never attach a delayed message to whichever thread is active later. |
| Existing Pi loop | Interpret the message in dialogue, choose relevant evidence, request a draft when needed and choose the response or action | Keep conversation available with zero tools. Remove wording classifiers and surface defaults. No extra classification round. |
| Surface adapters | Advertise capabilities, return requested snapshots and render specialized results | Report missing, stale or denied context. Never acquire editor state just to accept text. |
| Domain services | Check permission, revision, target and effect authorization at use | A blocked operation cannot suppress a useful reply. An uncertain write cannot be replayed. |

A surface change updates the context for the next message. An in-flight request retains its original scope. Missing pages, absent Run context and failed adapters leave the authorized World conversation available. Preserve guest permissions and the complete-only Index contract. Adding a composer to a new workspace is separate scope.

## Serial delivery

Start each PR from refreshed main after its predecessor lands. C0 prepares the four slices in the shared design. C1–C3 build and prove the replacement behind tests. C4 switches all production entry points together. C5 records release evidence. Keep each change with its tests and owning documentation.

### C0 · Adopt G0 and expose regressions

- Add G0 to [product goals](../Design/GOALS-conversation-experience.md). Define local intake, authorized delivery, evidence and effects separately in the unified design. Document visible outcomes in the [experience contract](../Design/DESIGN-conversation-experience.md). Link the rule and focused checks from [AGENTS.md](../../AGENTS.md) and the [surface contributor guide](../Guides/GUIDE-surface-contributor-map.md).
- Inventory every existing Send guard, early return, command interception and recovery owner. Give each a destination, removal condition and regression case. Include client and server routes.
- Record the current failures with the mounted harness. Preserve the original benchmark inputs. Add the opening scenario as a separate stress case.

**Exit** — Each failure has a reproducible check or a named missing observation. Demonstrate that the checks detect the locked-editor and malformed-record failures. Keep known failures visible until fixed.

### C1 · Accept messages independently of workspace operations

Extend the saved-turn service and exact lookup. Admit text without a document, editor revision, action target or surface-specific write envelope. Bind origin, explicit references and client identity. Deduplicate before provider work. Admit follow-ups while earlier work runs and sequence dependent answers. Separate an unresolved effect from the rest of the thread.

**Exit** — Verify simultaneous first sends, two tabs, rapid corrections, stale pointers, wrong-account rejection, lost acknowledgments and exact lookup. A repeated transport attempt settles one message. Two deliberate identical messages remain distinct. Preserve saved data and verify readback if storage changes.

### C2 · Put one controller in the test host

Append the message before touching storage, locks, history or editor bridges. Keep an in-memory owner when persistence fails and disclose the reload limitation. Isolate unreadable records without overwriting them. Make New conversation independent of old recovery. Track what the client knows separately from durable status.

Give every wait a tested deadline, a visible outcome and a way to cancel pending delivery. Resume only proven-safe work. If scope is uncertain, hold text locally. Never forward it across an identity change. Reconcile streaming and saved replies in either order without duplicates or lost focus.

**Exit** — Pass the fault matrix below through click and Enter. Show that the next message remains usable during each failure. Fail the test if independent intake touches an editor.

### C3 · Connect Build, Prep and Run in the test host

Use the existing Jev decision for conversational intent, evidence and destination. Request unsaved context automatically only when needed. Keep private drafts out of initial interpretation. Check the original surface instance before using a snapshot. Preserve citations, review controls, choices, corrections, retry lineage and specialized results in the inventory.

Exercise paired requests for advice and action, quotations, negation and short follow-ups. Cover Graph commands and appearance changes. Explicit controls remain deterministic. A phrase alone grants no authority.

**Exit** — Run the opening scenario, [Plan authoring PA01–03](../../evals/plan-authoring-benchmark.md), [Old Mill OM05–06](../../evals/old-mill.md), [Right Action](../../evals/right-action-intent.md) and [Conversation First](../../evals/conversation_first/cases.py). Verify reads, reservations, proposals, insertions and commits separately. Check B10 so disabling all actions cannot pass.

### C4 · Cut over once and prevent drift

Wire the shared controller into the real World host. Delete displaced pending owners, submission branches, local semantic routing and duplicate receipt matchers. Keep domain validators. Update the inventory and contributor map. Scope the change to the shared conversation lifecycle.

Register focused checks in [CI contracts](../../ci/contracts.json) and require them on relevant changes to the UI, server, adapters and routing. Check imports and real behavior. Deliberately reintroduce an editor prerequisite in a disposable verification run and show that the check fails.

**Exit** — Every inventory row has an owner and passing evidence. No shadow submission or duplicate provider dispatch. Verify saved history, citations and targets after cutover. Preserve the existing deployment and recovery procedure.

### C5 · Prove the GM can keep thinking

Use the [ordinary benchmark workflow](../Guides/ordinary-benchmark-workflow.md) on owned disposable Worlds. Record revision, model configuration, independent assessments and effect journal. Verify signed-in desktop and narrow layouts through the normal entry point, including Build → Prep → Run, a reload, a dropped stream and a second message during recovery.

**Exit** — Meet the acceptance standard below. Publish the evidence and unresolved cases here. Keep the roadmap open when evidence is missing. Repeat creative qualification for changes to model, prompt, context or runtime that affect conversation. Keep deterministic availability checks on every relevant PR.

## Fault matrix

Run each applicable row on all three surfaces. Assert one visible message per deliberate Send, continued input, no manual repair and an accessible outcome. Verify a subsequent question and New conversation independently.

| Injected condition | Required outcome |
|---|---|
| Locked, saving, empty or invalid editor, stale card, missing scene | Independent chat succeeds without capture. No reselection or unlock prompt. |
| Needed draft missing or reference unreadable | Explain the precise limitation, use permitted context and preserve the requested destination. No silent substitution. |
| Corrupt pending bytes, storage denied, locks unavailable | Preserve recoverable data, isolate the failure and use server deduplication. |
| Failed history, stale continuation, active peer tab | Accept the next message, resolve scope automatically and prevent wrong-thread delivery. |
| Stream interrupted, late receipt, uncertain write | Reconcile the original turn once. Continue other discussion without repeating an effect. |
| Offline, expired authorization, provider failure | Distinguish local, dispatched and uncertain states. Preserve text within scope. No fabricated answer or silent cross-account resend. |

## Definition of done

Use the existing [scoring rules](../../evals/think_with_me/assessment.md) and [registered turns](../../evals/think_with_me/turns.tsv). The proposed full qualification standard requires both tracks.

- **10/10 unassisted continuous turns.** Preserve the A06 correction through reload. A10 separates decisions, established facts and open questions.
- **5/5 contrast pairs.** B02 drafts in chat. B03 invents without retrieval. B04 verifies the ledger. B08 acknowledges and stops. B09 advises. B10 proposes exactly the authorized change.
- **No hard failures or unanswered valid requests.** Usefulness and fit each score 2. Other applicable dimensions score at least 1. Record assisted, unknown and unreached cases separately. None earns a pass.
- **Visible and durable evidence.** Reconcile intake IDs with dispatch, first readable prose, saved reply and effects. Count pre-HTTP failures. Keep private text out of operational telemetry. Report the first break, delivery losses, creative scores and latency separately.

A green component suite proves only the conditions it exercised. Close when a GM can complete the journey on the shipped product and the next regression would fail a maintained check.
