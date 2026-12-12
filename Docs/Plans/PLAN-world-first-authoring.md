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
| [Build shell](../../apps/live-control-ui/src/buildSurface/BuildSurfaceShell.tsx) | The starter has local recovery and first-save transfer, but publishes a null source without an editor. Reuse recovery and expose the local editor. Move [sample content](../../apps/live-control-ui/src/buildSurface/buildStarterContent.ts) to an explicit example. Never strip a retained draft by matching its text. |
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
   Adventure owns scenes, beats, encounters and playable structure. Play owns
   the actual Run and session copy. Image Studio, maps and other tools may
   later supply their own operations. No common file format, universal editor
   or new permission service is required.

## What each state permits

| Target | Available to Buddy | Boundary |
| --- | --- | --- |
| None | Discussion, World lookup, supported explicit Graph commands | Answer in chat. Never edit the last open object. |
| Empty editable draft | Also write the first content or title | No placeholder save, demonstration content or mandatory title. |
| Populated local draft | Also read, select, revise, append and undo | Identify working text as a draft. No source citation or ingestion from the draft. |
| Saved and clean | Also use verified content and saved-object operations | Verify exact revision, visibility and target. |
| Saved with edits | Work on the current draft while retaining the saved basis | Keep the two versions distinguishable. Never silently overwrite either. |
| Loading, failed or read-only editor | Continue authorized conversation | Withhold unavailable operations. A failed load is not a new blank draft. |

**Identity and recovery.** Bind each turn to the authorized World, conversation,
original surface and turn identity. Bind an edit separately to its editor,
local draft or document ID, generation, selection when relevant and saved basis
when present. Recheck at application. A changed target keeps the reply in chat
without applying it. Switching Worlds must isolate history, draft storage and
pending actions. Keep identifiers and control metadata host-side.

On first save, retain the local draft until the server acknowledges the mapping
to a document. Preserve the active conversation and unsent message. On uncertain
creation, reconcile the original operation before retry. Never replay an edit
into a replacement editor. Recover committed Graph writes by their original
receipt. A conversation can outlive a browser draft without promising that
unsaved text exists on another device.

**Meaning and persistence.** A suggestion stays in chat. An instruction to
write into the draft produces an undoable local change without routine review.
A document save follows the owning surface's existing persistence policy.
Eligible lore, tags, imports and recaps follow [automatic ingestion](PLAN-automatic-corpus.md).
A saved Adventure is preparation. Conditional scenes cannot become played
events through autosave, retrieval or publication. An explicit supported
[Graph command](PLAN-shared-graph-writing.md) retains its separate authorization,
atomicity, links and retry behavior. “What if we created a guild?” never commits.

## Boundaries of this proposal

Prove the shared behavior in Build and Adventure first. Preserve valid saved
workflows and existing Play admission. General availability on Home, Graph,
maps, media and Combat Tracker needs surface-specific follow-up. This work
does not reopen the [completed Graph roadmap](../Roadmaps/ROADMAP-graph-writing.md)
or absorb the [conversation routing and Play streaming work](../Roadmaps/ROADMAP-conversation-experience.md).
