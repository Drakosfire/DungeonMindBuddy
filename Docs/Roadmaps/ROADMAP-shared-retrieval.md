# Replace retrieval orchestration and prove the result

Follow the [single-owner decision](../Design/DECISION-action-and-retrieval.md). The replacement is planned. The retrieval goal and runtime releases remain paused. This roadmap supersedes the incremental queue in [#6202](https://github.com/Drakosfire/DungeonMindBuddy/pull/6202). Use its implementation evidence and prepared patches selectively. Never merge the stack as a prerequisite.

## Starting evidence

[Production #6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7459896272) verified exact passage reopening and anchored skips. Anchored Plan still made two Jev calls and ran related-catalog work. Play made one call. The [later traces](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949) show substantial pre-Jev delay even on Play. Different turns cannot price a rewrite.

Preserve MIND projections, exact passage and ranking implementations, the shared cap, typed decisions, citations, recovery facts, [observability](../Reports/REPORT-send-to-saved-reply-observability.md) and [benchmark evidence](../Reports/REPORT-retrieval-rebuilds.md). The [5.101 s isolated Build median](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7453847740) is a reference for the final comparison. It establishes no production median.

The [donor and evidence index](RETRIEVAL-donor-index.md) pins the superseded patches and the checks they earned. Use it to recover useful changes without reviving the old queue. The separate citation-correction design in #5269 remains open at the proposal boundary.

## Delivery order

After resumption, start from fetched main. Deliver one reviewable outcome at a time. Coordinate entry points with the Plan/Play owner. Reuse existing fixtures and receipts. Each executable PR gets focused failure checks and independent review at its actual head. Keep release and live workflow requirements. Stop for a failed invariant or evidence that changes the next decision. Reserve full qualification for the integrated result.

<a id="high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory"></a>

### 1. Own the attempt and the opening

Route ordinary Build, Plan and Play through one claim, intent and continuation owner. Reuse the existing native loop where it fits. Move destination policy behind edit intent. Remove displaced opening dispatches as callers move. Carry the typed checkpoint through writer admission. Use [#6259](https://github.com/Drakosfire/DungeonMindBuddy/pull/6259) for the anchored Plan lesson.

**Stop at the first working vertical path.** With fixed responses, compare the same read-only request and equivalent saved context through each ordinary entry. Require one intent decision at most, zero placement, related catalog, fresh source or Graph work, one runtime Turn decode at claim and zero subsequent full decodes or copies. Verify a real edit still resolves placement and a stale claim cannot advance. Fix divergence here.

**Local qualification.** The common claim opens a guarded checkpoint for ordinary Build, Plan and Play. Plan's acknowledged current-page intent supplies its writer destination directly. Requests for another page and edits retain their existing owners. The fixed question used one Jev call, one Turn decode at claim and zero copies on each surface, including Build with an editor snapshot. At runtime revision `0596a7ab2c1`, execution entry to writer-ready was 513 ms in saved Build, 361 ms in Build with a snapshot, 333 ms in Plan and 391 ms in Play. Treat these as individual local observations. The signed-in serving comparison remains the release check.

### 2. Close the evidence loop

Connect shared preparation, direct and Graph acquisition, compatible grants and outcomes, and the writer packet. Reuse [bulk lookup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6250) and [batched nomination](https://github.com/Drakosfire/DungeonMindBuddy/pull/6258) where applicable. Delete redundant adapters, proof passes and progress writes alongside adoption.

**Stop at the recovery boundary.** Replay the fixed Q06 shape with two saved pages, 29 direct selections and 19 opened sections. Compare ordered evidence, packet, citation identities, SQL, grants, batches, commits, decodes and copies. Require zero standalone progress commits and no routine full reloads. Interrupt after grant and during partial acquisition. Reopen committed progress, resume outstanding work without duplicate effects, reject revoked access and check an ambiguous provider outcome. Verify Q04/Q09 witness survival and combined Graph plus passage limits. Synthetic parity cannot establish corpus coverage.

### 3. Finish with demolition and proof

**Demolition is measured on the final tree.** Pin the starting and final SHAs. Trace each ordinary caller from submit through writer admission. Record the old symbols, their replacements, removed callers and remaining exceptions with reasons. Inspect PlanJevHarness, PlayJevHarness, Build orchestration, PlanJevDriver and native_retrieval_runtime by responsibility. Require one reachable retrieval loop, zero competing surface schedulers, zero legacy fallback branches for ordinary turns and zero duplicate catalog or full-prefix passes. Remove dead code, temporary switches and obsolete tests. Report net runtime lines and operation counts alongside the call paths. Renaming a wrapper earns no deletion credit.

**Proof runs after deletion.** On the integrated candidate run the registered writer-off cohort once with pinned corpus, Graph, model, prompts, budgets and timing boundaries. Require 15/15 packets, 72/72 evidence, every offered citation reopened exactly, zero whole or over-cap recap reads and median dispatch to verified writer-ready ≤6.54 s. Target six seconds. Report slowest case and per-case packet bytes, Jev calls, batches, commits, full decodes and copies. Missing counters are unknown. Preserve failures and explain differences from the reference before claiming a gain.

Once release is authorized, verify the deployed revision and activation. Use signed-in Enter for anchored and source-required controls across Build, Plan and Play capabilities, including both contexts if the UI consolidates. Require a cited second hop contributing new evidence on each, exact reopening, shared cap enforcement and an interrupted recovery. Compare matched timings from Send through saved reply, separating pre-Jev, provider, host, writer-ready and display. Keep shortcuts separate. Clean up owned test chats. Record the deletion inventory, production receipt, regressions and remaining uncertainty in the [audit](../Reports/REPORT-retrieval-rebuilds.md). Close only when both demolition and proof pass.
