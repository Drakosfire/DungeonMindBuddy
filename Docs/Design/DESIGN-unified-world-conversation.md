# One World conversation interface

**Status** — Governing implementation contract, December 19, 2026. Buddy owns this redesign. The [experience contract](DESIGN-conversation-experience.md) owns reading, focus and placement behavior. The [roadmap](../Roadmaps/ROADMAP-conversation-experience.md) records shipped evidence. This document specifies the replacement and its cutover.

## Outcome and scope

A GM sends a question about a Build page, opens Adventure during a session while Buddy answers, and reopens the conversation. The transcript contains one question and one saved reply. The reply identifies the original Build page. Its citation opens the intended passage. Reviewing a proposed edit takes the GM to the originating page and checks its current revision. The next question uses the work in view when the GM sends it.

A contributor adding a World surface implements context capture and any specialized result views. Sending, progress, recovery, history, conversation selection and dock placement have one implementation. A contributor changing disconnect behavior edits one lifecycle owner and exercises the same acceptance cases on Home, in Build and in Adventure before and during play.

Adventure is a single product surface. Its document and session registrations carry different evidence, permissions and targets. The protocol values `plan` and `play` identify those origins. Starting play changes what a new request can use. It preserves the transcript and cannot change a pending request’s target. The same rule applies when returning to the document.

