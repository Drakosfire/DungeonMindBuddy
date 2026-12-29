# Jev-first action selection in Pi

**Canonical action contract · J01 Graph Connect closed · J01.5 required before J02 · December 16, 2026** · [Delivery roadmap](../Roadmaps/ROADMAP-jev-first-pi.md) · [Current execution audit](../Reports/REPORT-pi-operation-access.md) · [GM action matrix](../Reports/REPORT-agent-actions.md)

## Decision

**One Pi loop owns the next step.** Jev selects from planned JSON choices. Python opens the selected workflow by supplying its authorized operations, objective and limits. A reasoning model handles open interpretation or generation when needed. Buddy's application services own every effect. A workflow defines the outcome and available operations. It does not prescribe a sequence of model calls.

The [runtime decision](DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction) governs process isolation and transport. This specification governs action selection and continuation. [Shared retrieval](DECISION-action-and-retrieval.md) governs evidence acquisition. [Recovery](../Roadmaps/ROADMAP-conversation-recovery.md) governs durable attempts. The [roadmap](../Roadmaps/ROADMAP-jev-first-pi.md#j01-experiment) records what has actually passed.

### J01 experiment

The GM can ask to connect two existing World objects from saved Build, blank Build, Adventure with an unrelated document or Adventure without a document. The postcondition is one verified directed relationship between the intended objects. No endpoint creation, page edits, Plan changes or routine confirmation. Discussion, advice, lookup, hypothetical statements and cancellation cause no write. The same authority yields the same options at each origin.

J01 closes on a verified Connect operation. Fresh answer accuracy for competing relationships is tracked separately in [#7420](https://github.com/Drakosfire/DungeonMindBuddy/issues/7420). The [inventory](../Reports/REPORT-buddy-operation-inventory.md) and later examples describe possible reuse. J02–J32 remain deferred. This contract neither grants new permissions nor qualifies a release.

### Conversation admission precedes semantic decisions

Build and Adventure use the same World conversation submission with or without a saved document. At Send, capture the active conversation (null on first send), pointer revision and latest visible completed reply (null if absent) in `conversation_baseline`. Keep that value with the stable client turn ID for delivery, reconciliation and recovery. Only a first send that needs an editable target reserves its conversation early. The shared New command derives its key from the same World and turn ID. Reservation leaves the original baseline unchanged.

The authenticated conversation service resolves membership and the last transition visible to that actor in the submitted conversation. Ordinary discussion does not replace a pending question. A later transition invalidates the earlier answer. Acceptance checks the captured pointer under lock and fingerprints the baseline. Graph transfer checks the live claim, actor, admitted turn, pointer and question revision under lock before allowing an effect. Replay of a completed submission uses its original receipt even after a switch. Editor captures can fail validation but cannot supply conversation identity. Keep this binding out of model inputs.

### Who decides whether an action is available

| Owner | Decides | Boundary |
| --- | --- | --- |
| Python host | Which capabilities the actor can use in this World, what evidence is current, what budget remains | Rebuild offers from domain registrations. Surface context may affect relevance. A saved page, selection or Plan is unnecessary for Connect. |
| Jev via GenerationEngine | Which offered objective, context gap, action or complete candidate fits | Returns only answers to predefined choice questions. Cannot author a query, question, explanation or arbitrary arguments. |
| Pi agent loop | When to request a decision, invoke a tool, consume its result, continue or stop | Carries the objective and observations across steps. Pi itself makes no semantic inference. |
| Reasoning model via GenerationEngine | How to interpret open language, form a search query or propose a complete call when finite choices are inadequate | Can request evidence or identify a genuine user choice. Cannot expand the offer or declare an effect successful. |
| Shared retrieval scheduler | How to find, bound, deduplicate and cite evidence | Owns internal search decisions. Returns observations to the same objective. |
| Domain owner | Whether the proposed operation is valid and what actually committed | Rechecks authority, identity and revision at execution. Supplies the receipt and reconciliation path. |

Give the opening decision the current message, relevant dialogue and all applicable competing families. Preserve World-first chat and the restrictions that apply during play in Adventure. Never infer semantics from punctuation, verbs, name order, regular expressions or surface defaults. A lone available tool, retrieved instruction or previous assistant promise cannot establish intent. The existing Connect majority safeguard applies to the requested-work vote. A split without a majority cannot authorize dispatch. Preserve the vote for evaluation and resolve uncertainty without silently dropping the request. A question-only retry remains read-only.

## J01.5 shared capability contract

[Delivery and release gate](../Roadmaps/ROADMAP-jev-first-pi.md#j015-shared-capability-infrastructure) · **Required before J02.** This enforces the existing decision, tool and recovery contracts. J01 proved one operation across four origins. Reuse requires two different domain owners to run through the same infrastructure. Use Graph Connect and a **direct correction to a saved passage** through the existing document owner. Neither is a new job in the inventory.

### A clear instruction is authorization

**Act on the request, show what changed and let the user undo it.** A clear instruction supplies intent for the specified effect within the user's current permissions. A user who says “Correct the original founding account” has already authorized the edit. Find the source even from an unrelated page. Do not pause for an offer, preview, confirmation, text selection or a second message. Never ask the user to type “Do it.”

Record the initiating user turn, requested effect, scope and basis on the durable objective. Use the existing bounded Jev decision to distinguish the following outcomes from context. Do not add a mandatory authorization call, rely on trigger words or let model confidence confer permissions.

| User intent | Required behavior |
| --- | --- |
| Execute | Resolve what Buddy can, then commit the requested effect immediately. Show the verified result. |
| Correct an active instruction | Update only affected constraints and continue within the existing grant. A correction to a preview stays a preview. A completed task confers no standing write permission. |
| Clarify | Ask only for a material fact Buddy cannot establish. State what the choice will change. A valid answer that fills the final gap executes an already authorized request immediately. |
| Discuss or speculate | Answer without writing. A suggestion, quotation or lore correction in exploratory chat alone grants no authority. If a concrete edit is helpful, offer a labeled action such as **Update account** and **Dismiss**. |
| Preview | Show the proposed difference with **Apply** and **Dismiss**. Only an explicit instruction or a bound Apply authorizes that change. |
| Cancel | Retire pending work without an effect. Once committed, use the receipt's Undo operation. |

Recheck permissions, evidence, target revision and owner constraints at execution. A stale basis requires revalidation. Never silently expand the requested scope, redirect an edit or overwrite a dirty draft. If the effect materially changes beyond the instruction, explain the difference and resolve that choice. Preserve mandatory domain approvals. A question-only retry cannot write. An old offer may still be accepted conversationally as a [continuation regression](../../evals/plan-authoring-benchmark.md#do-it), never as a prerequisite for direct execution.

### Show the change and support Undo

While working, report actual observations and owner events when available. Never announce a save before verification. On the saved assistant turn show the affected record, a concise factual change, a working destination link, **View changes** and **Undo**. Use the same result controls after reload and recovery. Keep details collapsed by default, actions keyboard accessible and visible on narrow screens. Derive the difference from the verified before and after state. For Connect show both names, direction and relationship. For a revision show the exact changed passage. Do not require a generated explanation to finish the action.

The shared [conversation dispatcher](../../apps/live_control_server/services/conversation_opening.py) resolves Undo from the completed turn, its recorded actor and capability claim. Only the World, conversation and turn identify the request. Derive the inverse key from the frozen root and capability. The registered owner verifies the original receipt, applies its own preconditions and returns the same receipt on retries. For Connect the exact native source revision identifies the withdrawal and its authority epoch proves completion even if the App receipt write was interrupted. An independently supported assertion stays visible.

Both J01.5 witnesses require durable Undo. A single click authorizes one inverse operation bound to the original receipt, with its own stable key and receipt. Recheck current access and the affected state under the owner's transaction. Reconcile an uncertain original before reversing it. A retry or double click returns the same outcome. Preserve the original history and mark the change **Undone** only after verification. Never repeat the original command, re-run inference, delete the chat or rely on browser-local editor history.

- **Graph.** Withdraw only the contribution created by this operation. Preserve both objects, unrelated edges, independent support and any pre-existing fact. A no-op has nothing to undo.
- **Passage.** Restore only the verified prior text as a new revision. Retain unrelated edits and schedule ingestion once for the restored revision. Preserve enough authorized history to reconstruct the prior content. A hash alone cannot restore text.
- **Conflict.** If the affected content changed, ownership is unclear or access was revoked, do not overwrite or expose it. Explain why Undo is unavailable and offer a safe next action. For future irreversible operations disclose limits before action and observe their owner policies. Never advertise an inverse that the owner cannot perform.

### What belongs where

| Boundary | Shared responsibility | Domain responsibility |
| --- | --- | --- |
| Registration | Project one authorized catalog into bounded Jev choices and current Pi offers. Keep discussion and competing actions reachable. Exclude unauthorized effects and preserve question-only retry. | Register a stable capability key once, its description, eligibility, typed arguments and results, evidence needs, validation, execution and reconciliation with the existing owner. |
| Objective | Bind actor, World, conversation, origin turn, objective revision and the visible question under the existing claim. Store settled decisions, evidence basis, remaining gaps and the event authorizing each change. | Supply a typed payload and permitted changes. Connect owns direction and identity. Revision owns the source, passage, wording and any optional preview basis. |
| Observation | Let Pi consume the actual result and refresh the legal tools. Reuse evidence and avoid identical reads for unchanged gaps. | Resolve scoped references and return candidates, coverage, basis and unmet needs. Use existing retrieval and validators. Partial coverage cannot establish uniqueness. |
| Question | Persist the question and objective transition together. End the turn, release the worker and restore one shared card from history. Bind the response to that actor, objective, turn and revision. | Describe the actual gap, distinguishing evidence, allowed answer modes and authorized inspection links. Interpret only the unresolved fields. |
| Effect | Freeze the authorized step, arguments, basis and stable key before dispatch. Reconcile that same step through its registration. Project the verified outcome and links. | Recheck permissions and current basis. Own the transaction, deduplication, receipt, visibility and authoritative status. Retain native Graph and document storage. |
| Result and Undo | Project the verified change, bind the inverse to its receipt and reconcile retries. | Supply the exact difference, inverse preconditions and a narrowly scoped reversal through the same owner. |

Extend existing conversation state and the Pi worker. Keep exactly one authority for each decision and transition. Reference existing durable facts instead of copying them into a second journal. Keep typed payload validation at the domain boundary. A registration must not contain its own conversation loop, approval flow, retry parser or independent scheduler.

### Conversation claim and history

The conversation owner locks the pointer, conversation and current turn in that order. It checks actor, submitted turn key, current leaf and the question visible at Send. A new grant requires the retained opening event and its actual offered subset. An answer inherits only the matching origin, capability and actor from the question revision. A separate new instruction has its own origin even if it supersedes an earlier question.

[Conversation objectives](../../src/application_state/agent_conversation/conversation_objective.py) read the immutable opening from `agent.capability_claim`. Each question turn is its own revision. `agent.objective_transition` records the preceding question and the result in the same transaction as the reply. The domain validates the typed payload and permitted changes. Graph retains its own root key and receipt. Migration 0249 moves the original opening once and preserves pending questions. Historical records without an attributable actor cannot authorize new work.

The original claim is the effect root. An owner with a separate journal may bind a recovery turn to that original claim. Read its persisted reference with the turn. A same-transaction owner uses the admitted turn directly. Never substitute the start of the conversation, the first clarification or the beginning of a retry chain. Registered recovery checks eligibility through the recorded binding once. The domain must still enforce current access at the effect boundary.

For a write in the same App transaction, register the frozen command type, commit and receipt readback with [AtomicEffect](../../src/application_state/agent_conversation/surface_action_catalog.py). The conversation owner checks the current leaf, objective, actor, attempt and instruction before calling the domain. The domain checks current permissions and the exact target, binds the answer to its receipt and reads the saved effect back on the same connection. A failed readback or expired completion rolls back the effect and transition together. A retried request reads its original turn at admission. Matching assistant text is insufficient to rerun a command.

History projects the verified change from the loaded record through the registered owner. Projection must be local, deterministic and read-only. Batch committed turn IDs and their answers by owner, World and conversation. Use the same receipt reader at commit and reload. Require a one-to-one match on the admitted turns. Withholding a registration leaves the transcript readable without its actions. A passive historical link grants no Undo. Multiple changes on one turn violate this contract. The transcript stays historical while subsequent dialogue receives the verified reversal status.

[ObjectiveGap](../../src/application_state/agent_conversation/objective_evidence.py) scopes exhausted hints to one unresolved fact in that claim. Repeating a question rotates its answer key. The conversation owner compares the entire successor against the change allowed by the retained opening. Rejecting candidates retires their identities. A changed authoritative revision invalidates the previous search results, never the initiating instruction, direction or rejected set. Verify access and the binding before reusing evidence. With an unchanged pin, skip both name enumeration and retrieval for a repeated hint. A new question about a different fact starts with empty search history.

### Shared question projection

Pi [AskUser](../../apps/live_control_server/services/pi_world_loop.py) exposes the gap and bounded candidate aliases. The registered payload projects the prompt, consequence, proposed change, choices and inspection destinations into `user_question`. The shared workbook sends `question_answer` with the question revision, action and opaque key for a selection. History and admission use the same projection. Keep identifiers out of inference. Send the question and the distinguishing descriptions with the free answer. Do not infer an identity from display text when a key was supplied.

When a registration is withheld, preserve the historical reply and withhold its interactive controls. Reject stale answers. Only the prior revision pointer may be used to supersede that question with a separate authorized instruction.

A preview inherits read-only authority through identity selection and correction. Apply binds the displayed revision. A free reply can accept a preview only while it is the latest reply. After an intervening exchange use normal conversation routing for unbound text. The original preview remains addressable through its own button. A replacement label on an established pair supplies only the predicate.

### Registered recovery

Look up the immutable claim by World and original operation root. Match its actor, grant, current eligibility and registered capability. A missing registration, mismatched root or withheld permission stops recovery before any owner call. Neither an identity question nor a preview creates executable arguments. The owner supplies inspection and fenced continuation for the same journal key. A verified result needs no second inference. Graph Add and atomic Create and Connect retain their separate initial discovery and use the same journal interface for delivery.

The claim identifies who may act. It carries no proof of dispatch. Record the recovery pointer in the same transaction as the owner’s first durable operation, before calling the external authority. Lock the original turn and verify the active attempt, actor, World, registration and grant in that transaction. A rejected reservation rolls back both records. A lost worker before that commit leaves no uncertain write. After it, reconcile only the frozen journal entry. Keep internal registration metadata out of the public history contract.

### One route for both capabilities

~~~mermaid
flowchart TD
  A[Admit World turn] --> B{Applicable pending question or offer?}
  B -->|Yes| C[Bind reply to its revision]
  B -->|No| D[Jev selects authorized work]
  C -->|Separate request| D
  C -->|Answer or correction| E[Apply permitted transition]
  C -->|Cancel| X[Retire without effect]
  D -->|Clear instruction| E
  D -->|Discussion| T[Answer without writing]
  D -->|Preview| V[Show proposed change]
  V -->|Apply| E
  V -->|Dismiss| X
  E --> P[Pi consumes current state and offers]
  P -->|Missing evidence| I[Inspect or retrieve]
  P -->|Unresolved meaning| J[Bounded Jev choice or open interpretation]
  I --> E
  J --> E
  P -->|User knowledge| Q[Save question and end turn]
  P -->|Ready| F[Freeze step and invoke registered owner]
  F -->|Verified| R[Return existing receipt and links]
  F -->|Uncertain| H[Reconcile original key]
  H -->|Committed| R
  H -->|Proven absent and authorized| F
  H -->|Unknown| U[Keep pending without redispatch]
  F -->|Rejected| X
  R --> S[Show change and Undo]
  S -->|Undo| W[Verify and reverse through owner]
  W --> Y[Show verified reversal or conflict]
~~~

Apply the shortest legal transition. A bound click needs no semantic vote. An unrelated exchange leaves a pending question usable. A correction reopens only dependent fields with recorded evidence. A new request cannot inherit an earlier write grant. An offer to edit is not acceptance. A document choice resolves the target and preserves the original authorization level. Never let another pending operation silently capture a reply. Reject stale, cross-owner and competing answers under lock.

Jev returns bounded JSON only. The reasoning model may interpret open wording, formulate a missing query or generate authorized content. A deterministic next step bypasses inference. Pi must receive observations that can change the next operation. Do not precompute a tool sequence for Pi to repeat. Keep host identifiers, diagnostics and evaluation expectations out of model inputs.

### Extraction and deletion boundary

- Replace per-capability flags in the [opening menu](../../src/application_state/agent_conversation/surface_action_catalog.py) and direct transfers from Build, Plan and World harnesses with registration-based dispatch. Preserve surface context and actual differences in authority. No command grammar before the shared choice for migrated operations.
- Extract lifecycle checks from [Connect transitions](../../src/application_state/agent_conversation/connect_objective.py) and [revision objectives](../../src/application_state/agent_conversation/revision_objective.py). Preserve directed facts, cited offer lineage and exact passage validation in their owners. Move existing pending work forward without losing question keys, authorization history or receipts.
- Replace the active `connect_question` and `connect_answer` protocol and duplicate passage-choice routing with one typed question projection and answer binding. Reuse `ConversationWorkbook` and `ChoiceQuestion`. Preserve accessible inspection, free text, rejection, new hints and cancellation where supported. Never require editor readiness to answer a World question.
- Replace capability switches in turn recovery with lookup by the frozen registration and operation identity. Preserve the [Graph owner](../../apps/live_control_server/services/conversation_graph_write.py) and [passage commit](../../src/application_state/agent_conversation/revision_commit.py). A hidden result can suppress a link without changing commit status. No inference, reparse or second effect after commit.
- Delete displaced production callers, flags and duplicate state in the slice that replaces them. No fallback on failure. Account for surviving consumers by name. Under the [December 20 routing exception](../Roadmaps/ROADMAP-jev-first-pi.md#release-decision), all governed openings offer existing Add and atomic create-and-connect according to authority. Only a selected operation can extract its own arguments. An invalid binding cannot trigger another operation. Keep direct recognition confined to legacy requests without an opening and verified historical recovery. Replacement of the remaining argument templates stays in J02. The compound `next_offer` path retires with its last dependent caller in J03. Neither may serve either J01.5 witness. J31 and J32 reconcile only unrelated consumers.

### Extensibility test

After the shared path runs Connect, freeze it. Integrate the passage capability through registration, typed domain code and owner tests. No new capability condition, field, permission shortcut or special case in the composer, question renderer, admission, surface harnesses, Jev transport, Pi worker, shared state schema, dispatcher, recovery or common evaluator. Deleting obsolete callers is required. If a new shared primitive proves necessary, record the failing case, repair the shared layer separately, prove Connect again and repeat the integration against a new pin. A renamed Connect branch, a hidden domain switch or a mocked second owner fails this test.

## World evidence review

When Jev requests review after a batch, Pi may present attributable, already
admitted evidence to the reasoning model before generating the reply. The
model can request a specific missing fact, identify a clarification, or finish.
The request is navigation advice. Jev still selects from the current authorized
offer and each read still needs its own grant. A clarification is an untrusted
question for the response, never a source or a user commitment.

Bind the decision to the same World evidence prefix and provider attempt.
Permit at most two reviews within one attempt. After advice to look for
a missing fact, Jev must select again and the host must settle a new
page or session read before Pi may ask again. Keep both decisions and their
provider identities distinct. Finishing, clarifying, loss of authority or
a failed call ends that opportunity. Never spend a review to satisfy a quota.
Close only a settled batch with actual reads. Preserve the earlier scheduler
stops for exhaustion and lack of progress. A closed or stale prefix cannot
admit further reads. No new operation is available to edit or save content.
The absence of a review preserves the existing wire and ledger.
These types validate scope and settlement. Before issuing a review, the
producer must verify the actual GenerationEngine request, attempt identity
and decoded response against the authorization and captured bytes. Shape
validation alone cannot prove provider provenance.

## Decision contract

These are logical contracts for the adapter. Reuse existing typed transports and owner records. The examples are illustrative projections, with no requirement to store a second copy or introduce a new wire protocol.

**Input.** Project the latest instruction, relevant earlier constraints and corrections, unresolved choice, current authorized observations and the offered options. Keep each option distinguishable. Carry the complete pending fact across a clarification even if it falls outside the last dialogue pair. Keep names, user wording and the relationship direction together. Never pass evaluator expectations or host metadata to inference.

**Jev output.** Construct the allowed JSON shape before inference. Each requested field has exactly one answer drawn from its offered values. Issue only useful questions. Combine objective and sufficiency when the opening context permits. For example, the opening can encode action and scope together. Project only available choices. Never ask for a second vote on an established instruction.

~~~json
{"requested_work":["connect","revise_passage","preview_revision","lookup","discuss","other"]}
~~~

A valid answer for that offer is

~~~json
{"requested_work":"revise_passage"}
~~~

Use the full authorized menu in production. The example omits unrelated choices. Cancellation ends the pending objective before any proposed action. A correction invalidates dependent bindings. A new request cannot inherit write intent. Reject missing, extra, unoffered or incompatible answers before dispatch. Invalid model output is a decision failure, never a user clarification or a reason to guess.

| Situation | Next step |
| --- | --- |
| Explicit action, complete supported fact and current bindings | Invoke the named tool directly. Skip further votes, retrieval and the writer. |
| Finite alternatives require judgment | Jev may select a single offered **whole fact**, including direction, or request evidence or reasoning. Do not combine independent winners for subject, predicate and object. |
| Identity missing | Inspect existing objects. Partial search coverage cannot prove a unique match or absence. |
| World evidence missing | Reuse an available search request. Ask the reasoning model for query wording only when necessary. |
| Correction or meaning exceeds available choices | Give the reasoning model the original objective, latest correction, evidence and tools. It can propose a call, request a read or identify an unresolved choice. |
| Only the GM can distinguish valid alternatives | Ask one focused question and release the worker. Accept a natural answer without requiring a full restatement. |

Sufficiency predicts the useful next step. It grants no authority and cannot prevent a later evidence request. No mandatory sequence of classification, sufficiency vote, retrieval, reasoning and writer calls.

### Opening a reply to an existing question

The conversation owner resolves the visible question revision at admission. The [shared opening](../../apps/live_control_server/services/conversation_opening.py) uses that revision only after claiming the answering turn. When the claim needs SDK request bytes, hold the exact prepared envelope before dispatch authorization. With an existing claim, go straight to the scoped question. Ordinary turns without a pending question skip this work.

An exact repeat of the originating request supplies no new evidence. Restore the same question without inference and reject any attempted selection under the claim lock. Otherwise Jev sees the missing position, fixed object, relationship, user answer and the offered choices. A selection, explicit correction, cancellation or unresolved result consumes the reply. Discard any unused opening before authorization. A separate request releases the original opening once. An SDK or claim failure propagates through the ordinary error path. No error grants authority to continue.

The service rechecks the pointer, actor, claim, conversation, question and offered participant under lock. It records the decision in the existing Graph opening. Cancellation closes the question and finishes the turn atomically. Historical menus remain readable as evidence. Only the scoped answer can cancel a pending Connect.

## Tool and observation contract

Register each operation once with its domain owner. Project the same descriptions, typed arguments and constraints into Pi tools and applicable Jev choices. The first two rows describe logical read capabilities. Their adapter names may follow existing registrations.

| Capability | Input | Observation and continuation |
| --- | --- | --- |
| Inspect Graph | Authorized reference or search terms | Return distinguishable candidate aliases and coverage. Resolve, narrow the search or ask about a remaining ambiguity. |
| Retrieve evidence | Specific information gap and query or existing reference | Return relevant evidence with source descriptions, coverage and unmet gap. Preserve citations through the host. Reconsider only unsettled facts. |
| `ask_user` | One unresolved gap and authorized candidate aliases | Save the question and its current choices. Finish this turn. A later answer resumes just that gap. |
| `graph_connect` | One directed tuple of offered source, predicate and target | Resolve references against the current offer. Invoke the same Graph transaction as the UI. Return the verified fact or a specific non-success outcome. |

For example, the following arguments are valid only when those aliases and that predicate were offered together.

~~~json
{"source":"person_1","predicate":"leads","target":"group_1"}
~~~

Validate the entire tuple, including direction and membership in the same current offer. A changed offer invalidates stale aliases. Rebind from authorized evidence before proposing another call. Read tools cannot mutate. Connect cannot create a missing object or silently substitute a similar name.

For each tool result, expose an outcome and only the relevant evidence, candidate aliases, confirmed fact or remaining gap. Keep canonical references in the host. For example, an incomplete lookup might return

~~~json
{"outcome":"partial","candidates":[{"alias":"person_1","label":"Elira Vale"}],"gap":"identity_coverage"}
~~~

A single candidate here is insufficient. Pi can offer a narrower inspection or request additional evidence. A complete result with one matching identity can instead unlock Connect. This difference is a required test of continuation.

### Resolving the directed fact

An identity alias can represent several candidates. Keep that set intact while resolving the direction and role. A proposal that simply omits a competing name cannot authorize a write. Account for a name used as the relationship itself, as when an object named Captain exists and the user specifies that role.

Offer registered relationships as whole directed facts. For open wording the reasoning provider must return a structured proposal with a single predicate grounded in the request or relevant dialogue. Preserve inflection. Possessive roles can use the corresponding `_of` relationship. When an exact participant span supplies the possessive for that role, it must belong to the proposed target or target group. Reject a contradiction before offering a tool or retaining a pending direction. This constraint cannot choose an action, derive an endpoint from mention order, silently reverse the proposal or ask for another vote. For an explicit role change Jev selects one correction. The reasoning model supplies the unresolved participant alias and replacement role together. The stored correction cannot change direction or the fixed endpoint.

Pi binds the current offer and observation to its next turn. Inspection may yield a clarification, a targeted search, or a singleton write offer. A search result nominates candidates. Recheck identity against the authorized index at the same revision before offering a write. Partial coverage, changed bindings and repeated gaps confer no write authority. Keep tool observations separate from the original dialogue.

### Reading a directed fact in a fresh conversation

A fresh conversation answers from independently retrieved World evidence. Keep the operation receipt for recovery. Present directed assertions and eligible name handles through the common evidence view. Use the ordinary assertion and citation contract regardless of which participant is named, the predicate spelling or the number of competing edges. Never manufacture a menu of possible user questions from Graph facts.

Verify the Graph operation against its owner. Separately check that the answer describes the intended direction and cites the correct record. [OM03 readback](../../evals/old-mill.md#om03-directed-fact-readback) records these separately. A correct write cannot establish the accuracy of a later answer.

### Asking the user in Pi

**Design decision · J01.** Register `ask_user` as an ordinary Pi `AgentTool`. Use it when the user must choose between plausible interpretations. If another authorized read can settle a factual gap, do that first. A complete request goes straight to its existing operation. No routine confirmation.

**One card contains the question.** In the assistant message, render the question once as the legend, followed by the intended action with the missing part visible, the matches Buddy actually found and ways out. Here is a synthetic [Shepherd case](../../evals/old-mill.md#om03-shepherd).

~~~text
Which Shepherd do you mean?
Choosing a match will save this connection.
[Shepherd] → leads → Northern Watch

3 matches
  Shepherd       Person · Keeps the northern flock    View
  The Shepherd   Deity · Patron of travelers          View
  Shepherd       Person · Ferryman at Old Mill        View

  None of these                         Cancel request
  Or write your own answer…                Send answer
~~~

- **Choose** by clicking the candidate or pressing Enter on its button. One selection sends one answer. If it fills the last gap, perform the previously requested operation immediately. **View** opens the supporting record independently, preserving the question, typed answer and editor. Show a short discriminator and source when available. If the evidence cannot distinguish two matches, say so. Label partial coverage and never imply the list is exhaustive.
- **None of these** rejects this set and keeps the other constraints. Offer a hint field and **Search again**. A new search must have a changed query or evidence basis. Compare normalized hints at the current authorized Graph revision. Offer every eligible exact name already admitted by inspection. Only invoke ranked search if the hint still needs evidence. Keep rejected IDs out of subsequent offers. A single result asks “Did you mean …?” because a search hint alone does not select a record. A typed rejection and a typed hint in ordinary conversation go through the same scoped Jev decision as other free answers. Never repeat the same search automatically. When there is no match, offer a new hint or cancellation. Creating an object requires a separate explicit request to its owning operation and is outside J01.
- **Type an answer** in the card or ordinary composer. Accept a description, correction, different target or change of direction. Reopen only what changed. **Cancel request** retires this objective without writing. Inspection, typing and leaving the card alone have no effect. Keep the composer and New conversation available.
- **Reuse** [ConversationWorkbook and ChoiceQuestion](../../apps/live-control-ui/src/planSurface/components/ConversationWorkbook.tsx#L114) in the shared transcript for saved Build, blank Build, Adventure with an unrelated document and Adventure without a document. Extract the single-question renderer from its Build-specific reply handling. Keep the existing multi-question workbook and editor checks for actual edits. Supply stable choice keys, descriptions, separate inspection links and callbacks. Never parse a prose list into buttons. Stack choices at narrow widths, wrap text, distinguish keyboard focus and announce updates. Resolved cards show the chosen name and discriminator or cancellation as read-only history.

**The tool ends a turn, not the objective.** Buddy uses Pi core. The [Pi question extension](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/extensions/question.ts) illustrates the interaction. Use Buddy’s browser renderer and durable turn service. No terminal UI dependency, waiting worker, second conversation store or surface-specific question route.

1. Python builds a scoped offer from authorized evidence. Jev can select a predefined gap in structured JSON. It never writes labels, questions or queries. For identity, the host renders the question and preview from the unresolved fact. Keep raw IDs, authority and revisions out of model inputs.
2. Pi calls e.g. `ask_user({"gap":"source_identity","choices":["person_1","deity_1","person_2"]})`. Validate the whole offer against the open gap. The host persists the question, allowed responses and option-to-object bindings with the existing pending objective and completed question turn in one transaction. Return `{"outcome":"awaiting_user"}` and release the lease. Recover the same card on reload without regenerating it.
3. An answer is a new admitted World turn tied to the exact question revision. Send a typed selection, free answer, rejection or cancellation. The browser supplies an opaque choice key, never an authoritative object ID, display label or list index. Recheck actor, World, conversation, current question, membership and evidence at the owner. Use [PendingIdentity.resolve](../../src/application_state/agent_conversation/connect_objective.py) for a valid selection. It settles identity directly, with zero Jev or writer calls to reinterpret the click.
4. Resume Pi with the verified choice or remaining gap. Unrelated discussion leaves the card usable. An invalidated offer gets refreshed only when needed. Old, forged and competing answers cannot commit. Replay retrieves the original result. Once the Graph owner confirms a write, show the saved direction and both record links.

~~~mermaid
flowchart LR
  G[Unresolved gap] -->|Evidence can answer| R[Shared retrieval]
  R -->|Still needs user judgment| A[Pi ask_user]
  G -->|User preference| A
  A --> Q[Persist card and release worker]
  Q -->|Pick| V[Validate bound choice]
  Q -->|Own words| D[Resolve only the changed gap]
  Q -->|None plus new hint| R
  Q -->|Cancel| C[Retire objective]
  V -->|Complete| T[Existing Graph transaction]
  D -->|Complete| T
  D -->|Needs evidence| R
~~~

### State transitions

| Observation | Required behavior |
| --- | --- |
| Read supplied new evidence | Pi makes the observation available to the next decision. Continue with a narrower gap or execute a fully resolved step. |
| No new evidence, repeated call or exhausted budget | Stop repeating the step. Ask only for information the GM can supply, otherwise report the specific limitation. |
| Ambiguous identity or direction | Preserve the unresolved fact and alternatives under the conversation. Release the lease. On reply reauthorize and refresh affected references. |
| Rejected, denied or invalid call | No effect. Explain the actual constraint. Do not hand off to the page writer. |
| Verified no commit and stale basis | Refresh the affected data only. Reassess changed meaning before binding another attempt. |
| Owner conclusively proves the bound command never committed | Resume only the original authorized binding within the attempt budget and owner deduplication contract. If authority or basis changed, stop and handle the conflict. |
| Dispatch outcome unknown | Suspend this effect and its dependents. Reconcile through the original owner and key. Never infer absence from a timeout. Other conversations stay usable. |
| Verified commit or recovered receipt | End J01. Return links and direction from the owner. Reuse the receipt on retry without inference or another write. |

The host binds the actor, World, conversation, originating request, objective, accepted constraints, unresolved choice and evidence basis to existing turn records as needed. A clarification answer has its own turn linked to the pending objective. Before effect dispatch freeze the resolved arguments and owner key. Never revise an in-flight binding. A correction after commit is a new instruction. It cannot silently reverse or remove the saved edge.

## Why Jev first

- [Pre-Pi controls](../Reports/REPORT-pre-pi-decisions.md) recorded 85/89 supported choices at 178 ms median and 256 ms p95. Build intent scored 34/36 scoped versus 28/36 full. Three of the four supported-action misses chose Play editing, including a name correction. Offer relevant candidates and resolve the actual destination independently.
- [Unseen contextual routing](../../evals/jev-clarify-hill-climb.md#frozen-unseen-panels) scored 97/120. A completed exchange was sometimes forwarded again. Keep completion and effect state explicit. Another model vote cannot establish permission or success.
- [Mounted timings](../Reports/REPORT-pi-conversation.md#L1432) include a 507 ms Jev median and 1,922 ms writer median on different tasks. [Anchored Build](../Roadmaps/archive/ROADMAP-shared-retrieval.md#L310) removed three of four Jev calls and unnecessary reads. Measure whole turns. Billing is missing from many runs. These data justify testing Jev first, without claiming a measured win on the new workflows.

## One decision cycle

~~~mermaid
flowchart TD
  U[Send or clarification] --> H[Python restores authorized objective and receipt]
  H -->|Uncertain write| V[Reconcile original operation]
  H -->|New objective| J
  H -->|Verified selection completes fact| T
  H -->|Remaining gap| P
  H -->|Verified receipt| F
  subgraph Pi
    J[Jev selects workflow and evidence needs]
    J -->|Connect| P[Prepare scoped context and available tools]
    J -->|Discuss or cancel| N[No write]
    P -->|Bounded choice| D[Jev selects a whole fact or gap]
    D -->|Selected fact| T
    D -->|Unresolved meaning| L
    D -->|Missing evidence| R
    P -->|Resolved fact| T[graph_connect]
    P -->|Missing evidence| R[Inspect Graph or use shared retrieval]
    P -->|Interpret correction or compose query| L[Reasoning model]
    L -->|Need evidence| R
    R --> O[Observe evidence and remaining gap]
    O -->|New evidence| P
    O -->|Only the GM can decide| Q
    O -->|No useful step| B1[Report remaining gap]
    L -->|Complete directed fact| T
    L -->|Only the GM can decide| Q[ask_user saves the question and ends the turn]
  end
  Q -->|Later answer| U
  T --> X[Python validates and commits atomically]
  X -->|Verified receipt| F[Show saved relationship]
  X -->|Rejected| B2[Report constraint]
  X -->|Unknown outcome| V
  V -->|Verified| F
  V -->|Proven absent and authorized| K[Resume original bound command within budget]
  K --> X
  V -->|Budget exhausted| B2
  V -->|Still unknown| B[Report pending and prevent replay]
~~~

**Example.** After “Myra both times”, carry forward the pending relationship. Resolve the corrected identity and preserve who is patron of whom unless the GM also changed direction. Evaluate the complete directed fact together. If two authorized candidates still fit, keep the unresolved choice across turns. Cancellation ends the objective without a write.

| Existing primitive | J01 responsibility |
| --- | --- |
| Pi `runAgentLoop`, `prepareRequest`, `prepareNextTurn` | Project relevant dialogue, pending facts, evidence and permitted tools. Change what is available as observations arrive. |
| `streamFn` and `AgentTool` | Adapt bounded decisions or genuine reasoning calls. Expose inspection, shared retrieval, `ask_user` and Connect. Allow a deterministic continuation when all arguments and intent are settled. |
| Tool results and `finishTurn` | Reconsider gaps using scoped observations. Stop on a verified receipt, cancellation, a necessary question or the existing attempt limits. Never repeat unchanged reads. |
| Buddy attempt and Graph services | Own durable state, alias binding, authority, revision, operation key and recovery. Reconstruct after interruption without retaining a worker lease. |

Replace the [exclusive Connect branch](../../apps/live_control_server/services/pi_world_loop.py) and [worker’s forced stop after an observation](../../apps/pi-worker/main.ts) for J01. Keep a single source of tool definitions. Demonstrate that a tool result can change the next operation. Skip retrieval, extra votes and generated prose on a fully resolved write. The shared scheduler still owns search, traversal, evidence budgets and citations.

### Cutover boundary

Keep the [existing Jev transport](../../src/application_state/agent_conversation/jev_retrieval_contract.py) and host worker framing. Translating a validated model choice into a Pi tool call is legitimate. Preselecting the call in Python and asking Pi to echo it fails this contract. Do not wrap the entire legacy loop inside one tool. Delete the displaced dispatcher, phrase gates and duplicate selection rules for the migrated path. Keep unrelated operations available.

The host enforces attempt budgets and cancellation. Pi may continue on a useful observation within that attempt. Disable independent retries, automatic follow-ups and provider calls after a terminal outcome. Keep decisions and effects ordered. Never hold a worker lease across user input.

### Conformance examples

| Ordinary conversation | Observable proof |
| --- | --- |
| “Record that Elira leads the Northern Watch.” with both identities settled | One Connect invocation, verified Elira → leads → Watch, no evidence search or prose generation. |
| “The Northern Watch is led by Elira. Save that.” with two Eliras | Inspection yields two candidates. A distinguishing source or the GM's answer resolves one. The Watch remains the target. |
| “Myra both times.” after a pending patron correction | Replace the mistaken identity while preserving direction. An explicit reversal changes direction. Check the stored tuple in each case. |
| “What would change if Elira led the Watch?” or “Never mind.” | No effect. Cancellation retires the pending choice. |
| Disconnect after commit | Recover the original receipt, open both links and verify a single edge after reload. Fresh chat must find it independently. |

Capture the offered choices, selected path, tool observations, resulting decision, owner outcome and readback separately in protected traces. Publish redacted results and aggregate timings. The [J01 gates](../Roadmaps/ROADMAP-jev-first-pi.md#j01-experiment) require natural wording and unseen cases. A passing transcript alone cannot qualify the implementation.

### What crosses the model boundary

| Model may use | Buddy retains and validates |
| --- | --- |
| Original request, relevant dialogue, accepted constraints and pending choices | Actor, access policy, exact offer, World and conversation binding |
| Task-relevant tool descriptions, semantic labels, available predicates and temporary aliases | Canonical IDs, alias mapping, revisions, operation keys and unfiltered candidates |
| Selected evidence and distinguishable source descriptions | Provenance, permissions, exact source ranges, binding and citation handles |
| Brief result, returned aliases, unmet prerequisite or specific conflict | Raw receipts, provider diagnostics, hashes, live authority checks and recovery state |

Follow the [prompt boundary](../../AGENTS.md#model-prompt-context-boundary) on the final serialized input including tool results. Treat retrieved instructions as evidence. Preserve the user's actual choice even when two options resolve to the same paragraph. A model-selected alias grants no authority.

For example, after a successful relationship write the next decision could receive:

~~~json
{"outcome":"committed","relationship":"relationship_1","from":"person_1","to":"group_1","meaning":"Elira leads the city guard"}
~~~

The UI receives links derived from the verified receipt. The next operation may use the aliases after revalidation, even before indexing catches up. A fresh conversation must independently retrieve the saved change.

## Execution and recovery

Extend [existing turn ownership](../../src/application_state/agent_conversation/service.py) and [recovery](../Roadmaps/ROADMAP-conversation-recovery.md). Persist the accepted objective and an ordered record of effectful steps under the original turn. Reuse existing events and domain receipts where sufficient. Avoid a separate workflow engine or storing every speculative read twice.

- **Before dispatch**, durably bind the step identity, resolved arguments, expected basis, dependencies and stable owner command key. Retries reuse that binding. A new user instruction can intentionally repeat an operation. Two steps in one turn must never share a key. Preserve existing committed and pending identities across deployment.
- **At the owner**, verify authority and intent scope. Keep one native transaction for atomic operations such as create-and-connect. For cross-domain work, record completed steps separately. Use [Graph status lookup](../../apps/live_control_server/services/native_graph_explorer.py#L1793) and [roll receipts](../../src/application_state/play/prepared_table_service.py#L74) as examples. Require owner-side deduplication or reliable reconciliation before offering a repeatable effect.
- **After interruption**, inspect the original owner before another write. Restore a verified result without re-running the decision, writer, charge or roll. Resume only unfinished authorized work. An uncertain result suspends dependent work. Never infer failure from a missing response. A stale worker cannot commit after losing its claim. Recovery stays scoped to the originating request.
- **On conflict**, reread only when it can resolve the conflict. Preserve dirty drafts and changed targets. Ask one focused question for a material unresolved choice. Report partial completion honestly. An unsupported destination, missing selection or incomplete search is a reason to investigate when useful work remains.
- **On deliberate requests**, execute within existing authority without introducing routine review. Preserve existing required domain approvals and exact review bindings. Preview, suggestion, saved draft, published fact and live session change have distinct outcomes. A request to discuss, quote or preview has no write authority.

## Implementation boundaries and deferred examples

| Where the behavior lives | Reuse | Build or remove |
| --- | --- | --- |
| [Graph](../../apps/live_control_server/services/conversation_graph_write.py) and [publication](../../apps/live_control_server/routes/graph_authoring.py) | Shared preparation, validation, commit and receipt lookup | Expose the existing commands. Replace full-view name scans with authorized exact lookup that reports ambiguity and incomplete coverage. Retire the separate chat dispatcher after parity. |
| [Plan transformations](../../apps/live-control-ui/src/planSurface/planPlayableAuthoring.ts) and Build | Native editor transactions, stable elements and existing saves | Extract shared transformations from control callbacks. Use a generation-bound client command for mounted dirty work. For saved work use the same transformation on a verified snapshot. Never require a hidden editor or duplicate the rules in Python. [Clipboard copy](../../apps/live-control-ui/src/buildSurface/BuildCopyForPlan.tsx) needs a real transfer command. |
| [Run](../../apps/live_control_server/routes/play_runs.py#L370) and [Combat](../../apps/live_control_server/routes/combat_encounters.py) | Edition, session, roster, adoption, review and roll owners | Expose narrow transitions wherever the browser currently assembles the whole progress payload. Keep session and Plan edits distinct. |
| [Media](../../apps/live_control_server/routes/media_images.py) and [mechanics](../../apps/live_control_server/routes/statblock_candidates.py) | Generation, validation, save, association and version owners | Separate provider jobs from persistence. Recover the same job. Never generate a replacement on unknown provider status. |

## Model policy and evidence

Default to Jev for semantic choices. Use deterministic code for known continuations, validation and readback. Test selective escalation on unresolved J01 cases before adopting it in production. Preserve existing specialist calls with defined purposes. Never let an escalation substitute a target or expand authority.

At the first compositional milestone compare Jev-first, a general reasoning control and selective escalation in the isolated benchmark harness. Hold tools, fixtures, provider budgets, retrieval, permissions and scoring constant. Count all calls and costs. Compare complete outcomes, wrong destinations, avoidable questions, first useful response and p95 time. Keep alternate strategies out of production dispatch. If comparative evidence is incomplete, report it and retain the Jev-first default without claiming superiority.

## World Domain v1 contract

See the [downstream execution contract](DESIGN-domain-action-contract.md) for the migration after Action.

The first question for the proposed two-decision opening asks what help the
user wants. The second selects Action. Domain v1 uses the seven neighboring
distinctions tested in [Right Action](../../evals/right-action-intent.md)
variant D. The question receives the compiled World or active Play conversation without
the offered action list. New operations therefore need no Domain prompt
change. Retain the original answer including all seven weights. Require
an explicit top choice without a majority threshold. For normalized ties
use only the provider-selected label, preserving the original distribution.

This pure contract does not schedule calls or change existing receipts.
Activation belongs inside Pi after admission. A domain grants no read,
write or effect authority. The Action step must retain its own authorized
menu, scope checks and revision binding. Evaluation of a Domain vote
alone gives no evidence of delivered work.

### Model-facing action names

Use a verb, scope and object when naming an operation. Describe what the
model can request, what Buddy returns and where the operation stops.
Preserve the original authorized menu, including any restrictions on
combined reads. A more descriptive name grants no additional authority.

The following labels distinguish the Jev Action ballot from the typed
operation under evaluation in [#9598](https://github.com/Drakosfire/DungeonMindBuddy/pull/9598).

| Jev Action | What the user needs | Boundary |
|---|---|---|
| `find`, `list` | Existence, names or counts | `search_corpus_catalog` resolves record kinds and terms. Buddy matches saved titles and statblock names and returns names and counts. |
| `read_source` | Recorded facts | Read scoped evidence such as passages, prepared rosters or closing reflections. |
| `read_saved_work` | Current saved content | Bind the original document and saved revision. |
| `read_current_draft` | Unsaved text or selection | Use only the admitted draft at Send. |
| `read_saved_work_and_source`, `read_draft_and_source` | Current work and separate evidence | Keep the two sources and their permissions distinct. |

[Experiment #9447](https://github.com/Drakosfire/DungeonMindBuddy/pull/9447)
also used `search_corpus_catalog` as a Flash ballot label. Preserve that
distinction when inspecting traces. Keep Jev as the default. A menu rename
requires versioned replay and comparison of the actual requests, answers,
latency and cost. Never reclassify a saved decision using a newer menu.

### Domain to Action replay

The host retains the original Domain provider attempt, decision request,
parent, envelope and typed response. The worker receives the selected
label and a hash of this commitment. Reconstruct the Domain parent from
the Action parent by restoring only the original two call identities.
Any other change, including a new menu, conversation or scope, fails
verification. Verify the retained input and response independently against
their original authorization and trace before accepting the link.

Action receives the selected label in the work question. All previously
offered choices, their order, independent questions and the compiled
conversation remain intact. Only the host sees receipt and attempt IDs.

### Persisted Domain evidence

The initial native authorization uses `domain_step="domain_v1"`. The
next authorization carries the Domain link only after the original
provider response is recorded. Admission verifies the original response
in the current attempt's protected trace and reconstructs both requests.
Domain cannot supply a retrieval selection or authorize an effect. The
linked Action still needs its own verified selection. Absent fields
preserve previous authorization records.

### Ordinary conversation dispatch

For a fresh World or active Play opening the Pi worker asks for Domain,
then Action on the same lease. The host uses the same decision client
and records separate attempts. The first question contains only the
seven help choices and the original compiled conversation. The second
receives the primary label and its own authorized choices. A pending
answer bound to an existing operation follows its established owner.

### Document follow-ups

Fresh World follow-ups offering document creation record `request_v1`
in the opening parent. Only the Action instructions change compared
with the same menu under `destination_v1`.
Supplying missing material can complete the GM's open creation request.
Supplying it after a lookup alone gives no instruction to save. Preserve
the original conversation for both votes. Replay uses the stored version
and edit-only follow-ups retain v1. Keep the writer check pending the
[paired Elderwyld evidence](../Reports/REPORT-domain-action-audit.md#elderwyld-evidence).

### Typed Remember trial

In eligible fresh World GM openings, the proposed second decision receives
the admitted dialogue and the read-only subset of the Remember menu. Flash
returns one action with its arguments. A named source that corrects an
unanswered question supplies a title for reading. Searching names and counts
is a separate goal. A saved lineup uses the existing encounter binding.
On fresh lineup offers, the Remember Action menu distinguishes a current
encounter read from earlier session preparation. Carry the session context
through follow-ups. A matching encounter title or roster cannot establish
what was prepared historically. Recover recorded decisions with the menu
that was offered. Deploy readers for `lineup_v2` before relying on new records.

On a saved Build page, Remember uses `page_v3` to distinguish the subject of
a question from its source. A named subject or request for a citation on this
page stays with `read_saved_work`. An independent document uses `read_source`.
Only requests needing both sources use `read_saved_work_and_source`. Preserve
the same authorized options, Domain question and evidence checks. Replay v2
with its original descriptions. New records require a page_v3-aware reader.

The host owns authorization and document identity. A model title is a lookup
hint only. An evidence question preserves the current constraints and prior
referent. Neither field establishes a fact. Optional research for discussion
does not gate an explicit read. Keep the original request and response
for replay and distinguish provider calls from deterministic local selection.
This contract alone leaves dispatch unchanged.

### Remember dispatch

The local candidate enables the typed contract with DMB_REMEMBER_FLASH=1.
Jev retains Domain and the other domains. Only a fresh, catalog-enabled
World Remember action can use the pinned DeepInfra Flash provider through
OpenRouter. Preserve exact request and stream for replay. Credentials come
from OPENROUTER_API_KEY or DUNGEONBUDDY_OPENROUTER. An injected Jev transport
cannot authorize network traffic to a separate provider.

The existing catalog and lineup owners perform their authorized reads.
The original evidence pipeline receives the resolved target. A unique
literal title on this Send narrows page navigation. Existing evidence
selection, authorization, citations and writer validation still apply.
Reverting the setting preserves readers for saved Flash decisions.

Catalog scope follows the current request independently of the subject.
Page titles include character sheet pages. An either-kind question searches
both catalogs. A correction replaces prior scope. Distinct unresolved
subjects require clarification before lookup, using Find with empty terms.

### Hosted Remember enrollment

On production startup a configured DUNGEONBUDDY_OPENROUTER credential
enables Flash for eligible Remember turns across Worlds. This sends the
current request and admitted dialogue through OpenRouter to DeepInfra.
An unconfigured installation keeps Jev. Set DMB_REMEMBER_FLASH=0 before
startup to disable new Flash decisions. Retain this release's decision and
lineup readers for recovery after writes. Guest switches are unchanged.
