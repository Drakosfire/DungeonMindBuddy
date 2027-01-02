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

## Cold restart across conversations

[Regression test #10713](../../tests/test_creative_memory_boundary.py) checks the ordinary discussion path at the HTTP boundary. It uses disposable PostgreSQL, real Pi workers and scripted providers. It checks worker exit, matching Domain and Action history, writer speaker text, and exclusion of full prior utterances from the three fresh requests. The permanent test uses generic text to keep campaign data private.

A separate private replay ran **serving source cefca277b243** with locked Core b104c2c and worker SHA256 acb1ef5d1c023eac990e95295ea1bc973bb6958e882e8c24d1b4da54b5d23619. The disk-backed B01 restore verified the existing manifest across 81 pages, 208 sources and two campaigns. 78 pages had no recorded coverage issues. The App database migrated to 0308. The harness supplied a fixture owner and scripted the provider results. It launched the mounted app and worker in a separate process for each Send. This exercised local clones, with no live inference or production writes.

| Request | Prior pairs in both decisions | Prior speaker messages at writer |
| --- | --- | --- |
| First five retained turns on Build | 0, 1, 2, 3, 4 | 0, 2, 4, 6, 8 |
| Final question on Workspace in a new chat | 0 | 0 |
| Same question after reopening the original on Workspace | 5 | 10 |

All prior text matched in the reopened conversation. The fresh question referred to an unspecified earlier idea. It is a useful isolation control. It cannot establish that Buddy should have inferred a particular source chat. Keep the explicit speaker history isolated when adding decision recall.

**Anchored control.** In a separate counterfactual B01 variant, the GM adopted the second option, rejected another, left one outcome open and corrected a specific detail. The follow-up independently identified the scene. The exact correction appeared in none of the three fresh requests, all three reopened requests and none after removing the test conversation from the isolated clone. Service lookup confirmed removal. The first test assertion mistakenly expected the correction to be absent when the GM supplied it. The corrected run counted that occurrence separately.

These results establish where the recorded text is available. Scripted replies cannot establish whether an unprompted writer would use a memory, infer something similar, or retrieve related facts independently. No live model latency, cost or quality claims follow.

### What the history can establish

At the serving Core pin, [fictional time](https://github.com/Drakosfire/DungeonMind/blob/b104c2c861aad63443fc4c6cec634c9bc7e41e07/src/dungeonmind/application/fictional_time_query_service.py#L24-L49) requires a stored revision and a caller-supplied claim bundle. [Publication history](https://github.com/Drakosfire/DungeonMind/blob/b104c2c861aad63443fc4c6cec634c9bc7e41e07/src/dungeonmind/application/publication_history.py#L42-L70) scans ancestors for finalized reviews under the selected reviewer and schema. Neither establishes when a GM heard an unrecorded detail. Buddy’s saved passage reader checks the precise source anchor against the historical graph revision. If unavailable, it fails without substituting the latest text.

The prior private B01 historical controls already distinguish an earlier recap with no stated species, an isolated hypothetical revision, and a later disclosure. Retain those separate histories. Do not promote a synthetic fact into the recovered original.

### Saved preparation and conversation-only decisions

The retained Elderwyld Authoring and Revision run at 04f09696 connects a recap, campaign selection and brainstorming to a new preparation document. On Send five, Domain, Action and the document writer each received all four earlier pairs verbatim. The saved turn identifies the new document and its first revision in the effects ledger. The preparation preserved an unresolved choice. This is evidence of saving, not of later recall.

The cold control at cefca277b243 copied that revision's exact Markdown into a new isolated document. This gives the copy a different identity. Each probe asked the same question in a new process and chat. Scripted decisions and answers test the path to the writer independently of model quality.

| Path | What reached the writer |
| --- | --- |
| Workspace discussion | No prior speakers or distinctive preparation sentence |
| Build discussion with the page open | Page context, without that sentence |
| Build saved read before verified publication | No matching sentence in the earlier run |
| Build saved read after verified publication | A section containing the sentence in native body evidence |

The first replay used the wrong test data type and later attempts mishandled the separate navigation ballot and its transport. These interruptions remain in private logs. In the successful publication control the same App revision went from no verified link to a Core registry source with matching content hash and zero uncovered bytes. The [publication sweep](../../apps/live_control_server/services/page_search_backfill.py#L36) acknowledged 30 items and deferred 52 with missing saved recap commands in this clone. Only the target was checked for successful publication. Do not infer current hosted coverage, campaign membership or a played event from that result.

[Build focus](../../src/application_state/agent_conversation/jev_retrieval_contract.py#L891) scopes Core retrieval. After publication the scripted selector chose lexical navigation and was then offered four passages. This verifies a route for reading saved prep. It does not show whether an autonomous model selects the right passage or uses it well. No live inference or production writes were involved in the replay.

**Architecture decision.** Keep published prep in Core. When a GM adopts an idea in chat, the decision and its standing belong to Buddy. A document may cite or develop that idea without establishing that it happened. The first proof should test the decision alone, with no answer-bearing page. Require source and permission checks even when the target chat has no prior turns. A full transcript copy would fail the unrelated-chat control.

**Next.** Measure an independently anchored cold follow-up against the serving baseline, with a nearby unrelated request, correction, withdrawal and source deletion. Keep the recovered historical evidence distinct from the controlled variant. Verify publication for every required document before scoring evidence recall.

## Phase 3B • Decision binding

The [binding](../../src/application_state/agent_conversation/creative_decisions.py) is a pure host contract. It does not activate memory. The first diagnostic targets a new GM chat after a creative choice, correction or withdrawal. In six scripted controls at release 8f22cc02, the identical follow-up produced identical Domain, Action and writer request bytes after adoption, correction, withdrawal, deletion and no history. The unrelated question differed. These controls measure the direct route only.

- The semantic producer names the zero-based offer exchange and paraphrases the adopted idea, rejected alternatives and open questions. The index identifies the exchange, not a position in unstructured prose. Semantic fidelity inside a single reply needs independent grading. A suggestion or uncertain choice must not produce an adoption.
- The host supplies the ordered, authorized offers and a distinct completed GM decision turn. It checks the origin actor and exact visible pair. A missing historical actor cannot be inferred from current World ownership. A correction supplies a complete replacement against the selected revision. A withdrawal closes that lineage.
- The storage owner must supply the current head, enforce atomic comparison on update, and reload all sources under current permissions. Archive alone does not revoke access. Exclude trashed, deleted and revoked sources. Never query an older matching revision as a substitute. Only after relevance selection may the writer receive the current creative choice as data. It grants no permission and cannot establish a played event.

[Boundary tests](../../tests/test_creative_decisions.py) use typed selections. Persistence, autonomous selection and request integration remain separate proofs.

### App storage contract

[App 0309](../../src/application_state/migrations/versions/20270102_0309_creative_decisions.py) adds empty origin and revision tables without touching existing chats. The [store](../../src/application_state/agent_conversation/creative_store.py) has no active runtime caller yet. Pin the original scope in the same transaction that first accepts the Send. Never backfill ownership. Only the host supplies the live GM scope and dialogue authorization. Use the caller's transaction, recheck the selected head at use and preserve ordinary Send if memory is unavailable.

A correction retires the preceding head atomically. A withdrawal supersedes it with a closed record. Trash suspends reuse. Erasing any source cascades through its dependent revisions, leaving any earlier superseded rows ineligible. Both tables participate in App fingerprints. Restore a complete App snapshot with a compatible reader and verify the fingerprint. Never reconstruct decisions by replaying dialogue or downgrade a populated store. The [database tests](../../tests/application_state/test_creative_decision_store.py) exercise the storage API with explicit selections and a test authorizer. They confer no model or production credit.

### Direct discussion selection

[Creative writer format](../../src/application_state/agent_conversation/creative_writer.py) extends the ordinary answer with a nullable choice. Only an ordered prior exchange is eligible. The response prompt adds the named instruction layer only for this shape. The first answer retains its original schema and instructions. No extra request is needed. This contract alone does not enable the format at dispatch or persist decisions.

The host must verify the original request, retain raw responses, validate the ordinary answer separately and resolve any proposed exchange against the exact authorized speaker pairs. Invalid proposals grant no authority. A correction or withdrawal requires an unambiguous live decision and matching expected revision. Preserve questions and rejected options as such. The [tests](../../tests/test_creative_writer.py) check encoding, rejection and instruction provenance. Whether the model correctly recognizes a real choice remains an empirical question.

### Direct GM changes in App 0311

A direct edit is a GM decision about preparation. It creates no chat turn and grants no new source access. The authenticated caller supplies the current scope and source authorizer for inspection and every change. A correction or replacement supplies the complete new choice or exclusion. Undo steps back through direct edits on that choice. Forget permanently closes the choice for reuse. It leaves the private change history with the source records until those conversations are erased. It does not erase conversation text.

[The editor](../../src/application_state/agent_conversation/creative_management.py) locks the live revision and checks its expected digest before appending the change. Even undoing to identical text produces a fresh digest. The recorded time describes the GM change, never an event in play. [Inspection](../../src/application_state/agent_conversation/creative_library.py) and cold recall use the latest change. The chat extractor cannot overwrite a manually managed choice based on an earlier transcript.

The [migration](../../src/application_state/migrations/versions/20270102_0311_gm_choice_changes.py) adds an empty change list to each revision. It follows the Graph display cache at 0310. Originals keep their existing hashes. Drain older readers before enabling writes. After the first edit use a 0311-aware reader for recovery, since older readers would see the original choice. Preserve the entire App snapshot and verify its fingerprint. This storage change alone enables no UI or hosted capture.

### GM inspection and management API

The conversation library exposes GET `/api/live/agent/worlds/{world_id}/conversations/creative-decisions` and POST on that path plus `/{adoption_id}`. The returned list is private and uncached. Each change supplies the displayed revision hash as `expected` and one operation. Correct and supersede require the full replacement. Undo and forget carry no replacement. A stale or unavailable choice returns 409 without disclosing another user's selection. Re-read before editing again.

The server derives GM identity and the World lore scope independently of request data, checks ownership again inside the transaction and keeps hosted and local choices separate. No guest, campaign or hypothetical branch selector is supported. Hosted capture remains disabled in this slice.
