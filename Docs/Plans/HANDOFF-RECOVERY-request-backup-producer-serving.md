# Serve preserved recovery requests

ACTIVE under the recovery-through-production objective. Port main producer
[#5353](https://github.com/Drakosfire/DungeonMindBuddy/pull/5353) at
`9c56e247ef3246f95d8fa32ffdf857990e764f07` onto serving reader #5349 at
`ebaf732ff205b76566e6657bf763c82bd2271b19`. The serving ancestors #5330,
#5332 and #5338 have merged; the editor #5339 and reader #5349 remain drafts.
Reconcile with the actual merged main producer and repeat exact-head checks
and independent review before delivery. The producer must not
activate before the compatible reader and an established rollback or reviewed
forward-recovery path are deployed. The main editor parent remains held on old-tab qualification; this port does not resolve that hold.

Preserve and verify the exact per-turn envelope before pending-slot writes or
Build/Play dispatch; provide explicit orphan review and retry; retain uncertain,
conflicting and malformed copies. Retire only after the real HTTP owner reports
a validated correlated semantic success and an exact matching pending copy is
removed under the World lock. This does not claim server attestation of every
browser byte or serialize distinct old/new client effects.

Scope is this handoff, the World conversation request owner and mounted tests,
and focused Build/Play HTTP owner tests. No server implementation, schema,
provider or deployment changes. Verify storage failure, conflicting and
malformed records, mixed-version replacement, orphan restore and keep,
retirement, same-tab preflight, synthetic HTTP persistence/replay, exact diff,
and independent review. Qualify actual old/new browser and rollout behavior
before relying on it in production.
