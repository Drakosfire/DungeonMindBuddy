# Buddy on an empty workspace

Design proposal · 2026-12-12 · [Delivery roadmap and evidence](../Roadmaps/ROADMAP-world-first-authoring.md)

A GM who has opened Elderwyld can talk to Buddy immediately. A document gives
Buddy something to work on. Saving gives the document a durable identity.
Neither step is required to start the conversation.

## Two ways to start

**Build.** Open a blank page and ask “Which northern settlements already have
temples?” Follow citations, brainstorm three orders and ask “Put the second one
on this page.” Revise the opening, undo a change and give the page a title.
If the GM explicitly asks to create a leader and connect her to an existing
faction, that command can commit independently of saving the page. The other
two ideas remain conversation.

**Adventure.** Open an empty Adventure and ask “Where did we leave off last
session?” Use authorized recap evidence. If the campaign is ambiguous, ask
which one before asserting a chronology. Discuss the abandoned temple, draft
three scenes and make combat conditional on the negotiation failing. Save the
plan, then start Play from a verified edition. A fresh chat about what happened
last session must still report the recap, even if the plan says the king dies.

## Why both surfaces block the first turn

Source trace at main `f58c5ab27cc`. Adventure preparation is called Plan in code.
These are implementation findings, not live acceptance of the proposed flow.

```mermaid
flowchart TD
  B[New Build page] --> L[Local starter editor]
  L --> N[No saved source or editing bridge]
  N --> X[Composer disabled]
  A[New Adventure] --> D[Local Plan draft with an ID]
  D --> P[No saved Plan or editing bridge]
  P --> Y[Save this Plan to start a conversation]
  S[Saved work] --> R[Document ID and revision]
  R --> T[Prepare a turn and stream a reply]
  T --> Q[Look up World evidence]
  T --> E[Offer document operations]
```

| Boundary | Finding and change |
| --- | --- |
| [Build shell](../../apps/live-control-ui/src/buildSurface/BuildSurfaceShell.tsx) | A new page starts with one empty paragraph. Keep local recovery, working target and first-save transfer. Parse [sample content](../../apps/live-control-ui/src/buildSurface/buildStarterContent.ts) only on explicit insertion. Never strip a retained draft by matching its text. |
| [Adventure shell](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx) | Local draft IDs and uncertain-create recovery exist. The edit bridge depends on a saved document ID. Reuse the draft identity and separate editing from starting a Run. |
| [Registration](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx) and [composer](../../apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx) | Build checks the saved source in both the controls and submit handler. Plan returns a save-first notice. Separate conversation readiness from the current target. Never attach a previously registered Plan to a new draft. |
| [Requests](../../apps/live-control-ui/src/api/types.ts), [transport](../../apps/live-control-ui/src/api/liveApi.ts) and [route](../../apps/live_control_server/routes/agent.py) | Saved-object checks also govern streaming. Admit an explicit World-only turn on its real surface. Keep [terminal reply identity checks](../../apps/live-control-ui/src/api/buildConstructionStream.ts) and validate recovery without dereferencing absent work. |
| [Turn service](../../apps/live_control_server/services/agent_turn_service.py) and [native reads](../../apps/live_control_server/services/native_graph_reads.py) | A fresh World request outside the governed paths is rejected. Native route admission assumes saved work, though the reader can query an authorized World. Extend governed retrieval and citations. Index chat sends a graphless request and cannot substitute for this path. |
| [Turn identity](../../src/application_state/agent_conversation/types.py), [native context](../../src/application_state/agent_conversation/native_context.py) and [Build execution](../../apps/live_control_server/services/build_jev_harness.py) | Generic history can represent absent work. Saved Build intent, provider context and reply projection assume a verified source. Represent World-only execution explicitly through replay. Pending source verification still anticipates a saved source. |
| [Request validation](../../apps/live_control_server/models/agent_turn.py) | Keep exact Plan, Build, selection and Play checks for operations that use them. Do not invent a revision or weaken a saved-work contract to admit conversation. |

## Three responsibilities

