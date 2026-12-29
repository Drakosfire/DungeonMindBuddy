# Development and verification

Start with the [repository README](../../README.md) for the locked local setup,
then [AGENTS.md](../../AGENTS.md) and the current assignment for the applicable
verification standard, scope and isolation. This guide routes you to tools; it
does not replace that policy or make every listed test necessary for every edit.

For repository-level measurements, use the [Developer Agent Readiness Benchmark](../../evals/developer_readiness/README.md).
Its Git inventory can compare exact revisions without starting Buddy.

## Find the owning boundary

Use the [documentation map](../README.md) to find the relevant domain guide,
contract, source and focused tests. Trace a change across the frontend, Buddy
server and external owners where applicable. For example, the
[surface map](GUIDE-surface-contributor-map.md) links page components and tests;
the [source map](GUIDE-source-ingestion-and-evidence.md) distinguishes Buddy
source storage from DungeonMind admission and publication.

Select only the minimal checks that verify the changed invariant at its owning
boundary. Inspect the cumulative diff and identify concrete affected behaviors
and failure cases. A documentation-only change normally needs a diff review and
checks of the affected links or mirrors, not product tests. For code, run focused
cases with the locked environment and an isolated exact-SHA checkout when exact
source matters. Record commands, coverage and omissions. Do not run a full named
backend contract, full frontend suite or full-project test run for local agent
verification. If separate full-suite evidence is required for release, record it
as missing rather than claiming focused checks qualify it.

Before running or delegating a command, inspect what it selects. If it cannot
select the relevant cases, use a narrower entry point or record the gap. Apply
the root policy to assignments, reviewer requests and inherited commands. Reuse
sound evidence when it covers the reviewed revision and behavior. Record the
owner and outstanding evidence for any separate release gate.

The [CI contract catalog](../../ci/contracts.json) is an inventory, not a test
selection instruction. A test's inclusion in a large named contract does not
require running every other test in it. The `inventory` action classifies test
**files**; it does not establish case-level coverage. Focused database tests
require the disposable isolation below.
Never use operator or live data as test fixtures.

### Focused PostgreSQL checks

