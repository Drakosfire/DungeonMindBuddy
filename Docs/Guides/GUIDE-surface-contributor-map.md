# Product surfaces: contributor map

Buddy's Build, Plan and Play surfaces share a UI shell while retaining different
product responsibilities. This map identifies starting points in the repository;
individual routes and deployed releases may support only a subset of the
intended experience. For setup and commands use the [frontend guide](../../apps/live-control-ui/README.md).

## What Buddy brings together

Buddy is a campaign workspace for tabletop GMs: a place to create and organize
material, explore a World in conversation, prepare a session, and use that
preparation at the table. Its capabilities connect across surfaces:

- **Documents and composition:** Build supports campaign sources and authored
  Pages; Plan supports World-owned session preparation, including composed
  layouts. Work is saved through its owning document workflow.
- **Conversation and assisted authoring:** the Agent can discuss ideas,
  acquire relevant context and propose supported edits. In bounded Build and
  Plan paths, a proposal targets a particular document or slot and is reviewed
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
- **Play and Combat:** Play brings prepared session material to the table.
  Combat provides an encounter workspace with a roster, turn controls, HP,
  conditions, notes and access to saved sheets. See the
  [local Play runbook](../Runbooks/RUNBOOK-local-play-dogfood.md).

DungeonMind owns durable World knowledge, revisions, provenance and scoped
retrieval; Buddy owns its product surfaces and Agent orchestration. WorldKeeper
coordinates supported governed changes, and GenerationEngine supplies shared
inference execution. A model's suggestion is not automatically a published World
change.

Recent retrieval work batches some graph and provenance reads and reduces
unnecessary work in bounded Plan paths. Component benchmarks and serving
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
| Plan | Prepare session material with campaign context | [PlanSurfacePage](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.tsx) | [Plan surface tests](../../apps/live-control-ui/src/planSurface/PlanSurfacePage.test.tsx) |
| Adventure Loose ends | Track private GM decisions and evidence across the selected World | [Loose ends contract](../Design/DESIGN-adventure-loose-ends.md) | [Mounted ledger checks](../../tests/application_state/test_loose_ends_http.py) |
| Play | Work with prepared material during a session | [PlaySurfacePage](../../apps/live-control-ui/src/playSurface/PlaySurfacePage.tsx) | [Play surface tests](../../apps/live-control-ui/src/playSurface/PlaySurfacePage.test.tsx) |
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
