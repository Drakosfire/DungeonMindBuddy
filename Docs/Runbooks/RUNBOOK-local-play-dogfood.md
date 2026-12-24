# Runbook: Local Play dogfood

Make merged Beat-first Play reachable from a normal developer checkout.

This is the supported **Play dogfood gateway**. It does not migrate on FastAPI
boot, does not import leftover files on boot, and does not reuse the World Graph
database as Buddy application state.

## What this proves

```text
configured safe Buddy application-state DSN
→ explicit bootstrap
→ ordinary uvicorn + Vite
→ /play
→ choose or start an exact Run
→ BF3A Current Moment cockpit
```

## Prerequisites
Build PDF region review and local Graph PDF evidence use Poppler. For these
workflows, install `poppler-utils` on Debian or Ubuntu and verify that
`command -v pdftoppm` and `command -v pdftotext` both return a path.

- PostgreSQL is already running.
- A **separate** Buddy logical database name is available. Recommended:

  `dungeonbuddy_application_state`

- Do **not** point Buddy application state at `dungeonmind`,
  `dungeonmind_cutover_live`, or the configured World Graph database.
- The same PostgreSQL **server** may host both databases.

The example DSN below targets the dedicated PG19 APP-STATE instance on 54332.
The retained PG16 server on 54331 hosts other databases and is not the active
Buddy APP-STATE authority after the transition. Compose
project names do not isolate this database across checkouts. For parallel
dogfood that needs isolated state, provision a separate disposable PostgreSQL
target using the [recovery runbook](RUNBOOK-application-state-authority-recovery.md#restore-into-a-second-clean-target-recovery-witness).
Confirm the configured host, port, and database name before running bootstrap.

## First setup / after application-state schema changes

1. Configure repo `.env` or `.env.development` with a safe Buddy DSN:

   ```bash
   DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL=postgresql://USER:PASSWORD@127.0.0.1:54332/dungeonbuddy_application_state
   ```

2. Run the explicit bootstrap:

   ```bash
   uv run python scripts/bootstrap_local_play.py apply
   ```

That command may create the standard Buddy logical database when it is missing,
and upgrade it to Alembic head. Runbooks are created and saved through Buddy’s
normal controls in the Content database. Bootstrap does not discover or import
workspace files, start a Play Run, or seed content.

Inspect without mutating:

```bash
uv run python scripts/bootstrap_local_play.py check
```

Do not run bootstrap on every server restart. Re-run `apply` after application-state
schema changes, or when `check` reports `NEEDS BOOTSTRAP`. Both commands return
exit code 2 when Play is not `READY`. A freshly migrated application-state
schema with no committed Runbook reports application state `READY` and Play
`NOT READY`; that result does not mean the schema migration failed.

## Disposable App database for development

After locked dependency setup, use the development database helper from the
Buddy checkout root. It uses a local Docker Unix socket and the cached image
pinned in the repository's App-state Compose file. It provisions an independent
container with tmpfs data and a Docker-assigned loopback port. Run it from each
checkout that needs independent state.

```sh
./run app-db start
./run app-db seed
./run app-db status
./run app-db down
```

The start command migrates owned App state and reports the checkout revision,
port, schema and directory containing a private dotenv file. It does not start
the API. The seed command prepares the synthetic Lantern Harbor World and a
committed starter Plan through Buddy's App write services. Reseeding retains
a saved Plan and any persisted working copy. A repeated start on the same checkout
and live lease reuses that database. Down verifies the lease and exact container
before removing it and clearing the generated credentials. Closing the
container discards its disposable data. If a Docker allocation was interrupted
and its result is unknown, status reports an unconfirmed lease. Keep the
receipt so a later down can confirm ownership and remove the container.
Use the live Play runbook above for operator state. For pytest, follow the
[focused PostgreSQL commands](../Guides/GUIDE-development-verification.md#focused-postgresql-checks)
to run selected cases against a separate clone of this disposable database.

## Disposable fixture website

On Linux, run from a clean Buddy checkout after locked setup:

```sh
./run app-db start
./run app-db seed
./run fixture-web serve
```

Open the printed loopback URL. Select **Lantern Harbor** to work with the
starter Plan **At the Quay** from **Load Adventure**. The launcher builds the
current frontend and
serves it with the real Buddy API on a single OS-assigned port. It uses the
same checkout's disposable App database, private temporary storage and a
fresh local-operator environment. For direct API writes, use the printed
scheme, host and port as the `Origin` header.

From **At the Quay**, open **Conversation** and ask for one complication
at the quay. The fixture runs Buddy's normal World conversation and Pi worker
using deterministic provider responses. It saves a reply about a second
lantern so you can reload and reopen the conversation. Send
`Fixture: simulate an incomplete provider reply.` to exercise interrupted
delivery. The fixture supports World discussion. Workflows that use external
services require their own configuration.

From a second terminal in the same checkout:

```sh
./run fixture-web status
./run fixture-web down
./run app-db down
```

Status reports serving revision, URL, and whether the API and frontend
responded as expected. A modified checkout or a different HEAD invalidates
the revision match. Stop the website before removing its database. After a
normal stop, the bundle and temporary files are removed while the App
database remains available for reopening the Plan. If the launcher was
interrupted, down checks the launcher lock before removing recorded scratch.
Use a separate checkout
to run a second fixture website with its own database and port.

## Normal runtime

Terminal 1:

```bash
DMB_DEPLOYMENT_ENVIRONMENT=local DMB_AUTH_MODE=local_operator \
  uv run uvicorn apps.live_control_server.main:app --reload --host 127.0.0.1
```

Terminal 2:

```bash
npm --prefix apps/live-control-ui ci
npm run dev
```

Then open `http://127.0.0.1:5173/`, choose **Play**, or go to
`http://127.0.0.1:5173/play`.

## Expected Play path

- Existing Runs load from application state, or show that none exist.
- Start a Run lists active committed Runbooks.
- If none exist, **Create blank Runbook** asks for a campaign (or uses a valid
  World Graph focus) and commits one Untitled Beat. It does not start a Run.
- Start exact Run admits v2 native READY.
- A blank Runbook opens BF3A in Beat-only Current Moment (`current Scene = null`).
- Make Scene Current, reload, and the same Scene resumes.

Zero leftover file-backed Runbooks is a truthful bootstrap `NOT READY`. Create
the first Playable document in Play; do not ask bootstrap to invent one.

## Readiness results

| Result | Meaning |
| --- | --- |
| `NEEDS CONFIGURATION` | Set `DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL` to a separate Buddy database |
| `NEEDS BOOTSTRAP` | Run `apply` (database missing, schema behind, or leftover Runbooks not adopted) |
| `READY` | At least one active committed Runbook can be started |
| `NOT READY` | Application state is at head, but no committed Runbook exists. Nothing was faked. |
| `BLOCKED` / `UNAVAILABLE` | Isolation failed, import conflicted, or PostgreSQL did not reply |

## Forbidden shortcuts

- Do not start FastAPI hoping it will create the database or migrate.
- Do not reuse the World Graph DSN.

Use `scripts/bootstrap_local_play.py check` for current Play readiness. The
retired statblock/combat session-file preflight remains available as
[historical source](https://github.com/Drakosfire/DungeonMindBuddy/blob/7437655daa637def7948226af76169faed76d82b/scripts/live_dogfood_check.py).
The separate `scripts/live_dogfood_reset.py` tool remains available for its
documented disposable-session workflows.

## Related

- Application-state architecture: `Docs/Design/ARCHITECTURE-application-state-layer.md`
- Current Moment cockpit: `Docs/Design/DESIGN-play-current-moment-cockpit.md`