From a Buddy worktree with locked Python dependencies, use the
[disposable App database](../Runbooks/RUNBOOK-local-play-dogfood.md#disposable-app-database-for-development)
and pass the exact pytest node IDs to its test command. This requires local
Docker access and the cached, pinned App-state PostgreSQL image.

```sh
uv sync --locked
./run app-db start
./run app-db test tests/application_state/test_application_state_authority.py::test_isolation_rejects_world_authority_dsn
./run app-db down
```

The test command creates one owned clone from the worktree's disposable
database for the selected cases, provisions the owner receipt privately,
uses the container's PostgreSQL clients, and removes the clone on normal exit.
You can pass several node IDs in one invocation. Use `down` when finished
with the worktree's disposable database. After an interrupted run, inspect
`./run app-db status` and stop the owned test process before removing its database.

Database CI uses one owned App clone for the complete serial workstream, including
retries. Local pytest runs outside this launcher must receive
`DMB_CI_APP_OWNER_FILE` (the active owner receipt) and `DMB_CI_APP_DATABASE_URL`
privately in their environment. The receipt pins the
loopback endpoint, database name, OID and cluster identity and records owner,
role and cleanup state. There is no operator database or default-port fallback.
The owner retains the clone until the result is accepted or abandoned; a pytest
fixture borrowing it never drops it. After an interruption, inspect the existing
receipt and workers before starting another run. Reuse the existing read-only
Core snapshot for cases that need Core; these fixtures allocate no Core database.

The App fixture prepares a migrated pristine dump once per pytest session and
restores the owned database before and after each case. Those resets can dominate
runtime, so select only the cases needed to verify the affected boundary. Never
skip a reset required for isolation. A lock refuses overlapping cases or pytest
sessions, and open connections refuse a reset. Predecessor migrations,
empty-schema bootstrap and recovery rehearsals use serial empty states in that
same owned database. Recovery saves the expected fingerprint and offline backup
before reset, then proves restored output/parity; it does not claim simultaneous
live source/target physical isolation. Product same-source and World guards stay
unchanged. Bootstrap's database-creation decision is tested by mocked dispatch;
real empty-schema migration and readback are tested on the owned App database.

Ephemeral GitHub jobs set `DMB_CI_APP_TEMPLATE_DATABASE` to their explicit App
seed, `DMB_APPLICATION_STATE_TEST_DATABASE_URL` to the loopback maintenance
endpoint, and `DMB_CI_WORKSTREAM_ROOT` to their job output directory. The runner
uses the repo-owned disposable helper once around the aggregate job, records
acceptance or abandonment, closes workers/connections, and verifies exact clone
removal. No per-case clones or full contents inventory scans are used. Install
matching PostgreSQL clients on PATH; local checks may use isolated task-local
clients. Keep the ownership receipt and qualifying output, parity, latency and
failure evidence; omit credentials and connection strings from reports.

## Buddy test conversations

Create a dedicated conversation for chat tests and hosted dogfood. Prefix its visible title with `[TEST]` and include the workstream or fixture name. Keep a list of the exact conversation IDs created by the run. Use a disposable World when it can exercise the required behavior.

Save the evidence needed for review or replay, then permanently delete the exact test conversation IDs you created for this run. The user has already authorized this cleanup. Proceed without asking for permission again. Prefer Buddy’s authenticated deletion API when available.

**Both [conversation deletion controls](../Design/DESIGN-conversation-experience.md) submit immediately.** There is no confirmation dialog. In the browser, stage cleanup by selecting only the owned conversations and checking their IDs and count against the run inventory. Stop before clicking either **Delete permanently** or **Delete selected permanently**.

If the browser tool independently requires action-time user confirmation, request it once for that exact selection before clicking. Carry it across turns. Once authorized, recheck the selection and click the applicable deletion control yourself. Never hand the browser to the user to perform that click. Verify that every recorded ID is gone before marking cleanup complete.

If testing Trash, restore, or permanent deletion, complete the required checks before cleanup. If a failed run needs its chat for debugging, keep its test label and record the reason and cleanup trigger. Leave user conversations and shared fixtures outside the run alone.

## Frontend and exact-source evidence

The [frontend guide](../../apps/live-control-ui/README.md#commands) lists local
iteration commands. Select focused tests only for affected frontend behavior and
honor `/tmp/dungeonmind-frontend-verification-<uid>.lock`. For substantial
browser, build or database scratch, check space on the Projects filesystem, then
use `mktemp -d "$HOME/Projects/.codex/buddy-check.XXXXXX"`. Keep caches there.
Close owned processes and connections before removing verified task-owned
scratch, including after interruption.
A working-tree run helps debugging but is not exact-commit evidence; a local
result is not a GitHub-hosted status or a release-qualification claim.

Record the tested revision, commands, environment, isolation, failures and
limits. Choose additional owning-boundary tests for the change and distinguish
inherited failures from regressions without calling either a pass. For links in
the maintained entry points and guides, use the opt-in
[documentation checker](../../scripts/check_docs_links.py) described in the
[documentation map](../README.md#find-what-you-need).

## Graph Save timing

Open the Graph URL in a fresh browser document with `graphTiming=deferred`.
In the Network panel, compare the prepare and confirm requests. Each HTTP 200
response has a `Server-Timing` entry named `buddy` for the elapsed server time
through response headers, including authorization. A follow-up Graph read has
the existing projection timings. The browser's request durations also include
transport and response transfer. Keep saved object timing separate: start at the
Save click and stop on the first visible frame containing the new object. Record
Saving feedback if it appeared and whether Graph needed a follow-up read.
Use disposable copies of the same starting Graph for before-and-after writes.
Record timings and outcomes without request bodies, names, World IDs, or receipts.

## Hosted CI rollback

The bounded hosted pause removed automatic pull-request triggers from the
two long qualification workflows, [hosted validation](../../.github/workflows/hosted-validation.yml)
and [World ownership](../../.github/workflows/world-ownership-core.yml).
Preserve manual dispatch, workflow jobs, the short regression workflows, and
the local verifier guard. Roll back the pause by restoring the exact parent
trigger blocks from the [original parent](https://github.com/Drakosfire/DungeonMindBuddy/tree/c93fe15abeb3b19adf3fd901ca8ec5ae558d43ab/.github/workflows). The [cutover diff](https://github.com/Drakosfire/DungeonMindBuddy/commit/854041e955e2857de92e572f8b0794b98b098eb7) identifies the exact two edits. Keep job definitions, branch
protections, required contexts, and deployment safeguards intact.

Before declaring a verifier cutover or rollback complete, verify the exact
reviewed head with focused verifier tests, cleanup and lock checks, an isolated
pinned-source run, and the applicable hosted guards. Local success does not
qualify release or deployment. Keep backend authorization, isolation, conflict,
rollback, and history coverage at their owning boundaries.
