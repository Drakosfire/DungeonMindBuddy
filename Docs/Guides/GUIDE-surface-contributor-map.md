# Product surfaces: contributor map

Build and Adventure share a UI shell. Adventure covers preparing a session and
playing it. Code and stored turns use `plan` for the document and `play` for
the active session. These origins preserve the intended target when the GM
moves between activities. This map identifies starting points in the repository.
Individual routes and releases may support a subset of this experience. For setup and commands use the [frontend guide](../../apps/live-control-ui/README.md).

## Registering conversation capabilities

[G0](../Design/GOALS-conversation-experience.md) applies to every composer. Register optional origin, context and action capabilities with the shared World host. Keep Send, delivery, recovery and history in the shared owner. Never veto intake from an adapter. Exercise [focused failure checks](../Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory) with the adapter missing, stale and throwing.

A generic `workspace` may offer a reader with `X-Buddy-Draft-Stream` on a World discussion. Omit the header when there is no reader. The offer carries no text or edit permission. Only an authorized initial decision can request the excerpt. Match the one-shot reply to the account, World, client key, turn, attempt, origin and instance. Return unavailable if the reader has retired.

[BuddyApp](../../apps/live-control-ui/src/BuddyApp.tsx) mounts the personal World conversation above page selection. A page with no capabilities already gets conversation. For a custom workspace, pass the result of `registerWorkspace(account, world, instance)` to the [World host](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx) as its `workspace` binding. Use a stable opaque instance per context. Scope an optional `draftReader` to the current revision and retire it on navigation. The [Atlas fixture](../../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx) exercises registration through the test layout.

