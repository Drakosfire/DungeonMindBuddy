# Recovery: carry split question retry to serving

**HOLD; write lease released.** The reported Stafl turn has no stored retry
marker or incoming retry edge, so this marked-retry producer cannot fix that
incident. Preserve this draft as separate potential recovery work. The reader
prerequisite in #5244 has also released its lease. Re-anchor and explicitly
reacquire a lease before resuming either draft; the broader goal remains active.

Original ACTIVE serial slice. The user authorized the recovery goal through
production delivery. Owner: this Buddy lane. Base serving revision
`ebf542fa23a71a537d7c3b8b45fba56302669722`; branch
`codex/recovery-split-retry-serving`, checkout at this handoff. The design
predecessor is #5242, merged `9910b9bb0851166229872118e8bb49c240f5b912` on
main. This serving branch does not contain that docs-only merge; its contract is
the pinned proposal and this handoff. Target the existing serving lineage; recheck
the actual serving parent before opening, merging or deploying. No start
prerequisite is pending.

## Reader-first checkpoint

**Producer HOLD.** A synthetic stored-record read on exact serving base rejected
an opening `write_current_page` followed by resolved `discuss` with `Build
resolution cannot replace the retained opening intent`. The same invariant is
present on this producer head. This shape test did not replay an actual provider
or establish installed-image rollback. A reader-first prerequisite is necessary
before the producer can write this shape. Transfer the
`build_intentional_response.py` and `test_build_intentional_response.py` write
lease temporarily to the serial reader lane `codex/recovery-split-retry-reader`,
based on serving `ebf542fa23a71a537d7c3b8b45fba56302669722`. The reader must
accept only the existing explicitly marked question-only mapping, preserve old
records, and reject unmarked or forged mismatches; it must not emit new shapes.
Review, qualify and deliver that compatible reader first. Then re-anchor the
producer on its actual merged serving revision, reapply its changed paths and
re-establish exact-head tests and review before producer delivery. #5241 remains
an independent active lane on its named paths; recheck its head and the serving
parent at each release. The general recovery objective continues after this slice.

An author chooses Retry question on a settled interrupted Build turn. If the
stored retry explicitly requests an answer in conversation and the split intent
vote says current-page writing, resolve the work as discussion, preserving the
actual vote, separately verified source scope, request and existing retry fences.
The ordinary visible result is a source-supported reply without requiring a page
destination. Unmarked or authoring requests retain their original meaning;
ambiguous page edits do not write without a target. Carry the reviewed main
correction `590a4dd69d8c5ace9af77997a2a9d8b8fb0fab1d` only after checking
its compatibility with this serving tree. No new effects, schema or access grants.

Exclusive expected writes: `apps/live_control_server/services/build_jev_driver.py`,
`apps/live_control_server/services/build_jev_harness.py`,
`src/application_state/agent_conversation/build_intentional_response.py`,
focused existing tests `tests/test_build_intentional_response.py` and
`tests/test_surface_native_build_ordinary.py`, this handoff, and the action
catalog if the evidence status changes. #5241 owns `native_execution.py`,
`service.py` and its focused source-free test; do not edit its lease. No shared
ports, database, or runtime are allocated at start. Any disposable App clone is
owned exclusively by this lane, reused for serial cases and closed and removed
after acceptance or abandonment under the repository verification standard.

Failure cases: unmarked requests silently redirected; source-scope or proof drift;
replay accepting forged ballots; duplicate provider or mutation dispatch; stale
access; source evidence omitted or falsely cited; historical reader refusing the
new record. Verify the split and combined proof, marked/unmarked controls, and
ordinary HTTP path with synthetic provider responses at the actual owner, plus
historical/readback controls and no page mutation. Obtain independent review of
the exact head and applicable checks before merge. For production, carry onto
the actual current serving parent, establish compatible rollback/readers, deploy
through Buddy Actions, and verify a signed-in Retry question with cited answer
and unchanged page. Do not claim general recovery-loop completion from this slice.
