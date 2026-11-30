# Recovery: semantic writer targets

**ACTIVE for implementation, not merge or deployment.** The user authorized the broader
recovery and production delivery. This proposed serial slice follows reader
[#5251](https://github.com/Drakosfire/DungeonMindBuddy/pull/5251), merged as
`80030f3bb454f2918af2f6ff9ee74cbd5469b264` and deployed by
[run 142](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46509140899).
The serving image is `sha256:44f3402fd1f0fab39c44615760ad167e7a91396d6705b1b244846a7c11e0f519`;
the registry digest is `sha256:2fb5271a21c2c8bc89e3268401534a921ab28c41c89666736ae718055240ca27`.
This reader is the minimum rollback after new-format records are emitted.

Branch `codex/recovery-writer-target-producer`, base the deployed
revision above, checkout `/home/drakosfire/Projects/.codex/70b8/DungeonMindBuddy`.
Exclusive write set: this handoff, `native_build_work_view.py`, and focused
tests in `tests/test_native_build_work_view.py` and existing document, image,
discussion and citation writer test owners, excluding paths leased by #5250. No schema or
database change. No live provider or database is used as a fixture.

The ordinary Build writer should receive the kind of captured insertion or
the author's selected text without host-owned numeric offsets. Design:
default the work-view producer to semantic targets only when the captured
editor has no competing page-wide offer or boundary editor; reconstructors
must explicitly retain the form of the recorded request. Verify all callers,
full serialized authoring, discussion and image requests, completed and
persisted interrupted proof readback, historical bytes, selection, tampering,
and the reader rollback floor. Check historical and future related-page and
recap citation readback and interrupted or unknown-outcome retry. For image
requests, prove the task and host authorization remain image-direction only,
with no insertion, save or generation, and run focused paired model probes
for direction quality. The semantic `replace_selection` label is action-bearing
in an image request; these probes bound evidence, not all model behavior.
Page-wide offers and their existing offset exposure are outside this slice.

Independent pre-implementation critique conditionally approved this bounded
design: the stored-proof readers select the form from the recorded frame, and
the related-page citation projection consumes only related-page data. Both
claims require the boundary tests above. Exact-head independent review and all
release gates remain required. Discussion without captured editor must preserve
its existing bytes. Captured image and discussion paths are coupled to the same
work-view default; they must be qualified rather than silently left on a newly
reachable offset-bearing path.

Serial delivery: review and release this independently useful producer, then
rebase and qualify blank-page capture #5249, followed by automatic placement
and other recovery work. The user-visible blank-page workflow and broader goal
remain incomplete until signed-in production acceptance. Concurrent #5250
owns `native_writer.py`; this proposed slice does not edit that file. Re-anchor
and reconcile serving revisions before release.