```mermaid
flowchart TD
  U[GM in a verified World] --> C[World conversation and history]
  C --> R[Authorized retrieval and citations]
  C --> G[Explicit Graph command]
  G --> W[Existing atomic writer and receipt]
  C -->|Authoring request| T{Current editable target?}
  T -->|None| H[Keep the answer in chat]
  T -->|Empty or populated| D[Capture draft and selection]
  D --> B[Build prose and references]
  D --> A[Adventure scenes and encounters]
  B --> V{Still the same target?}
  A --> V
  V -->|Changed| H
  V -->|Yes| E[Undoable editor transaction]
  E --> S[Save through the owning workspace]
  S --> F[Eligible source follows ingestion policy]
  S --> P[Saved Adventure can prepare a Run]
```

1. **Conversation and knowledge.** Resolve user, role, World and active thread
   independently of the editor. Keep one history, retrieval engine, citation
   path and Graph writer. Require server-verified scope for every read and
   mutation. A World alone supplies no implicit campaign or session focus.
   Preserve guest restrictions. If retrieval fails, distinguish unavailable
   evidence from no matches. Keep brainstorming available where permitted.
2. **Shared authoring.** Each editor exposes its current identity, generation,
   available operations, bounded content or selection, and a way to apply a
   validated change. Use existing editor transactions, undo and draft recovery.
   Capture editing context only when needed. A lore question should not require
   serializing an editor, preparing an insertion or creating a document.
3. **Domain behavior.** Build owns prose, references and source settings.
   “Add a section about the crossing to this page” admits one level-two
   heading and plain paragraphs. Only the picker supplies a World tag.
   Resolve it against the selected World before save. Ingest on persistence.
   Adventure owns scenes, beats, encounters and playable structure. Play owns
   the actual Run and session copy. Image Studio, maps and other tools may
   later supply their own operations. No common file format, universal editor
   or new permission service is required.

## Independent lifecycles and capability owners

Conversation starts with an authorized World and survives editor changes.
Authoring starts with an editable target and can end in discard. Persistence
starts with an authorized save and can succeed, fail or need reconciliation.
A pending save can block another save without blocking a World question.

| Capability | Minimum requirement | Authoritative decision |
| --- | --- | --- |
| Converse | Authorized World | The conversation service resolves the principal and active World thread. |
| Retrieve and cite | Authorized World with accessible evidence | The retrieval service checks scope and visibility and admits evidence for citation. Missing evidence cannot support a claim. |
| Read working text | Valid editable context | The active workspace supplies the bounded draft or selection for this request. Saved evidence is a separate read. |
| Apply an edit | Exact current target and generation | The editor checks identity, generation and relevant selection inside the transaction. |
| Persist | Valid save authority | The owning save service checks permission and creation identity or expected revision. |
| Start a session | Verified playable edition | Adventure's Run service verifies the saved edition and start authority. |

Expose each owner's decision and reason through one shared view of available
operations. Composer, keyboard submit, tools and retry consume that view.
Avoid a separate readiness formula per entry point. The server enforces its
own authority at execution, even if a client submits stale or forged state.
Resolve expensive inputs on demand. A capability check must never fetch a
snapshot or run retrieval just to decide whether to enable Send.

**One Adventure workspace.** Preparation and running a session change the
available operations in place. Keep the conversation and Adventure identity
through that transition. Show the current editing destination, especially
when a change applies to the session copy. Plan and Play remain internal
contracts with distinct revision and evidence rules. Never require another
conversation, a manual context transfer or a separate product to begin play.

