# World-first conversation and authoring

**Planned · 2026-12-12 · Next up A1a.** No implementation or hosted acceptance
is claimed here. [Design, diagrams and code audit](../Plans/PLAN-world-first-authoring.md) ·
[Roadmap index](README.md)

A GM can open Build or Adventure, ask about their World, write the first line
with Buddy, revise it, save and continue the same conversation. A new page
requires no preliminary save, source selection or routine review.

## Delivery order

Deliver A1a–A8 in order, one serial PR at a time from freshly fetched main.
The dependency column names the minimum prerequisite. The sequence keeps
shared conversation and editor changes out of competing branches. Each PR
includes focused tests and relevant documentation. A milestone closes only
when all its rows have evidence. Do not defer safety or recovery for a new
operation to A7.

| PR slice | Depends on | Outcome and scope | Proof before closing |
| --- | --- | --- | --- |
| A1a · World conversation | Current main | Admit and recover World-only Build and Adventure turns through the existing service, provider, stream and history. Preserve the true surface. | Exercise both surfaces at the route. Cite a known fact without primary work, reload the same turn, reject mismatched Worlds and unauthorized requests, retain saved-turn behavior. |
| A1b · First message | A1a | Remove save-first controls and submit gates on both surfaces. Preserve World history, references where authorized and useful errors. | Signed in, ask from each unsaved workspace, follow a citation, ask a follow-up and reload. No document, ingestion job or mutation. Switch away from a saved page and prove its context cleared. |
| A1c · Deliberate Graph writes | A1b | Expose the existing supported owner command on both empty surfaces, including Plan admission. Keep one writer and original receipt. | Brainstorm without writing. Create and connect in one command, open both links, reload Graph and retry without duplicates. Deny unauthorized writes. |
| A2 · Working context | A1b | Share the distinction between no target, draft, clean and modified work. Adapt both existing editors and scope local identity to user and World. | Distinguish two blank drafts. A failed load, stale registration or read-only editor cannot become an editable target. Conversation still works. |
| A3 · Empty workspaces | A2 | Give both surfaces a blank start. Offer the mill as an opt-in Build example. Preserve existing drafts and saved pages. | Open fresh, recover a populated draft, discard it and start again. No example content in an ordinary prompt or save. Verify desktop and narrow layouts. |
| A4 · Draft-aware discussion | A3 | Supply bounded current text and selection for requests that need them. Separate draft, saved evidence and history. | Ask about an unsaved change and a conflicting saved fact. Verify attribution and citations. Switching targets cannot leak draft text. No write on discussion. |
| A5a · Write the first passage | A4 | Apply a requested title or first prose to either empty editor as an undoable local change. | Ask Buddy to start a page, undo, redo and recover locally. Typing or switching while Buddy replies prevents stale application. No automatic placeholder record. |
| A5b · Revise and append | A5a | Share selection replacement and append through native editor operations. Preserve unrelated content. | Revise one passage and append another on each surface. Move the selection mid-turn, retry and check that no replacement or insertion happens twice. |
| A6a · Build tools | A5b | Connect Build structure and authorized references to the draft. Keep saved-only operations scoped to verified revisions. | Insert a World reference, save and reopen it. Check eligible related context through existing ingestion. Brainstormed alternatives stay out of Graph. |
| A6b · Adventure tools | A5b | Author scenes and conditional encounters using Adventure structure. Preserve the saved edition requirement for Play. | Save a conditional encounter, open the correct Run and check fresh chat against actual recap evidence. No planned event reported as played. |
| A7 · Continuity | A1c, A6a, A6b | Finish cross-surface continuity through first save, navigation, reload and interrupted creation. Reconcile draft identity and unsent text. | Delay a reply across first save, switch documents and return. Recover an uncertain save once. Verify one document, one turn, no stray edit and isolation after changing Worlds. |
| A8 · Retirement | A7 | Remove superseded save-first notices, duplicate readiness checks and obsolete tests after replacement proof. Leave unrelated runtime paths alone. | Run the journey below, verify saved Build, Plan and Play regressions, inspect remaining save gates and record why each retained gate is needed. |

## Workspace lifecycle and performance lane

The optimization audit owns L1–L6. The World-first authoring thread owns
**A1a** and the A sequence, including admission, composer readiness, working
context, editor bridges, provider execution and conversation continuity.
The audit can measure these paths. Coordinate changes to shared contracts
and files before editing. Neither lane waits for unrelated PRs in the other.

