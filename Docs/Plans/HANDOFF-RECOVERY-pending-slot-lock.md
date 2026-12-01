# Coordinate the World pending-turn slot across tabs

ACTIVE under the user's recovery-through-production objective and the #5311
review checkpoint. Branch `codex/recovery-pending-slot-lock` is stacked on
#5307 at exact head `646264439f56be8b311dca96b5b6e621fa7a0c53`, following
#5282 and #5274. Merge/rebase in that order, then rebase #5311 on this slice.
One owner uses the existing checkout serially; no parallel writer to the shared
conversation component is authorized. The serving port is separately based.

Outcome: a Build or Play pending request and its exact recovery bytes cannot be
replaced or removed by a concurrent tab without verifying the same expected
bytes under a shared World-scoped browser lock. All World pending-slot mutations,
including new sends, original-context retry, terminal cleanup, kept-request and
recovery operations, participate in the same lock. A missing lock, stale bytes,
storage failure, unmount or changed scope fails safely and keeps recoverable
requests. No provider request may dispatch until its exact envelope is saved.
Do not treat a different retained copy as authorization to overwrite the slot.

Write scope: this handoff; the pending-turn storage owner in
`apps/live-control-ui/src/planSurface/components/WorldPlanAgentConversation.tsx`;
a focused shared pending-slot coordinator and tests if helpful; the existing
`WorldAgentConversation.planPlay.integration.test.tsx` cases needed to prove
ordinary Build, Play and retained retry behavior; no server, schema, source
retrieval or package changes. Preserve #5282's manual retry behavior. The future
#5311 automatic writer must use this same coordinator; its former auto-only lock
is insufficient. Older open tabs that do not participate need a qualified
rollout/fence; a cooperative Web Lock alone does not protect against old clients.

Audit all indirect reads/mutations of `pendingPlayTurnStorageKey`, including
clear, keep, restore, decline, retry and cleanup. Test two independent owners
racing insert versus insert, clear versus replacement, retained recovery and
unknown dispatch; prove one winner and preserve every distinct possibly-sent
exact request. Test owner unmount/reload, missing Web Locks and storage errors,
then run TypeScript and focused existing UI regressions. Independently review the
exact parent-to-head diff. This slice does not implement automatic recovery or
claim production delivery.
