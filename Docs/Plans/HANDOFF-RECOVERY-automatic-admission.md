# Admit one bounded automatic Build retry

**SETTLED on main by #5307 at `bca95c68f4c7b747af8446b0db927e6ba70b31e9`; the mainline lease is released.** Original assignment: **ACTIVE serial admission slice based on merged main.** The user's recovery-through-production objective remains active. Branch `codex/recovery-automatic-admission` is rebased on #5274's main merge `423168a3f87c9fa87b2af1ed1410282d7f6bdd77`, following #5282. Review and validate this exact rebased head, then merge this slice before #5316 and #5311. The serving ports follow their own serial lineage. The same owner uses the existing checkout serially.

Outcome: a client that has freshly captured the original Build page can request
one automatic successor of a verified settled, unapplied writer failure. The
normal retry admission remains authoritative for access, page, action capability,
lineage, settlement, and idempotent replay. A committed automatic edge consumes
the root's allowance in the same transaction as the successor. This server slice
never dispatches on its own; a separate editor successor must initiate the retry.
Uncertain or unverified effects, already consumed allowance, stale page, selection
or image work, and changed conversation stop without a new attempt.

Write scope: this handoff; the automatic grant and admission regions of
`src/application_state/agent_conversation/retry.py`; the exact authenticated
retry route in `apps/live_control_server/routes/conversation_library.py`; one
App migration after #5274's 0209; and the focused owning, retry-fixture and
ordinary-route tests. #5250 is parked and owns separate Plan/Build source
preparation and retrieval regions; this slice does not edit those regions or
`agent_turn_service.py`. #5243/#5244 cover distinct question-only execution.
The manual and accounting parent scopes are serialized with this lane.

The host grant binds a verified failure and revision to a server-generated
successor identity. Ordinary retry wire and persisted intent remain unchanged.
Issuance and admission each recheck the applicable owner and no-effect conditions;
consumption and the retry edge share the admission transaction. An expired grant
identity is retained and refused rather than becoming a manual request. The
future automatic editor path must use this owner. A manually submitted request
remains a deliberate existing operation; an uncontrolled external caller cannot
be proven to be human merely from the request.

A subsequent UI slice supplies fresh captured page authority. This slice does
not itself initiate recovery, establish early-session retrieval correctness, or
prove compatible production rollout. The accounting and grant migrations,
compatible readers, mixed-version behavior and rollback must be qualified before
activation.

Verify actual PostgreSQL admission, exact replay and changed-key rejection,
competing attempts, a consumed root through manual descendants, unknown or
applied effects, stale or missing capability, and historical manual compatibility.
Exercise the ordinary HTTP boundary with scripted providers and inspect the exact
parent-to-head diff. Independently review the exact head. A separate serving port
must account for its migration lineage and pass the same boundaries.

## Review checkpoint

Independent review of `66987abf901a360f4c4f57141c198714cf0e859b` found that
its public marker did not establish host-owned initiation and made older readers
reject persisted intents. This redesign removes that marker; a fresh independent
review of the resulting exact head is required. The retained historical review
also identified the need to verify mixed-version and rollback behavior and
actual model-facing packet content.

## Host-owned grant redesign

This owner revises the same slice; no parallel runtime lane is dispatched.
Use an authenticated server-issued grant tied to a failed turn, revision and
server-generated successor identity. Store grants in a new additive migration;
consume the grant and record the automatic edge within ordinary acceptance's
transaction, after its existing fresh-page and no-effect checks. Ordinary retry
wire and persisted intent remain unchanged. Reuse an unexpired grant on repeated
issuance, expire an abandoned one, and refuse stale or cross-scope use. The
root index still enforces the one-attempt bound. A manual action remains an
explicit existing request. The future automatic editor path must exclusively
use the grant; an uncontrolled external client can always initiate a manual
request and is not evidence of host automatic dispatch.

Expanded write scope, serially owned in this checkout: this handoff; a single
App migration after #5274's 0209; the automatic grant and admission regions of
`src/application_state/agent_conversation/retry.py`; the exact authenticated
retry route in `apps/live_control_server/routes/conversation_library.py`; and
focused owning and HTTP tests, including the affected `tests/test_build_turn_retry.py`
unit fixture. Remove the previous public marker and its tests.
This change does not edit #5250's retrieval paths or agent-turn service. Parent
#5274 must merge first, followed by this PR, then the editor producer and the
separately based serving ports. Verify real SQL grant/edge atomicity, races,
replay, expiry, rollback, previous no-effect and fresh-page checks, old wire
compatibility, access changes, and model-facing packet content. A compatible
schema/reader floor and mixed-version rollout remain required before activation.

## Same-conversation sequence fence

The #5311 deferred-recovery review found that a later turn can commit while an
automatic grant or fresh page capture is in flight. This server-owner slice also
checks, under the existing World pointer and conversation locks, that no turn
with a higher conversation sequence exists both when issuing the grant and when
admitting its successor. The acceptance check and successor insertion remain in
one transaction. Manual retry and exact replay retain their existing behavior.
Exercise a real PostgreSQL newer-turn counterexample and competing admissions;
client-side history checks alone do not close this race. Rebase and re-review
#5316 and #5311 after the exact parent changes.