| Scope | Responsibility | Evidence |
| --- | --- | --- |
| L1 · Shell | Keep navigation and projections compact across workspaces. | Measure usable desktop space and first usable content on cold and warm entry. |
| L2 · World library | Browse and permanently delete Worlds and objects with explicit confirmation. | Verify owner, affected and protected records, stale versions, interrupted operations, retry and readback using disposable data. |
| L3 · Lifecycle | Open, switch, close and recover work without stale selections. | Check pending edits, first save, back navigation and isolation across Worlds and accounts with the authoring owner. |
| L4 · Data acquisition | Remove redundant requests, snapshots, SQL and blocking reads. | Compare request counts, rows and elapsed time on the same workloads. Preserve authorization and revision checks. |
| L5 · Performance | Establish desktop Build and Adventure baselines before and after relevant A milestones. | Measure composer readiness and first visible reply. Check that a World question needs no placeholder save, draft serialization or edit preparation. |
| L6 · Retirement | Remove duplicate paths as replacements prove themselves. | Record retained checks and reasons by revision and line range. Reconcile with A8 and current main. |

Start with the PDF folder and direct-open release ([#6833](https://github.com/Drakosfire/DungeonMindBuddy/pull/6833),
[#6834](https://github.com/Drakosfire/DungeonMindBuddy/pull/6834)). Then integrate
[confirmed World, graph and PDF deletion](https://github.com/Drakosfire/DungeonOverMind/issues/119).
Buddy owns local dependencies, confirmation and recovery. WorldKeeper verifies
the operation and DungeonMind owns durable native deletion. Keep production
purge disabled until the paired releases, migration and recovery checks pass.
Continue independent lifecycle and measurement work while dependencies settle.

Track the [full repository audit](../Reports/Buddy-performance-audit-2026-12-11.md)
separately from A-row acceptance. Preserve file and line coverage, purpose,
disposition, before/after evidence and remaining gaps across revisions. Close
each change with focused checks and production verification for shipped behavior.

## Signed-in acceptance journey

Use an owned disposable World with known lore, an existing faction and a
session recap. Use dedicated test conversations and retain their exact IDs.

1. Open blank Build. Ask which settlements have temples, open a citation and
   brainstorm three orders. Verify that discussion alone created no page or
   Graph object.
2. Ask Buddy to put one idea on the page, revise it, undo and continue.
   Explicitly create a leader connected to the existing faction. Reload Graph
   and follow the receipt. Save the page, then check its eligible source links.
3. Continue in an empty Adventure in the same World. Ask where play ended,
   outline three scenes and make combat conditional. Save and start Play from
   that edition. Check that the prior Build document was untouched.
4. Reload and continue the thread. In a fresh conversation verify the leader,
   the relationship and the recap citations. The hypothetical combat must
   remain hypothetical. Switch Worlds and check that no draft or turn follows.

## Evidence and closeout

For each row, update this file in the delivery PR or its immediate evidence
follow-up. Record status, PR and merged revision, focused checks, hosted
release and observed result, cleanup and the next open row. Distinguish
service-only verification from a user-visible workflow. Record failures and
specific remaining gates. Never mark a row closed on merge alone.

Follow [focused verification](../Guides/GUIDE-development-verification.md),
[Buddy design patterns](../Guides/GUIDE-buddy-design-patterns.md) and the
[deployment runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md).
Use independent exact-head review for executable changes. Check changed UI
with keyboard, desktop and narrow layouts in the affected themes. Update the
[action catalog](../../evals/plan-authoring-benchmark.md#action-catalog) and
[owning benchmark](../../evals/README.md) as behavior and permissions change.
Delete and verify only the run's own test conversations after recording proof.

| Date | Scope | Status and evidence | Next |
| --- | --- | --- | --- |
| 2026-12-12 | Planning | Source audit and design recorded. The [Graph and corpus predecessor](ROADMAP-graph-writing.md) closed independently in [#6830](https://github.com/Drakosfire/DungeonMindBuddy/pull/6830). | A1a |

At A8, reconcile the index, link the final acceptance evidence and identify
any separately owned follow-ups. Broader surface adoption is outside this
delivery sequence.
