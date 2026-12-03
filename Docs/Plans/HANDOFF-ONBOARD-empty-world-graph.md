# ONBOARD: open a new World's Graph

Status: DELIVERED. Alan authorized fixing the new World Graph and Play blockers.
Serial slice, based on `origin/main` at `56f2f16763`: initialize the exact
owner's reserved native Graph on opening Graph, including a safe retry after an
interrupted initialization. Existing source-only history must be preserved;
unexpected semantic history must fail closed. This does not authorize Graph
editing routes, which are a dependent slice with separate ownership checks.

Write lease: this handoff, the World Graph binding service, World-container
route and hosted access registration, selected-World Graph entry, warm-read owner and API
transport, focused tests for those boundaries, and their CI inventory entry. This checkout is
`codex/empty-world-graph`; no shared database, port or runtime is leased.

Verify the ordinary owner action at the HTTP/UI boundaries, idempotent retry,
foreign and revoked ownership, reservation drift, unexpected history, and empty
Graph readback using focused isolated tests. Review the cumulative diff and
obtain independent exact-head review before merging. The production change
creates durable native state; apply the relevant recovery and compatibility
checks before deployment.

## Delivery evidence

Merged in [PR #5605](https://github.com/Drakosfire/DungeonMindBuddy/pull/5605) and deployed in [Actions](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46996477049). The trial World opened its Graph; owner and conflict cases were checked at the hosted boundary.
