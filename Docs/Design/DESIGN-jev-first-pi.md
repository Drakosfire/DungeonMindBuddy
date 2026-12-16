# Jev-first action selection in Pi

**Proposed architecture · December 15, 2026** · [Delivery roadmap](../Roadmaps/ROADMAP-jev-first-pi.md) · [Current execution audit](../Reports/REPORT-pi-operation-access.md) · [GM action matrix](../Reports/REPORT-agent-actions.md)

A GM working in Adventure should be able to say “Connect Elira to the city guard as its captain, then use that relationship to update the roster page.” Buddy should find the existing records, change only the requested relationship, use the saved result to identify the next operation and show what actually changed. If the page is ambiguous, the relationship should survive while Buddy asks which page. This is a target experience. The first delivery covers the relationship. General page changes remain subject to the existing authoring contract.

## Decision

Use **one Pi loop with Jev as its default decision model**. Buddy supplies the available actions and executes them under the user's authority. Jev chooses the next useful action, including when to gather evidence, clarify, invoke a specialist or finish. Keep the original request and constraints throughout. The current surface helps establish relevance. It cannot grant access or prevent an authorized operation elsewhere.

Start with the 32 app-supported jobs missing from chat at [c95476c2160](https://github.com/Drakosfire/DungeonMindBuddy/tree/c95476c2160). They are user outcomes. Some need multiple commands, others share one. The [inventory](../Reports/REPORT-buddy-operation-inventory.md) includes operator controls outside this scope. Keep automatic ingestion automatic. Preserve existing conversation, draft, first-save, source authority, session history and recovery behavior.

### Who decides whether an action is available

The open workspace supplies context. The requested operation determines the owner. For example, a GM can connect two World objects while looking at an unrelated Plan, a saved page or an empty editor. Each opening can offer its own editing choices alongside the same World action. Use the existing first decision so ordinary questions incur no additional model call. Bind the admitted choice to the current turn before acquiring sources or preparing edits. From there use one implementation for argument binding, execution, receipts and recovery. Switching workspaces must never reinterpret a committed action. Adventure Run keeps its live-session authority and historical constraints.

The shared Connect menu separates looking up a relationship, explaining how to connect and actually recording it. A split vote can favor Connect over every individual alternative while the majority is for other work. Only advance a selected Connect with a majority of the requested-work vote. Otherwise continue discussion and preserve the raw vote for inspection. This rule can only withhold transfer. It cannot grant permission, choose a different effect or replace validation of the pair and direction. A question-only retry remains read-only.

The host filters by product capability, actor, World and authority. Give Jev the current message, relevant dialogue and access to permitted action families before interpreting the destination. Do not use verbs, punctuation, name order, regular expressions or phrase templates to hide a family, choose a tool or infer the remaining steps. A model validating a host-selected command cannot establish discovery. Apply the same rule to client preparation and retries.

After selection, deterministic code may validate typed arguments, look up exact identities and permitted predicates, check revisions and resolve aliases. Ask about genuinely conflicting identities. Preserve permission checks and durable replay. If a Graph action cannot bind, return that specific outcome without asking the page writer to improvise. [Release evidence](../Roadmaps/ROADMAP-jev-first-pi.md#conversational-access-is-a-release-gate) must cover both ordinary speech and execution.

### Why Jev first

- [Pre-Pi controls](../Reports/REPORT-pre-pi-decisions.md) recorded 85/89 supported choices at 178 ms median and 256 ms p95. Build intent scored 34/36 scoped versus 28/36 full. Three of the four supported-action misses chose Play editing, including a name correction. Offer relevant candidates and resolve the actual destination independently.
- [Unseen contextual routing](../../evals/jev-clarify-hill-climb.md#frozen-unseen-panels) scored 97/120. A completed exchange was sometimes forwarded again. Keep completion and effect state explicit. Another model vote cannot establish permission or success.
- [Mounted timings](../Reports/REPORT-pi-conversation.md#L1432) include a 507 ms Jev median and 1,922 ms writer median on different tasks. [Anchored Build](../Roadmaps/archive/ROADMAP-shared-retrieval.md#L310) removed three of four Jev calls and unnecessary reads. Measure whole turns. Billing is missing from many runs. These data justify testing Jev first, without claiming a measured win on the new workflows.

## J01 experiment

Can Buddy preserve a GM’s intended fact across a correction, retrieve only what is missing and save it exactly once? Test a single Pi loop with bounded Jev decisions, selective reasoning and a small amount of durable objective state. The [roadmap](../Roadmaps/ROADMAP-jev-first-pi.md#j01-experiment) defines the proof. The other 31 jobs remain deferred.

## One decision cycle

~~~mermaid
flowchart TD
  U[Send or clarification] --> H[Python restores authorized objective and receipt]
  H -->|Uncertain write| V[Reconcile original operation]
  H -->|Open work| J[Jev selects workflow and evidence needs]
  subgraph Pi
    J --> P[Prepare scoped context and available tools]
    P -->|Resolved fact| T[graph_connect]
    P -->|Missing evidence| R[Inspect Graph or use shared retrieval]
    P -->|Interpret correction or compose query| L[Reasoning model]
    L -->|Need evidence| R
    R --> O[Observe evidence and remaining gap]
    O --> P
    L -->|Complete directed fact| T
    L -->|Only the GM can decide| Q[Save objective and ask once]
  end
  Q -->|Later answer| U
  T --> X[Python validates and commits atomically]
  X -->|Verified receipt| F[Show saved relationship]
  X -->|Unknown outcome| V
  V -->|Verified| F
  V -->|Still unknown| B[Report pending and prevent replay]
~~~

**Jev returns planned JSON only.** Give it a schema with finite choices for objective, capability scope, evidence gaps and next action. Combine choices where useful. It can choose offered references or escalate. A reasoning model handles free-form interpretation, new query text, clarification wording and arguments that cannot be selected reliably. A sufficient-context decision is a hint. The model may still request evidence. Python applies product constraints and never interprets a correction through phrase rules.

**Example.** After “Myra both times”, carry forward the pending relationship. Resolve the corrected identity and preserve who is patron of whom unless the GM also changed direction. Evaluate the complete directed fact together. If two authorized candidates still fit, keep the unresolved choice across turns. Cancellation ends the objective without a write.

| Existing primitive | J01 responsibility |
| --- | --- |
| Pi `runAgentLoop`, `prepareRequest`, `prepareNextTurn` | Project relevant dialogue, pending facts, evidence and permitted tools. Change what is available as observations arrive. |
| `streamFn` and `AgentTool` | Adapt bounded decisions or genuine reasoning calls. Expose inspection, shared retrieval and Connect. Allow a deterministic continuation when all arguments and intent are settled. |
| Tool results and `finishTurn` | Reconsider gaps using scoped observations. Stop on a verified receipt, cancellation, a necessary question or the existing attempt limits. Never repeat unchanged reads. |
| Buddy attempt and Graph services | Own durable state, alias binding, authority, revision, operation key and recovery. Reconstruct after interruption without retaining a worker lease. |

Replace the [exclusive Connect branch](../../apps/live_control_server/services/pi_world_loop.py) and [worker’s forced stop after an observation](../../apps/pi-worker/main.ts) for J01. Keep a single source of tool definitions. Demonstrate that a tool result can change the next operation. Skip retrieval, extra votes and generated prose on a fully resolved write. The shared scheduler still owns search, traversal, evidence budgets and citations.

### Replace the synthetic tool incrementally

Today [the worker](../../apps/pi-worker/main.ts#L77) emits an argument-free `apply_selection`, filters tool messages and stops after writing. [The Python host](../../apps/live_control_server/services/pi_world_loop.py#L164) runs a predetermined decision, application and writing sequence. [Surface menus](../../src/application_state/agent_conversation/surface_action_catalog.py) and [Build policy](../../src/application_state/agent_conversation/build_intentional_response.py) separately decide which work can be named.

1. **Discover.** Extend the existing runtime port and host adapter. Domain owners register an operation once with a stable name, description, typed arguments and result, effect, availability, executor and recovery method for effects. Project both the Pi tool definitions and Jev choices from these definitions. Check parity in tests. Keep benchmark expectations independent. Avoid a second registry in TypeScript.
2. **Choose.** Start with a compact set relevant to the objective, current work, prior results and permitted domains. Offer discovery of other authorized families when necessary. Never load every document, editor snapshot or tool schema for ordinary chat. If only one valid deterministic continuation remains after an explicit choice, execute it without another model call. A single available tool alone is no evidence of intent.
3. **Call.** Reuse the [configured Jev transport](../../src/application_state/agent_conversation/jev_retrieval_contract.py), dialogue checks and worker framing. Convert a valid Jev selection to a named Pi tool call with typed arguments. Resolve entity, direction, predicate and other finite choices from offered options. Carry user-supplied numbers and wording exactly. Use a writer or domain generator for new content. Do not assume Jev emits arbitrary JSON or code. Reject unoffered choices and malformed arguments before dispatch.
4. **Execute.** Route Pi tool execution through the host to the same application command used by the UI. Recheck actor, World, object, revision, evidence and command-specific authority at execution. Keep checks currently in HTTP handlers when extracting shared application services. Never expose arbitrary HTTP, SQL, browser clicks or whole-state replacement to the model.
5. **Continue.** Return a typed observation. Rebuild the next decision from the objective, unresolved work and relevant observations. Enable the next tools through Pi's turn context. Retain only the information needed for the next choice. A saved receipt can render a short response directly. Generated prose can be an intermediate artifact. Preserve the existing reply writer for authored answers.
6. **Stop.** Finish when all requested effects have evidence or report exactly what remains. Bound calls, elapsed time and repeated decisions under the existing attempt budget. Stop a repeated action on unchanged inputs with no new evidence. Do not hold a worker lease across a human answer or long provider job. Resume through durable state.

Keep the [shared retrieval scheduler](DECISION-action-and-retrieval.md) responsible for candidate acquisition, evidence bounds, citations and stopping. A lookup can use its existing Jev decisions. Avoid an outer vote for each inner read. Batch independent authorized reads, serialize dependent mutations and skip rechecking settled facts. The current explicit Graph command must stay fast and atomic through migration.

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

## Implementation boundaries

| Where the behavior lives | Reuse | Build or remove |
| --- | --- | --- |
| [Graph](../../apps/live_control_server/services/conversation_graph_write.py) and [publication](../../apps/live_control_server/routes/graph_authoring.py) | Shared preparation, validation, commit and receipt lookup | Expose the existing commands. Replace full-view name scans with authorized exact lookup that reports ambiguity and incomplete coverage. Retire the separate chat dispatcher after parity. |
| [Plan transformations](../../apps/live-control-ui/src/planSurface/planPlayableAuthoring.ts) and Build | Native editor transactions, stable elements and existing saves | Extract shared transformations from control callbacks. Use a generation-bound client command for mounted dirty work. For saved work use the same transformation on a verified snapshot. Never require a hidden editor or duplicate the rules in Python. [Clipboard copy](../../apps/live-control-ui/src/buildSurface/BuildCopyForPlan.tsx) needs a real transfer command. |
| [Run](../../apps/live_control_server/routes/play_runs.py#L370) and [Combat](../../apps/live_control_server/routes/combat_encounters.py) | Edition, session, roster, adoption, review and roll owners | Expose narrow transitions wherever the browser currently assembles the whole progress payload. Keep session and Plan edits distinct. |
| [Media](../../apps/live_control_server/routes/media_images.py) and [mechanics](../../apps/live_control_server/routes/statblock_candidates.py) | Generation, validation, save, association and version owners | Separate provider jobs from persistence. Recover the same job. Never generate a replacement on unknown provider status. |

## Model policy and evidence

Default to Jev for semantic choices. Use deterministic code for known continuations, validation and readback. Escalate unresolved reasoning only if a measured comparison supports it. Preserve existing specialist calls with defined purposes. Never let an escalation substitute a target or expand authority.

At the first compositional milestone compare Jev-first, a general reasoning control and selective escalation in the isolated benchmark harness. Hold tools, fixtures, provider budgets, retrieval, permissions and scoring constant. Count all calls and costs. Compare complete outcomes, wrong destinations, avoidable questions, first useful response and p95 time. Keep alternate strategies out of production dispatch. If comparative evidence is incomplete, report it and retain the Jev-first default without claiming superiority.
