# DungeonMindBuddy Live Control UI

React product surfaces for DungeonMindBuddy. The UI talks to the merged FastAPI
server; it does not treat corpus files, browser state, or surface-local state as
a substitute for server/graph authority.

The landing page at `/` links to the product surfaces. Open the graph visualizer at `/graph`. Adventure, Ingest / Graph Review,
Build, and Combat Tracker are first-class doors; the older `/surface` Live
Control module board remains reachable for legacy smoke coverage but is not the
current product composition model.

Theme asset sources, font credits and the remaining parchment permission decision
are recorded in the [statblock theme notice](src/statblocks/render/statblock-theme/README.md).

## Current surface model

The shared chrome and document model are now explicit:

```text
AppChrome
  ├─ global World Graph status / lens
  ├─ Agent + Projection host
  ├─ Tool host
  ├─ Edit host
  └─ SurfaceContextHost
       └─ active surface publishes its own context modules

active surface
  └─ Canvas / work object
       └─ exact workspace documentId when document-backed
```

The governing distinction is:

> **World Graph tells DungeonBuddy what world is available. Surface Context tells each surface what the operator has loaded into it. Canvas tells us what work object is being edited.**

Important ownership rules:

- workspace `documentId` is opaque server-issued work-object identity;
- campaign/session graph lens is application context, not document identity;
- Surface Context owns context presentation; individual surfaces own what their
  modules mean and how their controls behave;
- `MarkdownCanvasSession` owns accepted document record, revision, body,
  content SHA, dirty draft, reconciliation, and Markdown Save CAS;
- shared Tool/Edit/Agent/Projection hosts consume surface publications rather
  than requiring each surface to own duplicate floating bars;
- graph writes and worldbuilding authority elevation remain governed operations,
  not ordinary document metadata edits.

### Plan

Plan publishes `PREP` into Surface Context. The operator can choose an exact
active prep document or intentionally create a new one. Multiple prep documents
may share the same **For session** affinity; each remains a distinct server-owned
workspace document with its own opaque `documentId` and workspace path.

Session affinity is planning metadata. It does not name the file, identify the
document, or imply promotion to a canonical `Session N Prep.md` artifact.

### Build

Build publishes `DOCUMENT` into Surface Context. Bare `/build` is read-only with
respect to document creation: no worldbuilding source is created until the
operator chooses **New source**. Existing sources can be selected across the
admissible Build scope by exact `documentId`.

The final DOGFOOD-POLISH slice adds source rename from DOCUMENT context. Rename
is metadata-only but revision-aware: it PATCHes against the live Canvas
revision, rebases the returned revision into the same Canvas, preserves body,
content digest, dirty state, and editor identity, and serializes against Save.
Build graph-reference search/insert already uses the active World Graph
projection; rename does not cold-reload that projection.

See [`Docs/Reports/DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md`](../../Docs/Reports/DOGFOOD-POLISH-CLOSEOUT-2026-08-11.md)
for the closed workstream and residual product tracks.

## Contributor guides

- [Shared conversation](src/agentInteraction/README.md) for Send and reply recovery
- [Adventure authoring](src/planSurface/README.md) for editing, saving and reopening Plans
- [Build](src/buildSurface/README.md) for source intake, review and publication
- [Play](src/playSurface/README.md) for starting and reopening a Run
- [Combat](src/combat/README.md) for encounter and casting boundaries

## Prerequisites

- Node.js 22 (the frontend package declares `22.x`)
- DungeonBuddy live-control FastAPI server running (defaults from
  `apps/live_control_server/config.py`)

## Environment

| Variable | Default | Purpose |
|----------|---------|---------|
| `VITE_LIVE_API_BASE_URL` | `""` (same-origin) | API base URL when not using the Vite dev proxy |
| `VITE_LIVE_API_PROXY_TARGET` | `http://127.0.0.1:8000` | Dev-server proxy target (see `vite.config.ts`) |
| `VITE_LIVE_PLANNING_MANIFEST_PATH` | `evals/c2_live_prep/benchmarks/c2s23_planning_corpus_manifest.json` | Repo-relative manifest for legacy Chat `context_lookup` dogfood |

**Server (repo `.env`):** LLM-backed paths require `OPENAI_API_KEY` via
`src/bootstrap_env`. Optional model/runtime settings are controlled by the
server and `MODEL_POLICY.json`; do not put API keys into Vite/client env.

## Commands

```bash
cd apps/live-control-ui
npm ci
npm run dev        # http://localhost:5173 — proxies /api to the server
npm test       # Vitest
npm run build      # typecheck + production bundle
```

