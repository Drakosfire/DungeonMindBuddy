# Port the shared World pending-slot lock to serving

ACTIVE under the operator's recovery-through-production objective. Branch
`codex/recovery-slot-lock-serving` is stacked on serving admission
[#5332](https://github.com/Drakosfire/DungeonMindBuddy/pull/5332) at
`320e35c5536c70882a9fb2c08a4caea5dc8688b6`, following #5330, #5293 and #5321.
Merge and rebase in that order; then rebase and review this port on the actual
serving parent. Reconcile merged main #5316 and its parents before delivery and
recheck actual live image, browser clients and runtime lease.

Outcome: port the reviewed World-scoped browser lock for all pending request
slot mutations, including Build, Play, retained retry, cleanup and keep-for-later.
A missing lock, changed scope, stale bytes or storage failure must preserve
recoverable requests and prevent an unreserved dispatch. This slice does not
initiate automatic recovery. Existing old tabs that do not use the lock require
a qualified rollout fence or drain before relying on the guarantee.

Exclusive writes: this handoff; `pendingTurnSlot.ts` and the pending-slot owner
in `WorldPlanAgentConversation.tsx`; focused cases in
`WorldAgentConversation.planPlay.integration.test.tsx`. The main #5316 and
serving #5293 UI paths are serialized with this lane; #5332 owns server grant
paths. No server, schema, source or dependency changes are included.

Verify mounted Build and Play sends, competing pending writes, clear versus
replacement, retained retry, scope changes, unavailable Web Locks and storage
errors. Run TypeScript and affected source checks, inspect the exact cumulative
diff and obtain independent review. Old-tab safety, real browser/server joined
recovery, release compatibility and signed-in acceptance remain separate proof.
