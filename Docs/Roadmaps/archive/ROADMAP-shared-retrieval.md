# Shared retrieval across Build and Adventure

Archived 2026-12-14. This record preserves the completed delivery and its evidence. See the [roadmap index](../README.md) for current work.

## World-first retrieval and execution

**R1–E2 closed · deployed and verified signed in.** A GM asking the same World question in
Build or Adventure should get equally precise evidence at comparable cost,
whether the editor is empty, dirty or saved. Explicit page and scene requests
keep their own context and permissions. Follow the [design and deletion boundaries](../../Design/DECISION-action-and-retrieval.md#world-first-execution-design)
and the [World-first contract](../ROADMAP-world-first-authoring.md#ordinary-world-question).

### Why reopen this work

The registered benchmark attaches a saved Build page. Ordinary World questions
can omit that page even when it is open. At `aef11d60a97` the same 15 questions
ran once on each Build route against Elderwyld Graph
`rev:131d7f948ea7d8b88dec0b7a27fbc912`, source epoch 1441. Both reached the
writer boundary 15/15 times and missed the same Q06 escape evidence.

| Observed before changes | Saved Build | World-only Build |
| --- | ---: | ---: |
| Required evidence | 71/72 | 71/72 |
| Median server time to first Jev dispatch | 248 ms | 1,485 ms |
| Median request to writer-ready | 5.22 s | 17.77 s |
| Median accumulated execution append spans | 0.58 s | 8.51 s |
| Jev calls across 15 questions | 59 | 81 |
| Reopened citation options | 3,913 | 5,400 |
| Whole documents among native body options | 0/430 | 7/636 |
| Whole related pages supplied separately | 15 | 0 |

These are two routes on one revision. They neither date a regression nor
measure final answer quality. On Q02 both received the same apothecary text.
Saved Build received related-page Markdown. World-only offered all 33 lines
as one citation. A native-only counter would miss the other source of excess
context. Q08 took 9.33 s versus 62.63 s despite equal coverage. Append spans
overlap other phases and include application work. Measure actual writes
before attributing the difference to the database.

### Serial delivery

Each row is a reviewable PR based on the preceding merged change. Start R1
from current main. Record the PR, exact revision, evidence, deletions and
remaining misses here as each lands. Keep previous release receipts below.

| Slice | Outcome and removal | Acceptance before advancing |
| --- | --- | --- |
| R1 · Prove the four routes | Extend the existing writer-off harness to validate World receipts and their Build or Prep origin. Replace local request rewrites and scoring against enclosing reads. | Run the matrix below before product changes. Record action controls, packet bytes and cost breakdowns. Reject wrong origins, stale fixtures and changed passage bounds. |
| R2 · One opening | Route eligible World and document discussion through the existing scheduler. Remove eager preparation and duplicate opening decisions where the trace proves they are unnecessary. | Test direct answers, research, clarification and deliberate actions. No inferred edit target, repeated discovery or editor work for a plain World question. |
| R3 · One acquisition and evidence path | Share batch closure, passage selection and citation binding. Delete route-specific whole-read forwarding and redundant acquisition loops. | Reopen exact passages and Graph support. Test partial reads, missing evidence, mixed sources, stale access and resume. Compare both routes on the same broad sources. |
| E1 · Proportional persistence | Use R1 measurements to remove duplicate decoding, reconstruction and writes on the active attempt. Keep required durable boundaries. | Compare event counts, bytes, reads, commits and time on short and long attempts. Prove interruption, competing claims, revocation and retry safety. |
| E2 · Integrated qualification | Remove remaining superseded entry points and tests. Publish the paired results and explain retained differences. | Repeat the complete matrix and action gates, deploy and verify real Sends, citations and recovery in signed-in Build and Adventure. Clean up owned fixtures and chats. |

### R1 baseline · [#6931](https://github.com/Drakosfire/DungeonMindBuddy/pull/6931) · `fc19f4ff103`

The [four-route report](../../Reports/REPORT-world-first-retrieval-baseline.md) records 60 writer-ready packets, exact citation readback, overlap, controller usage, action controls and timing. The harness now accepts ordinary unbound Build and Prep requests directly, checks actual origin and saved revision, and scores selected passage boundaries. Retire the diagnostic request rewrites and enclosing-read comparisons.

R2 must address both eager World startup and premature saved Prep closure. Seven saved Prep turns skipped required World evidence, reducing coverage to 32/72. The other three routes scored 71/72. Both World-only routes exceeded 17 seconds median and offered unrequested whole documents. Keep those failures open through R3 and E1. Recheck the retired Plan controls against current admission during the opening replacement.

### R2a · Saved Prep decisions

The opening now distinguishes evidence needs from the destination of the answer in one existing call. It no longer assumes an open Plan contains campaign history. Removed the separate discussion projection that dropped an admitted working draft. Reused the existing conversation and saved-basis checks without authorizing placement. Original wire descriptions remain available for retained decision verification.

[Decision results](../../../evals/right-action-intent.md#saved-prep-evidence-and-destination) cover the 15 questions, eight registered Plan actions, ten contrasts and ten unseen requests. Six authoring controls, eight native Plan checks, five opening checks and three two-column controls passed. The two-column discussion retained the selection and unsaved draft without an insertion target or proposal. The original R1 fixtures also reproduced the missing-draft failure and outdated source decision assumptions. R2b still needs to defer eager World preparation. E2 must prove end-to-end coverage, final citations and latency. Opening votes alone cannot establish those results.

### R2b · World discussion on either surface

[R2a](https://github.com/Drakosfire/DungeonMindBuddy/pull/6932) landed at `ee395415291`. Saved Prep Q01, Q09 and Q15 reached the writer with 17/18 witnesses and 882/882 exact reopens. Q09 missed continued prison distribution. Check this in R3.

Unbound Build and Prep now start with the existing retrieval decision over question and dialogue. No catalogue or Graph traversal precedes it. A research choice uses the same recorded source preparation as Run, with World authority and origin preserved. Direct replies and drafting skip those reads entirely. The trail comes from the committed discovery. Tests exercise denial, recovery after lost delivery, citation replay, follow-up history, unavailable evidence and draft placement. The isolated writer-off Jev 1.14.0 opening selected research for 15/15 cohort questions and honored both explicit no-search controls. The ordinary World-only Prep sample Q01, Q09 and Q15 recovered 18/18 witnesses and reopened 1,212/1,212 options exactly. Median dispatch was 300.5 ms. Median writer readiness was still 17.72 s across 20 Jev calls in three turns. The sample qualifies the opening only. Full route precision and execution cost remain open through E2.

### R3a · Close verified reads

[R2b](https://github.com/Drakosfire/DungeonMindBuddy/pull/6933) landed at `e629f8447f7`. World discussion now uses the existing Prep read plan after its own source settlement. Removed the restriction that forced another decision after a successful final Graph batch. Kept the source-free opening, the Run ballot and Plan authoring authority separate. The two-origin HTTP controls expect one opening and one selection for terminal Graph reads, and a further decision for reads marked for review. Interrupted writers must retain the same evidence. R3b owns passage selection and related-page context.

### R3b · Select passages from inspected documents

[R3a](https://github.com/Drakosfire/DungeonMindBuddy/pull/6934) landed at `3970a896569`. A World research turn uses the saved Prep passage selector for writer input and citation binding. A broad read alone cannot close a World batch. When a source has only one heading, the inspected catalog reuses paragraph boundaries from the existing selector. A source with no smaller selectable span contributes no passage. Keep historical selector identities for citation replay. A single coverage rule now applies to combined grants, live acquisition and replay.

Both authoring origins exercise a direct read, a narrower selection from the same read, writer exclusion of unrelated text, and citation delivery after reload. Eleven focused source checks passed. Of fifteen mixed controls, ten passed and five also failed on the unmodified parent. Three direct Build controls encounter initial lexical discovery. Named-source acquisition and the older combined-selection assertion also need reconciliation. Recheck those in the saved Build slice before E2. **R3c** owns optional saved pages, including avoiding unrelated full Markdown while retaining explicit page reads and source identity.

### R3c · Saved Build evidence

[R3b](https://github.com/Drakosfire/DungeonMindBuddy/pull/6935) landed at `60847b49e2c`. Direct and lexical reads now share unchanged section handles. New paragraph offers include a bounded preview. World Graph assertions respect the same single-campaign and as-of-session filter as Prep.

Saved Build distinguishes opening a whole saved page from researching its topic. Asking for an explicitly named verified recap can now go straight to passage nomination while retaining lexical search as an option. Broad questions may still benefit from initial lexical discovery. The five prior controls used an unnamed question to demand direct navigation, missing recap geometry, or a recap to test full Worldbuilding reads. Direct controls now name the recap and retain the no-scan check. The combined read uses a Worldbuilding source and the current selection family. The broad and lexical routes remain separate controls.

The [optional-page decision experiment](../../../evals/right-action-intent.md#optional-saved-pages) isolates page selection. Recheck all actual mixed ballots and writer bytes in E2.

### E1 · Carry the committed World execution

[R3c](https://github.com/Drakosfire/DungeonMindBuddy/pull/6936) landed at `181b12ff1a9`. All 23 mixed, seven optional-page and four direct-reader checks passed.

World discussion now keeps the existing verified session through source settlement and writing. Removed the World handoff to full Turn reconstruction after discovery. Run intent still hands off. Source operations return committed events even when a detached opening view exists. 24 World controls and ten transaction, renewal and claim controls passed.

World-only Prep Q01/Q09/Q15 compared with R2b, including R3 changes, retained 18/18 required items. All 378 options reopened. Median dispatch fell from 301 to 195 ms and writer-ready from 17.72 to 4.32 s. Jev used 14 calls, 147,290 input and 29,163 output tokens. Cost unavailable. Writer disabled.

| Question | Events | Event bytes | Append ms | Turn decodes | SQL selects | Commits |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | 111 → 58 | 1,328,710 → 1,235,539 | 6,186 → 698 | 87 → 7 | 453 → 433 | 77 → 47 |
| Q09 | 165 → 175 | 1,888,977 → 1,796,212 | 8,577 → 729 | 115 → 7 | 589 → 901 | 99 → 91 |
| Q15 | 69 → 37 | 3,486,868 → 2,624,851 | 12,669 → 996 | 93 → 7 | 477 → 490 | 80 → 54 |

Reads still vary with acquisition and permission checks. E2 must repeat all four arms.

### E2a · Qualify the action boundary

[E1](https://github.com/Drakosfire/DungeonMindBuddy/pull/6937) landed at `f5b880ef761`. A forced lease renewal after World source settlement now exercises the verified checkpoint on both surfaces. Replace two retired Plan harness checks with the current Prep replay factory guard and World HTTP follow-up checks. Confirm one history read, dialogue in decision and writer, no legacy navigation and no repeated provider call on replay.

A World discussion receives explicit guidance to preserve the source and proposed meaning and hand off an unsupported revision honestly. A requested draft change retains its own instructions. No capability or edit target is inferred. Finish the four-arm measurements and signed-in proof including Mirathorn after the qualification repairs.

### E2b · Restore saved Prep coverage without a second source filter

[E2a](https://github.com/Drakosfire/DungeonMindBuddy/pull/6938) landed at `8ce7ff6de0f`. Saved Build retained 71/72. Saved Prep reached 66/72. The additional Prep-only term ranking hid eligible direct choices and weaker matches after discovery. Removing it restored 71/72 at 7.63 s. Keeping the verified opening through the discussion decision reduced median Turn decodes from 18 to seven. The combined run reached 15/15, 71/72, 4,434 exact reopens and 219 ms / 5.42 s median dispatch / ready. Q06 still missed the escape.

Preserve cutoff, campaign and explicit-source scope. Keep the existing handoff for authoring. 92 scope checks, eight Prep controls, six authoring contrasts, four selective preparation and authoring cases and the forged accounting control passed. The latter challenges the authorization presented for entry because the committed event now lives in the append-only checkpoint.

World-only Build reached 68/72. E2c must restore the first actual source ballot after deferred discovery and recheck both World origins. The E2c recheck below cleared the retrieval gates.

### E2c · Restore World keyword selection

[E2b](https://github.com/Drakosfire/DungeonMindBuddy/pull/6939) landed at `11791f75f81`. World opening deferred discovery but incorrectly consumed the first keyword opportunity. Only a proven empty discovery can now precede the first keyword ballot. Remove the blanket veto after any decision.

The [integrated qualification](../../Reports/REPORT-shared-retrieval-qualification.md) records all 60 packets, 71/72 per arm, 18,872 exact reopens, zero whole-body options and zero recap violations. Both World origins recovered the Q03 and Q13 items. Controlled action replay was identical. Two live choices varied. Live Activity redesign and cross-document writes remain separate.

### E2 release · signed-in results

[#6940](https://github.com/Drakosfire/DungeonMindBuddy/pull/6940) landed at `c33251c6733`. [Publication](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49082160195) and [production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49082392374) passed. The [release record](../../Reports/REPORT-shared-retrieval-qualification.md#production) identifies the image and release evidence.

The [isolated Mirathorn check](../../Reports/REPORT-shared-retrieval-qualification.md#mirathorn-in-isolated-conversations) verified both live-model handoffs, answer recovery and an explicit draft proposal. Prep omitted two original details from the proposed rewrite.

[Signed-in verification](../../Reports/REPORT-shared-retrieval-qualification.md#signed-in-elderwyld-checks) on December 13 recovered one answer per surface after reload. All three citations reopened the exact founding passage despite the “Full document” label. First usable prose rendered in 17.60 s in Build and 9.04 s in Prep. Both retained the Mirathorn handoff through “Do it” and applied a separate literal opening in the intended editor. Removed all four test chats, undid the Build draft and moved the auto-saved test Plan to Trash.

Keep Q06 escape coverage open against the earlier 72/72 target. Follow up on the citation label, slow initial opening in Prep, Build asking for previously cited text, inconsistent free-form draft actions and Prep undo after automatic first save. These observations are separate from the measured retrieval gates.

### Before and after

- Run the [registered cohort](../ROADMAP-graph-retrieval-cleanup.md#fresh-snapshot-qualification-result)
  on **Build World-only, Build with a page, Adventure Prep World-only and
  Adventure Prep with a plan**. That is 60 cases per revision. For each arm
  start with one fresh question and verify the actual request, admitted work,
  origin, writer boundary and citation reopen before continuing. Keep failures
  in the denominator. Verify any reused capture against the same pins.
- Use the [ordinary benchmark](../../../evals/README.md#ordinary-retrieval-benchmarks)
  with disposable state, identical questions, authority, per-arm work pins,
  budgets and model configuration. Keep gold local. Record revisions, Jev calls, tokens,
  available costs and setup separately. Preserve the same source window.
- Report each question and arm separately. Target **15/15 packets**, **at
  least 71/72 required items**, all offered citations reopening exactly,
  zero recap violations and zero unjustified whole-document options. Inspect
  every lost or gained item, even when totals match. Pursue 72/72 without
  changing the rubric. A 71 does not close the earlier 72-item release gate.
- Report median, p95 and worst times to first Jev dispatch and writer-ready.
  Target medians **≤500 ms** for dispatch when needed and **≤6.54 s** to
  writer-ready per arm. Report execution writes and time per question. Count skipped calls separately. Compare time to first
  visible prose in the browser. Explain every miss and keep unmet gates open.
- Run the [action and workflow benchmarks](../../../evals/README.md#actions-and-workflow-coverage)
  before and after. Compare decisions, destinations and effects case by case.
  Require no new failures or unintended writes. Include the Mirathorn control
  in the design. Exercise blank, dirty and saved work, first save, deliberate
  Graph writes, and Adventure Run with scene and audience restrictions.
  Verify real final citations separately from the writer-off scores.

Revisit Live Activity after E2 using the measured delays. Preserve current
streaming, truthful traversal and citation responsiveness throughout. Editing
a discovered source from another workspace is a separate follow-up.

## Original release

**Complete.** The single-owner rollout, demolition and integrated
qualification closed on the deployed revision. The cohort passed 15/15
packets and 72/72 required evidence items. Signed-in Build, Prep and Run
verified anchored and source-required Sends, and cleanup was verified.
[Production closeout](../../Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof)

Follow the [single-owner decision](../../Design/DECISION-action-and-retrieval.md). The shared path is live on `1ab882dd906`. The exact integrated revision passed 15/15 verified packets, 72/72 required items, 3,629 exact citation reopens, and the recap cap at a 5.016 s writer-ready median. Ordinary Sends passed in Build and Adventure Prep and Run. [Production proof](../../Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof) · [Original delivery gates](#delivery-order) · [Donor index](../RETRIEVAL-donor-index.md)

The [Graph reader cleanup](../ROADMAP-graph-retrieval-cleanup.md) records the subsequent release on a different fixture. Its evidence gate remains separate.

The user-facing surfaces are Build and Adventure. Exercise both Prep and Run within Adventure. Older evidence and internal code may call these contexts Plan and Play. The contexts supply their own saved page or scene and permissions to the shared execution path.

## Starting evidence

[Production #6161](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7459896272) verified exact passage reopening and anchored skips. Anchored Plan still made two Jev calls and ran related-catalog work. Play made one call. The [later traces](https://github.com/Drakosfire/DungeonMindBuddy/pull/6195#issuecomment-7461553949) show substantial pre-Jev delay even on Play. Different turns cannot price a rewrite.

Preserve MIND projections, exact passage and ranking implementations, the shared cap, typed decisions, citations, recovery facts, [observability](../../Reports/REPORT-send-to-saved-reply-observability.md) and [benchmark evidence](../../Reports/REPORT-retrieval-rebuilds.md). The [5.101 s isolated Build median](https://github.com/Drakosfire/DungeonMindBuddy/pull/6161#issuecomment-7453847740) is a reference for the final comparison. It establishes no production median.

The [donor and evidence index](../RETRIEVAL-donor-index.md) pins the superseded patches and the checks they earned. Use it to recover useful changes without reviving the old queue. The separate citation-correction design in #5269 remains open at the proposal boundary.

## Delivery order

Start each PR from fetched `main` after its predecessor lands. Deliver one reviewable outcome at a time. Coordinate Adventure entry points with the Adventure owner. Reuse existing fixtures and receipts. Each executable PR gets focused failure checks and independent review at its actual head. Keep release and live workflow requirements. Stop for a failed invariant or evidence that changes the next decision. Reserve full qualification for the integrated result.

<a id="high-priority-after-redundant-work-removal--keep-live-retrieval-state-in-memory"></a>

### 1. Own the anchored attempt and opening — shipped

[#6290](https://github.com/Drakosfire/DungeonMindBuddy/pull/6290) shares the guarded claim and carries the admitted Turn through the anchored opening and writer admission in Build and Adventure. Prep uses the acknowledged current-page intent to reach the writer directly. Source-required openings still hand control to their existing owners. Requests to edit still resolve placement after edit intent.

**Keep the anchored regression checks.** With fixed responses, use the same read-only request and equivalent saved context in Build and both Adventure contexts. Require at most one intent decision, zero placement, related-catalog, fresh source or Graph work, one full Turn decode at claim and zero subsequent full decodes or copies through writer-ready. Preserve exact saved-context references, post-intent placement for real edits, stale-claim refusal, and recovery from the committed boundary.

**Release evidence.** Fixed-input tests met the anchored operation counts, including Build with an editor snapshot. At `0596a7ab2c1`, execution entry to writer-ready was 513 ms in saved Build, 361 ms in Build with a snapshot, 333 ms in Prep and 391 ms in Run. These are individual local observations. The [production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48113993929) served `e7a89759e4`. Ordinary signed-in sends in Build and Adventure Prep and Run each saved a reply with one Jev call and no fresh source or Graph work in the retained trace. The Build heading and first-body-line probes quoted other saved lines. A question naming the creature returned the exact saved AC and HP. This is live path verification. A matched live latency comparison remains open.

### 2. Close the evidence loop — shipped and qualified

<a id="next-pr--carry-one-admitted-turn-through-source-and-graph-preparation"></a>

#### Carry one admitted Turn through source and Graph preparation — shipped

In the ordinary source-required path, Build and Adventure pass the guarded checkpoint from settled intent into one preparation owner. It resolves current source authority and the pinned Graph once and hands prepared input to the shared retrieval driver. The exact-predecessor checks from [#6244](https://github.com/Drakosfire/DungeonMindBuddy/pull/6244) informed the landed claim. Preserve durable authorization before selected reads and the recovery entry point.

Qualify one fixed source-required opening through ordinary Send in Build, Adventure Prep, and Adventure Run. For each, compare the same saved context and pinned authority against its baseline, from settled intent to prepared input. Require one preparation pass, zero routine full Turn reloads or copies after claim through that handoff, and identical ordered source and Graph inputs and access decisions. Verify that a stale claim, replaced checkpoint, or revoked access cannot advance. Interrupt before acquisition and resume from the committed state without repeating a completed effect. Reuse the anchored checks above to show all three contexts skip preparation. Record decodes, copies, reads, commits, and elapsed time at the handoff. After deployment, verify one cited source-required reply through ordinary Send in Build and both Adventure contexts, plus their anchored controls. Use the fixed checks to identify removed work and the live sends to verify the shipped route.

[#6292](https://github.com/Drakosfire/DungeonMindBuddy/pull/6292) extends the guarded claim through Build's App navigation and Adventure's source and Graph settlement. Fixed ordinary sends each prepared once and used one full Turn decode at claim with zero later full decodes or copies through preparation settlement. The anchored controls still skipped preparation. The PR records the before-and-after operation counts, recovery checks, and production acceptance for this slice.

<a id="following-work--batch-acquisition-and-close-the-writer-packet"></a>

#### Batch acquisition and close the writer packet — shipped

**Status.** Article reads, direct recap nomination, passage settlement and closure, and saved pages with passage grants are live. The integrated qualification below covers the fixed mixed-acquisition replay, recovery and cap checks, and ordinary Sends across Build and Adventure Prep and Run.

The shipped acquisition slices reuse the [bulk lookup](https://github.com/Drakosfire/DungeonMindBuddy/pull/6250) and [batched nomination](https://github.com/Drakosfire/DungeonMindBuddy/pull/6258) work. Keep the direct and Graph acquisition, compatible grants and outcomes, and writer packet on the shared path as the remaining orchestration is removed.

**Worldbuilding article batch.** Build and Adventure Prep and Run use the same direct reader. Under one acknowledged ballot, a consecutive group of up to eight compatible exact Worldbuilding articles shares one Core body read and one provenance load. Each grant is durable before Core I/O. The App lock is released during I/O, and outcomes settle in ballot order. A temporary transport failure reopens the Core connection and resumes the outstanding grants. Recheck access before using any buffered article after a fresh read. A terminal error settles the verified prefix and leaves the rest pending in the interrupted Turn. The existing claim fence still governs reclaim after a worker or lease is lost.

The fixed writer-off ordinary Build fixture on `6937e6a831b` and the candidate used four articles, five Jev calls, and two acquisition commits in both arms. Physical Core body-open operations fell from four singles to one bulk call, with the same four ordered exact citation identities and reopened bytes. Grant-to-settlement elapsed time was 40.62 ms and 21.24 ms in this local fixture with a memory Core port and PostgreSQL App storage. The operation counts establish work removed. Production latency requires its own measurement. The boundary checks interrupt after grant and during a deferred article read, verify the lock is free and settled evidence is preserved, and refuse stale access and substituted revisions. See the [qualification and release record](https://github.com/Drakosfire/DungeonMindBuddy/pull/6293) for the exact reviewed head, deployment receipt, and ordinary Sends.

**Direct recap term batch.** Under one durable ballot and one current Core source scope, combine term lookups for recaps with identical effective terms. The existing per-recap ranker, shared passage budget and ordered settlement continue to own the results. An incomplete term wave falls back to the individual scoped searches. A transport interruption reopens the Core connection and resumes outstanding work under the original grants. Verified results keep their order. Stale authority and substituted revision proofs still fail before they can supply evidence.

The fixed ordinary Build comparison against `b92775e5b87c` used real PostgreSQL Core with the writer off. Two term requests became one, six term SELECTs became three, and the term adapter scopes took 3.34 ms and 1.85 ms in this local pair. Both runs had three identical Jev requests, two acquisition commits, the same two ordered passage identities and the same 6,654-byte writer packet. Separate ordinary reopening checks verified both citations exactly in each arm. See [#6294](https://github.com/Drakosfire/DungeonMindBuddy/pull/6294) for the recovery evidence, witness replay, and release receipt.

**Terminal passage settlement.** Build and Adventure Prep and Run use the same passage observer. When the passage group finishes an explicitly terminal ballot, App can append its exact verified outcomes and the conclusion in one transaction. The durable grant still precedes Core I/O, which runs outside the App lock. The existing closure proof checks all selected reads and the same locked Rules gate governs both paths. An unfinished batch keeps its verified prefix. The existing writer authorization still checks current access.

The fixed ordinary Build comparison against `68b05d2a6611` used PostgreSQL App storage with the writer off. A ballot listed the passage first, then settled the saved page before the passage in both arms. The four Jev requests and 7,000-byte writer packet matched byte for byte. Both arms reopened the passage citation to its original digest in a separate ordinary completion. From final observation through batch closure, App commits fell from two to one, SQL SELECTs from 39 to 20, mutations from four to two, and Turn model copies from four to two. Both arms had zero full Turn decodes and zero deep copies. Elapsed time over that boundary was 11.023 ms and 3.600 ms in this local pair.

The recovery checks resume an unstarted passage after an already committed page and reopen a completed batch without reissuing reads or Jev. When a durable passage grant has no recorded outcome, the existing recovery rule leaves the batch open and refuses an ambiguous replay. A pending Graph grant and an unresolved Rules read each prevent closure, and revoked access prevents writer authorization after closure. See [#6295](https://github.com/Drakosfire/DungeonMindBuddy/pull/6295) for the qualification and release record.

**Saved pages and following passage grants.** Under one acknowledged mixed ballot, App can settle the selected pages and authorize their compatible bounded passage group together. Build keeps its page-first acquisition order. Adventure Prep folds the pair when the ballot already puts the pages first. Both use the same passage grant proof and open the exact committed grants outside the App lock. If a page fails, App settles the verified prefix and issues no passage grants. A missing outcome after grant follows the existing ambiguous-read rule. Adventure Run keeps its ordinary passage acquisition path and the terminal passage closure above.

The fixed ordinary Build pair against `b9589f515270` used PostgreSQL App storage with the writer off. The two durable appends became one, with four to three total commits including read-only transactions, 53 to 34 SQL SELECTs, four to two mutations, and four to two Turn model copies. Both arms had zero full Turn decodes and deep copies. The boundary took 31.2 ms and 27.2 ms in this local pair. All four Jev requests, ordered evidence, and the 7,000-byte writer-ready packet matched. Separate ordinary completions reopened the exact passage in both arms. See [#6298](https://github.com/Drakosfire/DungeonMindBuddy/pull/6298) for recovery checks and the release record.

**Offer Build passages alongside saved pages.** Five ordinary Build Sends settled a saved page on their first ballot before bounded passages could be offered. Adventure Prep already discovers passages before asking Jev to choose reads. Build now reuses that discovery at its settled source-required discussion boundary when saved-page offers are present. Keep discovery to one durable grant and one settled result under the current source scope. Core runs outside the App lock. A grant without an observation fences further work for recovery. The first ballot can offer saved pages and bounded passages together, and #6298 still owns the combined acquisition commit. Anchored controls skip discovery. Require the fixed writer-off packet comparison and exact citation reopening, then verify the combined commit in an ordinary live Build Send.

The fixed ordinary Build comparison against `8d3567b95f62` removed the search-selection Jev request, from four calls to three. The three remaining requests, ordered evidence and 7,000-byte writer-ready packet matched. The selected page and passage boundary kept one durable append, 34 SQL SELECTs, two mutations, two Turn model copies and zero full Turn decodes. Writer-ready took 853 ms and 768 ms in these local samples with fixed Jev responses and the writer off. The serving check below confirmed that the provider selected a compatible mixed ballot from the earlier offers. [#6299](https://github.com/Drakosfire/DungeonMindBuddy/pull/6299)

**Stop at the recovery boundary.** Replay the fixed Q06 shape with two saved pages, 29 direct selections and 19 opened sections. Compare ordered evidence, packet, citation identities, SQL, grants, batches, commits, decodes and copies. Require zero standalone progress commits and no routine full reloads. Interrupt after grant and during partial acquisition. Reopen committed progress, resume outstanding work without duplicate effects, reject revoked access and check an ambiguous provider outcome. Verify Q04/Q09 witness survival and combined Graph plus passage limits. Synthetic parity cannot establish corpus coverage.

##### Integrated acquisition and recovery qualification

**Fixed Q06 shape.** Buddy `a8ebb0a23b7743d741546d990586a3e7a5a5c979` and Core `88c56794a85ab4fc0efb6b9861d9e3234aa37eb0` ran the retained synthetic bridge-survey fixture through the ordinary Build endpoint. The fixture uses `rev:fixture`, 29 generated camp recaps, one survey with 19 distinct sections, two saved pages, fixed Jev responses, an in-memory Core source port and disposable PostgreSQL App storage. The first decision resolved the discussion opening. The second selected the two pages, all 29 direct sources and all 19 passages, and requested closure on success. The 48 opened source excerpts matched their original fixture bytes and appeared in the same order in the validated 23,322-byte writer packet. Separate ordinary completion checks reopened both exact saved pages and a bounded passage. The replay stopped at the local writer transport with no writer request sent.

| Boundary | Result |
| --- | --- |
| Local HTTP send to validated writer-ready | 1,159 ms in one sample |
| Jev and Core | 2 fixed Jev requests, 1 mixed acquisition ballot, 1 scout term request, 4 direct nomination requests with 16/16/16/10 pins, 1 bulk direct passage request with 29 pins |
| App through writer-ready | 453 SQL SELECTs, 48 mutations, 40 commit tags including read-only transactions |
| App through the local transport stop and its error handling | 26 commits with writes and 19 without writes |
| Mixed acquisition durable writes | 4 commits for saved pages with passage grants, direct grants, direct results, and passage results with closure |
| Turn through writer authorization | 1 full decode at claim, 0 later full decodes, 0 deep copies, 38 `Turn.model_copy` calls |
| Display progress | 0 standalone commits |

These are fixture operation counts and local timing. Carry the 38 model copies and 453 SELECTs into the final demolition comparison. The fixture does not price production retrieval or substitute for registered Q06 corpus coverage.

**Recovery checks.** The [ordinary Build cases](../../../tests/test_surface_native_build_ordinary.py) exercised interruption after an initial or combined grant, a successful page followed by an unavailable page, a changed checkpoint, revoked access, and closure after the passage settles. The partial and restart cases reloaded committed evidence, skipped completed effects and resumed only work the checkpoint proved unstarted. When a grant had no outcome and replay would be ambiguous, the same request was refused without reissuing the reads or Jev. The [source boundary checks](../../../tests/application_state/test_native_corpus_sources.py) rejected stale claims before observations and the [mixed cap cases](../../../tests/test_surface_native_authored_references.py) enforced one allowance in both attachment orders across Graph and source evidence. The App lock remained free during Core I/O in the grant checks.

**Q04 and Q09 coverage.** The fixed replay used archived Elderwyld bytes with Graph `rev:5c052d7d5bd8e97bfa06fcf161278905`, source epoch 388, and the pinned artifact, source revision and full-body digest per recap. Both Graph support and source passage ranges spent from the current `min(4,096 bytes, 80% of substantive bytes)` union. The retained bounded candidate (`fd92d0edae7c`) passed all 246 Q04 and 86 Q09 acquired ranges through the cap with zero whole or over-cap recap results. Local reopening verified original bytes for 237 distinct Q04 and 81 distinct Q09 citation ranges. Physical coverage stayed at 4/4 and 8/8 respectively. The older `66fc64e9530` control still covered 4/4 for Q04, while Q09 went from 7/8 to 6/8 after three recorded lexical transfers were refused. One Q09 witness was already missing from the older acquisition and another did not survive the cap replay. The bounded capture shows both can survive with different earlier selections and ranking. This is fixed historical acquisition geometry and exact byte verification against the current cap, with no new Jev selections. [Original capped replay and limits](../../Reports/REPORT-retrieval-rebuilds.md#the-substantive-cap-changes-which-evidence-survives)

**Serving check.** Signed-in ordinary Sends ran on `a8ebb0a23b7`, with `DMB_SHARED_RETRIEVAL_SAVED_PAGES=1`. Build and Adventure Prep each committed a saved page with its passage grants and closed the batch. Adventure Run acquired direct sources, discovered and opened two bounded passages, and closed its final batch through the shared observer. All three completed. Both displayed citations per context reopened through the ordinary UI with HTTP 200. The four bounded citation digests matched their durable excerpts. The Run reply did not establish the requested guardhouse event, so it qualifies the path and exact reopening only. [Serving deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/48176227718)

**Qualification closeout.** All three owned test chats were permanently deleted through Buddy. Each conversation and associated Turn was verified absent by exact ID. The disposable App fixture was removed. The remaining corpus and timing targets belong to the final proof below.

<a id="3-finish-with-demolition-and-proof"></a>

### 3. Finish with demolition and proof — complete

Use one PR per removed responsibility. Compare each deletion against its pinned starting tree with the fixed writer-off packet, ordered citations and App operation counts. Keep recovery and shared-cap checks and verify the changed path through ordinary Sends. Run the registered cohort after the final deletions.

**First deletion shipped — Replay of acknowledged navigation metadata.** Ordinary `agent_turn_service` dispatch routes Build through `BuildJevHarness._native_completion`, Adventure Prep through `PlanJevHarness.execute`, and Adventure Run through `PlayJevHarness.execute`. Each reaches `PlanJevDriver.run` and `run_retrieval_loop` before `PlanJevWriter` admission. App owns the exact acknowledged ballot. The next source projection reconstructs lexical focus and expansion from that ballot. [#6302](https://github.com/Drakosfire/DungeonMindBuddy/pull/6302) deleted `NativeBodyNavigation.accept_keyword_selection`, `expand_selected` and `_require_metadata_selection` and their per-choice calls from Adventure. Fresh Build uses the acknowledged ballot for metadata routing and skips its second keyword and expansion catalog construction. Adventure checks the attempt scope once for a ballot with navigation metadata. Build recovery still reconstructs scope from the committed state when it has no live dispatch. The affected runtime files shrank by 17 lines.

The matched writer-off Q06 fixture compared `46596403d966` against this deletion using Core `88c56794a85a`, the same synthetic Graph and sources, fixed fixture identities and the same Jev decisions. Both arms produced two byte-identical Jev requests, the same 48 ordered and byte-verified source excerpts, two saved pages, and a byte-identical 23,322-byte writer-ready packet. The mixed ballot used four acquisition commits, one initial term request, four compatible direct term requests and one bulk direct passage open in each arm. App remained at 453 SELECTs, 48 mutations and 40 commit tags through writer-ready. Through the local transport stop there were 26 commits with writes and 19 without writes. Both arms had one full Turn decode at claim, zero later full decodes, zero deep copies, 38 Turn model copies and zero standalone progress commits. The fresh Build pass went from one keyword catalog rebuild to zero. Local request-to-ready samples were 1,198 and 1,118 ms. The count establishes the deletion. The samples give no production latency estimate. [Review, deployment and ordinary Send receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/6302)

The deployed merge `fcb48f522985` completed ordinary signed-in Sends in Build and Adventure Prep and Run. The two, two, and five displayed citations respectively all reopened with HTTP 200. Build and Prep combined saved-page settlement with passage grants. Run exercised direct, Graph, and passage acquisition and cited Graph sources. All three owned test chats and their associated Turns were verified absent after deletion. [Serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6302#issuecomment-7536307116) · [Cleanup receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6302#issuecomment-7536427460)

<a id="next-slice--remove-full-offer-replay-from-selected-source-batches"></a>

#### Second deletion — Remove full offer replay from selected source batches

One PR from freshly fetched `main`. `PlanJevDriver` already applies an acknowledged selection in Build and Adventure. The shared reader then calls `offered()` inside `_select_with_read_session` to reconstruct the entire source offer catalog for each selected batch, even when App already issued exact passage grants. Remove that second projection from fresh acknowledged batches in all three contexts. Use the exact current selection to route its handles and the existing App grant owners to verify their pins, current access, and outcome before continuing. Retain the committed-state recovery checks when a live dispatch is unavailable. [Shared driver](../../../apps/live_control_server/services/plan_jev_driver.py) · [Selected source reader](../../../apps/live_control_server/services/corpus_source_navigation.py)

Count full offer projections after ballot acknowledgement on the same fixed writer-off Q06 before and after. Require zero for fresh selected-source batches and byte-identical Jev requests and writer packet, ordered exact evidence, and unchanged or lower App operation counts. Exercise malformed or stale selections, revoked access, preissued passage grants, already-covered sections, and interrupted partial batches. Require a durable grant before Core I/O, exact durable outcomes, and refusal to repeat ambiguous reads. Preserve the shared Graph and passage cap and the anchored preparation skip. Verify the changed path with ordinary Sends and exact citation reopening in Build and Adventure Prep and Run. [App source grant checks](../../../tests/application_state/test_native_corpus_sources.py) · [Mixed ballot and recovery checks](../../../tests/test_surface_native_build_ordinary.py)

**Fixed comparison.** Against `84a9544960df` with Core `88c56794a85a`, the pinned writer-off Q06 replay cut full offer projections inside acquisition from one to zero. Both arms made one offer projection to construct the ballot, sent two byte-identical Jev requests, and returned the same 48 ordered exact source pins and 23,322-byte writer packet. Both used one initial term request, four compatible direct nomination requests, one bulk direct passage open, and four durable acquisition commits. App recorded 453 SELECTs, 48 mutations and 40 commit tags through writer-ready. Through local transport stop, 26 commits contained writes and 19 did not. Both arms had one full Turn decode at claim, none afterward, 38 Turn model copies, zero deep copies and zero standalone progress commits. Local request-to-ready samples were 1,186 and 1,110 ms. The comparison establishes the removed projection and packet parity. Production latency remains unmeasured for this slice.

**Read boundary.** The shared reader now matches the ordered subset against the current acknowledged ballot, checks unresolved search and read grants, and routes only the selected handles. App still owns new grants. For preissued passages the exact current grant group must match before any read. The reader consults durable outcomes to avoid replaying reads and to skip already-covered sections. Recovery without a live ballot retains catalog reconstruction. [Review, deployment and ordinary Send receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/6304)

#### Third deletion — Make the shared ballot the only fresh saved-page owner

Build captures eligible App page pointers after intent. The shared retrieval ballot owns selection and closure even when the captured World has no usable corpus or Graph head. App proves the exact selected pages, current access, revision and claim at read time. With no settled Core scope, the ballot offers only its captured saved pages and cannot authorize Core I/O. A resumed App-only ballot keeps that scope. The separate Build page-selection and coverage controllers and their deployment switch are gone. Historical event readers still reopen saved replies. [Build discovery and acquisition](../../../apps/live_control_server/services/build_pending_app_pages.py) · [Shared ballot and dispatch proof](../../../src/application_state/agent_conversation/native_retrieval.py) · [Review, deployment and ordinary Send receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/6305)

On pinned `98ccb75860df`, the switch-off ordinary Build control completed with three Jev requests for intent, page selection and coverage. The shared candidate completed with two, for intent and shared selection. Both read two saved pages. Candidate ordinary tests reopened both exact pages with normal preparation, a missing corpus head and a missing Graph head. The app-only path adds no source grant. Recovery checks cover changed access and revisions, interrupted acquisition, already-settled pages and ambiguous replay.

Fixed writer-off Q06 kept two identical Jev requests, the same 48 ordered exact source pins and the same 23,322-byte writer-ready packet. Both arms used one initial term request, four direct nomination requests, one bulk direct passage open and four acquisition commits. Through writer-ready, both logged 453 SELECTs, 48 mutations and 40 commit tags. Through the local transport stop, 26 commits included writes and 19 did not. Both used one full Turn decode at claim, 38 shallow Turn copies, zero deep copies and zero standalone progress commits. Local request-to-ready was 1,529 and 1,457 ms in the matched pair. The deployed predecessor already used the shared route for this fixture. The pair verifies parity on that route.

Fresh Build Sends with explicit authored references and a mounted draft use the same ballot for optional saved-page selection. The authoring path still verifies the references the user attached. After intent admits evidence-seeking work, App discovers optional pages once and settles the selected exact saved revisions through the shared reader. Anchored work skips optional page discovery and reads. Existing receipts retain their recorded selection path. [Build startup eligibility](../../../apps/live_control_server/services/agent_turn_service.py) · [Shared page discovery and read](../../../apps/live_control_server/services/build_pending_app_pages.py) · [Ordinary Send and exact citation checks](../../../tests/test_surface_native_build_ordinary.py)

#### Close the anchored explicit-reference loop

[#6306's live anchored control](https://github.com/Drakosfire/DungeonMindBuddy/pull/6306#issuecomment-7539729556) skipped optional pages but made 25 Jev calls and read 27 current-page sections. Anchored discussion with a mounted draft now resolves intent and discussion scope in one opening. The writer receives the frozen draft and exact attached evidence. Exact object preparation resolves only the attached targets. Additional saved mechanics, corpus and Graph evidence require evidence-seeking intent. An expired claim can resume the same acknowledged attempt with its committed references before writer authorization. An ambiguous provider dispatch prevents recovery. [Review and serving receipts](https://github.com/Drakosfire/DungeonMindBuddy/pull/6308)

**Fixed writer-off check.** On Buddy `1d90028f059d` and Core `88c56794a85a`, the matched ordinary Build fixture kept the exact draft and both attached assertion identities. Jev calls fell from four to one, retrieval ballots from two to zero, and speculative section reads from two to zero. Writer input fell from 7,968 to 7,359 bytes. Through writer-ready, SQL SELECTs fell from 315 to 144, mutations from 38 to 20, commit tags from 53 to 23, full Turn decodes from 51 to 23, and shallow Turn copies from three to one. Local samples were 2,400 ms and 1,474 ms. The counts establish removed work. The samples give no production latency estimate. The fixed writer-off Q06 replay retained the same two Jev requests, 48 ordered exact source pins, 23,322-byte writer packet and App operation counts.

**Source-only attachment.** A live #6308 Send in a Graph-enabled World read the exact attached passage and interrupted at writer preparation. The writer still required Graph settlement. The original source-only test disabled the Graph binding and missed this case. The writer now uses the same anchored admission proof as retrieval, so it accepts the committed passage and marks Graph as unrequested. Keep the Graph-enabled ordinary Send case with one Jev call, zero retrieval ballots and exact citation reopening.

**Live verification and cleanup.** On `0b6065965b92`, an anchored Build Send with an attached Graph object made one Jev call with zero retrieval ballots or speculative section reads. It answered from the draft and emitted no reopenable citation. On the same serving revision, the source-required control reopened the separate saved page at revision 2 after reload. On `021854699515`, the attached-passage anchored Send completed with one Jev call, zero retrieval ballots, zero speculative section reads, and one exact authored passage read. After reload, the citation reopened at the pinned source revision with the same 97 bytes. The follow-up fixed Q06 comparison kept both Jev requests, all 48 ordered source pins, the 23,322-byte writer packet and App operation counts identical. Recovery reused committed evidence and refused revoked access, stale claims and ambiguous dispatch. Buddy confirmed four permanent deletions and exact lookups verified the four conversations and Turns were gone. [#6308 live controls](https://github.com/Drakosfire/DungeonMindBuddy/pull/6308#issuecomment-7540791885) · [#6309 Q06 comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/6309#issuecomment-7540782337) · [#6309 serving receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6309#issuecomment-7540910677) · [Cleanup receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6309#issuecomment-7553502047)

#### Skip current-page offers for lookup beyond the draft

The existing discussion opening can choose `other_source_lookup` when the requested evidence is elsewhere and the mounted draft supplies current-page context. The shared driver verifies the admitted draft basis and skips construction of the current-page section catalog. `source_lookup` keeps exact saved current-page sections eligible when the request needs saved text or a citation. Anchored discussion still skips acquisition. [Live regression example](https://github.com/Drakosfire/DungeonMindBuddy/pull/6308#issuecomment-7553592839) · [Shared driver](../../../apps/live_control_server/services/plan_jev_driver.py)

**Editor-bound writer-off comparison.** Against `270083d4e8f8` with pinned Core `88c56794a85a`, the Build control with matching saved and draft text kept the separate page's revision and bytes and both attached assertion identities. Current-page offers and reads each went from two to zero. Jev calls went from four to three, with two retrieval ballots in both arms. Writer input went from 8,912 to 8,303 bytes, SQL SELECTs from 383 to 304, and commit tags from 58 to 46. Local writer-ready samples were 2,614 and 2,185 ms. The distinct saved-page control reopened the original bytes after a newer save. The interrupted page batch reused its completed prefix, and stale claims and revoked access were refused. Fixed Q06 kept both requests, 48 exact ordered source pins, the 23,322-byte writer packet, and App operation counts identical. [#6311 review and serving evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6311)

**Ordinary read-only Build.** The first signed-in check after #6311 sent a mounted draft and explicit reference without an editor write capability. The opening offered two scope choices and the shared ballot still opened 172 current-page sections. This request now gets the same saved-page scope choices in its existing opening. Work other than discussion keeps its existing source lookup behavior. The section-offer filter, read ownership, and recovery remain shared. [Failed signed-in control](https://github.com/Drakosfire/DungeonMindBuddy/pull/6311#issuecomment-7555646692) · [Correction and release verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6312)

**Read-only writer-off comparison.** Against the same fixed baseline, section offers and reads each went from two to zero. Jev calls went from four to three and both arms used two retrieval ballots. Writer input went from 8,861 to 8,252 bytes, SQL SELECTs from 370 to 291, commits from 57 to 45, and full Turn decodes from 59 to 45. The draft digest, attached assertions, and separate saved page revision and digest matched. The local writer-ready samples were 2,493 and 2,001 ms. The read-only positive control reopened saved current-page text after a later save. Fixed Q06 preserved both Jev requests, all 48 ordered citation identities, the writer packet, and App operation counts.

**Qualify the prompt on the model.** The #6312 signed-in check offered all three choices, but the source question told Jev to choose both lookup options for a separate source. Jev chose `source_lookup`, and the turn still opened 172 current-page sections. The revised discussion instructions reserve that choice for the mounted Page's saved revision and send separate-page requests to `other_source_lookup`. Work other than discussion retains its existing scope. A single Jev call on the captured opening with only that question's instructions changed selected `other_source_lookup`. The fixed writer-off rerun kept zero duplicate offers and reads and the same Q06 evidence. Use ordinary Send for the deployed routing and citation claim. [Failed live turn and exact opening replay](https://github.com/Drakosfire/DungeonMindBuddy/pull/6312#issuecomment-7556178430) · [Final qualification and release verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6313)

#### One owner for acknowledged reads and batch closure

The shared runtime applies acknowledged handles and closes their batch. The driver binds the selection to its actual ballot and supplies the admitted readers. Pending Build settles pages before Graph. Adventure retains its Graph and ballot order, including the compatible saved-page and passage grant. Both routes share the selected lexical search before a fresh Graph grant, contiguous corpus routing, and terminal passage and batch closure. Recovery checks the durable closure before opening a navigator or offering another ballot. It skips completed reads and leaves ambiguous grants unresolved. [Shared application and closure](../../../apps/live_control_server/services/native_retrieval_runtime.py) · [Ballot and scope binding](../../../apps/live_control_server/services/plan_jev_driver.py)

On the fixed writer-off Q06 fixture, against `ff7bf2b1728d` with Core `88c56794a85a`, both arms kept two exact Jev requests, two ordered saved pages, 48 ordered source identities, and the same 23,322-byte writer packet. Both kept one scout term request, four direct nomination groups, and one 29-member direct passage request. App kept 453 SELECTs, 48 mutations, 40 commit tags through writer-ready, one full Turn decode, 38 Turn copies, and no full deep copies. Local dispatch to writer-ready took 1,159 and 1,170 ms in one sample per arm. The focused recovery check interrupts after the last observation and before closure, then requires closure with no new navigator or Jev request. [Review and production qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6314)

#### Shared attempt owns acquisition scheduling

Build and Adventure Prep pass admitted intent and their capabilities to the shared runtime for source opening. Adventure Run applies its admitted opening in the same retrieval loop. The loop checks the acknowledged round before constructing a follow-up Jev request. A successful finish plan closes with the reads. An unresolved read plan can continue while another admitted read or discovery remains available. Keyword hints cannot keep acquisition open on their own. An exhausted offer or an unchanged offer with no new durable evidence commits a stop through the same batch-closure owner. App binds the stop to the offer projected at the current event checkpoint, verifies the original offer from the acknowledged ballot, and checks the selected read outcomes before admitting the closure. Recovery uses the retained offer identity and settled evidence. Writer admission and Build's separate writer-evidence ballot are the next slice. [Shared scheduler](../../../apps/live_control_server/services/native_retrieval_runtime.py) · [Closure proof](../../../src/application_state/agent_conversation/native_batch_completion.py)

Use fixed writer-off Q06 to check exact Jev requests, ordered evidence and citation identities, writer packet bytes, and storage operation counts. Exercise a useful second ballot, all three stopping cases, and recovery with both committed and ambiguous work. The release receipt records ordinary Send controls and exact citation reopening in Build and Adventure Prep and Run, followed by exact-ID cleanup of the test chats. [Review, verification and deployment receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6315)

#### Shared writer admission uses the acknowledged retrieval attempt

Build and Adventure Prep and Run admit writer input from the same validated retrieval prefix. Build's ordinary path now uses the already selected and settled reads, including the exact attached references, saved-page reads, and source extents. It uses the existing packet and citation checks in App. The separate Build relevance ballot is gone from this route. The writer still attributes supported details and surfaces gaps using the supplied evidence. Preserve the established passage projection and configured packet limit. An oversized packet leaves the request and evidence saved without contacting the writer or opening another ballot. [Writer input and evidence proof](../../../src/application_state/agent_conversation/native_writer.py) · [Shared dispatch and claim handoff](../../../apps/live_control_server/services/plan_jev_writer.py)

An ordinary reply can reclaim its committed retrieval handoff. Once a writer is authorized, reclaim requires the same attempt, an exact SDK packet, current claim and access, and no acknowledged SDK entry. The resumed SDK call uses the original durable writer authorization. A possibly sent writer is refused, and a completed turn replays its saved result. Preserve the separate authorization for edits and proposals.

The fixed Build control removed one of five Jev calls and reopened the same source bytes. The fixed writer-off Q06 comparison, exact-head review, and production acceptance are recorded on [#6316](https://github.com/Drakosfire/DungeonMindBuddy/pull/6316).

The shared writer uses the Rules record returned by the same transaction that admits its exact input. The host checks the committed scope, attempt and request digest before SDK entry. The live claim and dispatch acknowledgement still fence transport. Recovery reads the committed state when the original acknowledgement was lost. Fixed writer-off Q06 requires identical provider requests and source pins, four fewer SQL reads and one fewer read-only transaction, with the same durable writes. [Q06 comparison and production receipt](https://github.com/Drakosfire/DungeonMindBuddy/pull/6317)

Fresh writer admission proves the exact Rules packet once under the App lock. The admission appends the authorization and inclusion to the same sealed Rules ledger and uses that transaction's proof to verify their binding and output schema. Recovery and readback prove the original request against committed state. Fixed writer-off Q06 must retain exact requests, ordered evidence, source batches and durable writes with one packet proof per fresh admission. A real Rules lookup exercises excerpt, support and digest binding, including rejection of substituted evidence before SDK entry. [Qualification and release evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6318)

After appending writer authorization and inclusion, App strictly validates the updated Rules ledger once. The same transaction uses that ledger to verify settled lookups, exact writer binding and output schema. Count the initial locked load separately in fixed Q06. Recovery and independent readers validate committed state before checking its writer binding. [Qualification and release evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/6319)

The native writer verifies evidence and work from one strictly decoded SDK envelope. Its evidence, work, and retained text readers use that same envelope. Embedded messages retain their own validation, and the exact request bytes still bind the authorization and Rules proof. Fixed writer-off Q06 and the explicit-reference anchor verify byte parity and unchanged recovery facts. [Qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6320)

The native writer builds one acquired body catalog within packet verification and uses it for passage forwarding, prompt evidence, and the exact support join. The same selected support records render the frame and bind citations. This keeps ordered extents, covering-read checks, and whole-recap exclusion at the existing owner. [Qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6321)

Fresh Build requests with explicit authored references can claim the shared opening checkpoint. It carries anchored draft, intent, and exact authored reads into the shared writer frontier. An evidence-seeking decision settles the opening before acquisition. Commands owned by another admitted path receive the committed Turn. Current access, exact saved-context reopening, and committed-state recovery remain acceptance checks. [Qualification](https://github.com/Drakosfire/DungeonMindBuddy/pull/6322)

#### Remaining delivery order

These were the serial delivery and regression gates for the rollout. The closeout below records the result.

1. **Delete duplicate work along the resulting path.** Use the fixed Q06 and explicit-reference anchored counters to locate repeated catalog and prefix passes, copies, validations, reads and commits with no new durable fact. Delete proven duplicates or validate only the changed records against the admitted in-memory prefix. Keep locked claim, current access, revision and expiry checks, pre-I/O grants, exact outcomes and reply settlement. Require no full reload, deep copy or full-prefix revalidation on ordinary appends after claim. Preserve readback of saved user data and the explicit committed-state recovery entry. Measure the removed operations against the pinned predecessor. [Durable append decision](../../Design/DECISION-action-and-retrieval.md#keep-durable-append-work-proportional-to-the-new-events)
2. **Prove demolition and run the registered writer-off cohort.** Pin the starting and final SHAs. Record removed symbols and callers, the surviving ordinary route, recovery exceptions, net runtime lines and operation counts. Require one reachable retrieval loop, zero competing surface schedulers, zero legacy fallbacks on fresh ordinary Sends, and zero duplicate catalog or full-prefix passes. Remove dead code, switches and obsolete tests. Then run the cohort once with pinned corpus, Graph, model, prompts, budgets and timing boundaries. Require 15/15 verified packets, 72/72 required evidence items, every offered citation reopened exactly, zero whole or over-cap recaps, and median dispatch to verified writer-ready ≤6.54 s. Target six seconds. Report the slowest case and per-case packet bytes, Jev calls, batches, commits, decodes and copies. Preserve failures and missing counters. [Registered benchmark and capture workflow](../../../evals/README.md#ordinary-retrieval-benchmarks)
3. **Verify production and close the roadmap.** On the exact deployed revision and activation, use signed-in Enter for anchored and source-required controls in Build and Adventure Prep and Run. Anchored turns skip acquisition. Each source-required control earns a cited second hop with new evidence and exact reopening after reload. Verify the shared cap and interrupted recovery. Compare matched Send-to-saved-reply timing with pre-Jev, provider, host, writer-ready and display boundaries and count overlaps once. Permanently delete the owned test chats and verify their IDs and Turns are absent. Record the deletion inventory, production receipt, regressions and remaining uncertainty in the [audit](../../Reports/REPORT-retrieval-rebuilds.md). Close when demolition and proof both pass.

**Delivery complete.** #6320–#6326 removed the repeated decode, catalog, Build-only producers, and writer and Rules prefix work. #6328 restored Graph-before-direct on eligible mixed openings and brought the cohort to 71/72. #6330 reused charged recap bytes only after App commits the lexical observation, with current Core authority and exact target proof. This recovered Q15 at 9/9. The final cohort passed on the deployed revision, with 272 net runtime lines removed from the serving start. All three live anchors used one Jev call and skipped preparation and retrieval ballots. The source controls acquired new evidence and reopened four citations after reload. The fixed cap and interruption checks ran on the exact release. All six owned test conversations and their 14 Turns were permanently deleted and independently verified absent. [Production proof and evidence limits](../../Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof) · [Cleanup receipt](../../Reports/REPORT-retrieval-rebuilds.md#hosted-cleanup-receipt)

#### Retired Build saved-page decisions

Removed 424 net runtime lines for the former Build-only page-selection and coverage producers. The four service methods had no registered caller on the preceding tree at `d43f434c9ee`. The deletion also removes their protocol and handoff entries, prompt compilers and response-admission proofs. Build reaches the same [retrieval driver](../../../apps/live_control_server/services/plan_jev_driver.py) as Adventure Prep and Run after surface-specific work has been admitted. Durable saved-page reads, prompt acknowledgement, current access checks, and the [coverage and selection records used by historical readback and recovery](../../../src/application_state/agent_conversation/native_execution.py) remain.

The fixed writer-off Q06 comparison preserved both exact Jev requests, the 23,322-byte writer request, 48 ordered source pins, two saved-page pins, and 39 App commits. The explicit-reference anchor preserved the exact 7,359-byte writer request and its assertion pins with one Jev call and zero retrieval ballots or optional catalogs. The deletion leaves the operation counts for these controls unchanged.

#### Writer authorization from the guarded execution

When App owns the exact locked execution, admit the strictly decoded writer authorization as a suffix. Guard the current claim, revision, expiry, pointer and access at the same boundaries. Keep writer role, provider sequencing and budget, exact read and work inclusion, and the Rules ledger proof. Persist the writer authorization and its Rules events together before dispatch. Recovery and open callbacks still use the full codec.

In fixed writer-off comparison with `9f2c8864d81`, the redundant full writer-admission binding went from one to zero for both controls. It previously decoded 113 execution events in Q06 and ten in the explicit-reference anchor. Both controls retained exact Jev and writer bytes, evidence pins and App operation counts. Single local writer-ready samples were 1,479 and 1,589 ms for Q06 and 492 and 506 ms for the anchor. This slice has no isolated production timing. See the [integrated production comparison](../../Reports/REPORT-retrieval-rebuilds.md#ordinary-production-sends).

The writer composer reuses its detached view when the live App session or retrieval checkpoint proves an exact match. An unmatched view and writer recovery take the full codec before rendering. In fixed comparison with `2d5279bd77`, this removed a second round trip, over 112 existing events in Q06 and nine in the explicit-reference anchor. Jev and writer bytes, evidence pins, and App operation counts matched. Single local writer-ready samples were 1,215 and 1,334 ms for Q06 and 415 and 425 ms for the anchor.

Rules setup uses the same exact-view proof before creating its runtime. The Rules owner still binds the live attempt, checks the source and request bindings, and opens the ledger under the App claim. Fixed comparison with `a94dd8a8ab` removed one full seven-event Turn decode during Q06 setup and one receipt decode and request identity pass in the nine-event anchor. The requests, pins and durable facts matched. Single local writer-ready samples were 1,261 and 1,227 ms for Q06 and 448 and 472 ms for the anchor.
