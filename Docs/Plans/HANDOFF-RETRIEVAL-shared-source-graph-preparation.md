# Shared source and Graph preparation

**ACTIVE for deferred Plan and Play only.** The user authorized the non-overlapping preparation slice. The write lease is `apps/live_control_server/services/plan_source_turn.py`, `apps/live_control_server/services/agent_turn_service.py`, `tests/test_agent_native_corpus_sources.py`, `tests/test_play_authored_source_references.py`, and this handoff. Use the current isolated branch `codex/shared-source-graph-preparation` and one disposable PostgreSQL App fixture for verification. No changes to recovery-owned files.

**Build remains BLOCKED pending the #5392 recovery integration or an explicit lease transfer from its owner.** Planning base is `38912a0d304fff88641f7514d3d4dee441e36c78` on `codex/shared-retrieval-dogfood-release`. Start the Build port from the verified landing revision of #5392. If #5392 is superseded, re-anchor to the replacement that preserves the live missing-target behavior. The release branch remains the PR target.

Use the [shared retrieval decision](https://github.com/Drakosfire/DungeonMindBuddy/blob/2b6c62a558/Docs/Design/DECISION-action-and-retrieval.md#intent-before-placement-and-source-preparation).

## Ordinary behavior and write scope

For a source-required Build, Plan or Play request, the surface's admitted intent and access scope reach one source and Graph preparation owner. The user gets the same authorized evidence and exact citations. Anchored or otherwise evidence-sufficient turns skip preparation. On Build, placement gates an intended edit only when placement is required for the chosen action.

Share the existing source resolution and Graph prepare or reopen sequence. Carry World, principal, source revision, admitted references, and corpus-only or Graph requirements as explicit inputs. Adapt the current shared helpers and deferred callbacks. Keep Build's page and coverage policy, Plan's Graph-need decision, and Play's scene and source intent gates at their current owners. Preserve Build settle and reopen, Plan settlement, and Play started and settled events, with their existing transaction, access, claim and interruption semantics. The same prepared values should flow into the existing settlement operations without a second resolution merely to cross the shared interface.

Expected write paths after transfer are the existing source preparation helpers in `plan_source_turn.py`, callback wiring in `agent_turn_service.py`, Build preparation in `build_pending_source.py`, and the affected ordinary Build, Plan and Play fixtures. Confirm exact paths and worktree after #5392. No Core contract change, record migration, additional model call or new evaluator. Keep the Core Event passage consumer separate.

## Verification

- On ordinary source-required Build, Plan and Play, observe one call to the shared preparation owner, exact authorized scope, existing settlement records, and unchanged selected evidence or writer request under frozen fixture decisions. Reopen citations. Cover the Plan corpus-only branch.
- On ordinary anchored controls for each surface, assert zero shared preparation calls, source resolution and Graph preparation. Verify acknowledged intent precedes Build placement, and cover both the unresolved placement edit and the missing-target source response preserved by #5392.
- Run focused interrupted preparation and retry controls for the three settlement protocols on one disposable App database. Require exact committed scope on recovery, stale claim and changed access refusal, and existing interruption behavior when only a start record survives.
- Compare matching parent and candidate fixtures with pinned dependencies and the same scope. Count calls, reads and commits, and report preparation and dispatch-to-writer-ready timings. Report variation and overlapping spans. Accept a simpler path only with preserved behavior and no demonstrated slowdown. Require independent review of the exact head before merge.