[Composer availability](../../apps/live-control-ui/src/agentInteraction/conversationAvailability.ts)
projects current World, admitted work, history, pending operations and target
readiness into one decision for typing, Send, Enter, evidence actions and the
readiness explanation. It receives values only. The editor still checks the
actual selection and generation at apply time. Adventure’s toolbar and chat
share the same save eligibility, while starting a Run uses the existing
verified-edition check. For an unsaved Build page or Adventure, the composer uses
the World decision directly. Bind the message to the observed conversation
pointer and refresh the active messages once on success. Read the saved
outcome on interrupted delivery. Only an explicit reference such as “this draft” or “the selected text”
reads the active local editor at Send. Bound the title to 512, opening text
to 8,000 and selection to 4,000 UTF-16 units. Flag truncation. Retain the
excerpt in the protected turn intent for replay. Keep it out of browser
recovery, search, citation evidence and direct Graph writes. The writer
can discuss the draft alongside independently retrieved facts. Saved pages
retain their revision checks. A reply may cross first save in the same thread.
If the editor has been replaced, keep the answer in chat and explain why the
page was unchanged. See [continuity evidence](../Roadmaps/ROADMAP-world-first-authoring.md#a7-continuity).

### World questions with an open page

On Build and Adventure, a clear lore question such as “Who lives in
Mirathorn?” or “What do we know about the herald? Cite the session
evidence.” uses the same World request with work state `none` on a saved
editor. Skip document snapshots, placement and revision preparation.
Keep explicit attachments, selected cards, corrections, page questions,
mixed requests and ambiguous follow-ups with their existing owner. Play
retains Run context. All routes share the active-turn exclusion.

### World questions without a page

Build and Adventure send the same explicit current-World question. Keep the
actual workspace and instance on the turn. The discussion receipt binds that
origin, the verified World and absent primary work. Use the client turn UUID
as the discussion instance on both surfaces. Local editor keys stay local. APP 0243 checks these
together. A saved request with a bad revision must still fail at its own
boundary. Never reinterpret it as a question without work.

Resolve conversation access before reading history. Reuse the native
retrieval controller, citation checks and writer shared with Play. Only
discussion carries no work basis. It can cite admitted evidence, propose
ideas or explain a gap. It cannot apply an edit, start a Run or attach a
saved-page claim. Replay projects the stored answer and citations, even
after the editor changes.

A streamed preview grants no authority. Check the terminal against the
original turn, thread, conversation baseline, World, surface instance and
receipt. Keep one exact pending question per account and World across tabs.
On lost delivery read the saved outcome by client turn ID and expected
conversation. Never automatically send another question. Only a matching
answer or explicit dismissal clears those exact bytes. Server recovery may
resume a finished retrieval before writer SDK entry. After entry, prevent
a second writer.

## What each state permits

| Target | Available to Buddy | Boundary |
| --- | --- | --- |
| None | Discussion, World lookup, supported explicit Graph commands | Answer in chat. Never edit the last open object. |
| Empty editable draft | Also write the first content or title | No placeholder save, demonstration content or mandatory title. |
| Populated local draft | Also read, select, revise, append and undo | Identify working text as a draft. No source citation or ingestion from the draft. |
| Saved and clean | Also use verified content and saved-object operations | Verify exact revision, visibility and target. |
| Saved with edits | Work on the current draft while retaining the saved basis | Keep the two versions distinguishable. Never silently overwrite either. |
| Loading, failed or read-only editor | Continue authorized conversation | Withhold unavailable operations. A failed load is not a new blank draft. |

## First save and recovery

Establish the identity contract in A2 before exposing draft text to Buddy.
[Build](../../apps/live-control-ui/src/buildSurface/BuildSurfacePage.tsx)
keys each local page by account, verified World and local ID. Preserve
unassigned drafts in their own slot. An owner opening the corresponding
local ID can download an unassigned copy without putting it in the World.
Save a World-bound page to its own World. An unbound page still needs an
explicit destination. On hosted Build, give the canvas one storage adapter
scoped to the account and the admitted page’s World. Use it for edits,
layouts, conflicts and recovery. Preserve older document-only bytes in
place. Without evidence of authorship they cannot enter the hosted editor
or a prompt. Local operator storage retains its original scope.

Adventure scopes the mounted editor by account and
World, and checks ownership before recovering from older shared storage.

Both workspaces publish [working target metadata](../../apps/live-control-ui/src/agentInteraction/workingTarget.ts)
through the current conversation registration. Read it on demand. A stale
registration returns no target. Guest, unavailable and unbound work stays
outside this authoring capability. A target conveys neither editor text nor
permission to save. A2b owns the transition from local to saved identity.

```mermaid
flowchart LR
  C[World and conversation] --> T[Turn and reply]
  D[User, World, workspace and draft ID] --> S[First save operation]
  S -->|Acknowledged| M[Bind draft to document ID and revision]
  S -->|Unknown outcome| R[Retain draft and reconcile original operation]
  R -->|Confirmed| M
  R -->|Confirmed failure| D
  M --> E[Continue editing the saved document]
```

Bind each turn to the authorized World, conversation,
original surface and turn identity. Bind an edit separately to its editor,
local draft or document ID, generation, selection when relevant and saved basis
when present. Recheck at application. A changed target keeps the reply in chat
without applying it. Switching Worlds must isolate history, draft storage and
pending actions. Keep identifiers and control metadata host-side.

Retain one random [first-save key](../Design/CONTRACT-workspace-document-identity-v1.md#first-save-allocation)
with the exact creation request before dispatch. Reuse it to reconcile
a missing response. Never search by title or mint a replacement key on
timeout. Content serializes matching requests and returns the untouched
allocation only. APP 0244 retains the consumed UUID across deletion.
A conflicting or deleted allocation requires recovery, never overwrite.
Verify [runtime permissions](../Runbooks/RUNBOOK-application-state-authority-recovery.md#first-save-allocation-permissions)
separately from migration success.

Build stores the attempt and original title with the World draft before
sending. Keep body editing available during Save. At activation, verify the
same draft and attempt, open one untouched editor snapshot and hand over
the latest body as dirty text. Scope chat text to the local draft. Move it only into an empty
destination. Retry from the draft directly, without the destination picker.

Adventure retains the initial title and key through subsequent typing.
Read back the durable key before dispatch. After transport loss retry once while the same draft is active. Verify an
untouched Plan and retain its binding before preparing content. A newer
edit gets its own autosave. Keep manual recovery for terminal conflicts and previously
unidentified creations where replay could duplicate work.

In Adventure, preserve the editor on first allocation. Rebind commands
to the saved ID immediately. Remount on content replacement or layout
change so history cannot cross documents.
Record the draft generation submitted for first save. Bind only the matching
acknowledgment and preserve newer edits as dirty. Clear only the acknowledged
draft copy after durable content is verified. A late acknowledgment cannot
switch the active editor. Preserve the active conversation and unsent message. On uncertain
creation, reconcile the original operation before retry. Never replay an edit
into a replacement editor. Recover committed Graph writes by their original
receipt. A conversation can outlive a browser draft without promising that
unsaved text exists on another device.

**Meaning and persistence.** A suggestion stays in chat. An instruction to
write into the draft produces an undoable local change without routine review.
“Title this page …” and “Start this page with …” capture one local
destination. Only a fresh verified creative proposal can fill it. Leave
retrieval warnings in chat. Reject changed targets, generations and content.
Start both editors with one empty paragraph so Undo can return to a valid cursor.
Reuse the title field’s native undo history and the existing Markdown
admission and editor transaction for plain paragraphs. A recovered turn is
read-only. A document save follows the owning surface's persistence policy.
“Replace the selected text …” captures a single paragraph range and
“Append … to this page” adds new paragraphs at the end. Send a bounded
excerpt for writing. For a saved editor the browser checks the admitted
document ID and revision, while the writer receives no saved work authority
(`client_work_state: none`). Apply only to the captured editor once. Reject
a moved selection. Preserve explicit reference and playable operations on
their existing verified paths.

“Draft three scenes in this adventure with combat only if talks fail”
targets a blank Adventure body. The writer receives only the selected operation’s format and supplies prose. Adventure
assigns identities and connects the opening to two optional scenes in one
undoable transaction. A conditional encounter here is a scene with a cue.
Preparing a combat roster remains a separate operation. Start Play still
requires the saved, verified edition.

Eligible lore, tags, imports and recaps follow [automatic ingestion](PLAN-automatic-corpus.md).
A saved Adventure is preparation. Conditional scenes cannot become played
events through autosave, retrieval or publication. An explicit supported
[Graph command](PLAN-shared-graph-writing.md) retains its separate authorization,
atomicity, links and retry behavior. “What if we created a guild?” never commits.
On empty Build and Adventure the server matches the entire user message
and verifies the hosted owner before reconciliation. A local command has
no retrieval or provider execution. Its saved turn binds the operation
and both Graph links. Wrap between the links so each has a continuous
click target. Check reply reads that turn. Only an explicit retry
of an incomplete command resubmits the original request and operation key.

## Boundaries of this proposal

Prove the shared behavior in Build and Adventure first. Preserve valid saved
workflows and existing Play admission. General availability on Home, Graph,
maps, media and Combat Tracker needs surface-specific follow-up. This work
does not reopen the [completed Graph roadmap](../Roadmaps/ROADMAP-graph-writing.md)
or absorb the [conversation routing and Play streaming work](../Roadmaps/ROADMAP-conversation-experience.md).
