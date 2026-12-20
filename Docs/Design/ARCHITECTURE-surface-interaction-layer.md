---
document_id: dmb-architecture-surface-interaction-layer
title: Surface Interaction Layer — Architecture Authority
document_class: architecture_authority
status: active
version: 1.3
created_at: "2026-08-01"
updated_at: "2026-09-25"
supersedes_as_ui_shell_authority:
  - partial claims in ARCHITECTURE-plan-surface-toolbox.md (bars/projection hosts)
companion_authorities:
  canvas: DESIGN-shared-markdown-canvas-surface-composition.md
  plan_composition: ARCHITECTURE-plan-surface-toolbox.md
  world_product_boundary: ARCHITECTURE-campaign-supergraph.md
  application_state: ARCHITECTURE-application-state-layer.md
  play_runtime: ARCHITECTURE-playable-material-and-runtime.md
  execution_history: PLAN-surface-interaction-hoist-build-first.md
  implementation_closeout: ../Reports/DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md
  surface_information: CONTRACT-surface-information-v1.md
companion_targets:
  agent_source_graph_magic: DESIGN-magic-moment-contextual-source-to-world-graph.md
  agent_runtime_direction: DECISION-agent-runtime-and-semantic-adjudication.md
---

# Surface Interaction Layer — Architecture Authority

## Appearance and authored content

Buddy loads its shared [semantic tokens](../../apps/live-control-ui/src/ui/tokens.css) from the entry stylesheet. Components read tokens for their role. Presets set token values at the root, so a component works in both palettes through the same stylesheet.

| UI role | Tokens |
|---|---|
| Workspace, navigation, and dock backgrounds | `--ui-background-app`, `--ui-background-chrome`, `--ui-background-ops` |
| Text and supporting labels | `--ui-text-primary`, `--ui-text-secondary`, `--ui-text-quiet` |
| Action and keyboard focus | `--ui-accent-action` |
| Quiet and strong borders | `--ui-border-subtle`, `--ui-border-strong` |
| Authored paper, ink, and borders | `--ui-background-paper`, `--ui-text-on-paper`, `--ui-border-paper` |

The interface preset owns application chrome. The independent page style controls the default Build reading canvas and campaign statblock presentation. Original uses the established page palettes. Dossier supplies shared background, ink, heading, border, and typography values. An explicit Markdown reader theme takes precedence, including the existing themed Plan reader. Page styling does not write document text, layout, images, or statblock mechanics.

[Appearance settings](../../apps/live-control-ui/src/ui/appearanceSettings.ts) support the Buddy, Deep Teal, and Wayfinder interface presets and either the preset accent or Sky blue. The separate Page style control selects Original page styles or Dossier. Saved settings without a page style use Original, including the legacy preset-only record. Preferences are browser-local and apply across Worlds. The entry HTML restores the allowlisted values before rendering. When adding a setting, keep the entry bootstrap and runtime contract aligned. Preview applies temporary values to the root. Apply saves them, Cancel restores the prior values, and Reset previews the defaults until confirmed.

For a new component, start with the shared surface host and existing tokens. For example, Build and Plan both use the [conversation dock stylesheet](../../apps/live-control-ui/src/ui/ConversationDock.css). It takes its shell background and text from the shared tokens and uses the action token for keyboard focus. A new button in the dock inherits the focus rule. A new preset supplies values for these roles once in the token file, and both surfaces pick them up.

Wayfinder uses the shared navigation button’s reticle glyph. The button retains its accessible name and behavior across presets, and its decorative SVG is hidden from assistive technology. Wayfinder also selects the self-hosted IBM Plex Sans Latin variable face under the [SIL Open Font License](../../apps/live-control-ui/src/ui/fonts/FONT-LICENSE.txt). The browser requests it when styled text uses the family. Dossier also uses the self-hosted Plex Mono Latin face for short labels and readouts. Both fonts use the same license and fallback strategy. System fonts cover first paint and characters outside the subset.

Check text, controls, keyboard focus, selection and status in each preset. Verify that preview and cancel preserve the saved preference and that a reload restores it. Compare an authored artifact before and after the change. For loading checks, record route, action, visible completion marker, cache condition, timed-out runs, app revision, and compressed CSS bytes. Keep cold entry, warm navigation, and saved document opens as separate workloads.

