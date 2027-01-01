# Phase 3A • What reaches the next conversation

[Goal and acceptance cases](../Roadmaps/GOAL-narrative-and-creative-memory.md) · First audit, 2027-01-01. No runtime changes. This is a decision about the first experiment. Cross-chat delivery remains open.

**The narrow gap is carrying a selected idea into a relevant new conversation without importing the old chat.** Within one conversation Buddy already reconstructs speaker history. Copying the whole session would also bring back abandoned options, incorrect answers and unrelated private material.

## Current path

Serving reference [cefca277b243](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/53208412043). Source inspection b22fd591757c on main. The worker, agent turn service, Pi World loop, source acquisition, conversation repository and dialogue projection matched that serving reference. Subsequent main 0c1ef7f745ff includes a Story UI. No claim that this UI or its narrative view shipped with the serving reference.

~~~mermaid
flowchart TD
  A[Send with page and World] --> B[Host checks owner and conversation]
  T[(Saved turns in this conversation)] --> B
  B --> C[Project eligible dialogue and pending objective]
  C --> D[Domain then Action]
  C --> P[Pi start messages]
  D --> P
  P --> R[Authorized read or typed action]
  R --> G[Core passages and source revisions]
  G --> P
  P --> W[Writer projection]
  V[Eligible World voice] --> W
  W --> S[Saved reply and evidence]
  R --> E[Effect and revision receipt]
  E --> S
  S --> T
~~~

| Boundary | What survives and where to verify |
| --- | --- |
| Browser → host | Page at Send, World, conversation, client turn and durable attempt scope the work. A page identifies context. It grants no right to reuse another chat. Follow [turn opening](../../apps/live_control_server/services/agent_turn_service.py) and [library](../../apps/live_control_server/routes/conversation_library.py). |
| App → opening | [opening_pairs](../../src/application_state/agent_conversation/repository.py) pages backwards by sequence within World and conversation. The ordinary reader loops over batches of 50 and passes complete_history=True. The separate bootstrap path in agent_turn_service uses [opening_dialogue](../../src/application_state/agent_conversation/dialogue_projection.py) and its own limit. Do not extrapolate either path to every consumer. Prior graph saves and revision objectives have separate bindings. |
| Host → Pi | [World opening](../../apps/live_control_server/services/pi_world_loop.py) constructs role/content pairs plus this question. [The worker](../../apps/pi-worker/main.ts) feeds start.messages to runAgentLoop. The empty initial context does not imply an empty prompt. The ordinary prefix has no slots for replaying prior native tool calls. |
| Pi → provider | transformContext keeps the prefix and, for applicable review, a validated latest observation. The ordinary writer projects prior speakers into dialogue_reference and separates rules, evidence and current question. Tool results cannot become new speaker instructions. Inspect each specialist separately. |
| Read → evidence | [Source acquisition](../../apps/live_control_server/services/world_source_acquisition.py) checks readability and tracks anchor, evidence, artifact and revision together per turn. [Source passage opening](../../apps/live_control_server/services/agent_source_passages.py) has dedicated saved-evidence readers. Reopen authorized spans after validating their pins. Keep a citation distinct from the model having seen the passage. |
| Effects → next Send | [Conversation service](../../src/application_state/agent_conversation/service.py) owns saved turns and deletion. A saved document has a separate document and revision identity. A write receipt is history, never an instruction to repeat the write. The audited dialogue query cannot choose a decision from another conversation. |

## Observations and limits

Retained private Elderwyld fixtures below are historical deployments. They establish what the captured requests contained. They are separate cases, not one continuous production journey.

- **Creative Partnership**, 04f096967de8, group A. Across six Sends, Domain and Action each received 0 through 5 completed exchanges. All 15 earlier request/reply pairs matched Luna’s corresponding nested speaker text exactly. The GM retained several possibilities and explicitly removed one detail. The final request was for a card in chat. It did not authorize saving anything.
- **Authoring and Revision**, c4522c74073e, job 1. The host retained five sequential turns including a campaign clarification, brainstorming and creation. Domain, Action and the create_document request each had four prior exchanges on turn five. The saved turn includes a document ID and work revision. This does not establish cold restoration.
- **GM Workflow**, c4522c74073e, job 1. The first writer input contained the incorrect name and lacked the correct one. The second contained both after a targeted follow-up. The saved answer changed to the verified name. Recalling the earlier assistant answer as a settled fact would amplify the error. Inspect evidence priority separately from history retention.
- **Cold worker**, Node 22.23.0, pinned lock, 36 worker tests passed. Rebuild with npm ci --ignore-scripts and npm run build in apps/pi-worker. Following the World discussion fixture in [worker tests](../../apps/pi-worker/worker.test.mjs), pass the last creative question and its ten earlier role/content messages to a fresh process. Stub the discussion ballot, evidence material and completed reply. Repeat in another new process with just the question. Both emitted world → context → write → complete. The projected history contained exactly ten then zero messages. No model traffic. This tests the IPC boundary. It does not exercise App restart, access revocation or deletion.

