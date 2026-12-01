# Admit one bounded automatic Build retry

ACTIVE under the user's authorized recovery-through-production objective. Branch
`codex/recovery-automatic-admission` is stacked on #5274 at exact head
`2f567d6e8218c02ed4183e6b172c217fee66f09c`, itself stacked on #5282 at
`2f5cc43637fbc1f35c34ec23b9d09dff25d24ef5`. Merge #5282, rebase and merge
#5274, then rebase and review this slice on actual main. The same owner uses the
existing checkout serially; no other lane writes its scoped regions concurrently.

Outcome: a client that has freshly captured the original Build page can request
one automatic successor of a verified settled, unapplied writer failure. The
normal retry admission remains authoritative for access, page, action capability,
lineage, settlement, and idempotent replay. A committed automatic edge consumes
the root's allowance in the same transaction as the successor. This server slice
never dispatches on its own; a separate editor successor must initiate the retry.
Uncertain or unverified effects, already consumed allowance, stale page, selection
or image work, and changed conversation stop without a new attempt.

Write scope: this handoff; only `RetryTurnReference` in
`src/application_state/agent_conversation/types.py`; automatic admission and edge
retention in `src/application_state/agent_conversation/retry.py`; and focused
`tests/application_state/test_turn_retry.py` and ordinary-route cases. #5250 is
parked and owns its separate Plan/Build source preparation and retrieval regions;
this slice does not edit those regions or `agent_turn_service.py`. #5243/#5244
cover distinct question-only execution and do not authorize this producer. The
manual and accounting parent scopes are serialized with this lane.

The marker is explicit and fingerprinted in the retry reference, omitted for
ordinary historical requests, and restricted to the supported authoring case.
Old code must reject the new request rather than treat it as a manual retry. The
accounting migration's guarded downgrade and old-host schema compatibility must
be checked before activation; do not activate a producer on an unqualified
serving or rollback image. A subsequent UI slice supplies fresh captured page
authority; this slice does not imply automatic production recovery or early-session
retrieval correctness.

Verify actual PostgreSQL admission, exact replay and changed-key rejection,
competing attempts, a consumed root through manual descendants, unknown or
applied effects, stale or missing capability, and historical manual compatibility.
Exercise the ordinary HTTP boundary with scripted providers and inspect the exact
parent-to-head diff. Independently review the exact head. A separate serving port
must account for its migration lineage and pass the same boundaries.