The [ownership test](../../apps/live-control-ui/src/agentInteraction/conversationOwnership.test.ts) checks production TypeScript imports and the literal turn endpoint. Pages may use registration helpers and types. Keep the composer, request owner and dispatch in their shared modules. Run `npm exec -- vitest run src/agentInteraction/conversationOwnership.test.ts` from `apps/live-control-ui`. [The negative controls](../Design/DESIGN-world-conversation-cutover-inventory.md#c4--ownership-after-cutover) cover failures visible only during interaction.

## What Buddy brings together

Buddy is a campaign workspace for tabletop GMs: a place to create and organize
material, explore a World in conversation, prepare a session, and use that
preparation at the table. Its capabilities connect across surfaces:

- **Documents and composition.** Build supports campaign sources and authored
  pages. Adventure supports preparing sessions and composing layouts.
  Each document keeps its own save workflow.
- **Conversation and assisted authoring:** the Agent can discuss ideas,
  acquire relevant context and propose supported edits. In supported Build and
  Adventure workflows, a proposal targets a particular document or slot and is reviewed
  before the user applies or saves it. A conversation does not itself publish
  a World fact. See the [Agent context guide](GUIDE-agent-context-and-runtime.md).
- **World knowledge and evidence:** the World Graph provides scoped object,
  relationship and evidence reads. Source workflows can produce candidates for
  review and governed publication; extraction alone does not make a candidate
  durable truth. See the [source ingestion map](GUIDE-source-ingestion-and-evidence.md)
  and [World architecture](../Design/ARCHITECTURE-campaign-supergraph.md).
- **Images and statblocks:** Image Studio can generate World-owned artwork;
  authored Pages can use managed images. Build also supports reviewed
  statblock variants. The available editing and Agent actions depend on the
  specific surface and current workflow.
- **Adventure and Combat.** Adventure brings prepared session material to the table.
  Combat provides an encounter workspace with a roster, turn controls, HP,
  conditions, notes and access to saved sheets. See the
  [local Play runbook](../Runbooks/RUNBOOK-local-play-dogfood.md).

DungeonMind owns durable World knowledge, revisions, provenance and scoped
retrieval; Buddy owns its product surfaces and Agent orchestration. WorldKeeper
coordinates supported governed changes, and GenerationEngine supplies shared
inference execution. A model's suggestion is not automatically a published World
change.

Recent retrieval work batches some graph and provenance reads and reduces
unnecessary work in supported Adventure document workflows. Component benchmarks and serving
qualification have different scopes: see
[Core neighborhood batching](https://github.com/Drakosfire/DungeonMind/pull/283),
[Buddy batch integration](https://github.com/Drakosfire/DungeonMindBuddy/pull/4353)
and [Plan claim projection](https://github.com/Drakosfire/DungeonMindBuddy/pull/4391).
The latter's measured whole-turn p95 improvement was not reproducible; these
results are not a general latency guarantee.

Capabilities in source do not establish their availability in a particular
hosted deployment, and focused tests do not establish full release qualification.
Consult the deployed revision, relevant evidence and the
[deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md).

## Surface entry points

| Work area | Product intent | Frontend entry point | Focused tests |
| --- | --- | --- | --- |
| Build | Work with source documents and review material | [BuildSurfacePage](../../apps/live-control-ui/src/buildSurface/BuildSurfacePage.tsx) | [Build surface tests](../../apps/live-control-ui/src/buildSurface/BuildSurfacePage.test.tsx) |
| Adventure document | Prepare session material with campaign context | [PlanSurfacePage](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx) | [Adventure document tests](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx) |
| Adventure Loose ends | Track private GM decisions and evidence across the selected World | [Loose ends contract](../Design/DESIGN-adventure-loose-ends.md) | [Mounted ledger checks](../../tests/application_state/test_loose_ends_http.py) |
| Adventure during play | Work with prepared material during a session | [PlaySurfacePage](../../apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx) | [Adventure session tests](../../apps/live-control-ui/src/playSurface/PlaySurfacePage.test.tsx) |
| Shared hosts | Compose chrome, surface context and document work | [AppChrome](../../apps/live-control-ui/src/chrome/AppChrome.tsx), [SurfaceContextHost](../../apps/live-control-ui/src/surfaceInteraction/contextHost/SurfaceContextHost.tsx), [MarkdownCanvasSession](../../apps/live-control-ui/src/markdownCanvas/MarkdownCanvasSession.tsx) | [Chrome](../../apps/live-control-ui/src/chrome/AppChrome.test.tsx), [context host](../../apps/live-control-ui/src/surfaceInteraction/contextHost/SurfaceContextHost.test.tsx), [canvas](../../apps/live-control-ui/src/markdownCanvas/MarkdownCanvasSession.test.tsx) |

The [surface interaction architecture](../Design/ARCHITECTURE-surface-interaction-layer.md)
describes shared-host ownership and distinguishes a surface's context from its
active work object. Its companion contracts cover Plan, Play, application
state and World boundaries. Buddy owns product interaction and work state;
DungeonMind owns durable World identity, source/evidence admission and governed
publication. Review the [source ingestion map](GUIDE-source-ingestion-and-evidence.md)
and [agent context guide](GUIDE-agent-context-and-runtime.md) when a surface
change crosses those boundaries.

These test files are entry points, not an exhaustive acceptance suite. Trace the
specific server route, authorization and storage owner for a change, then use
[repository verification policy](../../AGENTS.md#review-and-verification)
to select exact-source checks. The local operator profile
and a hosted signed-in session have different admission conditions; check the
[deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md) and
the actual release before claiming hosted availability.

## Capability routes

Start at the contract and work through the owning boundary for the behavior you
are changing. Run Python examples from the repository root and Vitest examples
from `apps/live-control-ui`. The [verification guide](GUIDE-development-verification.md)
covers browser proof and owned disposable databases.

### World question admission

Preserve ordinary Send and the next question when a surface capability fails.
The [G0 admission contract](../Design/DESIGN-unified-world-conversation.md#g0-admission-boundaries)
governs intake and the [Jev-first contract](../Design/DESIGN-jev-first-pi.md)
governs the admitted turn.

[WorldConversationHost](../../apps/live-control-ui/src/agentInteraction/WorldConversationHost.tsx)
mounts the shared owner. [WorldConversationSession](../../apps/live-control-ui/src/agentInteraction/WorldConversationSession.tsx)
uses the [World turn transport](../../apps/live-control-ui/src/api/worldTurnApi.ts).
[Agent routes](../../apps/live_control_server/routes/agent.py) bind the World
and conversation scope for the [turn service](../../apps/live_control_server/services/agent_turn_service.py).
Buddy owns admission and saved turn state. DungeonMind supplies authorized World
knowledge, and the Pi worker and GenerationEngine execute admitted model work.

The [shell test](../../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx)
exercises continued intake during object and source outages.

```sh
npm exec -- vitest run src/agentInteraction/WorldConversationShell.test.tsx -t 'through object and source outages'
```

### World turn delivery and recovery

Recover the original admitted turn if delivery is interrupted. The
[conversation experience design](../Design/DESIGN-conversation-experience.md)
and [cutover checks](../Design/DESIGN-world-conversation-cutover-inventory.md#g0-gate-inventory)
define the expected readback and failure behavior.

The shared [World conversation session](../../apps/live-control-ui/src/agentInteraction/WorldConversationSession.tsx)
uses [recoveringConversation](../../apps/live-control-ui/src/agentInteraction/recoveringConversation.ts)
and [conversationDelivery](../../apps/live-control-ui/src/agentInteraction/conversationDelivery.ts)
to resolve the retained turn identity. The
[conversation library route](../../apps/live_control_server/routes/conversation_library.py)
serves the saved turn outcome after verifying its World and account scope. The
[conversation library](../../src/application_state/agent_conversation/library.py)
reads durable state from Buddy's application database.

Use the [dropped-stream shell case](../../apps/live-control-ui/src/agentInteraction/WorldConversationShell.test.tsx)
and the [saved-turn acknowledgement test](../../tests/test_saved_turn_recovery.py)
for exact identity after recovery. The backend test requires an owned App database.

```sh
npm exec -- vitest run src/agentInteraction/WorldConversationShell.test.tsx -t 'recovers one dropped stream'
```

```sh
uv run pytest -q tests/test_saved_turn_recovery.py::test_lost_first_acknowledgement_recovers_exact_saved_turn_after_pointer_switch
```

### Adventure Plan editing and save

Keep edits attached to the correct World and document revision through save
and reopen. The [workspace identity contract](../Design/CONTRACT-workspace-document-identity-v1.md)
governs document identity and first-save retries.

[PlanSurfacePage](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx)
owns the editing and pending-save UI. It calls [live document transport](../../apps/live-control-ui/src/api/liveApi.ts),
the [live write routes](../../apps/live_control_server/routes/live.py),
and the [prepare and commit service](../../apps/live_control_server/services/tiptap_markdown_write.py).
Use [workspace document routes](../../apps/live_control_server/routes/workspace_documents.py)
for identity, creation and snapshot reopen. Buddy's [Content service](../../src/application_state/content/service.py)
commits the Markdown revision and current pointer together. Governed publication of World knowledge follows the
[World authoring contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md).

The [Plan Cards integration test](../../apps/live-control-ui/src/planSurface/WorldPlanCardProjection.integration.test.tsx)
edits an existing Plan, saves it and reopens the exact committed revision. The [live writer tests](../../tests/test_live_tiptap_markdown_write.py)
verify the exact World boundary before preparation and commit.

```sh
npm exec -- vitest run src/planSurface/WorldPlanCardProjection.integration.test.tsx -t 'ordinary Save and fresh reopen'
```

```sh
uv run pytest -q tests/test_live_tiptap_markdown_write.py::test_world_plan_write_is_bound_to_exact_world_before_prepare_and_commit
```

### Adventure session and Combat continuity

Keep the running session tied to its admitted Runbook and preserve encounter
edits after reopen. Use the [Run architecture](../Design/ARCHITECTURE-playable-material-and-runtime.md)
and [Combat roadmap](../Roadmaps/ROADMAP-combat.md) to locate the owning contracts.
Use the [Combat contributor guide](../../apps/live-control-ui/src/combat/README.md)
for the live cast path, focused tests and H5 resume record.

[PlaySurfacePage](../../apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx)
consumes [World Run v2 routes](../../apps/live_control_server/routes/play_runs.py).
[CombatSurfacePage](../../apps/live-control-ui/src/combat/CombatSurfacePage.tsx)
calls the [encounter routes](../../apps/live_control_server/routes/combat_encounters.py)
and Buddy's [encounter state service](../../src/application_state/combat_encounters/service.py).
Buddy App owns admitted Run and encounter state. World material and its revisions
come through DungeonMind's authorized integration.

Use the [World Run reopen checks](../../tests/test_world_play_runs_v2.py) and the
[encounter persistence and conflict checks](../../tests/test_live_combat_encounters.py).
For the actual browser path, follow the [local Play runbook](../Runbooks/RUNBOOK-local-play-dogfood.md).

```sh
uv run pytest -q tests/test_world_play_runs_v2.py::test_world_plan_http_run_reopens_exact_pin_after_save_and_discard tests/test_live_combat_encounters.py::test_world_scoped_encounter_http_create_open_save_and_conflict
```

### Build recap and World evidence

Admit selected sources into the correct review workflow, with publication bound
to a governed World operation. The [source authoring contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md)
and [source ingestion contributor map](GUIDE-source-ingestion-and-evidence.md)
cover artifact identity, evidence and publication.

Start in [BuildSurfacePage](../../apps/live-control-ui/src/buildSurface/BuildSurfacePage.tsx),
then the [recap routes](../../apps/live_control_server/routes/recap_ingest.py)
for process admission or the [source statement routes](../../apps/live_control_server/routes/source_statements.py)
for evidence interactions. Buddy owns pending work and review. DungeonMind
owns durable World facts and provenance, with WorldKeeper coordinating the
supported publication path.

When a saved page becomes a source, [the document owner](../../apps/live_control_server/integrations/dungeonmind/native_world_source_admission.py)
keeps the page and World locked during dispatch. Use the saved document
revision, original timestamp and admission ID to verify a record receipt.
An interrupted reply can be reconciled by ID even after another edit.
[Recovery checks](../../tests/test_record_document_source.py) also exercise
withdrawal and exclusion of concurrent World removal. Page reconciliation
reads the two receipt formats together under one source epoch. Only
independent current access can authorize opening the text.

The [Recap source client](../../apps/live-control-ui/src/api/nativeRecapSourceApi.ts)
advertises support for record admission receipts on submission, status
and explicit resume. Keep the run ID and saved command intact. A new
record publication requires the negotiated format before reserving a
run. An original snapshot receipt remains readable after conversion.
[Receipt tests](../../tests/test_record_recap_source.py) cover lost replies,
explicit settlement and unavailable openings after withdrawal.

For a selected passage, the [extension client](../../apps/live-control-ui/src/api/nativeRecapPublicationApi.ts)
advertises record receipts through the Accept header while keeping the saved
request unchanged. It checks either the original snapshot receipt or a record
receipt with the new source epoch, body digest and published revision. Keep
the exact request for retry if the response cannot be verified.

For a record-backed statement using an original or v2 text admission, follow
[statement preparation and confirmation](../../apps/live_control_server/services/record_statement_write.py).
Keep the signed packet intact on an uncertain save. Retry it to verify
the original operation and its admitted source before displaying the
result. A changed parent requires fresh review for an unsaved edit.
Record headers and legacy graph digests have distinct meanings. A converted
v1 admission retains its original receipt. The statement review pins that
receipt, the selected evidence and the exact parent. An old confirmation
packet can recover an existing save after conversion. If the edit was
never saved, prepare it again to review the record change.

For [subject discovery](../../apps/live_control_server/services/record_statement_read.py),
read the subject's incoming links and only the statements they admit in the
selected campaign, role and revision. A missing proof makes the result
partial. Keep verified siblings and omit unavailable text. Check the binding,
current document policy and shared source epoch before returning the result.
[Subject tests](../../tests/test_record_statement_read.py) use the same isolated
Core and application fixtures as the statement writer.

[Native answers and citation reopening](../../apps/live_control_server/services/native_statement_answer_context.py)
verify the selected passage against the saved statement at its original
publication. The two scopes share a role, campaign and current source
authority. Retain only the verified passage when closing a statement read.
Verify the exact allocation and chain of headers, including converted history.
Missing record proofs cannot delegate to a snapshot or an unpinned head.
A failed original proof stops the request before provider dispatch.

For [initial Graph discovery](../../apps/live_control_server/services/record_graph_discovery.py),
pin the current or requested revision before searching. On record storage,
Core searches the indexed terms and reads the matching objects, their
incoming links and the necessary endpoint names. A human attachment
requires a separate check at its selection revision. Only the question's
revision supplies current offers. A source catalog grants no Graph access.
Keep the source epoch, caller and binding fixed, recheck document visibility
and retention before release, and discard the query on disagreement.
[Discovery tests](../../tests/test_record_graph_discovery.py) compare the
queries, grants and event scope with the full reader.

For [selected Plan support](../../apps/live_control_server/services/native_graph_reads.py),
begin with the authorized statement IDs and the discovery witnesses from
the pinned query. Read only each selected statement and its publication
under the current caller and the match’s campaign. Charge the shared
passage budget at both revisions. Recheck the source epoch, document
policy and World binding before returning any selected answers. Query
discovery and historical query reopening are separate reads.

For [saved Plan citations and replay](../../apps/live_control_server/services/record_plan_history.py),
use the original grant and retained revision. Verify the query descriptors
against that revision and recheck current access. Read the assertions
and their admitted evidence in one transaction. Open each distinct span
once across the grant and compare the result with the saved read before display.
For a workspace destination, check only the cited evidence IDs. They must
all resolve to the same authorized artifact, revision and origin. Verify the
saved grant before offering the page and recheck access before release.
When resuming a settled Plan or Build query, reopen the original record
selection alongside the source owner’s independently verified catalog.
Keep the saved query and acquisition intact. Check current access at the
same source epoch before handing off the pair. Recap coverage and checkpoint
restoration use that catalog. On record storage, read only the evidence
versions at the saved event, including sources with no assertions. Refresh
through the same repository so Core can recheck the grant, retained revision
and current source epoch. Only snapshots use the full revision reader on
this path. Reopening does not repeat discovery or publish another settlement.
Standalone source inspection, Play selections and saved excerpts use
the same [source owner](../../apps/live_control_server/integrations/dungeonmind/native_corpus_source.py).
Read the original selection at its own revision and verify it against
current source access. Before returning text or metadata, have Core
recheck the retained grant and reject an epoch change during the read.
[Selection tests](../../tests/test_record_source_selection.py) cover
withdrawal after opening the body and before the HTTP response.
[History tests](../../tests/test_record_plan_history.py) forbid whole graph
reads after discovery and cover withdrawal and changes during a read.

For a passage added before conversion, keep the extension ID in the
statement proof. The internal packet binds both the original source and
the extension receipt. Only the extension owns that span. Recovery checks
the same pair and current source access before showing the statement.
For a passage added on record storage, the signed packet pins the extension
publication separately from the reviewed parent. Core verifies the original
admission, whether it predates conversion or was saved on record storage.
Readback uses the extension’s evidence ID, span and epoch. An unrelated
later edit cannot substitute a new passage or trigger another source save.
A proposal stays attached to the original extraction admission. Check that
identity against the authenticated extension before saving a decision,
even if the text and its digest match another admission. A recovered save
must have the same evidence proof as the decision, even if another save
wins between review and confirmation. Replaying a saved
decision rechecks access to the original proposal without calling the provider.
Creating a new extension is a separate publication. The
[extension handler](../../apps/live_control_server/services/record_statement_extension.py)
uses the authenticated GM’s World and current document access. The existing
client sends exactly one Accept header with
`application/json;profile=dm_native_source_evidence_extension_receipt_v2, application/json`.
Only this explicit opt-in permits a record write. Keep the persisted request
body and operation ID intact. A converted v1 save returns its original
receipt even without opt-in. A new record save requires independent readback.
On an unknown outcome, retry the identical request with the same header.
A verified precommit conflict can be archived explicitly. Refresh the
parent and source even if only the shared source authority changed
(`knowledge_stale_source_epoch`). Keep the original request if the final
access check failed after publication.
The [HTTP regression tests](../../tests/test_record_statement_write.py)
require a disposable Core fixture and isolated application state.

Start with the [recap admission checks](../../tests/test_live_recap_ingest_api.py)
and follow the source ingestion guide for the affected publication gate.

```sh
uv run pytest -q tests/test_live_recap_ingest_api.py
```
