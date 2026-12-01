# Read a bounded automatic Build retry lineage

**SETTLED on main by #5274 at `423168a3f87c9fa87b2af1ed1410282d7f6bdd77`; the mainline lease is released.** Original assignment: **ACTIVE serial reader slice based on merged main.** The user's recovery objective authorizes this
reader for a future bounded automatic attempt. Branch
`codex/recovery-auto-retry-reader` is rebased on the actual manual retry
[#5282](https://github.com/Drakosfire/DungeonMindBuddy/pull/5282) merge
`f4aafee4ef64d2020132eefa58437784d7a1f3da`, in the existing checkout under
the same serial owner. Repeat exact-head review and focused checks on this base. The automatic producer
must be a separate reviewed successor and may not emit a marker until compatible
reader and rollback controls are deployed. The portable
[citation recovery proposal](https://github.com/Drakosfire/DungeonMindBuddy/blob/2be871e60fdf5f07562d99b73100e994bfa5d86a/Docs/Plans/HANDOFF-RECOVERY-citation-correction.md)
is design context, not a merge prerequisite. The last recorded serving revision
is `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`; its separate migration lineage
and actual live parent require a serving port and compatibility verification.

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
parked and retains `agent_turn_service.py`; this slice does not edit UI.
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
