# Port the shared World pending-slot lock to serving

**ACTIVE serial serving lock.** Under the operator's recovery-through-production objective, `codex/recovery-slot-lock-serving` is rebased on serving admission #5332, merged at `605ea8e77399809abefbe2c468af96fe7d598528`. The accounting and admission migrations have not yet been deployed. Repeat focused checks and independent review before merge; recheck actual live image, browser clients and runtime lease before delivery. Main #5316 merged at `861413ca40fbba80a0568152798ae5d4abf7531f`.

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
