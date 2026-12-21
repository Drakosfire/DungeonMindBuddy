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

The [ownership test](../../apps/live-control-ui/src/agentInteraction/conversationOwnership.test.ts) checks production TypeScript imports and the literal turn endpoint. Pages may use registration helpers and types. Keep the composer, request owner and dispatch in their shared modules. Run `python scripts/ci_contract.py run world-conversation-ui` from the repository root. [The negative controls](../Design/DESIGN-world-conversation-cutover-inventory.md#c4--ownership-after-cutover) cover failures visible only during interaction.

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
