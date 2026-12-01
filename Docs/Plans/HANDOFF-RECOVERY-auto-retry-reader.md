# Read a bounded automatic Build retry lineage

**PARKED; implementation write lease released.** The manual failed-proposal
retry slice is prioritized independently and will target current Buddy main.
This reader remains required before a future automatic retry producer; re-anchor,
reacquire its write lease, and refresh exact-head review and checks before resuming.
The user's recovery objective and blank-page priority authorize this reader slice. Design context is the
portable proposed [citation recovery contract](https://github.com/Drakosfire/DungeonMindBuddy/blob/2be871e60fdf5f07562d99b73100e994bfa5d86a/Docs/Plans/HANDOFF-RECOVERY-citation-correction.md);
its merge is not a start prerequisite. Branch `codex/recovery-auto-retry-reader`
starts from Buddy main `ea7cd997fa55cc9e7140b98dc73e318ad67308e5` in the
existing recovery checkout. The currently deployed source is separately pinned
at `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`. A serving port and actual live
parent, compatible rollback and migration procedure must be reviewed later.

Outcome: a host-owned, versioned distinction can identify existing deliberate
Build retry edges and a future bounded automatic successor across one root.
All existing edges and current insertions remain manual. A reader may observe
whether the single automatic successor allowance is already consumed across a
manual chain; the database enforces uniqueness atomically for concurrent
writers. The read is accounting only, never admission, authority, evidence of
no effect, or permission to dispatch. No producer may create automatic edges
in this slice. No user-visible retry policy, provider call, page mutation or
historical failed-turn transition changes.

Exclusive write set: this handoff; one additive application-state migration;
`src/application_state/agent_conversation/retry.py`; and narrowly focused tests
in `tests/application_state/test_turn_retry.py`. Do not edit shared conversation
controllers, `agent_turn_service.py`, the source navigator or producer paths.
Open #5243/#5244 have marked-question ownership in different files; #5250 is
parked and retains `agent_turn_service.py`; #3824 owns the conversation UI.
Recheck actual changed-file lists and leases before extending scope.

Candidate storage: a constrained `manual`/`automatic_v1` edge kind with a
`manual` default for old writers and a partial unique index on the scoped root
for automatic edges. The actual schema and read contract must not assume that
legacy readers enforce the new distinction. Existing predecessor/successor,
World/conversation FKs, revision checks, immutability and erasure protections
remain intact. The new reader accepts a scoped turn, resolves any descendant to its durable
root, verifies the root is itself a root, and rejects foreign, missing or
inconsistent lineage rather than turning absence into available authority. A database-level bound is not the
broader multi-strategy, elapsed-time or no-progress budget; that owner remains
unselected. Before any producer emits an automatic edge, qualify or deploy a
compatible reader/rollback floor or reviewed fail-closed fence. In particular,
old code ignoring the marker cannot be assumed to enforce a consumed budget.

Validate at real PostgreSQL: unchanged default manual insertion/readback and
history; one synthetic automatic edge across manual descendants; competing
attempts under one root and unrelated-root independence; descendant lookup,
wrong World or conversation, unknown turn, inconsistent root and malformed
kind; immutable edge behavior;
transaction rollback/lost acknowledgment; old reader queries and conversation
erasure. Use one explicitly owned disposable App clone, the managed pytest
wrapper and targeted tests. Verify migration upgrade and its guarded downgrade;
inspect the cumulative diff and obtain independent review of the exact head.
Do not claim this slice recovers the failed Stafl turn. Its eligibility, effect
proof, fresh page capture, source reacquisition, user-visible result and
cross-surface recovery remain serial successor work.
