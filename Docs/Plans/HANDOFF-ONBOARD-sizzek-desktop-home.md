# ONBOARD: Give signed-out visitors a Sizzek starting point

Status: ACTIVE under Alan’s desktop one-shot goal. Base: `origin/main` at
`3662294e7b7a65a7e87f8c1320f1fde0e347a74f`. Isolated branch:
`codex/sizzek-desktop-home` in the Buddy tour-help worktree. The open Sizzek
backlog PR #5081 edits Backlog.md. The older #3960 is a demo plan.

A signed-out visitor opens Buddy Home and sees Sizzek’s Apprentice when the
interactive guest Graph is enabled. The example links to ordinary guest
surfaces according to the existing build flags. The default image still offers
its generic sample. Guest routing, authentication and World data stay with
their existing owners.

Write lease: BuddyHome.tsx, the relevant App.guestEntry.test.tsx cases and this
handoff. No database, provider or production files are leased. Verify guest
Graph-only, combined guest and existing default and signed-in Home paths.
Review the exact PR revision independently. The deployment follows source
review and merge. Qualify the overlay on the healthy serving revision and
verify Home, the released source, a named graph connection and a prepared
scene in signed-out desktop Buddy before accepting this stage.

## Guest cutover on the current serving revision

The healthy default image at `0e2732694503f3586b16cee3c1ed0901869259dd`
already contains the desktop Home, World creation, Build copy, and Plan
download changes (#5681, #5684, #5685, #5688). This overlay records the
guest cutover intent without changing the serving executable source.

Publish from the exact serving lineage with guest Graph, Build, Plan, Play,
and media. Use the operator-approved document template pinned by the
previous guest deployment, [run 45685013652](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/45685013652).
Recheck the rollback image immediately before dispatch. Verify the release
receipts, then exercise signed-out Home, a sourced graph connection, a real
Build page, and a prepared scene. Record unavailable surfaces as they appear.