## Upstream study

Pinned source inspection, no upstream deployments or timing measurements. Separate code present in a library from behavior Buddy has enabled.

| Implementation | Mechanism and operating cost | Decision and failure to guard |
| --- | --- | --- |
| [Pi agent core 1.10.0](https://github.com/earendil-works/pi/blob/23b38e60d3506a7fefc2b31db65e680f4d7a8350/packages/agent/src/agent-loop.ts#L123) | Combines caller context and initial messages. Transformation precedes provider conversion. Rehydration can be local. Extra history still costs input tokens. | **Reuse** typed messages and conversion hooks. Restoring state upstream of a projection that discards it gives the writer no new evidence. |
| [Pi SessionManager](https://github.com/earendil-works/pi/blob/23b38e60d3506a7fefc2b31db65e680f4d7a8350/packages/coding-agent/src/core/session-manager.ts#L579) and [compaction](https://github.com/earendil-works/pi/blob/23b38e60d3506a7fefc2b31db65e680f4d7a8350/packages/coding-agent/src/core/compaction/compaction.ts) | Parent entries select a branch. Context reconstruction handles compaction and retained messages. Generating a model summary adds work. These facilities live in the coding agent outside [Buddy's dependencies](../../apps/pi-worker/package.json). | **Adapt** lineage and reconstruction principles. Decline a parallel filesystem transcript. A summary that flattens sibling branches can resurrect a rejected idea. |
| [Hermes store](https://github.com/NousResearch/hermes-agent/blob/0e8d3a41d255aff305891db9d26bd09ff6d16b9e/tools/memory_tool_store.py#L562) and [session search](https://github.com/NousResearch/hermes-agent/blob/0e8d3a41d255aff305891db9d26bd09ff6d16b9e/tools/session_search_tool.py#L1206) | Curated memory and user entries are separate from transcript search. Load deduplicates entries and freezes a prompt snapshot. Tools add, replace or remove, reject ambiguous targets and can detect drift. Search can recover surrounding messages. Each injected entry consumes prompt space. | **Adapt** targeted edits and separate evidence lookup. Use stable IDs, exact source turns and GM correction history. File snapshots alone cannot guarantee Undo or immediate withdrawal from a warm prompt. Search hits can contain superseded claims. |
| [OpenClaw flush plan](https://github.com/openclaw/openclaw/blob/622d2e593b24d92e2cdacb8c5634e1b35ce560ce/src/auto-reply/reply/memory-flush-plan.ts#L124) and [source sync](https://github.com/openclaw/openclaw/blob/622d2e593b24d92e2cdacb8c5634e1b35ce560ce/extensions/memory-core/src/memory/manager-source-sync-ops.ts#L106) | [Workspace notes and curated memory](https://docs.openclaw.ai/concepts/memory) can be searched separately from transcripts. Pre-compaction can spend a model turn. Incognito suppresses the plan. Built-in notes need writable access. Index sync removes stale files and tracks sessions separately. | **Adapt** stale source invalidation. Decline compaction as the sole capture trigger. A GM can leave a short conversation long before compaction. Removing a search row cannot retract an independent copy in another note. |

## Decision for the next proof

Compare production with native same-thread restoration, selective decision recall, then both together if each contributes. A fresh thread must not inherit a previous transcript. Keep the same model settings and World brief. Use the actual writer inputs and effects as evidence.

1. Resolve “the second one” against the prior options at decision time. Retain a reference to both turns, the selected content, who chose it, the rejected alternative and the still-open question. A provisional suggestion cannot promote itself. Test explicit correction and withdrawal.
2. In a fresh relevant conversation, surface only the authorized, current decision with provenance. Test a nearby unrelated request that should receive nothing. Verify that changing user, campaign or World excludes it. Verify forgetting after restart and removal of the originating chat. Avoid another lookup model on routine turns.
3. Keep Core as the source of World evidence. Use the [narrative projection](../../src/graph_memory/extraction/corpus_reader/narrative_view.py) as a pointer. It can join references to earlier passages in the same campaign. It supplies no bodies or proof of causation. Use existing permission-checked reads. Never infer past knowledge from session number alone. A current character seed cannot certify what the GM knew before that session. If the old revision or availability date is absent, label the historical verdict unknown.
4. Keep creative intent in Buddy. Preserve the existing [World voice](../Roadmaps/GOAL-world-creative-direction.md) independently. Require an OverMind ownership decision before changing shared contracts. No storage engine or new tool is selected here.

**Still open in 3A.** Follow one uninterrupted Elderwyld trajectory through correction, save, actual restart, new chat and deliberate forgetting. Verify the trace at each consumer and the historical version boundary in Core. Test upstream maintenance behavior where practical. Compare usefulness, failed dependencies, repeated reads, first useful output, completion median and p95, tokens and cost before selecting the implementation.