Focused verification commonly uses:

```bash
npm exec -- vitest run src/workspaceDocument/ src/markdownCanvas/ src/planSurface/ src/buildSurface/
npm exec -- tsc -b
npm run build
```

## Manual smoke

The first hosted release supported DungeonMind sign-in, World selection,
read-only Graph and sign-out. Additional workspace routes and operations depend
on the deployed revision, configured admission and release evidence. Workspace
links may carry the selected World; an available workspace does not imply that
every operation is enabled. Use the
[production deployment runbook](../../Docs/Runbooks/RUNBOOK-buddy-production-deployment.md)
for hosted sign-in, admission, Graph, and sign-out checks. Qualify write workflows
with their approved disposable World/provider targets. The smoke steps below
use the local operator profile, including legacy `/surface` Chat.


Play first-time setup is **not** just `uvicorn` plus `npm run dev`. Configure
`DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL` and run
`uv run python scripts/bootstrap_local_play.py apply` first. See
[`Docs/Runbooks/RUNBOOK-local-play-dogfood.md`](../../Docs/Runbooks/RUNBOOK-local-play-dogfood.md).

After that bootstrap, ordinary runtime is:

The repository `./run` launcher defaults the API to
`DMB_DEPLOYMENT_ENVIRONMENT=local` and `DMB_AUTH_MODE=local_operator`. If you
start Uvicorn manually, set both explicitly:

Terminal 1:

```bash
cd /path/to/DungeonMindBuddy
DMB_DEPLOYMENT_ENVIRONMENT=local DMB_AUTH_MODE=local_operator uv run uvicorn apps.live_control_server.main:app --reload --host 127.0.0.1
```

Terminal 2:

```bash
cd apps/live-control-ui
npm run dev
```

Open the landing page at `http://127.0.0.1:5173/`. Follow its Graph, Plan, and
Play links. Then open `/graph`, `/plan`, and `/play` directly in fresh tabs.
Confirm Graph renders the visualizer and Plan and Play show their respective
World selection screens when opened without a selected World.

### Plan smoke

1. Open **Plan**.
2. Confirm World Graph status remains in global nav and `PREP` appears directly
   below it in Surface Context.
3. Select an existing prep by title; confirm the URL/Canvas converge on one exact
   `documentId`.
4. Create a distinctly titled prep. `For session` is affinity only; creating a
   second prep for the same session must produce a different `documentId` and
   remain independently editable/savable.
5. Switch A → B → A and confirm any unsaved local draft for A returns.

### Build smoke

1. Open bare **Build** and confirm `DOCUMENT` shows no source loaded and no new
   source is created merely by entering the route.
2. Select an existing source; confirm Canvas appears only after exact-document
   admission.
3. Create a meaningfully named source and verify selector/URL/Canvas converge on
   the server-issued `documentId`.
4. Rename the active source from DOCUMENT context. With an unsaved sentence in
   Canvas, confirm rename leaves the sentence and `Unsaved changes` state intact;
   Save, hard reload, and verify both the new title and body survive.
5. Open **Tools → Find existing object**, inspect/insert a graph reference, and
   verify document rename itself does not restart World Graph loading.

### Combat Tracker

Select a managed World and open **Combat Tracker** at `/combat`. Confirm
that the selected World’s encounters load or that Buddy shows **No encounters yet**.
Opening the page should leave encounter state untouched.

The historical Mireward command board lives in
[`evals/c2_live_prep/mireward-prep/combat.html`](../../evals/c2_live_prep/mireward-prep/combat.html).

## Legacy `/surface` board

The full Live Control board at `/surface` and the old module-layout APIs remain
reachable for legacy regression coverage. They are not the architecture to
copy when adding new product capabilities. New Plan/Build composition should go
through AppChrome + Surface Interaction + Surface Context instead.

Legacy Chat smoke, when specifically needed, still uses `/surface` and the
existing server live-turn path.

## Backend regression

From repo root:

```bash
uv run pytest tests/test_live_control_server.py -q
```

### Standalone native Graph build

Run the native Graph tests through the main Vitest configuration with
`npm test -- nativeGraphDemo worldGraphCanvas`.

From this directory, build the standalone demo with
`npm exec -- vite build --config native-demo.vite.config.ts`. Its default output
is `dist-native-demo/`, which the build clears before writing. Git and the Docker
build context ignore this directory.