Scope covers the signed-in World dock on every Buddy page, its HTTP boundary and its saved-turn projection. Home and Graph use that same dock. Index retains a separate complete-response API contract. Hosted guest permissions stay with the existing access policy. The dock stays independent of the [selected Pi runtime](DECISION-agent-runtime-and-semantic-adjudication.md#3-pi-direction). Preserve the original surface separately from the resolved edit destination. Buddy checks target authority for both direct instructions and reviewed edits. No customer rollout cohorts are required. Saved Worlds, conversations, proposals and references are project data and must survive cutover.

## Conversation on every page

A signed-in GM can ask **“Which threats did I actually run last session?”** from Home with no document open, then correct the session in Adventure and ask for unused threats in Combat Tracker. The same thread carries the correction back to Home. No step requires opening a page, starting a session, unlocking an editor, pasting available records or sending the question again.

The account and World own the dock across Buddy routes. Every page gets the same conversation by default. A page without a registration contributes no capabilities. An explicit World selection takes precedence. With no selection, recover the active World from the signed-in session when unambiguous and verify access before disclosing history or reading records. A remembered link is a hint only. If the intended World is genuinely ambiguous, retain the message and clarify in the conversation. Never guess across Worlds, dispatch to a changed destination or grant guest access.

A reply made entirely of discussion must not acquire a technical search warning when it is saved. Keep partial search coverage in diagnostics. Preserve explicit evidence gaps and qualifications on supported claims. Check the visible stream against the saved reply and its replay after an unavailable lookup.

Use completed exchanges to carry the GM’s ideas, corrections and references across pages. The current request determines the work. An earlier edit or draft request grants no standing permission to repeat it. Keep explicit replies to pending choices bound to their original question. [Check both creative continuation and factual recall after an edit](DESIGN-world-conversation-cutover-inventory.md#c3--separate-the-current-request-from-earlier-work).

### Finding saved pages

For fresh factual work the [Core search decision](DECISION-action-and-retrieval.md#saved-document-search-through-core) supersedes the transitional App title and paragraph lookup below. Keep original citations readable. The open editor is not an alternate corpus.

A question about a person or event can require a different page even when the GM is looking at an Adventure. Build, Adventure and Home share the same authorized World lookup. The open document supplies optional context. It cannot silently narrow a World question to that document. Respect an explicit restriction to the current work or to conversation alone.

Once Jev requests evidence, the host can offer saved page titles and matching request terms from a paragraph alongside indexed sources. A navigation match supports no factual claim. Freeze the offered revisions with that turn. Send the writer only selected, verified text with local references. Reopen an exact quoted passage from its retained read after navigation or reload. An unavailable source limits claims, and independent conversation does no page discovery.

A saved page designated as a recap can establish the events and participants its passage explicitly records, even when no separate session record exists. Verify the document class, campaign and session against the committed revision in the authorized World. A heading, a mention, a plan or an interpretation alone cannot establish participation. Cite the supporting words and distinguish conflicting accounts.

The evidence reviewer and writer receive the session number and a campaign group local to the ordered reads. Equal groups identify the same campaign within this request only. For new Core recap passages, the writer and evidence reviewer use letter links with an explicit equality-only meaning. Never use order of retrieval as a campaign name or number. Keep registration keys private. A saved source title or passage can establish a campaign name independently. Where none does, keep the GM’s wording separate from what the source proves. The catalog pins the presentation so already authorized reads reconstruct their original labels. After new marked writes, recover forward with readers that understand the projection. Ordinary pages keep their authored reference role even alongside a recap. Historical reads without the recap role keep their original meaning. From the first persisted recap offer, use a reader that understands the recap binding for recovery. Even an unselected offer stores the binding in the saved page list before any passage is read.

A recap’s saved campaign and session identify the record. They cannot move a flashback or a copied prior account into a later session. Date events using the passage in context. If conflicting labels leave the date unresolved, cite the discrepancy and preserve supported details. Repeated descriptions of one event do not establish multiple occurrences.

When the writer receives a verified recap, apply its passage-level authority consistently across citation and session guidance. Cite the recap using its page selection and a session note using its session selection. Keep both citations when accounts disagree. A catalog offer alone never changes the writer instructions.

### Campaign recall

For completed sessions, record descriptions guide selection of complementary evidence for each requested comparison. The record handles and read permissions stay fixed. The session notes describe what happened in play. The roster describes prepared options, including reserves. The plan describes intended events. Replay accepts a ballot only if all its offered records match one supported set of descriptions, including either historical set. A successful read still needs supporting content for the claim.

When one session has passages from multiple record types, the writer receives comparison guidance. It should cite intent, preparation and play separately, answer the requested subset first and avoid inferring a reason from silence.

Opening a session citation rechecks World access and preserves the saved quote. With `include_context=true` the response may add `passage_context` for the same writer-visible scene note or prepared roster, up to 256 characters, when the record was untruncated and the passage adds context. Never include adjacent notes, private Markdown destinations or a fresh record. A roster describes preparation for that encounter only.

With `include_related=true`, the same access-checked route returns `related_indices`, the zero-based positions of other session citations in this completed answer sharing the World, run and review revision. Compare the authorized records, never titles or dates. These indices carry no passage text or permission. Each linked quote must reopen independently with its own segment index and read ID. An empty list is valid.

Jev determines whether the question needs evidence in the ordinary opening. The shared service discovers permitted session records regardless of the current page. Resolve the session from actual play and the GM’s corrections. A newer plan, a recently edited page or the currently open session cannot by itself establish the last session played.

| Available record | What Buddy can say |
|---|---|
| Adventure plan or proposed encounter | The GM planned the threat. |
| Prepared roster or linked encounter | The GM prepared it for combat. |
| Session notes, recap or recorded play events that identify actual participation | The threat appeared in play to the extent the record supports. |

Cite the records supporting the distinction. Explain a material conflict or evidence gap in the answer. Absence of evidence alone leaves participation unknown. When asked for ideas, distinguish confirmed unused threats from possibilities and give a playable suggestion. Recall, correction of the conversation and brainstorming leave saved campaign work untouched.

Exercise each signed-in route with the same authorized fixture, including an unmounted editor, an unrelated active session, a prepared-only threat and a played threat absent from the roster. Check a follow-up during navigation, a session correction, citation reopening after reload, access loss and zero writes. Include a direct creative question that needs no lookup. Keep all expected participants and evaluator labels outside model input.

## Reversible work

**Favor action when a mistake is easy to correct.** Separate three decisions.

1. **What did the GM authorize now?** “Create a recap with these details”
   requests creation. “Could this work as a recap?” requests discussion.
   Honor explicit previews. Neither an earlier command nor quoted text can
   authorize a new operation.
2. **What do we already know?** Resolve “these details” from the relevant
   authorized discussion across navigation and reloads. Carry accepted ideas
   and corrections forward. Preserve speaker and source. An unaccepted
   suggestion cannot establish a played event. A brief routing summary must
   not silently become the only context available to the tool.
3. **What would a mistake cost?** Pick a useful editable title and organize
   the text. Reuse a supported campaign and session, check the campaign in
   this World and show the assignment where the GM can change it. A title
   change cannot repair a session association. Where a draft can be saved
   without making an unsupported claim, keep the work and identify what is
   unresolved. When a required choice materially changes the effect and
   cannot safely be deferred, ask only for that choice and retain the draft.

No default token or turn caps. Preserve relevant authorized history and
complete output. A short routing window, character slice or storage page
must not silently discard earlier instructions. If a real provider limit
or measured failure requires a restriction, record the evidence, compare
against uncapped behavior where possible, test early and late corrections
and expose what was omitted. Convenience, inherited constants and predicted
savings alone do not justify a cap. Preserve historical replay separately.

For a requested new page, a similar title alone gives no authority to
overwrite an existing one. For an edit, distinguish the intended object
from a proposed name or wording. Verify the current revision, preserve
unsaved work, and reconcile uncertain outcomes before another write.
Saving a draft does not grant permission to publish, ingest, change access,
establish canon, start Play or perform permanent deletion.

Show the actual saved result and its correction or Undo path. Count
unnecessary refusals, repeats and approvals alongside wrong writes,
correction effort, latency and cost. A proposed restriction should cite a
reproduced failure or a specific invariant and demonstrate why a narrower
check or recovery would be insufficient. See the [tool audit](../Reports/REPORT-reversible-tool-audit.md).

## Ownership and boundaries

| Owner | Inputs and responsibilities | Output |
|---|---|---|
| World shell | Mount one conversation host for the signed-in account and World. Supply active conversation and the current surface registration. Coordinate library selection and dock placement. | One transcript, composer and shared request owner across same-World navigation. |
| Surface registration | Publish optional origin identity and available capabilities. Supply a requested snapshot only after verifying its original scope. Build supplies page or draft context. Adventure supplies document and selection or the current session and scene. Report unavailable work explicitly. | Typed input for the existing server admission path. Review and navigation delegates resolve an explicit origin. |
| Conversation controller | Own the unsent draft policy, submitted request identity, local recovery record, read subscriptions and transcript reconciliation. Keep transition logic pure. Put fetch, device storage and subscriptions at its boundary. | A single ordered view of saved turns and local pending rows, plus allowed user interactions. |
| Buddy server | Authorize request and current access, bind origin, perform idempotent admission, dispatch runtime, persist outcome, project history and retry eligibility. | The same public saved-turn representation from terminal success, lookup and history. |
| Dock and domain views | Render one message per logical turn, citations, optional progress and review controls. A domain view handles its own typed details. | User intent to check, retry, open a citation or review a specific action. Applying an edit remains a separate authorized domain operation. |

The shared [World host](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx)
mounts the signed-in [World conversation session](../../apps/live-control-ui/src/agentInteraction/WorldConversationSession.tsx)
through [WorldAgentConversation](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx).
The [cutover inventory](DESIGN-world-conversation-cutover-inventory.md) preserves
the earlier Plan-owned baseline. The [turn route](../../apps/live_control_server/routes/agent.py), [conversation library](../../apps/live_control_server/routes/conversation_library.py) and [durable store](../../src/application_state/agent_conversation/service.py) own the server lifecycle and saved outcomes. Introduce a new service or table only if an owning contract cannot be met using those paths.

## G0 admission boundaries

The [conversation goals](GOALS-conversation-experience.md) govern every entry point. The [delivery roadmap](../Roadmaps/ROADMAP-conversation-first.md) defines qualification. These are required behaviors during cutover.

1. **Intake.** Click and Enter synchronously append a nonempty message with a fresh client key and the intended scope. Clear only that draft. Keep accepting new turns. No history, storage, lock, selection, tool, editor or network prerequisite.
2. **Delivery.** Resolve authorized scope automatically before sending. Hold unresolved text locally within its original session. Never retarget it to a different account, World or conversation. Admit later messages independently and sequence dependent replies. Reconcile by exact identity. Block only effects that conflict with uncertain work.
3. **Evidence.** The existing [Jev decision](DESIGN-jev-first-pi.md) can answer directly or request necessary context. Fetch private drafts only on demand from the bound origin. An absent session limits scene operations. A missing source limits grounded claims. Neither disables conversation.
4. **Effects.** Validate permission, revision and target in the owning service when needed. Never infer authority from phrasing. Preserve an explanatory reply if an effect fails. Provisional prose grants no authority.

## Turn contract

These names describe required semantics. Use existing identifiers and codecs wherever they already supply them. Implement the shared projection at the server boundary once, including validation of surface-specific receipts.

| Operation | Contract |
|---|---|
| Submit | Capture client turn key, World, expected active conversation or expected empty pointer and revision, user text and any available origin identity, explicit references and explicit operation before first dispatch. Work, revision and action target are optional for conversation. First-send admission binds the assigned conversation ID to the key. A stale pointer is a conflict. Double activation reuses the pending owner. Under concurrency the same key and payload produce at most one durable turn and provider execution. Key reuse with different content fails explicitly. |
| Read outcome | Authorize by account and World, locate by original client key even when the first acknowledgement was lost, and verify the expected conversation when known. Return found, unseen at this read, or access/error. Reuse or extend an existing exact read if available. A paginated transcript cannot establish absence. The read never dispatches a provider. |
| Project saved turn | Return World and conversation ID, durable turn ID, original client key, sequence, revision, immutable origin, lifecycle status, submitted text and applicable answer, citation, trace, failure, lineage and action references. Keep expensive trace and prompt detail separately loadable. Server maps typed domain completions to shared message fields and typed attachments. Opaque action references are reauthorized when used. |
| Observe | JSON and streaming share one submission and terminal meaning. A stream binds frames to the submitted identity. Progress, ordered reply fragments and construction previews are disposable. A malformed optional preview may end preview rendering. A mismatched terminal cannot settle the request. Structured results that can reorder remain complete-only. |
| Retry | A saved failure exposes available retry options and their origin through the authorized server projection. An explicit retry creates a distinct child attempt bound to its predecessor. Verify target, revision and eligibility again on execution. A history check performs only a read. |
| Manage conversations | Keep existing new, resume, rename, archive, Trash, restore and permanent-delete commands and their receipts. A pointer mutation invalidates active history. A late result belongs only to its original conversation. Preserve existing in-flight deletion guards and separate saved World content. |

Host-only IDs, revisions, receipts and client recovery data stay outside serialized model inputs. Preserve existing provider acknowledgement, claim and uncertainty semantics. A server failure after provider dispatch must retain any uncertainty recorded by the durable owner.

### Chat about a Build selection

Build's selection toolbar and context menu can open a small question composer.
Freeze the exact selected prose before the editor loses focus. The explicit
attachment travels as untrusted working text alongside the separate question
on the active World turn. It gives no source citation or editing authority.
The existing conversation owner handles queuing and delivery. Send leaves the
dock and the ordinary composer draft alone. While the dock is closed, show
progress beside the launcher and offer **Reply ready** once the attached turn
is saved. Opening that notice focuses the corresponding reply. The excerpt
remains visible with the saved question in World history.

## Lifecycle and race rules

Track **durable status** (accepted, running, completed, failed or interrupted) separately from **observation** (sending, observing, checking or check paused). A lost connection changes what the browser knows. Only a verified saved outcome determines what happened.

| Event | Controller behavior |
|---|---|
| Send a nonempty message | Freeze the request and register its client key before dispatch. Display one submitted row. Store the recovery identity under the authenticated account and World. Record whether device persistence succeeded. If unavailable, keep the in-memory owner and display truthful reload guidance. |
| Admission or progress arrives | Bind the durable identity when known. Update the existing row. Apply ordered fragments only to the matching live attempt. Ignore duplicate or stale frames. A provisional answer grants no action authority. |
| Terminal and history arrive in either order | Validate identity and merge the newest durable revision. Replace provisional text in place. Deduplicate by client key and durable identity. Keep the saved sequence, viewport anchor and focus. A late preview cannot reopen a settled row. |
| Stream drops, response is lost, or browser reloads | Read the exact original outcome with bounded backoff while the owner is active. Accepted/running keeps the row pending. Unseen, timeout and inaccessible remain distinct internally. After the recovery budget, show the uncertain outcome on its own row. Manual inspection is optional. Preserve later sends and New conversation. Never replay a POST on mount, timeout, navigation or check. |
| Surface or dock changes | Keep the pending owner in the World shell. Stop painting previews into an unrelated conversation. Opening the same conversation shows its saved cross-surface history. Future sends capture the new origin. Closing a settled dock stops ordinary reads. An owned unresolved request can still reconcile. |
| World, account or conversation changes during a read | Retire old view subscriptions and check scope before applying each result. Keep retained recovery data partitioned by principal and World. A late result cannot populate a new view. Clear inaccessible content on authorization loss. Returning to an authorized scope may resume an exact read. |
| Reviewer opens an action after the origin changed | Resolve its immutable target, verify current access and revision, then open the owning review UI. A stale or missing target leaves the answer readable and explains why the action is unavailable. Never apply a proposal to the newly visible document. |

Separate editable drafts from submitted requests. Preserve the existing draft and selected-reference handoff between a saved Plan and its admitted run, including any prior run-specific draft. Continue the current multi-tab and multi-command server admission rules. Two tabs discovering the same saved result must converge independently without issuing a second execution. Persist only the recovery material needed for the authorized workflow. Retire it after verified settlement or explicit resolution.

## Presentation and resource use

Reuse the existing launcher, header, placement preference and [shared design patterns](../Guides/GUIDE-buddy-design-patterns.md). Side remains the default placement. Bottom and Float share the same controller. On narrow widths preserve the existing full-width Float behavior, composer access and keyboard return to the launcher. Use the existing dock open preference and available room. This redesign introduces no additional shared control. Announce pending, interrupted and settled transitions once, respect reduced motion and preserve scrollback during completion.

Page history by saved sequence, batch hydration, cancel retired reads and keep ordinary closed-pane history demand at zero. Keep the latest optional preview bounded and coalesce updates. For long construction previews, measure cumulative transmitted bytes and avoid resending each growing prefix on every line. Keep the full terminal result authoritative. Compare a matched ordinary turn before and after for first readable prose, terminal-to-saved render, history request count and provider dispatch count. Record sample conditions and separate model time from local work.

## Build and cut over

Use the [cutover inventory](DESIGN-world-conversation-cutover-inventory.md) to trace current entry points, saved results, recovery commands, action owners and verification.

Use serial PRs based on fetched main after the previous slice lands. Slices 1–3 prepare one implementation behind tests. Slice 4 switches every in-scope production entry point together and removes the displaced controller. There is one production cutover, with no per-surface routing flags, shadow provider calls or dual writes.

| Slice | Independently reviewable outcome and boundaries | Dependencies and exit evidence |
|---|---|---|
| 1. Define and serve the saved outcome | Map current send, exact lookup, history, first-send and retry receipts to the contract above. Implement the shared server projection and any missing exact read. Trace each conversation entry point and its owning test. Use existing result and action records to check preservation. Keep the existing UI serving. | Base main. Disposable database tests cover duplicate and conflicting keys, first-send response loss, wrong World, revoked access, retry lineage, and identical projections from terminal and history. Record storage decision and representative saved-data fixtures. |
| 2. Build the shared client lifecycle | Implement the controller, recovery storage adapter and JSON/stream transport normalization. Replace surface receipt inspection in the new path with shared outcome decoding. Use test-mounted consumers while the production host still uses its existing path. | After 1. Deterministic event-order tests cover the lifecycle table, repeated Send, two tabs, first-send lookup, storage failure, manual check and scope retirement. Assert actual POST count and one rendered row. |
| 3. Verify registration in the World host | Compose the real dock with the Build page, Adventure document and Adventure session registrations. Verify shared delivery with empty, unavailable and fourth-workspace registrations. Exercise existing results to check recovery and original targets. Record individual capability gaps in the [backlog](../../Backlog.md#conversation-capability-gaps). | After 2. Real interactions on desktop and narrow layouts cover navigation from Build to Adventure during play, separate document and session drafts, closed-pane demand, library selection, interrupted replies, keyboard focus, citations and stale proposal targets. Index remains complete-only and guest access stays restricted. |
| 4. Switch and remove | Wire the real World host once. Delete superseded pending owners, receipt matchers, surface-specific transport branches and controller code whose callers have moved. Keep domain validators at their authoritative boundaries. Update contributor links, owning behavior docs and action catalog where behavior or evidence changes. | After 3. Show every personal World conversation entry reaches the shared owner and no shadow sends occur. Follow the [delivery scope](../Roadmaps/ROADMAP-conversation-first.md#delivery-scope) when a release gate conflicts with an individual capability gap. Verify saved-data readback and exercise the live workflow below. |

If an internal format must change, include its data-preserving migration, existing backup procedure and forward recovery with the owning slice. Validate counts, ordered messages, references and proposal targets against representative pre-change data. Prefer the current durable model when projection suffices. A dependency on a cross-repository contract goes to DungeonOverMind before expansion.

## Cutover acceptance

1. In a disposable signed-in World, create a named test conversation. Send from a saved Build page, open an active Adventure session while the reply is arriving, close and reopen the dock, then reload. Observe exactly one submitted question, one saved outcome and one originating Build target. Open its citation and verify the passage. Send a follow-up about the active Adventure session and verify the new origin.
2. Drop delivery after readable prose. Exercise terminal-first, history-first and response-lost paths in focused tests. Confirm recovery only reads, duplicate activations dispatch once, a paused check is truthful, and optional preview loss cannot suppress a saved result.
3. Exercise a reviewed edit from each applicable surface, including an origin edited after Send. Verify explicit review and correct target; check both a permitted retry and a refused one. Exercise new/resume, pagination and deletion with owned fixtures.
4. Verify desktop and narrow rendering, focus return, screen-reader state announcements, reduced motion and scroll anchoring. Record observable results and any unverified case separately. Capture matched timing and read counts. Follow the production runbook and existing hosted gates. Record exact test conversation IDs, preserve evidence, permanently delete those fixtures and verify cleanup.

The redesign is complete when every signed-in World message uses one lifecycle owner across Buddy, the old shared controller has no production callers and is removed, and the acceptance record demonstrates cross-surface origin, recovery and saved-data integrity.

### Successive conversational Undo

Each fresh Undo reverses one remaining change on the same page. Pair committed
chat acknowledgments with their original edits in reverse order, then prove
the restored revision against the journal before proceeding. Replaying an
existing request returns its receipt. An archived creation, intervening
manual save, unverified reversal or switch to another page ends this chain.
Subsequent edits use the restored text and the same Undo annotations as the
conversation. A button reversal alone cannot authorize stepping past it.

### Build edit placement questions

An edit may have a verified destination while the location on that page remains
unclear. Keep the original instruction and revision-bound destination under the
existing conversation objective. Project an `edit_location` question containing
the prompt and page title. The browser submits the answer against the question
turn. Legacy title questions retain their original wire shape.

A saved highlight is reference material. Retain its source revision, byte range
and digest privately when the selection maps uniquely to saved Markdown. Read it
only under current authorization and verify the original bytes. Never persist
unsaved selection text in the location record or substitute the current editor.
If the saved basis no longer matches, explain which page needs refreshing.
Before emitting these records, deploy readers and enable the separate continuation
and commit checks. A location answer cannot settle a missing-title claim.

### Document edit vote and replay

A fresh World opening offering edit_document records edit_vote=unique_40_v1
on the decision parent. This host policy is part of the parent digest and
stays out of the model request. Only edit_document can advance with a
unique lead at or above 40%. Other gated actions retain the strict majority
rule. Permission, target resolution, revision and Undo checks still apply.

Always evaluate a saved decision against its original parent. Absent
edit_vote means strict majority, even on a new reader. Never upgrade an
old rejection into a write. Deploy readers together. After marked writes,
recover forward with a reader that understands both parent shapes.
