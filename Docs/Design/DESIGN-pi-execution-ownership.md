# Pi execution ownership

Started at Slice 4A on Buddy main at `ba137a1604a`. Updated as each entry moves. This inventory covers live conversation entry points and the operations they reach. It does not establish that every legacy entry is reachable from the current World composer. Use the [roadmap](../Roadmaps/ROADMAP-conversation-first.md#4-retire-the-remaining-competing-orchestration) for acceptance.

## World runtime contract

Canonical ownership and extension rules for personal World chat. Follow the
[runtime decision](DECISION-agent-runtime-and-semantic-adjudication.md),
[Jev-first contract](DESIGN-jev-first-pi.md), [context decision](DECISION-agent-context-compilation.md),
[prompt standard](DESIGN-prompt-composition.md) and [recovery contract](../Roadmaps/ROADMAP-conversation-recovery.md).
The [host design](DESIGN-unified-world-conversation.md) owns admission and delivery.
Apply the same rules to local operator exercise of the personal host.

1. Add a page by registering identity, authorized references and optional capabilities.
   Never introduce another Send path, intent classifier or editor prerequisite.
   The absence of capabilities leaves dialogue, correction and recovery available.
2. Admit the original World, conversation, client key, actor and origin once.
   For each attempt requiring semantic work, enter one Pi invocation before the first
   decision. Pi schedules Jev, reasoning, tools and continuation. The bridge may
   validate the expected protocol event and reject drift. It may not synthesize
   an unrequested decision or open a second loop. Trace the event that caused each
   dispatch. Deterministic receipt replay, authorization and direct UI controls
   need no new model call.
3. Add a tool at its domain authority. Resolve model aliases on the host, recheck
   actor, scope, target and budget at use, record the actual outcome and return
   the observation to Pi. Keep proposals distinct from committed effects.
   Reconcile uncertain effects by original identity before attempting another write.
4. Extend context through the authorized compiler and dispatch through GenerationEngine.
   Preserve speaker, source, omissions, selection and evidence links. Test the final
   serialized request. Keep operator IDs and diagnostics outside the model request.
5. CONVERSATION maintains the runtime, local-only configuration and private event
   export contracts. THINK WITH ME owns their independent consumption, scoring
   and tuning. New controls need versioned defaults, validation, authority and
   serialization tests, and replay examples. Never accept experiment settings
   through a browser or production request. Keep private exports out of ordinary
   telemetry. See the [handoff requirements](../Roadmaps/ROADMAP-conversation-first.md#working-agreement-with-think-with-me).
   These are requirements. Acceptance still needs independent evidence.

Hosted World turns borrow the app's Jev HTTP transport for the wire exchange.
The SDK, authorization, lifecycle writes and Pi invocation belong to the
original turn. The hosted event loop owns connections and response streams.
Overlapping exchanges can open independent connections, and idle connections
expire after 30 seconds.

### Reversible tool decisions

Apply the [reversible work decision](DESIGN-unified-world-conversation.md#reversible-work)
at each tool. Record the current instruction independently of the sources
that supplied arguments. Verify what reached the actual tool, including
early corrections, later rejections and omitted material. Revalidate object
identity and permission at commit. A routine internal transaction check
need not become a second user decision. A rejected argument should leave
the GM a useful way forward and retain available provider accounting.
Use [ACT](../../evals/plan-authoring-benchmark.md#act-show-and-undo) to
contrast direct execution, discussion, ambiguity and recovery.

## Slice 8 entry audit

The initial review compared main `3d9c1b20eef` with standalone deployment
`0470fc34831`. The later [combined publish and activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50918397297)
served `e4da52152e1`. Use that receipt as the predecessor for the
[Slice 8 port](https://github.com/Drakosfire/DungeonMindBuddy/pull/8471).
The [handoff](../Reports/REPORT-conversation-slice-eight.md) records the
final main revision, selector checks and independent tuning evidence.
The table describes the original audit and the corresponding checks.

| Boundary | Finding and disposition | Proof still required |
| --- | --- | --- |
| [HTTP entry](../../apps/live_control_server/routes/agent.py) | The UI sends World mode with no primary work. [World question](../../apps/live_control_server/models/agent_turn.py) covers build, plan, play and workspace. The route can inject agent_turn_runtime from app state. No production assignment found in apps. Preserve explicit test doubles. | Guard all four origins at the actual default selector, including factory precedence and failure without fallback. |
| [Default selection](../../apps/live_control_server/services/agent_turn_service.py) | The default [World runtime](../../apps/live_control_server/services/play_jev_harness.py) calls run_conversation. SavedDiscussion and work-bound branches are separate request shapes. Retain until their own consumers are audited. | Disable legacy alternatives under a mounted request. Keep [no-capability and draft tests](../../tests/test_plan_jev_harness.py). |
| [Bridge](../../apps/live_control_server/services/pi_world_loop.py) | The World opening predicts read, placement, revision, session and action events from the accepted selection. The [worker](../../apps/pi-worker/main.ts) resolves tools and prepareNextTurn. Event validation alone does not prove which side directed continuation. | Compare actual ordered frames and model IDs for direct, optional read, follow-up, denial, clarification, action, interruption and recovery. Fail on unsolicited dispatch or double start. |
| [Writer](../../apps/live_control_server/services/plan_jev_writer.py) | Pi projection, provider construction, authorization and retained-writer recovery share the execution boundary. Current [capture](../../evals/think_with_me/pi_capture.py) is evaluator-specific. | Provide supported local configuration and private export at the runtime boundary. Verify actual bytes, negative cases, cold bootstrap and offline replay before retiring any current reader. |

## Entry and exit map

| Entry | Current execution | Required disposition |
|---|---|---|
| [Agent route](../../apps/live_control_server/routes/agent.py) | `_execute_turn_in_session` admits one `execute_agent_turn` with the original client identity. [Turn service](../../apps/live_control_server/services/agent_turn_service.py) binds scope, claim and provider budget and constructs the runtime. | Keep admission, cancel, renewal, durable status and exact reply matching. The service selects the admitted adapter. Pi owns the next semantic step. |
| World question from any surface | [WorldPiRuntime](../../apps/live_control_server/services/play_jev_harness.py) enters `run_conversation`. [Bridge](../../apps/live_control_server/services/pi_world_loop.py) starts `_world_opening`. [Worker](../../apps/pi-worker/main.ts) invokes Pi before the opening. | Keep one start. Tool results, decisions, writer and termination must belong to that invocation. |
| World discussion, saved work, draft and World reads | Pi receives the admitted dialogue directly. The bridge serves reads, [review](../../apps/live_control_server/services/pi_evidence_review.py) and Jev choices before Pi projects the [writer](../../apps/live_control_server/services/plan_jev_writer.py) input. | After a newly settled page or session batch, Pi can reconsider a specific gap within a two-review ceiling. A second review requires another selection with new results. Exhaustion, no progress, revocation or an uncertain dispatch cannot renew the previous offer. |
| Adventure or Build suggestion from World | The opening registers eligible proposals. In that same Jev call, only a majority for the offered proposal and a majority for an action as the requested result permit placement. A correction stays in chat if the votes disagree. An independently requested source read still runs. Neither vote grants editor access. Pi requests [placement](../../apps/live_control_server/services/conversation_placement.py) after any source reads in that invocation. Only the retained suggestion can request an editor. | Moved in 4B. Keep origin, revision and reservation checks. An unavailable target leaves the writer in chat. Verify correction versus edit intent separately. |
| Registered action or preview | [Opening](../../apps/live_control_server/services/conversation_opening.py) resolves a binding. World registers actions, their eligible previews and a separately admitted pending answer in the original invocation. | 4B turns the selected registration into the current Pi offer. Keep authorization at claim and use. A preview has no write authority. |
| Graph connection or creation | [Graph writes](../../apps/live_control_server/services/conversation_graph_write.py) supply finite argument offers from [Graph execution](../../apps/live_control_server/services/pi_graph_connect.py) to the original World invocation. The earlier standalone entry is still available to specialist and receipt recovery callers. | 4B consumes typed calls and observations within the first invocation. Preserve direction, identity, dependent step keys, journal and reconciliation. |
| Combat preparation | [Roster action](../../apps/live_control_server/services/conversation_roster_action.py) resolves the saved scene, selects and validates rows, and asks or commits. | 4B returns the transaction outcome to the selected Pi tool. Keep the scene pin, authorization, source spans, transaction and repeat versus replay semantics. |
| Passage change or preview | [Passage binding](../../apps/live_control_server/services/conversation_passage.py) resolves the authorized source, compares candidates and returns a question, preview, change or no-change result. | 4B returns the durable change, question or decline to Pi. Keep target validation, conditional write and Undo. |
| Clarification, correction or cancellation | `PendingOpening` and registered resolvers bind the question to the existing objective. [Revision selection](../../apps/live_control_server/services/revision_selection.py) can request comparison or replay. | World now releases the worker at the question. The next Send binds the retained objective and resolves it inside the new invocation. Do not interpret a settled answer again. A new topic gets no inherited write authority. |
| Earlier work-bound Build entry | The [Build harness](../../apps/live_control_server/services/build_jev_harness.py) registers the native document before opening. The selected owner consumes pending scope, reference, media or writer work inside the original invocation. Reviewed actions bind their saved operation before supporting reads. | Writer recovery uses persisted work. For retained pre-native Graph work, the broker limits Jev ballots, authorized read batches and evidence dispositions. Pi consumes each new grant and ends retrieval before writer selection. No fresh request may bypass native GM authority. |
| Earlier work-bound Adventure and active session entries | The [Adventure adapter](../../apps/live_control_server/services/plan_jev_harness.py) registers the document manifest and offered actions before the first intent call. The selected tool resolves the existing editor scope, placement and authorized reference catalog. Pi consumes its resulting ballots on the same lease. Frozen pre-admission SDK requests keep their original wire.  [Active session](../../apps/live_control_server/services/play_jev_harness.py) now uses the same Pi invocation for the initial Jev request, actions, reads and its immutable session writer. The [driver](../../apps/live_control_server/services/plan_jev_driver.py) resumes retained ballots through Pi. | Keep the retained ballot on the same invocation. Active session is a context of Adventure. |
| Fallback and injected runtime | Turn service can construct [SavedDiscussion](../../apps/live_control_server/services/saved_discussion.py), which sends directly and can loop over Rules. The runtime port also supports injected callers. | The default World question selects WorldPiRuntime before this fallback. Do not route World to SavedDiscussion. Keep test doubles outside product selection. The separate Hermes integration must never become a fallback for World. |
| Replay, retry, interruption after an effect | Turn service first examines saved turns, prepared proposals, registered recovery and Graph journals. A retained writer can start without a fresh opening. | Keep exact receipt recovery deterministic. For unresolved model work, build one invocation from frozen authority. No new opening on a settled choice or second dispatch on an ambiguous attempt. Independent chat remains available. |
| Direct UI actions | Accept, reject, Undo and citation opening use deterministic controls and domain validation. | Retain checked receipts and scope. These controls do not require a semantic agent turn. |

## Slice 6 execution and recovery

A World opening retains one Pi invocation. The worker no longer invents a
conversation read for existing dialogue. The opening Jev vote binds the
available scope. In the reply phase the current tool menu determines whether
Pi may request another source. The former separate review stage and the
adapter that manufactured a read call from a text vote are gone.

- `apps/pi-worker/main.ts` consumes the provider call ID and validated detail
  in the registered read tool. It rejects reuse and closes projected replies
  with committed prose. Session, revision and effect receipts keep their own shapes.
- `pi_world_loop.py` transports offers, observed evidence and terminal replies.
  `pi_evidence_review.py` requires a settled, authorized World page or session
  batch and a remaining offer. A maximum of two inferences can request
  additional evidence. `action_arguments.py` binds dispatch and usage.
  Jev resolves finite candidates. Buddy enforces permission again at use.
- `plan_jev_writer.py` uses the same guarded GenerationEngine turn interface
  with no tools for the final schema and citation checks. A discussion with
  no read has one opening and one generation. A read request can add a
  decision before final writing. The open-ended inference cannot override
  a Jev scope decision, expose an unoffered record or grant write permission.
- Existing placement, revision, catalog, named argument and action branches
  still enforce owner-specific protocols. They preserve target, replay, Undo
  and effect checks. Final session packets and older retained writer requests
  still use their original provider formats.

For recovery, `NativeWriterAuthorizedV1.pi_direct` records the direct wire
format only when present. Reconstruct an unstarted request with that format
and the original provider attempt. Check the exact authorized body digest
before sending. Absence retains the historical format. A committed reply
survives worker loss. Read it by original identity and never regenerate it.
Before new receipts exist, revert the corresponding release as a unit.
After writes, recover forward with a reader that understands the marker.
Never roll persisted state back to an older schema or renew a spent attempt.

## Enforcement

The [runtime decision](DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction) and [action contract](DESIGN-jev-first-pi.md#cutover-boundary) assign execution to Pi. World transfers have been removed. The worker has one Agent Core call site. A retained ballot exposes its legal operations and request digest. Pi consumes the selected operation, then receives the new offer or settled state. The standalone driver uses this same protocol. Build's catalog service can only return the requested immutable grant. A changed ballot, repeated acquisition ID or refusal prevents new provider work. The active session binds its immutable request digest before the opening. It cannot register a World editor or dispatch a tool after Pi returns. A model choice translated into a typed tool, validation of legal options and a transport exchange are legitimate. A Python handler that selects what to do next and asks the worker to echo that phase remains a competing scheduler.

[CI](../../.github/workflows/test-inventory.yml) runs the [Python call-site inventory](../../tests/test_pi_execution_ownership.py) and [worker suite](../../apps/pi-worker/worker.test.mjs). The inventory counts direct calls in the server and checks known imported names and owners. The worker check inspects TypeScript execution sites alongside real bundled protocol tests. Remove each temporary entry with its owner. Do not add a matching exception for a new competing path.

These are structural checks. Dynamic dispatch, an extra iteration at one call site and indirect provider calls require execution evidence. For each attempt capture the start, each authorized offer and selected operation, effect key and receipt where applicable, observation, next decision and terminal reason. Separate the later answer to a clarification from a nested invocation. Exercise a duplicate opening and tool dispatch, a terminal followed by a model call, and a lost commit acknowledgment. Run the mounted controls as well as the [paired and supplemental evidence](../../evals/think_with_me/supplemental.md).

## Slice 4 observation boundary

The [release measurement](../../evals/think_with_me/pi-single-loop-2026-12-21.md) bound each of 79 Slice 4 World replies to one Pi start, the ordered event chain and a written terminal. All 79 writer inputs were projected by Pi. The paired correction stayed in chat. The explicit Adventure proposal passed through placement and writing in the original invocation. Two supplemental turns used both evidence reviews.

The benchmark ran the mounted World composer. Legacy callers, injected runtimes, domain writes, clarification and interrupted commits need separate coverage. The observed trajectories do not establish that every callable runtime enters Pi, that every answer is correct or that the release is ready for production.

## Slice 7 optional research scope

The optional `source_scope=optional_v1` contract adds one question to the
existing World opening. Keep the original `requested_work` vote. Only a raw
discussion with an independent `include` vote above half can offer optional
research. Explicit attachments keep their own scoped acquisition path.
Ties, missing probabilities, historical openings, actions and
revision continuations confer no offer. Reconstruct that decision on replay.
It never selects a read or grants access. The host must separately check
authority, budget and the actual native tool call before reading anything.

### Creative continuity in Make

In a fresh World opening with both Graph Add and document creation, the
Make source question (identical in `creative_scope_v3` and `creative_scope_v4`) separates permission to consult the World
from the destination of the reply. A request for prose in chat can still
depend on an established relationship. A source restriction in the current
request or admitted history still applies.

When a Make discussion in Build uses its first native source request,
the host may label the current page in the existing passage menu. Bind
`creative_page_sha256` to the original intent and the authorized Core
producer, revision and content digest. Require an exact saved revision.
A missing or stale match leaves the menu unmarked. The marker changes
no scope, candidate membership, rank, grant or citation. Explicit page
comparisons retain their own separate scope. Replay uses the saved marker.
Drain older readers before writing marked settlements.

Only a linked Make discussion with an affirmative optional research vote
records a creative offer. The v3 parent selects `creative_v1` and the v4
parent selects `creative_v2`. Reconstruct the offer from the original
ballot, including its wording version. The same event supplies the first
tool description at dispatch, authorization and recovery. The writer can
answer directly for a self-contained invention. When it asks for a fact,
use the existing authorized passage path. On the grounded continuation,
preserve an established detail while suggesting a compatible way to keep
the creative payoff. A tentative idea leaves a retcon up to the GM.

With `creative_v2`, the writer distinguishes who proposed an idea, what the
GM adopted and which outcomes someone reported in play. Compare claims
within the same subject, time and branch before warning about a conflict.
Only the writer offered a lookup needs to judge whether an outside fact is
missing. An open page supplies orientation. Its presence alone does not
connect a fictional scenario to the events on that page. A request to
compare preparation with actual play can still use both records.

Older ballots retain their original prompt and tool digest. Deploy compatible
readers before writing the new version. After a new receipt, use forward
recovery preserving these readers. No new store, inference stage or write
permission is involved.

### First evidence request

A fresh, authorized World discussion can now offer one strict `read_source`
function on the same streaming GenerationEngine request that can answer in
prose. No prior lookup or separate planning request is required. Pi accepts
one outcome. A tool request carries its original call ID and argument string
through the worker, transport receipt and source-start record. It spends one
of two evidence opportunities. The authority check runs again at execution.
Jev receives the missing detail for selection within the original World.
Public Rules lookup closes at the first writer and is omitted on continuation.
The subsequent writer receives the admitted evidence and its own attempt ID.

Only the verified request can precede an answer writer. The original
discussion finish cannot terminate evidence retrieval on recovery. Never
replay a tool-capable request through the answer-only recovery path or
redispatch uncertain I/O. Existing terminal recovery and the next Send
remain independent. The host retains scope, lease, accounting, source
authorization, validation and persistence. An offer or request cannot
disclose an editor or invoke an action.

### Continuation from the observed result

On native first requests, Jev selects offered evidence. It no longer has to
predict whether an unseen result will be sufficient. The versioned
`observe_result` field distinguishes these ballots from historical plans.
After a settled read with eligible remaining records, the original question
and admitted dialogue accompany the actual native function call. Its output
holds the new observation and the remaining options once. Pi can finish,
clarify, or spend the remaining opportunity on a focused request. The
existing server checks authorize every read and validate the stop. No new
opening, tool allowance or write authority is created.

The host still owns missing, stale, oversized and unavailable observation
handling. A revoked grant interrupts before material is fetched. A fresh
Send remains possible. Original Jev-led retrieval retains its conditional
batch plan and existing continuation ceiling.

### Exhaustion with unavailable records

The World host can close an exhausted offer even when a selected record
disappears. Match unavailable saved-page handles exactly against the
selected catalogue entries with no successful read. Keep typed missing
session and sheet outcomes separate from successful records. No unavailable
record supplies a read ID, citation or support. This applies only at an
empty remaining offer. Normal success and review still require actual
evidence. Changed access is a denial, never a stale-page fallback.

### World transcript delivery

World conversation renders the same reply Markdown while streaming, while
citation controls load and from saved history. The host attaches verified
citation controls to the saved segments. It must preserve the author's
qualifications, including a final uncited limitation. Rendering may style
the text but cannot delete an answer segment. Navigation changes the next
Send's origin only. No display transition calls the model or saves a
second answer.

### Synthesis within one attempt

The same authorized projection supplies evidence review and the final answer.
Assign each selected session and review revision a local session_group in
first-observation order. This keeps later observations aligned even when
titles are clipped or identical. The number conveys neither chronology nor
permission. Citations still bind one exact passage to a successful read.
The host never merges records into a derived participation claim.

The existing composer adds speaker and adoption guidance only with dialogue
and comparison guidance only with selected session records. Pi interprets
the latest correction, compares evidence and makes recommendations. The
host keeps the ordered original exchanges, validates exact quotes and
persists the reply. No classifier, summary pass or memory write intervenes.

Before a rollout, drain authorized writers on their original worker and
application versions. An unstarted authorization pins the exact request
digest. Reconstructing it with changed instructions or session grouping
can fail that check. Keep the interruption visible and allow a fresh Send.
Never reuse the old authorization for changed bytes. Same-version recovery
does not establish recovery across releases. After new-format turns are
written, recover forward with readers for those turns. Slice 6 remains
a comparison baseline only.

## Maintained regression boundaries

The inventory job runs tests/test_pi_execution_ownership.py. It counts known
server entry points, provider constructors, native generation calls, private
exports and saved-context checks by owner. It detects moved, missing or extra
sites and imported aliases. It cannot establish runtime control flow.

The GM's **Analyze reviewed recaps** action in Adventure starts a saved
Loose Ends job. Its [guarded inference operation](../../apps/live_control_server/services/loose_end_history_model.py)
performs one structured read or synthesis step against the reviewed source
scope. The job owns progress and historical findings. Pi owns conversational
execution.

When Pi selects Adventure opportunities in conversation, the registered
[Loose Ends action](../../apps/live_control_server/services/conversation_loose_ends.py)
uses the turn's approved writer and records both scoped calls on that
attempt. The GM's next turn can select a typed offer. Its receipt and
private effect commit together.

The World conversation runtime job complements that inventory. It builds the
ordinary worker and exercises the mounted host with synthetic providers and
disposable App data. test_local_observer_parity compares the exact Jev and
writer request bytes and saved prose with no installation and with the
version-only observer on all four origins. Other cases cover review limits,
tool selection, denied reads, worker recovery, unavailable capabilities,
draft access, passage execution and revocation during roster selection.
No model quality judgment or production claim follows from those checks.
The existing worker and World UI checks own protocol and browser regressions.

The standalone deployment above was followed by combined publish and
activate runs. The [Slice 8 handoff](../Reports/REPORT-conversation-slice-eight.md)
records the later verified serving parent and reviewed candidate.
