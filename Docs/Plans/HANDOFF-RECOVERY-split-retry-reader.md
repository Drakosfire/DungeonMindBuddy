# Recovery: read marked split question retries

**HOLD; write lease released.** Read-only inspection of the reported Stafl turn
confirmed that it has no `retry_of` marker and no incoming retry edge. This reader
and producer #5243 address a separate marked-retry case, not that incident.
Preserve both drafts and their evidence while the owning lane investigates the
ordinary unmarked path. Re-anchor and explicitly reacquire a lease before resuming.

Original ACTIVE serial prerequisite to producer #5243. User authorized the recovery
goal through production. Owner: this Buddy lane, branch
`codex/recovery-split-retry-reader`, base serving
`ebf542fa23a71a537d7c3b8b45fba56302669722`. The producer transfers the two
paths below in its pinned handoff at commit `90e37de1e7b8`; it remains on HOLD.
No runtime, port or database is allocated to this reader lane. #5241 owns its
separate shared retrieval persistence paths.

Read an existing split Build execution whose opening vote is current-page writing
and whose resolution is discussion only if the stored, validated retry reference
explicitly marks a question-only answer in conversation. Do not produce that
shape in this slice. Preserve the raw opening vote, source binding, controller
outcomes and all metadata checks. Old matching records remain readable; every
other mismatch, including unmarked retry and different action, remains rejected.
Raw provider proof remains validated at the existing locked append boundary.

Write lease: `src/application_state/agent_conversation/build_intentional_response.py`,
`tests/test_build_intentional_response.py`, and this handoff. Verify actual native
event validation with matched, marked and unmarked shapes, tampered votes and
readback; test the old reader against producer records before activation. Review
exact head independently. Re-anchor serving and #5241 before merge or release.
Deploy this reader first with compatible rollback and signed-in no-change smoke;
the producer must then rebase and be separately qualified. Neither slice completes
the broader recovery goal.
