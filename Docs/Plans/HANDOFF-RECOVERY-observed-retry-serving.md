# Port observed Build retry to the serving release

**ACTIVE serving-port slice; draft only until its reviewed main change lands.**
The operator authorized recovery through production and prioritized the original
Build request. Source behavior is [#5282](https://github.com/Drakosfire/DungeonMindBuddy/pull/5282)
at `2f5cc43637fbc1f35c34ec23b9d09dff25d24ef5`. The port branch
`codex/recovery-observed-retry-serving` starts at the refreshed serving branch
`codex/recovery-live-release`, `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`.
The latest listed successful deployment workflow names that revision; recheck the
actual live parent and runtime lease before release.

Outcome: expose the same manual retry admission for an observed Build request
whose writer response and failed, unapplied proposal are proven settled, while
retaining the serving revision's existing missing-destination recovery. Preserve
all provider/Rules outcome, original intent, page, access, idempotency, review
and replay fences. No automatic producer, source-selection policy, citation
repair, schema migration, or historical data mutation is included. The Build
retry control uses the existing typed probe to select fresh authoring or
question-only continuation; other errors stop before dispatch.

Serial topology: #5282 targets main and must merge first. This port targets
`codex/recovery-live-release`; after the main merge, reconcile the exact merged
source with this port, repeat affected checks and independent exact-head review,
then merge the port only when required checks and release gates pass. Any later
automatic producer still requires its own accounting reader and compatible
rollback floor. No ordinary request or production data may be replayed merely to
establish eligibility.

Exclusive expected writes: this handoff; `src/application_state/agent_conversation/retry.py`;
focused tests in `tests/application_state/test_turn_retry.py` and
`tests/test_surface_native_build_ordinary.py`; the Build retry routing region of
`apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx`
and its focused retry cases in `apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx`. Preserve #4411 Plan encounter registration, #3824 hosted authorization and #2298 shared fixture/native/history test regions. The main slice's overlapping
lease is held by this same serial owner; do not edit it concurrently. Recheck
other open PRs and active leases if expanding this boundary.

Verify on an owned disposable PostgreSQL App database: the observed failed
proposal and its negative controls, fresh-capability admission and replay,
competing retries, actual synthetic HTTP invalid-citation failure and recovery,
and both serving missing-destination paths. Compare exact source with #5282 and
review any serving differences at their owning boundary. Obtain independent
review at the exact cumulative head and run applicable checks. Before release,
re-anchor the live image, serving branch, schema and rollback; use the approved
publisher/cutover process and verify the signed-in workflow. Scripted provider
tests and a manually submitted retry do not establish autonomous recovery or
correct early-session evidence.
