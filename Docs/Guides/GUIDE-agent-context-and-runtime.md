# Working with Buddy Agent context and runtimes

This is a navigation guide for contributors. The linked decisions, policy and
code own their respective contracts. Check the serving revision for deployed behavior.

## Signed-in draft delivery

Keep the scoped `X-Buddy-Draft-Stream` header on the authenticated World
stream. The server requests a draft only when needed. Do not attach editor
contents at intake or require a ready editor for ordinary chat. Verify the
[hosted path](../Reports/REPORT-conversation-slice-eight.md#production-verification)
separately because local operator experiments bypass this transport.

## World Creative Direction composition

Buddy uses Pi Agent Core through the [World worker](../../apps/pi-worker/main.ts).
Its host prepares the actual provider request. Pi’s coding-agent
[system prompt hook](https://pi.dev/changelog/releases/0.39.0) operates in a
different host. Keep the [response composer](../../src/application_state/agent_conversation/response_prompt.py)
as the sole owner of ordered response instructions. The voice component contains
identity and collaboration guidance. Preserve the current GM request in the
user input. Apply a saved preference only after the caller has determined
creative scope and authorized the exact World and revision. Keep its identifiers
in private provenance. Empty and absent directions preserve the default prompt.

The composer alone has no effect on a Send. The integration must bind the
saved revision and verify the final request. A preference grants no access,
authorizes no action and supplies no campaign evidence.

## Follow a turn

1. Start with Buddy's [Agent runtime port](../../apps/live_control_server/services/agent_runtime.py),
   which defines the invocation, capability policy, runtime descriptor and result.
2. For context and scope, read the [context compilation decision](../Design/DECISION-agent-context-compilation.md)
   and [assembler](../../apps/live_control_server/services/agent_context_assembler.py).
   The [turn service](../../apps/live_control_server/services/agent_turn_service.py)
   calls the assembler and selects an execution path.
3. Follow the [World runtime contract](../Design/DESIGN-pi-execution-ownership.md#world-runtime-contract).
   With no explicit runtime injection, a World question selects WorldPiRuntime
   before work-bound Build, Plan, Play or SavedDiscussion. Hermes is not a World
   fallback. Check the admitted request and recovery state before inferring
   execution from the page name. Test doubles can have explicit precedence.
4. [World architecture](../Design/ARCHITECTURE-campaign-supergraph.md) describes
   the ownership boundary: Buddy owns product interaction and context policy;
   DungeonMind owns durable World identity, evidence and governed publication;
   WorldKeeper coordinates supported World changes. The
   [source-to-World contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md)
   distinguishes the accepted design from bounded implemented paths.
5. Before changing model-visible data, follow the prompt-context boundary in
   [AGENTS.md](../../AGENTS.md#model-prompt-context-boundary). Audit the final
   serialized request and host-side checks at the affected boundary.

## Delivering a saved statement answer

The [delivery check](../../apps/live_control_server/services/native_statement_delivery.py)
checks the GM, World binding and every source sent to the writer, including
uncited sources. Check access before starting an interrupted attempt, at
dispatch and before returning a new or replayed answer. Current authority
can withhold saved content. It cannot replace a historical selection or
authorize a second provider attempt.

The Agent history route checks source metadata once per page. If access
cannot be verified, keep the saved turn and show its position without the
answer or nested receipt. Reopening a citation still requires the exact
passage. [HTTP tests](../../tests/test_agent_native_statement_answers.py)
cover withdrawal and recovery from an unavailable source check.

[Library routes](../../apps/live_control_server/routes/conversation_library.py)
check saved outcomes, retry pages and active or archived message pages
before showing an answer. Lightweight reads select only source identifiers,
hashes, origin and scope for this check. The [library projection](../../src/application_state/agent_conversation/statement_access.py)
keeps the answer hidden when no source authorizer is available. Never
grant access from a cached copy of a completed turn.

World and Build follow-ups check the sources of saved statement answers
after reading the conversation. Omit the entire exchange from model input
when access is unavailable. Keep the original turn and receipt for recovery.
Recheck admitted sources at the provider send gate. If access changed,
refuse the send and record that the request was never sent. Recheck on
the next request, including when the underlying turn was cached.

## Find the owning tests

- [Runtime contract tests](../../tests/test_agent_runtime.py) cover the port and
  descriptor behavior, including an injected non-Hermes runtime.
- [Context assembler tests](../../tests/test_agent_context_assembler.py) cover
  scope and assembly. The conversation-only case checks that no World scope or
  retrieval session is attached and that the trace summary omits input and
  history content.
- [Hermes adapter tests](../../tests/test_hermes_agent_runtime.py) and
  [Pydantic AI adapter tests](../../tests/test_pydantic_ai_agent_runtime.py)
  cover adapter-specific behavior.

Choose tests for the invariant and surface actually changed; a filename alone
is not evidence that a path is covered. The repository's
[review and verification standard](../../AGENTS.md#review-and-verification)
applies in addition to focused tests.

## Changes to agent behavior

Apply the [Jev-first action contract](../Design/DESIGN-jev-first-pi.md) when
changing how the UI and runtime interpret requests and select actions. Use the
[prompt composition contract](../Design/DESIGN-prompt-composition.md) when
changing instructions, context, tools or output contracts. Verify what reaches
the model on both first and continuing turns.

## Conversation admission

For changes to Buddy conversation, surfaces, model routing, access, recovery or tools, verify [G0](../Design/GOALS-conversation-experience.md) against the [admission boundaries](../Design/DESIGN-unified-world-conversation.md#g0-admission-boundaries). Show that losing the affected capability preserves intake and the next question. Follow the [fault matrix](../Roadmaps/ROADMAP-conversation-first.md#fault-matrix) and [focused checks](../Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory). Never use wording rules or an additional classification round to decide whether the GM may speak.

## Agent action catalog

Update the [action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) when behavior or evidence changes and the [owning benchmark](../../evals/README.md) when action selection or permission changes.

## Provider inputs and benchmark routing

Keep host metadata out of serialized model inputs, including tool results. Resolve model-facing aliases on the host. Follow the [prompt policy](https://github.com/Drakosfire/DungeonOverMind/blob/main/Docs/Guides/GUIDE-model-prompt-context-boundary.md).

Paid model calls are authorized for assigned work and goals, including experiments, controls and retries, without per-call approval. TypeSafe Jev and Buddy’s configured OpenAI writer may receive the request and the user's corpus context selected for the task, including Elderwyld. Isolate benchmarks, disable the writer for retrieval benchmarks, keep gold and evaluator notes local, and record usage and available costs.

This standing authority also covers rules-ingestion work through Buddy’s configured DeepSeek V4.1 Flash route. It may receive the source passages and intermediate extraction context selected for the assigned run. Keep gold, expected rulings, and blind-review notes out of provider requests. Record the requested and returned model IDs, uncached input, cached input, output tokens, and available cost by arm and pass. Honor any user-set spending cap. Keep Writer out of rules-ingestion evaluations.

### World Creative Direction storage

Rehearse the 0307 → 0308 upgrade with a populated document. The candidate
predicts the new disabled default only for 0307 work objects when comparing
protected rows. On 0308 it hashes the actual switch along with every other
field. An empty document table cannot test preservation of existing rows.

App revision 0308 adds one optional Creative Direction document per World.
Build starts empty. The first save allocates its permanent Content identity.
Text uses ordinary work revisions. Restoring copies previous prose into the
current document. Enablement belongs to the document and survives a restore.
An enablement change advances the edit version even when text stays unchanged.
World removal counts this document with pages and includes its revisions.

Read and edit through the World-scoped Content direction service. Recheck
World access and charge the existing write quota in the caller's transaction.
Keep preferences out of authored page metadata, Core search and Play. After
saving a direction, recover forward with a reader that knows this Content kind.

Build uses GET and POST on `/api/live/worlds/{world_id}/creative-direction`
and GET on its `/history` child. These require the local GM or signed-in
World owner. An empty World returns null. Save with expected_revision zero
for creation, then the last document object_revision. On conflict keep the
local text for recovery. History restores the text of a revision of this
same document and preserves the current switch. In the open editor, Undo
returns both text and switch to their state before the last save of an
existing document. It uses the current object revision for conflict checks.

### Creative reply binding

For a World GM with saved-context access, the shared World answer writer
uses the admitted Imagine, Decide, Make or Change domain to look up the
enabled preference. There is no retrieval step or model vote for this lookup.
Remember, Understand and Run omit it. A writer offered a tool such as
`read_source` also omits the preference. If it answers immediately, that reply
uses the default voice. If it reads, the subsequent creative writer with no
tools receives the preference. No extra call is made for style. Verify each
request independently in the trace. Drain any previously marked tool-capable
authorizations on their original version before switching.

The creator's prose is a quoted final
instruction component. The user message remains the immediate request.

Authorization checks the current document, revision and final instruction
text. A recovered writer must retain its original revision and current access.
An unmarked old authorization stays unmarked. The next fresh writer sees the
new setting. Recover forward after recording a marked authorization.

### Inspecting creative instructions

Open Trace Explorer and select Models or step to the answer writer. Current
request shows the GM's instruction for this turn. Instruction layers breaks
the actual system text into expandable components, including identity,
collaboration and the enabled World preference. Open the World component to
see the document and revision. The trace indexes the retained instructions
in UTF-16 units. It never fetches a newer copy of the document. Historical
exports without component boundaries still show their original request.

### Creative Direction drafts

The Build wizard and its discussion use the World owner’s draft endpoint
`POST /api/live/worlds/{world_id}/creative-direction/draft`. It accepts short
answers, the working brief, prior exchanges and an optional chosen excerpt.
Buddy checks the selected page, World, revision and exact saved passage before
dispatch and again before returning a result. Only the excerpt goes to the
writer. A single structured request returns a reply and optionally a proposed
brief, with a private operation trace. A null result indicates failure.
This operation has no write tools. Only saving in Build changes the preference.

In Build, open **Toolbox → Creative Direction**. Choose **Worldbuilding
wizard** to mix genres and moods, add names or write a paragraph. The
optional checkbox when creating a World opens the same guide. Pause and
resume in that browser tab. Answers are scoped to the signed-in account
and World. Clear answers to remove those notes. The discussion lasts
until the editor closes.

**Develop with Buddy** also works without the wizard. Select a saved
paragraph from the open Build page if you want a specific example.
Review the proposal, bring it into the editor, edit freely and Save.
Use **Undo** or **Revisions** to return to earlier text. Disabling
**Use in creative replies** keeps the document available for editing.
