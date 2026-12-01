# Port the shared World pending-slot lock to serving

**ACTIVE stacked serving lock.** Under the operator's recovery-through-production objective, `codex/recovery-slot-lock-serving` is rebased on serving admission #5332 at `48a7af2df567ebc5440f5614f311b88320023df5`, following #5330, #5293 and #5321. Publish and verify #5321, merge and rebase the parents in order, then rebase and review this port on its actual serving parent. Main #5316 merged at `861413ca40fbba80a0568152798ae5d4abf7531f`. Recheck actual live image, browser clients and runtime lease before delivery.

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
