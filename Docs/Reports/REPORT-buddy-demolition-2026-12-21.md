# Buddy demolition study

21 December 2026 · Main inspected at `fe600cd2fb332f24c959ca1f2cfb977b1cf0eb05`

## Recommendation

Cut the remaining Hermes SDK implementation first. Retire the hidden Ingest
page next, by moving its active receipt and recap entry points. Then reduce
the number of Graph implementations and release paths Buddy has to maintain.
Each cut should remove a caller and the code it kept alive, or remove a
deployment obligation. A move or rename alone does neither.

This is an architecture and reachability study. It covers public entry,
frontend assembly, routers, runtime adapters, storage and recovery, build and
release, offline evaluation, and repository assets. It uses the
[earlier performance audit](Buddy-performance-audit-2026-12-11.md) and
[coverage record](Buddy-audit-coverage-2026-12-12.md) as prior evidence. Static
callers and build rules establish the findings below. Production traffic,
external callers, persisted variants and historical restore inputs still need
checking before removal. No runtime code or data changed.

## Ranked demolition candidates

| Order | Cut | Evidence and boundary | Proof before removal |
| --- | --- | --- | --- |
| 1 | **Hermes SDK implementation and dedicated fixtures** | [.dockerignore](../../.dockerignore) excludes seven Hermes Python modules from the production image. The SDK runtime, graph agent, host, dispatch adapter and plugin remain in source. Live callers still import session helpers, tool constants and prompts from Hermes-named modules. [Agent route](../../apps/live_control_server/routes/agent.py), [turn service](../../apps/live_control_server/services/agent_turn_service.py), [Plan writer](../../apps/live_control_server/services/plan_jev_writer.py), [image writer](../../apps/live_control_server/services/build_image_writer.py) and [saved discussion](../../apps/live_control_server/services/saved_discussion.py) establish that boundary. | Remove the excluded implementation and SDK-only tests after checking local entry points and research references. Keep active runtime contracts and historical transcript decoding. Verify the production image and run focused chat, saved-history and image-writer checks. |
| 2 | **Standalone Ingest page and context plumbing** | The navbar lost Ingest, but [BuddyApp](../../apps/live-control-ui/src/BuddyApp.tsx) still mounts it. [BuildProcessingReceipt](../../apps/live-control-ui/src/buildSurface/BuildProcessingReceipt.tsx), [SourcesModule](../../apps/live-control-ui/src/modules/SourcesModule.tsx) and [Adventure graph-object actions](../../apps/live-control-ui/src/planSurface/reference/buildPlanGraphObjectActions.ts) still send users there. [Home continuation](../../apps/live-control-ui/src/home/homeContinuation.ts) retains its query keys. | Move source opening and exact extraction receipts to the existing document and source reader. Give recap review a World-scoped destination. Check World, source, revision and extraction-run identity through bookmarks and continuation. Remove the page, route-specific context and redundant Sources module only after moving those actions. Keep extraction/publication services that still have callers. |
| 3 | **Standalone and legacy Graph presentation paths** | [BuddyApp](../../apps/live-control-ui/src/BuddyApp.tsx) branches into a signed-out synthetic playground and a local-operator legacy listing. [appEntryShared](../../apps/live-control-ui/src/appEntryShared.tsx) imports the managed renderer from `nativeGraphDemo`. [Graph Lens](../../apps/live-control-ui/src/graphLens/LoadedWorldGraphExplorer.tsx), [native Explorer](../../apps/live_control_server/routes/native_graph_explorer.py) and the [index Graph router](../../apps/live_control_server/routes/index_graph.py) reveal separate read and review entry points. | First use one managed projection/client with independent viewport state across Graph and Explorer. Compare root selection, expansion, citations, chronology, guest access and edits. Retire the standalone build or synthetic playground separately if its demo/onboarding outcome has a qualified replacement. Prove local legacy fixtures can be opened or migrated before cutting the index routes. |
| 4 | **Production registration of offline graph review** | [Server assembly](../../apps/live_control_server/main.py) conditionally registers Graph Preview while extraction/receipt paths share its URL prefix. [Graph Preview](../../apps/live_control_server/routes/graph_preview.py) contains gold comparison and manual review beds alongside ingest-run and recap reads. The shared prefix makes a prefix-wide removal unsafe. | Check mounting conditions and subscribers route by route. Move offline-only beds and gold utilities behind the research entry and remove production imports when possible. Keep product receipt and recap routes until their callers move. |
| 5 | **Legacy import and one-time adoption tools** | [Legacy import CI](../../.github/workflows/agent-legacy-import.yml) provisions PostgreSQL for a dedicated regression contract. [Conversation service](../../src/application_state/agent_conversation/service.py) still implements legacy import. [Ingest migration script](../../scripts/migrate_ingest_runs_to_application_state.py) and [historical adoption script](../../scripts/adopt_historical_ingest_runs.py) share libraries used by continuity inventory. The Elderwyld consolidation and restore commands explicitly bind each other's digests. | Validate last supported upgrade and restore inputs, confirm owner sign-off, then remove the completed importer with its runner and CI classification together or keep a reproducible archived revision. Treat linked apply/restore commands as one unit. Leave unrelated recovery and migration history alone. |
| 6 | **Competing conversation hosts and surface adapters** | The [Conversation First roadmap](../Roadmaps/ROADMAP-conversation-first.md#4-retire-the-remaining-competing-orchestration) already owns this cut. `WorldPlanAgentConversation`, older surface bindings, and saved/interactive retrieval replay still have callers. Current PRs #8199, #8200, #8215 and #8274 touch conversation ownership or registration. | Let the owning thread finish parity and cut old callers in the same series. Verify Build, Prep, Run, saved chat, recovery, source evidence and traces. Avoid a competing rewrite or deleting replay to shrink the UI. |
| 7 | **Release overlays and temporary modes** | [Image publication](../../.github/workflows/publish-buddy-image.yml) carries serving-specific modes and exact parent validation. [Deploy](../../.github/workflows/deploy-buddy.yml) is called by publication and can deploy an already-built image. The [runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md) uses different activation and App-fence paths. | End each temporary serving branch after the compatible main release and dependent owners clear it. Remove modes with no live or recovery pins. Keep deploy-only recovery, health gates and backed-up schema changes. Measure fewer routine steps and less operator time first. |
| 8 | **Historical artifacts and abandoned review branches** | Repository inventory below shows where checkout burden sits. [.dockerignore](../../.dockerignore) already excludes corpus, Docs, evals and tests. Several old PRs have their own base branches or pending evidence. | Move bulky evidence only where checks, citations and reproduction still resolve at immutable revisions. Reconcile each stale PR with its owner, replacement and unique evidence. Scope the payoff to repo checkout, CI and review time. |

## What to keep

- **World and object deletion.** The inventory, fresh consent, ownership, journal, readback and separate native authority handle distinct failure modes. [World management](../Roadmaps/ROADMAP-world-management.md) documents the verified deletion and recovery paths.
- **Build and Adventure behavior.** One Adventure entry can still have separate preparation and running capabilities. A Run can pin a saved edition while a Plan keeps changing. Consolidate duplicate navigation, loaders and orchestration where their contracts match, preserving that version boundary.
- **Combat, Players and Statblocks.** Separate template, encounter and runner state serve different lifecycles. Prefer shared controls and statblock readers. No evidence from this pass supports removing an entire surface.
- **World graph evidence and product publication.** Search, authoring, provenance and historical pins need an owner. Consolidate read adapters while retaining validated writes, source evidence and guest access boundaries.
- **Rules, PDF and media.** Keep cited rule retrieval, native PDF revision identity, cross-World link protection and permission checks. Retire redundant entry points and duplicate lifecycle code when a common implementation serves the same contract.
- **Migrations, recovery and evaluation.** Age, size and low invocation count are poor proxies for value. Preserve historical data and restore evidence. Keep tests covering distinct outcomes even if the implementation gets smaller.

## Repository inventory

Tracked snapshot from `git ls-tree -rlz origin/main`, counting uncompressed blob
sizes per tracked path. These are checkout figures and exclude Git history.

| Area | Paths | Decimal MB |
| --- | ---: | ---: |
| Corpus | 1,025 | 91.3 |
| Docs | 2,803 | 36.0 |
| Evals | 2,044 | 35.0 |
| Tests | 1,274 | 24.3 |
| Apps | 2,319 | 31.9 |
| Source packages | 874 | 9.1 |
| Entire tree | 10,619 | 229.7 |

## Delivery boundaries

1. **Hermes cleanup.** One PR for the dead implementation and dedicated tests,
   preserving live prompts, actions and history. Check focused caller contracts,
   image build and signed-in send/readback. Independent of Ingest.
2. **Ingest replacement, then removal.** Land destination and exact-link parity
   first. Base the removal slice on that merge. Verify signed-in receipt,
   recap review, refresh and reopening before and after.
3. **Graph reuse, then route retirement.** Establish one managed read path
   before cutting duplicate readers. Split playground and lab retirement from
   product convergence so either can ship or revert independently.
4. **Conditional cleanup.** Import tools, old release modes and artifacts each
   get a separate evidence-backed PR. Existing roadmap owners retain
   Conversation First and routine deployment changes.

For each PR record the entry points, callers, persistent formats, build inputs
and on-call procedures removed. Measure impact at the relevant boundary.
Compare request count and median/p95 for user workflows. Compare checkout
bytes and CI time for repository cleanup. Keep any missing proof explicit.