## Status and scope

This document is the **neutral architecture authority** for how DungeonBuddy surfaces compose shared chrome (Nav Bar, Agent Bar, Tool Bar, Edit Bar, Projection Pane hosts) around an independent **Canvas** / active work object.

| Concern | Authority |
|---|---|
| Shared bars and projection hosts | **This document** |
| Canvas / MarkdownCanvasSession | [`DESIGN-shared-markdown-canvas-surface-composition.md`](DESIGN-shared-markdown-canvas-surface-composition.md) |
| Plan domain composition, resolver, prep policy | [`ARCHITECTURE-plan-surface-toolbox.md`](ARCHITECTURE-plan-surface-toolbox.md) |
| Buddy durable application/work state | [`ARCHITECTURE-application-state-layer.md`](ARCHITECTURE-application-state-layer.md) |
| Playable / Play Runtime meaning | [`ARCHITECTURE-playable-material-and-runtime.md`](ARCHITECTURE-playable-material-and-runtime.md) |
| World product boundary / Buddy authority ports | [`ARCHITECTURE-campaign-supergraph.md`](ARCHITECTURE-campaign-supergraph.md) |
| Agent runtime / semantic-adjudication direction | [`DECISION-agent-runtime-and-semantic-adjudication.md`](DECISION-agent-runtime-and-semantic-adjudication.md) |
| Durable World/source/evidence authority | **DungeonMind current checked-in authority/contracts/state** |
| Historical hoist sequence | [`PLAN-surface-interaction-hoist-build-first.md`](../Plans/PLAN-surface-interaction-hoist-build-first.md) — superseded construction record |
| Plan/Build implementation closeout | [`DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md`](../Reports/DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md) |

**Shared does not mean identical.** Plan, Build, and Play publish different capabilities into the same host regions. Surfaces own domain meaning, policy, authorization intent, graph lens/admissibility intent, selected Canvas/work object, and typed publication into shared hosts. Surfaces do **not** own bars, projection host chrome, DungeonMind World identity/write semantics, private agent thread bodies, or private capability stacks.

`SurfaceShell` / `SurfaceFrame` may **only compose layout** — they are not bar owners and must not become hidden hosts for Nav/Tool/Edit/Agent/Projection.

### A text conversation with access to the workspace

The [conversation experience](DESIGN-conversation-experience.md) defines the turn lifecycle, delivery by surface, and acceptance criteria for the retrieval-to-answer transition.

The shared conversation is a text-first surface with one Send action. A user
can ask Buddy to inspect, describe, compare, or revise images already available
in the current workspace. Buddy uses the open document, selection, and wording
to resolve the intended image and operation. The surface makes relevant assets
available through its authorized context and action tools, with the same review
and approval flow for changes as other workspace edits.

Apply the same rule to tables, statblocks, and other workspace objects. Users
describe the result they want. Buddy resolves the object and chooses the
appropriate tool. If several objects fit and the choice affects the result,
Buddy asks a focused question. A separate composer button for each object type
or inferred operation adds a step to ordinary conversation.

Adding a new image to a conversation is a separate input design question.
Drag and drop can be explored later. Access to images already in the workspace
is part of the current experience.

### Re-anchored authority law — 2026-08-26

The post-cutover architecture is:

```text
DungeonMind
  = durable World identity, revisions/head, source/evidence admissibility,
    scoped World projection/retrieval, governed World publication

DungeonBuddy
  = surfaces, product work, Buddy application/runtime state,
    Agent Interaction, AgentRuntime contract, context assembly,
    tool/capability policy, trace semantics, proposal/review UX

Runtime adapter / agent harness
  = replaceable model/tool-loop execution mechanics behind AgentRuntime
```

The Surface Interaction Layer never becomes a second World or source/evidence authority.

