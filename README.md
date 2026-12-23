# DungeonMindBuddy

DungeonMindBuddy helps tabletop GMs turn campaign sources into material they
can build with, plan around, and use at the table.

## Start here

Open the DungeonMindBuddy Git checkout or a linked worktree for coding. Run
`git rev-parse --show-toplevel` to confirm which checkout your shell is using,
then run project commands from that root.

| Task | Entry point |
| --- | --- |
| Inspect or change code | Read [AGENTS.md](AGENTS.md) and find the owner in the [documentation map](Docs/README.md). |
| Run focused checks | Start with [Python-only checks](#python-only-checks) and use the [verification guide](Docs/Guides/GUIDE-development-verification.md#find-the-owning-boundary) to choose the owning test. |
| Open Buddy with synthetic data | Follow the [disposable fixture website](Docs/Runbooks/RUNBOOK-local-play-dogfood.md#disposable-fixture-website) from a clean checkout. |
| Run with DungeonMindServer | Follow the [full local stack](#full-local-stack) for the sibling server and App database. |

- **Build** prepares source documents and reviews extracted material.
- **Plan** uses campaign context to prepare the next session.
- **Play** brings prepared material into the live session.
- **World Graph** lets you inspect what Buddy knows and trace it to its sources.
- **Combat** helps run encounters with turns, tracked combatants, and sheets.

Buddy also brings together document authoring, World-owned artwork, and Agent
conversation. In supported workflows, the Agent can use relevant context and
propose an edit for review; availability and evidence vary by action.

For example, start with a synthetic recap saying that the party found a sealed
door beneath the mill. Review the door and its source in Build, then bring the
unresolved lead into your next session plan. Buddy's Agent interaction can help
explore context and prepare work; the GM remains responsible for reviewing and
confirming changes to shared World knowledge.

## How the pieces fit

Buddy owns the GM-facing surfaces, documents, product state, and Agent
orchestration. [DungeonMind](https://github.com/Drakosfire/DungeonMind) owns
governed World knowledge; [WorldKeeper](https://github.com/Drakosfire/WorldKeeper)
coordinates governed changes; and
[GenerationEngine](https://github.com/Drakosfire/GenerationEngine) provides
shared inference execution. The public dungeonmind.net product has its own
frontend and web API. These are separate boundaries, even when components run
in the same local environment. Start with the
[documentation map](Docs/README.md) for the contracts and operational guides.

## Actions and benchmarks

The [action catalog](evals/plan-authoring-benchmark.md#action-catalog) is the
canonical inventory of Agent choices, operator actions, evidence, and requested
capabilities. It distinguishes ordinary turns from component evidence and
unfinished work.

The [workflow decision benchmark](evals/plan-authoring-benchmark.md#workflow-decision-benchmark)
tests whether Buddy chooses the right action and avoids unwanted side effects.
The [coverage matrix](evals/right-action-coverage.md) specifies direct,
contrast, and multi-step cases. The
[adventure-to-follow-up benchmark](evals/adventure-to-follow-up-benchmark.md)
describes the joined journey from source intake through Plan, Play, Combat,
recap, and follow-up. These are specifications and recorded evidence, not a
claim that every action or end-to-end journey has passed. Start with the
[lab guide](evals/README.md) for runners, evidence and safety boundaries.

## Run locally

### Python-only checks

Use Python 3.13 and uv. From a fresh worktree, this command installs the
locked Python dependencies on first use and runs a focused check of the
fixture's database-ownership guard.

```sh
uv run --locked pytest -q tests/test_application_state_database_fixture.py::test_local_ci_never_allocates_or_falls_back_without_owner
```

Add `--offline` after `--locked` when the dependencies are cached. This check
runs without Node, the Pi worker, a server, or a PostgreSQL instance. For
tests that use those resources, follow the owning contributor guide. If uv
cannot write to its cache, point `UV_CACHE_DIR` to a writable directory on
the project filesystem.

### Full local setup

From the checkout root, run `./run doctor` for local prerequisites or
`./run doctor --json` for automation. It checks the selected tools, sibling
server, Pi bundle and listener table without installing dependencies, loading
dotenv files, starting services or connecting to PostgreSQL. Missing prerequisites
exit nonzero. A known listener or unverified database needs separate confirmation
before using that resource for exact-revision verification.

Use Python 3.13, uv, and Node 22.23.0. Run `./run setup` to install the
locked Buddy Python and frontend dependencies and build the
[Pi worker](apps/pi-worker/README.md). Pass `--offline` to use only cached
Python and npm dependencies. Run setup again after dependency or Pi worker
changes. The setup command shares the checkout's launcher lock with `./run`
and does not start services or prepare a database.

The [disposable fixture website](Docs/Runbooks/RUNBOOK-local-play-dogfood.md#disposable-fixture-website)
uses the real Buddy UI and API with a synthetic Plan and an isolated App
database. Its runbook covers Docker, launch, status, and shutdown.

### Full local stack

The launcher looks for DungeonMindServer beside the Buddy checkout by default.
When a worktree lives elsewhere, export the absolute path to the existing
server checkout in the shell you will use for diagnosis and startup.

```bash
export DUNGEONMIND_SERVER_ROOT=/absolute/path/to/DungeonMindServer
./run doctor
```

Follow the [server repository](https://github.com/Drakosfire/DungeonMindServer)
for server setup and the [local Play runbook](Docs/Runbooks/RUNBOOK-local-play-dogfood.md)
for Buddy's separate application-state database and runtime prerequisites.
Then run `./run` in the same shell and open the
[Buddy landing page](http://127.0.0.1:5173/).

In ordinary mode the launcher leaves a service already listening on one of its
ports in place; it does not establish that listener's checkout or revision. Use ports and
services you own when you need to verify a particular build. A new Play database
can be migrated successfully and still show `NOT READY` until a Runbook exists;
the runbook explains that readiness result.

On a local Linux filesystem with available inotify watches, run
`CHOKIDAR_USEPOLLING=0 ./run` to opt into event-driven frontend reloads.
Use plain `./run` for the default two-second polling interval, including when
inotify reports `ENOSPC` or file changes fail to trigger reloads.

If Buddy's statblock client is enabled and uses the local DungeonMindServer,
set both values when choosing a nondefault Server port:

```bash
DUNGEONMIND_SERVER_PORT=7861 \
DUNGEONMIND_STATBLOCKS_BASE_URL=http://127.0.0.1:7861 \
./run
```

If the statblock client uses a remote DungeonMindServer, keep its configured
remote URL. The launcher port controls the local Server process.
The launcher starts the API and Vite UI and installs frontend dependencies
from the npm lockfile when needed.

| Page | Path |
| --- | --- |
| Home and surface navigation | `/` |
| Graph visualizer | `/graph` |
| Plan | `/plan` |
| Play | `/play` |
| Build, Ingest, and Combat Tracker | `/build`, `/ingest`, and `/combat` |

Plan and Play prompt for a World when none is selected. The legacy Chat smoke
uses `/surface`. See the [frontend smoke guide](apps/live-control-ui/README.md#manual-smoke).

## Hosted Buddy

The first hosted release supported DungeonMind sign-in, World selection,
read-only Graph, and sign-out. Further hosted capabilities are being developed;
a merged change does not by itself establish what is deployed or accepted.
The local workflows above are not a claim that each surface is available on a
hosted installation. Check its deployed revision and release evidence before
relying on a hosted capability.

Follow the [production deployment runbook](Docs/Runbooks/RUNBOOK-buddy-production-deployment.md)
for database restore checks, the release build, DNS and TLS verification, and
the browser sign-in and sign-out smoke.

## Explore the repository

| I want to… | Start here |
| --- | --- |
| Understand the product and its contracts | [Documentation](Docs/README.md) |
| Contribute or pick up an agent task | [AGENTS.md](AGENTS.md) |
| Work on the UI | [Frontend guide](apps/live-control-ui/README.md) |
| Run tests for a change | [Verification standard](AGENTS.md#review-and-verification) and [frontend commands](apps/live-control-ui/README.md#commands) |
| Run an experiment or inspect evidence | [Lab and evaluation guide](evals/README.md) |
| Explore the product surfaces | [Product surface guide](Docs/Guides/GUIDE-surface-contributor-map.md) |
| Find actions and benchmark coverage | [Action catalog](evals/plan-authoring-benchmark.md#action-catalog) · [Coverage matrix](evals/right-action-coverage.md) · [Adventure benchmark](evals/adventure-to-follow-up-benchmark.md) |

The product runs from `apps/` and `src/`. Versioned contracts live in
`schemas/`, and verification lives in `tests/` and `ci/`. DungeonMind owns
durable World state, and WorldKeeper coordinates governed changes. Campaign
sources are private. Use synthetic inputs in public demos and issue reports.
