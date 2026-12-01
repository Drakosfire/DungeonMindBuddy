# Port observed Build retry to the serving release

**ACTIVE serial serving-port slice.** The operator authorized recovery through production and prioritized the original Build request. Main source #5282 merged at `f4aafee4ef64d2020132eefa58437784d7a1f3da`. Branch `codex/recovery-observed-retry-serving` is rebased on #5321's actual serving merge `c0f94606dcb630c77f6a37e27f2f237fa3d0d232`. The prior deployed parent was `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`; recheck actual live state before release. Repeat focused checks and independent review on the rebased head.

Outcome: expose the same manual retry admission for an observed Build request
whose writer response and failed, unapplied proposal are proven settled, while
retaining the serving revision's existing missing-destination recovery. Preserve
all provider/Rules outcome, original intent, page, access, idempotency, review
and replay fences. No automatic producer, source-selection policy, citation
repair, schema migration, or historical data mutation is included. The Build
retry control uses the existing typed probe to select fresh authoring or
question-only continuation; other errors stop before dispatch.

Serial topology: #5321 has merged on the serving branch; publish and verify that parent through the established path. Review and merge this port next, then rebase the separately scoped accounting serving port. Compare with merged #5282 while preserving the serving-only missing-destination paths. Later automatic producers require their own compatible reader and rollback floor. No ordinary request or production data may be replayed merely to establish eligibility.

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