The harness is not product architecture. Runtime selection is path-dependent:
the [turn service](https://github.com/Drakosfire/DungeonMindBuddy/blob/main/apps/live_control_server/services/agent_turn_service.py)
can use an injected runtime, chooses Jev for qualifying Build, Plan or Play
turns, and otherwise falls back to Hermes. The [Agent context and runtime guide](https://github.com/Drakosfire/DungeonMindBuddy/blob/main/Docs/Guides/GUIDE-agent-context-and-runtime.md)
routes contributors to the current selector and tests. Adapters remain
replaceable behind DungeonBuddy's `AgentRuntime`; none owns Surface meaning,
World authority, product tool semantics, or the Agent trace contract. Merged
selection logic does not establish the runtime deployed in a particular environment.

The historical phrase “Campaign Supergraph / Kernel owns graph writes” is no longer sufficient. Current product code may route through Buddy `WorldGraphAuthority`-family ports, but durable World authority is DungeonMind.

## Decision

DungeonBuddy adopts a three-layer interaction composition model:

1. **AppChrome / Surface Interaction Layer** — owns Nav Bar, Agent Bar (+ Projection Pane host), Tool Bar, Edit Bar, and the Active Canvas/work **host slot**.
2. **Canvas / active work object** — independent work object; owns/expresses document/work identity, exact selection, admission, and document-bound commands through its domain service.
3. **Surface** (Plan | Build | Play) — domain lens, policy, graph admissibility intent, current-work/runtime context, capability registration/publication upward; **never** bar ownership.

Surfaces publish a conceptual **SurfaceInteractionManifest** (documentation term only — no claim that one universal runtime type must exist) describing what each shared host should render for the active surface lease.

## Vocabulary

| Term | Meaning |
|---|---|
| **Surface Interaction Layer** | App-scoped shared chrome: Nav, Agent+Projection, Tool, Edit, Active Canvas/work host |
| **Canvas / active work** | Independent document/work object; not a bar child |
| **Surface** | Named work mode (Plan, Build, Play) with domain policy and publication |
| **SurfaceInteractionManifest** | Conceptual upward publication: tools, edit commands, agent context, projection bindings, active work pointers |
| **Publication / registration** | Surface binds capabilities into shared hosts for its lease; hosts render, surfaces do not own UI implementation |
| **WorkSelectionAnchor** | Exact Buddy product/work selection identity: owning work object/revision/digest + selected span; not automatically World evidence |
| **EvidenceAnchor** | Optional DungeonMind source/evidence identity proving a selection is admissible evidence for a World operation |
| **Characterized consumer** | First surface that proves a shared contract without becoming the shared API owner |
| **Landed primitive** | Merged, verified building block |
| **Current transitional implementation** | Runtime behavior not yet matching target ownership |
| **Target ownership** | End-state described here and companion authorities |

## Three-layer diagram

```mermaid
flowchart TB
  subgraph appChrome [AppChrome — Surface Interaction Layer owner]
    nav["Nav Bar"]
    agent["Agent Bar"]
    proj["Projection Pane host"]
    tool["Tool Bar"]
    edit["Edit Bar"]
    canvasHost["Active Canvas / work host slot"]
  end

  subgraph surfaces [Surfaces publish upward — never own bars]
    plan["Plan Surface"]
    build["Build Surface"]
    play["Play Surface"]
  end

  plan -->|"surface publication"| appChrome
  build -->|"surface publication"| appChrome
  play -->|"surface publication"| appChrome

  canvasHost --> canvas["Canvas / active work — independent domain object"]
  plan -.->|"selects / configures"| canvas
  build -.->|"selects / configures"| canvas
  play -.->|"selects / configures"| canvas

  agent --- proj

  appChrome -.->|"product tools / authority ports"| dm["DungeonMind World authority"]
```

**Never** depict Nav, Tool, Edit, Agent, or Projection as children owned by Build, Plan, or Play. Bars are AppChrome/Interaction Layer children; surfaces publish into them.

## Ownership table

| Region / concern | Owner | Surfaces may |
|---|---|---|
| Nav Bar | Surface Interaction Layer (AppChrome) | Publish nav entries, badges, surface switch targets |
| Agent Bar | Surface Interaction Layer | Publish ambient context pointers, thread handles, enabled contextual actions |
| Projection Pane host | Surface Interaction Layer (`AgentInteractionProvider`) | Register projection kinds, content renderers, lease-scoped open/close |
| Tool Bar | Surface Interaction Layer | Register tool launchers, adaptive drawer content |
| Edit Bar | Surface Interaction Layer | Register edit commands for selected editable context |
| Active Canvas/work host slot | Surface Interaction Layer (layout) | Select which Canvas/work instance fills the slot |
| Work/document identity and revision | Owning Buddy domain + APP-STATE where migrated | Publish handles; never duplicate storage authority |
| Canvas selection | Canvas / active work boundary | Publish an exact WorkSelectionAnchor |
| Source/evidence admission for World operations | DungeonMind | Request/resolve EvidenceAnchor through product tools; never broaden admission |
| Graph lens / admissibility intent | Surface domain | Publish requested lens into shared World bindings |
| World head / identity / writes | DungeonMind | Route through governed Buddy authority ports/capabilities only |
| Agent interaction semantics | DungeonBuddy Agent Interaction | Publish ambient context; never make harness memory World authority |
| Agent execution port / trace contract | DungeonBuddy AgentRuntime | Runtime adapters translate to a harness; harness-specific types do not become product contracts |
| Private agent thread bodies | Agent host + server / selected Buddy persistence if later earned | Not surface-owned stores |
| SurfaceShell / SurfaceFrame | Layout only | Compose regions; **no** bar ownership |

## State scope table

| State | Scope | Persisted by | Notes |
|---|---|---|---|
| Selected Plan/Runbook work | Buddy Content | APP-STATE WorkObject/WorkRevision/WorkingCopy | Stable identity independent of filesystem path |
| Dirty / working revision / digest | Owning work domain | APP-STATE / Canvas session as applicable | Tools receive exact work identity |
| Exact text selection | Current work lease | Transient WorkSelectionAnchor unless product behavior later requires durability | Selection identity is not World evidence by itself |
| Active Play Run/current position | Play domain | Buddy APP-STATE PostgreSQL | Play publishes current Beat/Scene pointers; Agent consumes |
| Active surface lease | AppChrome / AgentInteractionProvider | Transient; bounded client convenience | Tokenized bind/unbind |
| Open projection | Interaction Layer host | Provider / bounded client state | Lease-safe; clear or revalidate on surface change |
| Tool Bar selection / drawer | Interaction Layer | Provider | Surfaces register, not own drawer DOM |
| Edit Bar commands | Interaction Layer | Provider | Surface/work domain publishes commands |
| Agent thread / citations | Agent host | Server + pointer-only client; durable APP-STATE only if later justified | No corpus bodies in provider |
| Interaction attention | Agent Interaction | Minimum viable persistence; APP-STATE only if product correctness earns it | Pointers/intent, never World truth |
| World head / revision pin | DungeonMind | DungeonMind | Surfaces publish lens/pin request; hosts do not infer head |
| Evidence admission | DungeonMind source/provenance state | DungeonMind | Revision pin alone does not freeze future admissibility |
| Prep session / campaign focus | Surface domain | Surface descriptor/publication | Ambient product context |

## Publication model

A surface activating on a route may conceptually publish:

```text
SurfaceInteractionManifest {
  surfaceId: plan | build | play
  leaseToken: opaque bind identity
  nav: { entries, contextHeader? }
  agent: {
    ambientContextPointers,
    currentWork?,
    currentRuntimeContext?,
    enabledModes?
  }
  projection: { enabledKinds, registrations, graphLensBinding? }
  tool: { launchers[], drawerPolicy? }
  edit: { commands[], lockPolicy? }
  canvas: { canvasSessionHandle, hostProps? }
}
```

Rules:

- One host per bar — no second Tool Bar under Build, Plan, or Play.
- Publication is lease-scoped; cleanup uses the same lease identity.
- Inactive routes publish null/empty bindings.
- Surface context is pointer/identity oriented; do not copy World/source bodies into the provider.
- Characterize before moving: a first consumer does not become shared API owner.
- A surface may publish requested World scope/admissibility; DungeonMind still authorizes the actual World operation.

## Companion boundary — Surface Information

Surface Interaction publication remains the **structural** contract: tools, edit commands, projection registrations, agent-context contribution, canvas/work identity, and chrome capability publication.

Surface Information is a **separate** runtime contract for changing observations. One channel observes one information projection from one authority. A connected renderer subscribes to that channel.

The important rule is:

> Changing information does not require republishing structural AppChrome configuration or a new ReactNode.

Do not fold observation status, authority revision, or generation into `SurfaceInteractionPublication` identity. Do not treat AppChrome publication signatures as the reactivity mechanism for graph/APP-STATE/combat/source observations.

Semantic authority: [`CONTRACT-surface-information-v1.md`](CONTRACT-surface-information-v1.md). First product adoption is SI-3 (Plan/Build graph lens), not this architecture document.

## Current mapping — re-anchored 2026-08-26

| Primitive | Status | Evidence / authority |
|---|---|---|
| Canvas (`MarkdownCanvasSession` / `MarkdownCanvas`) | **Landed primitive** | Existing shared Canvas work |
| App projection host | **Landed primitive** | `AgentInteractionProvider` host |
| Neutral `graphReference` loop | **Landed primitive** | Existing shared resolver/projection behavior |
| Plan durable work identity | **Landed / migrated** | APP-STATE AS1: WorkObject/WorkRevision/WorkingCopy |
| Runbook historical revisions | **Landed / migrated** | APP-STATE AS2 |
| Play Runtime / active continuity | **Landed / migrated** | APP-STATE AS3–AS5; legacy Play file authority demolished |
| DungeonMind native World reads | **Production authority** | CUTOVER R.3 / native projection + retrieval |
| DungeonMind governed existing-parent writes | **Production authority through Buddy ports** | CUTOVER D.1/D.2A/D.2B |
| Reviewed first-world initialization | **Landed provider + Buddy consumer** | DungeonMind #46 / Buddy D.2C2 |
| Durable World authority | **Production authority — DungeonMind** | CUTOVER closed; Buddy #667 removed legacy graph-engine ownership |
| Agent Bar + Projection host | **Landed primitive, target partial** | Provider owns host; richer Agent Surface remains future work |
| Interaction Memory | **Design target, not yet durable authority** | Persistence to be selected only from dogfood evidence |
| Source→World Magic Moment | **Design target** | `DESIGN-magic-moment-contextual-source-to-world-graph.md` |

The shared-chrome/Canvas/World-ownership baseline is settled. Remaining rows
label genuine future product targets (for example richer Agent surfaces or
Interaction Memory), not unfinished SI-01–SI-05 construction work.

## Interaction contracts

### Tool launch

1. Operator activates Tool Bar affordance owned by Interaction Layer.
2. Active surface's published launcher resolves workflow.
3. Adaptive container / projection host opens registered tool content.
4. Surface change or lease expiry clears or revalidates open tool.

### Edit command

1. Edit Bar renders commands from active surface/work publication.
2. Commands target selected editable context.
3. Owning work domain arbitrates durable mutations.
4. Shared Markdown editing does not move Work/Source/World authority into AppChrome.

### Graph search / view / insert

1. **Find existing** is a shared Tool/Agent capability, not an Edit-Bar ownership claim.
2. Search uses surface-published World lens + DungeonMind-native scoped retrieval.
3. Inserting a durable graph reference into a document invokes the owning work edit path.
4. Viewing a World object uses Projection Pane host with lease-safe resolver states.
5. Hosts do not reconstruct a Buddy graph or broaden DungeonMind admission.

### Contextual Agent invocation from a selection

1. Canvas/work boundary establishes exact `WorkSelectionAnchor`.
2. Active Surface publishes ambient work/runtime context.
3. Agent Interaction assembles context; it does not claim work/source/World authority.
4. When needed, a product tool asks DungeonMind whether a valid `EvidenceAnchor` exists.
5. Agent uses DungeonMind-native World reads to assess existing identity/relationships/evidence.
6. Immediate result is noncanonical Graph Assessment.
7. Any durable proposal/write enters the accepted Buddy-governed publication path; it never writes from AppChrome/Canvas/harness directly.

### Play contextual publication

Play is a primary context producer for Agent Interaction.

Current semantics:

```text
Beat
  durable enclosing context

Scene?
  normal dominant central table workspace when current

Decision focus
  ephemeral; no durable currentDecisionId
```

Play may publish:

```text
run_ref
pinned_playable_revision
current_beat_ref
current_scene_ref?
resolved_beat_refs
selected_option_refs
contextual / At-a-Glance refs
linked_combat_handle?
```

Agent Interaction consumes these pointers. It must not infer or persist competing Play Runtime state.

### Chip reopen

1. Canvas renders durable refs through neutral reference rendering.
2. Click resolves exact/ambiguous/unresolved state — never silent auto-pick.
3. World object projection opens in the shared Projection host.
4. Current DungeonMind scope/admissibility is re-applied as required.

### Surface switch / stale lease

1. Surface publishes bind with lease identity.
2. On switch, prior lease cleanup runs before new bind applies.
3. Open projections clear/revalidate; async completions cannot mutate the wrong lease.
4. Interaction attention may preserve deliberate user continuity, but stale surface pointers do not become authority.

### Failure / disabled states

- Missing publication → host renders empty/disabled; no stale previous-surface config.
- Ambiguous graph ref → explicit operator choice; no first-ranked canonical open.
- Work not admitted/editable → commands disabled with truthful reason.
- Projection host inactive → open operations no-op or explicit error.
- DungeonMind unavailable/integrity failure → fail truthfully; never fall back to retired Buddy graph authority.
- WorkSelectionAnchor exists but no EvidenceAnchor → assessment may continue as contextual reasoning, but World publication cannot pretend the work is admitted evidence.
- Source/provenance state changed → revalidate EvidenceAnchor; graph revision pin alone is not enough.

## Surface examples

### Plan

- Publishes prep/session lens and active Plan WorkObject/WorkRevision.
- May publish exact Canvas selection as WorkSelectionAnchor.
- Contributes graphReference, statblock/ingest, and contextual Agent actions.
- Does **not** own Nav/Tool/Edit/Agent/Projection implementation.
- Planning prose remains work context unless separately admitted as World evidence.
- Preferred first proving surface for contextual source→World assessment because Plan revision identity is already stable.

### Play

- Publishes active Run + exact pinned Playable revision.
- Publishes current Beat and optional current Scene.
- Scene is dominant Agent working context when current; Beat remains enclosing context.
- Publishes contextual/At-a-Glance refs as retrieval seeds, not access control.
- Global/on-demand or Agent-assisted lookup may reach material not pre-authored into the Runbook.
- Combat remains Combat-owned and is projected by handle; Play/Agent do not duplicate its runtime authority.

### Build

- Publishes Build graph lens, active source/work identity, extraction/tool capabilities, and baseline editing.
- A worldbuilding selection may establish a WorkSelectionAnchor before its source family has a stable DungeonMind EvidenceAnchor.
- Does **not** own bars, app/shared provider state, DungeonMind writes, or source/evidence admission.

## Parallel Play + Agent lane contract

PLAY-SURFACE and AGENT-INTERACTION may proceed in parallel when write leases and runtime resources are disjoint.

The architectural direction is:

```text
Play produces current-work/current-runtime context
        ↓
Surface Interaction publishes pointers
        ↓
Agent Interaction consumes context
        ↓
DungeonMind supplies current World authority
```

Do not reverse this relationship:

```text
Agent memory chooses current Scene      # wrong
Play reads harness session as truth     # wrong
AppChrome stores copied World authority # wrong
```

Highest-risk shared collision paths:

- Canvas / TipTap selection plumbing;
- AppChrome / `AgentInteractionProvider`;
- projection registry/host;
- shared API types;
- source/provenance adapters.

A contested path is serialized or explicitly transferred between lanes. Git conflict resolution is not the ownership protocol.

Keep acceptance gates separable:

```text
PLAY
  proves current-moment behavior without Agent dependency

AGENT
  proves behavior against fixed context packets / current DungeonMind tools

INTEGRATION
  proves live surface publication produces the same useful Agent behavior
```

## Migration and demolition principles

1. **Characterize before moving** — map domain contributions before hoisting hosts.
2. **One host per bar** — no route-local second containers.
3. **Canvas/work independent** — hoisting bars never absorbs Work/Source authority.
4. **First consumer is not shared owner.**
5. **DungeonMind stays World authority** — no compatibility reconstruction in shared UI.
6. **Buddy APP-STATE stays product/runtime authority** — do not push Play/Agent state into DungeonMind.
7. **Agent harness stays replaceable** — interaction/product contracts cannot be Hermes-session contracts.
8. **Demote, don't silently rewrite history** — historical docs remain evidence; current authority is explicit.
9. **Serialize shared seams** — parallel work is encouraged only when write/runtime ownership is clear.

## Explicit non-goals

- No requirement for one universal runtime `SurfaceInteractionManifest` type.
- No SurfaceShell ownership of bars or projection registry.
- No surface-owned app/shared AgentInteraction store.
- No DungeonMind ownership of the agent harness.
- No AppChrome ownership of World/source/evidence truth.
- No graph write semantics defined inside Interaction Layer.
- No automatic promotion of WorkSelectionAnchor to EvidenceAnchor.
- No generic arbitrary JSON persistence for Agent memory.
- No requirement that every work/source family migrate before contextual Agent interactions begin.
- No reopening retired Buddy graph authority as a convenience fallback.

## World, work, and source authority boundaries

| Domain | Authority | Interaction Layer role |
|---|---|---|
| World identity, immutable revisions/head, scoped reads, source/evidence admission, governed publication | **DungeonMind** | Carry requested lens/pin and invoke product tools; never write directly |
| Buddy World product orchestration / authority ports | Campaign Supergraph/CUTOVER product boundary | Route product intent into DungeonMind; do not duplicate World truth |
| Plan/Runbook WorkObject/WorkRevision/WorkingCopy | Buddy Content / APP-STATE | Host/select work, expose exact identity/selection |
| Play Run/current position | Buddy Play / APP-STATE | Publish current-moment pointers |
| Combat mutable state | Combat domain | Project by handle only |
| SourceArtifact / evidence identity for World operations | Source + DungeonMind source/provenance authority | Resolve on demand; never infer from a filename or work title |
| WorkSelectionAnchor | Owning Buddy work domain | Publish exact selected work/span |
| EvidenceAnchor | DungeonMind | Resolve/revalidate when the selected work is admitted evidence |
| Agent/harness conversation execution | DungeonBuddy Agent Interaction / AgentRuntime | Host/persist pointers as product requires; never factual World authority |
| Projection views | Surface Interaction host + owning domain read service | Compose views without becoming authority |

CUTOVER is closed. Use its reports only as migration evidence; select new
Surface Interaction work from current workstream authority after re-anchor, not
from historical graph/CUTOVER PR tables.

## Verification pointers

- Canvas invariant: [`PLAN-shared-markdown-canvas-build-first.md`](../Plans/PLAN-shared-markdown-canvas-build-first.md) MC-01
- Plan/Build interaction closeout: [`DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md`](../Reports/DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md)
- Historical hoist sequence (do not dispatch): [`PLAN-surface-interaction-hoist-build-first.md`](../Plans/PLAN-surface-interaction-hoist-build-first.md)
- Plan composition: [`ARCHITECTURE-plan-surface-toolbox.md`](ARCHITECTURE-plan-surface-toolbox.md)
- Buddy durable state: [`ARCHITECTURE-application-state-layer.md`](ARCHITECTURE-application-state-layer.md)
- Play semantics: [`ARCHITECTURE-playable-material-and-runtime.md`](ARCHITECTURE-playable-material-and-runtime.md)
- Source→World Agent target: [`DESIGN-magic-moment-contextual-source-to-world-graph.md`](DESIGN-magic-moment-contextual-source-to-world-graph.md)

### Library selection

[LibrarySelection](../../apps/live-control-ui/src/shared/LibrarySelection.tsx)
filters loaded labels and updates a caller-owned map of stable ID to display
label. Provide unique IDs and a stable adapter. The host owns the collection
boundary, resets selection on owner or collection change, and keeps row focus
and expansion independent. Hidden rows include selected IDs missing after a
refresh. Clear them explicitly or reconcile against authoritative receipts.

Use LibrarySelectionActions inside the host toolbar. Lock selection during
submission. Pass complete only when all matching rows are present.
Authorization, exact versions, confirmation, operation IDs, retry order
and results belong to the domain adapter. Never use labels as authority.

Pass only confirmed applied IDs to `settle`. It removes those IDs from
the current selection, including hidden rows. Cancellation, failures and
unconfirmed replies preserve selection. Conversations settle on lifecycle
acknowledgement. Worlds settle when leaving review after catalog removal,
even if file cleanup still needs recovery.
