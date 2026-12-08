# Replace retrieval orchestration and prove the result

Follow the [single-owner decision](../Design/DECISION-action-and-retrieval.md). The anchored opening and writer handoff shipped in [#6290](https://github.com/Drakosfire/DungeonMindBuddy/pull/6290). The next PR carries that same admitted Turn into shared source and Graph preparation. Use implementation evidence and individual patches from the superseded [#6202 queue](https://github.com/Drakosfire/DungeonMindBuddy/pull/6202) as donors.

The user-facing surfaces are Build and Adventure. Exercise both Prep and Run within Adventure. Older evidence and internal code may call these contexts Plan and Play. The contexts supply their own saved page or scene and permissions to the shared execution path.

## Starting evidence

[Production #6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7459896272) verified exact passage reopening and anchored skips. Anchored Plan still made two Jev calls and ran related-catalog work. Play made one call. The [later traces](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949) show substantial pre-Jev delay even on Play. Different turns cannot price a rewrite.

Preserve MIND projections, exact passage and ranking implementations, the shared cap, typed decisions, citations, recovery facts, [observability](../Reports/REPORT-send-to-saved-reply-observability.md) and [benchmark evidence](../Reports/REPORT-retrieval-rebuilds.md). The [5.101 s isolated Build median](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7453847740) is a reference for the final comparison. It establishes no production median.

The [donor and evidence index](RETRIEVAL-donor-index.md) pins the superseded patches and the checks they earned. Use it to recover useful changes without reviving the old queue. The separate citation-correction design in #5269 remains open at the proposal boundary.

## Delivery order

Start each PR from fetched `main` after its predecessor lands. Deliver one reviewable outcome at a time. Coordinate Adventure entry points with the Adventure owner. Reuse existing fixtures and receipts. Each executable PR gets focused failure checks and independent review at its actual head. Keep release and live workflow requirements. Stop for a failed invariant or evidence that changes the next decision. Reserve full qualification for the integrated result.

<a id="high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory"></a>

### 1. Own the anchored attempt and opening — shipped

[#6290](https://github.com/Drakosfire/DungeonMindBuddy/pull/6290) shares the guarded claim and carries the admitted Turn through the anchored opening and writer admission in Build and Adventure. Prep uses the acknowledged current-page intent to reach the writer directly. Source-required openings still hand control to their existing owners. Requests to edit still resolve placement after edit intent.

**Keep the anchored regression checks.** With fixed responses, use the same read-only request and equivalent saved context in Build and both Adventure contexts. Require at most one intent decision, zero placement, related-catalog, fresh source or Graph work, one full Turn decode at claim and zero subsequent full decodes or copies through writer-ready. Preserve exact saved-context references, post-intent placement for real edits, stale-claim refusal, and recovery from the committed boundary.

**Release evidence.** Fixed-input tests met the anchored operation counts, including Build with an editor snapshot. At `0596a7ab2c1`, execution entry to writer-ready was 513 ms in saved Build, 361 ms in Build with a snapshot, 333 ms in Prep and 391 ms in Run. These are individual local observations. The [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48113993929) served `e7a89759e4`. Ordinary signed-in sends in Build and Adventure Prep and Run each saved a reply with one Jev call and no fresh source or Graph work in the retained trace. The Build heading and first-body-line probes quoted other saved lines. A question naming the creature returned the exact saved AC and HP. This is live path verification. A matched live latency comparison remains open.

### 2. Close the evidence loop

#### Next PR — Carry one admitted Turn through source and Graph preparation

Start from `main` containing #6290. In the ordinary source-required path, pass the guarded checkpoint from settled intent into one preparation owner shared by Build and Adventure. The owner resolves current source authority and the pinned Graph once and hands prepared input to the current retrieval loop. Reuse the existing checkpoint and preparation code. Adapt the exact-predecessor checks from [#6244](https://github.com/Drakosfire/DungeonMindBuddy/pull/6244) to the landed claim. Remove the routine full Turn reload or copy and duplicate preparation where callers move. Preserve the existing durable authorization before selected reads and the recovery entry point. Acquisition batching, evidence ranking, and writer delivery are subsequent changes.

Qualify one fixed source-required opening through ordinary Send in Build, Adventure Prep, and Adventure Run. For each, compare the same saved context and pinned authority against its baseline, from settled intent to prepared input. Require one preparation pass, zero routine full Turn reloads or copies after claim through that handoff, and identical ordered source and Graph inputs and access decisions. Verify that a stale claim, replaced checkpoint, or revoked access cannot advance. Interrupt before acquisition and resume from the committed state without repeating a completed effect. Reuse the anchored checks above to show all three contexts skip preparation. Record decodes, copies, reads, commits, and elapsed time at the handoff. After deployment, verify one cited source-required reply through ordinary Send in Build and both Adventure contexts, plus their anchored controls. Use the fixed checks to identify removed work and the live sends to verify the shipped route.

[#6292](https://github.com/Drakosfire/DungeonMindBuddy/pull/6292) extends the guarded claim through Build's App navigation and Adventure's source and Graph settlement. Fixed ordinary sends each prepared once and used one full Turn decode at claim with zero later full decodes or copies through preparation settlement. The anchored controls still skipped preparation. The PR records the before-and-after operation counts, recovery checks, and production acceptance for this slice.

#### Following work — Batch acquisition and close the writer packet

Connect direct and Graph acquisition, compatible grants and outcomes, and the writer packet. Reuse [bulk lookup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6250) and [batched nomination](https://github.com/Drakosfire/DungeonMindBuddy/pull/6258) where applicable. Delete redundant adapters, proof passes and progress writes alongside adoption.

**Stop at the recovery boundary.** Replay the fixed Q06 shape with two saved pages, 29 direct selections and 19 opened sections. Compare ordered evidence, packet, citation identities, SQL, grants, batches, commits, decodes and copies. Require zero standalone progress commits and no routine full reloads. Interrupt after grant and during partial acquisition. Reopen committed progress, resume outstanding work without duplicate effects, reject revoked access and check an ambiguous provider outcome. Verify Q04/Q09 witness survival and combined Graph plus passage limits. Synthetic parity cannot establish corpus coverage.

### 3. Finish with demolition and proof

**Demolition is measured on the final tree.** Pin the starting and final SHAs. Trace each ordinary caller from submit through writer admission. Record the old symbols, their replacements, removed callers and remaining exceptions with reasons. Inspect PlanJevHarness, PlayJevHarness, Build orchestration, PlanJevDriver and native_retrieval_runtime by responsibility. Require one reachable retrieval loop, zero competing surface schedulers, zero legacy fallback branches for ordinary turns and zero duplicate catalog or full-prefix passes. Remove dead code, temporary switches and obsolete tests. Report net runtime lines and operation counts alongside the call paths. Renaming a wrapper earns no deletion credit.

**Proof runs after deletion.** On the integrated candidate run the registered writer-off cohort once with pinned corpus, Graph, model, prompts, budgets and timing boundaries. Require 15/15 packets, 72/72 evidence, every offered citation reopened exactly, zero whole or over-cap recap reads and median dispatch to verified writer-ready ≤6.54 s. Target six seconds. Report slowest case and per-case packet bytes, Jev calls, batches, commits, full decodes and copies. Missing counters are unknown. Preserve failures and explain differences from the reference before claiming a gain.

Verify the deployed revision and activation. Use signed-in Enter for anchored and source-required controls in Build and both Adventure contexts. Require a cited second hop contributing new evidence on each, exact reopening, shared cap enforcement and an interrupted recovery. Compare matched timings from Send through saved reply, separating pre-Jev, provider, host, writer-ready and display. Keep shortcuts separate. Clean up owned test chats. Record the deletion inventory, production receipt, regressions and remaining uncertainty in the [audit](../Reports/REPORT-retrieval-rebuilds.md). Close only when both demolition and proof pass.