If you set `NATIVE_DEMO_BUILD_OUTDIR`, use a dedicated disposable directory. The
build clears that destination too. Use a fresh temporary directory when you
need an isolated build.

```sh
native_demo_output="$(mktemp -d)"
NATIVE_DEMO_BUILD_OUTDIR="$native_demo_output" npm exec -- vite build --config native-demo.vite.config.ts
```

### Concurrent visual verification

Run `npm run ui:visual` from this directory. To run another verification at
the same time, set a distinct unused port, for example
`BUDDY_UI_VISUAL_PORT=5185 npm run ui:visual`. Each port has its own Ladle
preview build under `out/` at the repository root. Explicit port overrides
also get a matching `out/ui-visual-playwright-<port>/` artifact directory.

### Legacy Mireward prep viewer

From this directory, run `BUDDY_MIREWARD_PREP=1 npm run dev -- --host 127.0.0.1 --port 5187 --strictPort`
and open `http://127.0.0.1:5187/index.html`. Use a separate loopback port
because the viewer owns legacy page paths, including `/index.html`, and serves
supporting files from the checkout.

## Statblock v1 upstream contract test

From this UI directory, point the test at a DungeonMindServer checkout or export
at commit `7273be812c0158b8e4aa645d0ff19acc0e1639b1`. This revision supplies
the generated client, OpenAPI schema, and the vendored human-adjudicated fixture. Update the
pin when refreshing the vendored contract.

```bash
DMB_STATBLOCK_CONTRACT_SERVER_ROOT=/absolute/path/to/pinned/DungeonMindServer \
  npm exec -- vitest run src/contracts/dungeonbuddy-statblocks-v1/dungeonbuddyStatblockV1Contract.test.ts
```

The two fixture tests run from the Buddy checkout. Set the override to also run
the generated-client and OpenAPI comparison against Server.

## Conversation history

Recent lists the current chat and saved chats by latest activity. Starting or
switching chats leaves the previous chat in Recent. Use **Archive conversation**
to move a chat to Archived, then **Continue conversation** when you want to
resume it and return it to Recent.

Buddy recognizes deliberate Archive from a saved Archive command. Older chats
whose only evidence is the old archived execution status appear in Recent.
Trashed chats stay in Trash. Restore returns a chat to its previous library
view without making it current.

Use **Select conversations** to check several chats in the current view. The
selection stays checked as you load more conversations. Moving or restoring
the selection reports the result for each chat. If a result is unconfirmed,
retry that same action to check the saved result before attempting the rest.

### Players

Open Players in a selected managed World. On older Worlds, review and confirm
the graph catalog update before creating PCs. Choose Add player, select a PDF
and verify the fields. Link the correct World PC by ID or create a new one.
PDF.js reads fillable forms locally. Read with Luna explicitly sends rendered
page images, including visible names, to OpenAI. Manual entry remains available.

Upload new sheet updates the selected PC. Edit sheet saves a correction with
the same original. Every save has a revision, even at the same level. Select
an earlier version to compare against current or view its exact source.
Inventory is a collapsed notes field and gold balance.

### Managed graph overview

Embedded managed graphs with more than 64 loaded objects start in compact
overview. Show full overview restores the full eligible set. The browser
remembers either explicit choice by managed scope when storage is available.
Search still covers all loaded objects. The display limit does not limit
what the server reads or what Buddy can retrieve.

### Editing World Creative Direction

Open **Build → Toolbox → Creative Direction** in a managed World. Use the paper
editor to draft a voice, toggle its use, then save. Use Revisions to preview earlier
text. Restore writes the selected text while retaining the current enabled
setting. Undo returns to the preceding saved text. The underlying Build draft
stays mounted. Narrow screens put the preference above the action row.

### Explore connections

On a managed graph, Explore connections reads the current revision on demand.
Find a name or action, select a participant to follow reviewed occurrences,
and inspect a claim to return to its original node and evidence. Identical
spellings without a visible reviewed group remain separate. Worldbuilding
subjects share a statement without gaining an invented relationship. The
view preserves the original predicate, uncertainty and reported or proposed
status. On a stale response close the view and refresh the graph.

In World connections, Derived relationships filters to directed readings
supported by a statement's visible roles. Crafted items marks the object
of a completed making event in that statement. Neither filter is exhaustive.
An item label does not establish delivery or possession. Select a participant
to follow its reviewed group, or inspect the claim to read its source.

Reviewed links in World connections show titles and membership from existing
review decisions. They stay with the account that supports them. These labels
are distinct from automatic readings and do not merge names across accounts.
