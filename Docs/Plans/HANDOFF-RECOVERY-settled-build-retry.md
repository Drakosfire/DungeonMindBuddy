# Admit a fresh retry after a settled failed Build proposal

**SETTLED on main by #5282 at `f4aafee4ef64d2020132eefa58437784d7a1f3da`; the mainline lease is released.** The serving port and production verification remain separate. Original assignment: **ACTIVE for a serial manual-retry slice.** The operator authorized recovery
through production and prioritized the original Build request. Branch
`codex/recovery-settled-build-retry` targets Buddy main
`ea7cd997fa55cc9e7140b98dc73e318ad67308e5` in the existing checkout.
Accounting reader [#5274](https://github.com/Drakosfire/DungeonMindBuddy/pull/5274)
is parked at `32d1ffb82db062d6186d62870b716ebef88f1946` and has released its
write lease. The manual slice does not use its reader or migration. The reader
must be re-anchored and requalified after this slice before automatic work.
No producer may emit an automatic retry until compatible accounting and rollback
controls are delivered and that producer is separately reviewed.

The ordinary outcome is that a failed Build authoring request with a verified,
settled writer response and provably unapplied failed proposal may be retried
with a freshly captured page capability, using the existing retry admission and
immutable lineage. Retain the original turn, provider receipts and failure;
never reopen its failed proposal or reuse its page capability. An actual failed
production turn has all eight provider authorizations settled, one failed
proposal with retained original response, and no observed review or insertion.
The current retry owner labels its later observed Build execution `unverified`;
a read-only process-local counterfactual reached the existing downstream checks,
but is not authority to retry or proof of absence of every effect.

Scope: `src/application_state/agent_conversation/retry.py`, focused owning
retry tests, this handoff, and the Build retry routing region of
`apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx`
with its specific retry cases in
`apps/live-control-ui/src/agentInteraction/WorldAgentConversation.planPlay.integration.test.tsx`.
The primary Retry action must use the existing host-owned discussion-input probe:
a typed authoring-required result routes through the existing original-page fresh
capture, a valid discussion result keeps the existing question-only path, and
`send_again` stays unchanged. Other probe failures and stale scope never dispatch.
This UI change is coupled to the eligibility change: without it, the existing
primary action sends a request the new owner refuses. The exact shared-file split
preserves #4411's Plan encounter registration, #3824's hosted authorization, and
#2298's separately leased fixture/native/history test families. Do not alter those
regions or their shared mocks. No provider, page mutation, runtime service, new
automatic producer, shared source navigator, schema or historical mutation.
The parked #5250 owns `agent_turn_service.py` and native execution/retrieval
paths; do not edit them. If this boundary cannot prove safety without those
owners, fail closed and checkpoint instead of weakening their contracts.

Qualify only the observed `SurfaceNativeContextReceiptV1` Build shape using its
validated captured draft; `BuildPendingContextReceiptV1` stays unavailable. Use
selected authoring operation, exact original writer authorization and response
hash, and the same World/conversation/turn and proposal origin. Under the
existing locked acceptance transaction, require a single terminal failed
proposal with no generated result or inserted marker and no proposal-review or
reviewed-action record. Preserve all provider and Rules settlement checks,
unknown outcomes and absence-of-record refusal. A current fresh page capture,
access and original intent remain the normal retry and request owners' job.
Unknown, inconsistent, stale, revoked, duplicate, image, unsupported, or
potentially applied work stays unavailable. No result may be inferred solely
from an absent acknowledgment.

Exercise the actual service/SQL boundary in one owned disposable App database:
valid settled authoring, writer/result/proposal mismatch, missing or multiple
records, reviewed or inserted state, unknown provider/Rules outcome, foreign
scope, stale claim or page, exact receipt replay, concurrent admission, and
historical unaffected cases. Include real ordinary request/UI verification where
this slice reaches it; unit helpers alone do not establish admission. Review the
cumulative main-to-head diff independently at the exact head and run required
checks. This slice does not itself automatically resume, repair citations,
ensure first-session evidence, or complete the recovery goal.
