# Admit a fresh retry after a settled failed Build proposal

**ACTIVE for a stacked implementation slice.** The operator authorized the
recovery objective through production delivery and prioritized the original
Build request. Parent [#5274](https://github.com/Drakosfire/DungeonMindBuddy/pull/5274)
is pinned at `a40e933031d074c01cdc3974fa1f3fe37b8e4123`; this branch
`codex/recovery-settled-build-retry` is stacked on that head in the existing
Buddy checkout. Merge #5274 first, rebase this slice on its actual merge and
repeat exact-head checks/review before merging this slice. No producer may emit
an automatic retry until the compatible accounting reader and rollback floor
are delivered and the producer is separately reviewed.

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
retry tests and this handoff. No UI, provider, page mutation, runtime service,
new automatic producer, shared source navigator, schema or historical mutation.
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
cumulative parent-to-head diff independently at the exact head and run required
checks. This slice does not itself automatically resume, repair citations,
ensure first-session evidence, or complete the recovery goal.
