# Coordinate the World pending-turn slot across tabs

**SETTLED on main by #5316 at `861413ca40fbba80a0568152798ae5d4abf7531f`; the mainline lease is released.** Original assignment: **ACTIVE serial slice based on merged main.** Under the user's recovery-through-production objective and #5311 review checkpoint, branch `codex/recovery-pending-slot-lock` is rebased on #5307's main merge `bca95c68f4c7b747af8446b0db927e6ba70b31e9`. Review and validate this exact head, then merge before rebasing #5311. One owner uses the existing checkout serially. The serving port is separately based.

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
