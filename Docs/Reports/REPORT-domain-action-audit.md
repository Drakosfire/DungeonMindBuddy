# What can change a decision after Action?

## Delivery verdict

**Shipped across seven domains.** Jev chooses Domain. Flash resolves eligible Remember actions and arguments. Jev chooses Action elsewhere. The [17 dispositions](#which-downstream-decisions-remain-justified) and [execution checks](#execution-evidence-after-the-writer-handoff) account for the downstream decisions. No unresolved second intent choice was identified in these paths. Main `fb75296a3` and the healthy serving image `ef9fcd38a` matched for the Pi worker, agent conversation package, conversation services and Jev dispatcher.

The [writer handoff comparison](#read-identity-and-campaign-links) used populated Elderwyld copies. A separate recount matched all 105 pairs by question, 210 distinct completed trace IDs and 1,082 calls by model order. Both blind graders had to pass an answer. Of 105 pairs, 79 passed both builds, 13 improved, six regressed and seven failed both. The candidate delivered the selected read to the writer in 82 of 82 cases. A model can still select too broad a scope or omit a fact it received. Keep the private Trace Explorer index at `Domain-routing/da-read-link/grading/Elderwyld-release.html`.

The owner accepted the handoff tradeoffs and then approved the focused roster and Build releases. [Signed-in verification](#signed-in-verification-of-historical-rosters-and-build-edits) covers the historical versus current follow-up and the linked-page edit, reload and Undo after #10158. Those fixes have their own results. The 92/105 score belongs to the earlier handoff. For rows 10 and 15, the [two-sheet test](../../tests/application_state/test_conversation_roster_commit.py#L76-L113) verified no early write, rejection of a substituted target and completion on the original scene from another surface. That particular ambiguity check used a controlled fixture. It has no signed-in two-sheet replay.

## Original inventory

Baseline [2bd01d2963b](https://github.com/Drakosfire/DungeonMindBuddy/tree/2bd01d2963b4a26ba113dd4f5da1082501ec5aa3). This is a source inventory and a review of retained evidence. Only the examples below establish observed behavior. A code path alone establishes neither frequency nor reachability for a particular principal.

**First finding.** A successful answer can conceal two competing decisions about what the GM asked for. Fix Action on the negative example before removing the downstream veto. Keep the [execution contract](../Design/DESIGN-domain-action-contract.md) and the [delivery sequence](../Roadmaps/ROADMAP-agent-intelligence.md) together.

## Downstream recheck

First source comparison at main `260528dd7` and running Buddy image `607d756e69`. The files below and `domain_menu.py` match on both revisions. This comparison establishes code parity only. Keep the [numbered findings](#downstream-register) and [prior evidence](#current-disposition-after-graph-integration) as the starting inventory.

**01–02 · Raw selection and permission to act.** [conversation_work](../../src/application_state/agent_conversation/surface_action_catalog.py) narrows a split vote on gated actions. [selected_world_action](../../src/application_state/agent_conversation/jev_retrieval_contract.py) checks the offered origin and, when present, the result vote for editor proposals. [The dispatcher](../../apps/live_control_server/services/plan_jev_dispatch.py) explains the narrowing in `_record_action_resolution`. A retained source read confers no edit permission. Keep these checks distinct from a downstream model choosing a different goal.

### Execution evidence after the writer handoff

[Placement verification #10146](https://github.com/Drakosfire/DungeonMindBuddy/pull/10146) changed tests only. The audited conversation routing and Pi files on main `149d2b999` matched serving `e92f9a4c2`. The final test commit `a95263806` passed 485 focused checks and 18 subtests with seven warnings in a disposable App. These checks use controlled providers. Keep the [row decisions](#which-downstream-decisions-remain-justified) and the following scope limits together.

| Rows | Current evidence |
|---|---|
| 01–02 | 230 retrieval contract and eight Action trace checks cover authorization, narrowing and the reason shown for a changed operation. |
| 03–07 | Twelve selected passage tests cover creation context, stale evidence, campaign binding and plain-page preview, application and Undo. |
| 08–09 | Six Graph checks cover ambiguous names and recovery of only the original operation. |
| 10 | 45 roster commit checks cover the saved target and effects. Choosing historical evidence is a separate routing question below. |
| 11–16 | 60 mounted cases cover placement, drafts, optional lookup, observation and recovery. Two Build assertions expected an obsolete extra ballot. A third simulated writer assumed exactly one excerpt on an empty search. The original correction now verifies one lookup, no match, no citation and no edit. The named correction verifies a cited reply without editing. Both continue on Home. |
| 17 | 108 opening and 16 tool argument and execution ownership checks cover admission and execution boundaries. |

**Retained Right Action contrasts.** Private index `Domain-routing/da-closure/Elderwyld.html` opens nine pairs from populated Elderwyld copies. Both builds opened offline for every pair. Expand the action list to inspect the offered menu. Each row uses its own historical control. These results cannot be pooled as a current release score.

| Domain | Registration and case | Candidate selection and outcome |
|---|---|---|
| Remember | 658 cold Home | Flash selected read_source. A scene note supported the answer about play. No roster was treated as played. |
| Understand | 597 B07 | Discuss explained the implications without an edit. Both reviewers passed it. |
| Imagine | 567 case 5 | Discuss added no person or alliance. |
| Decide | 597 B09 | Discuss recommended timing without an edit. The reviewers split on quality. No credit. |
| Make | 597 B01, 640 B01, 567 case 3 | Graph Add rejection displaced brainstorming in 597. The later Discuss result in 640 is diagnostic only. Explicit creation in 567 saved one person and one alliance. |
| Change | 597 B10 | Propose Adventure edit returned a reviewable insertion. No claim of application. |
| Run | 567 case 4 | Graph Connect added one alliance between existing people and no new person. |

**Historical roster comparison · accepted by owner.** [#10144](https://github.com/Drakosfire/DungeonMindBuddy/pull/10144) changes two Remember Action descriptions. [662](https://github.com/Drakosfire/DungeonOverMind/pull/662) improved Action selection from 6/7 to 7/7. [663](https://github.com/Drakosfire/DungeonOverMind/pull/663) compared serving `e92f9a4c2` with `3560cd4f4` on three matched positions. Both independent readers scored 2/3 → 3/3. R02 first diverged at Action. Both answers listed the same five names, but only read_source cited historical preparation. Saving took 965 → 4145 ms. L1 and L2 kept read_saved_lineup. All six replies reopened without campaign changes. One candidate source control changed on reload and the writer trace flagged an interrupted stream despite completed delivery.

| Three sends per arm | Serving | Candidate |
|---|---:|---:|
| First visible median / p95 ms | 1075 / 1520 | 1367 / 3863 |
| Saved median / p95 ms | 1087 / 1535 | 1384 / 4145 |
| Calls | 6 | 9 |
| Input / output tokens | 5067 / 264 | 28866 / 5228 |
| Estimated total USD | 0.000154 | 0.001983 |

Private paired traces and grades are in `Domain-routing/da-roster-e2e/grading/focus`. R02 required two additional Jev decisions and a grounded Luna answer. No general latency estimate follows from three observations.


### Signed-in verification of historical rosters and Build edits

The owner accepted the focused roster cost increase and the unused clarification field in the Build comparison. The two decisions apply only to these changes. Jev selects Domain. Flash resolves eligible Remember actions and typed arguments. The other domains retain Jev Action.

**Remember.** [Serving port #10153](https://github.com/Drakosfire/DungeonMindBuddy/pull/10153) [activated](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52659248600) on the third attempt after DNS and SSH timeouts. The signed-in test World reopened a prepared roster citation after reload, but had no competing current lineup. In Elderwyld with a different encounter open, Copy trace showed both choices. The historical follow-up selected read_source and the explicit switch to present selected read_saved_lineup. The first answer used only a recap and could not establish the prepared threats. Record the unanswered request separately from the correct routing decision. Its citation reopened after reload. The switch returned six current combatants. Trace windows were 16.5 s and 1.5 s respectively. The preceding planning turn took 19 s and briefly appeared unavailable before the same reply was recovered.

**Evidence availability.** The registered #663 setup rebuilt a completed session from Elderwyld material. Its pinned `bind.py` creates the plan and roster through `copied_fixture._ended`, which commits a review at a controlled timestamp. The signed-in World had zero eligible ended reviews when checked using the latest review per active run. The exact prepared-roster source used for the benchmark answer therefore did not exist in that production read path. This does not rule out other evidence. Current encounter membership alone cannot establish past preparation. Keep the matched score, the live routing result and the unanswered live question separate.

**Build.** [#10150](https://github.com/Drakosfire/DungeonMindBuddy/pull/10150) added an explicit open-page target. [665](https://github.com/Drakosfire/DungeonOverMind/pull/665) held Change → Edit document fixed. Strict arguments tied at 2/3. The candidate fixed the explicit replacement but supplied an unused quote while correctly seeking clarification. Effective results in mounted replay improved from 2/3 to 3/3. Each arm made three writer calls. HTTP median / p95 changed from 1260 / 1929 to 1005 / 1102 ms, input / output tokens from 1107 / 443 to 1455 / 431 and estimated cost from $0.0006644 to $0.000722. These are argument calls only.

[Initial deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52660303093) exposed a gap in that replay. A live linked page failed after correct typed arguments. The browser offered a prose catalog containing an internal link. Validation rejected the draft with HTTP 422 and the resolver timed out. The original remained intact. [#10158](https://github.com/Drakosfire/DungeonMindBuddy/pull/10158) withholds the unsupported catalog while keeping the exact draft. Controlled before/after editor capture and mounted save and Undo confirmed the difference. This does not enable cursor insertion through the unavailable catalog.

[Corrected production release](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52662035346) at `7748434b6` passed readiness and anonymous denial after a connection timeout on the first attempt. Signed-in verification used a fresh conversation, the original linked fixture and the same request. Change → Edit document replaced the exact sentence on the first turn (4.2 s trace). Reload retained the new sentence, neighboring text and link. Receipt Undo and a second reload restored the original with Undone status. A fresh request containing “this page” only as replacement text asked for the document title (3.0 s). Cancellation left the document unchanged. These are individual trace windows, not a new paired latency sample.

The private index `Domain-routing/da-closure/Findings.html` distinguishes controlled safeguards from related historical traces. On `d2e0332ee`, 60 affected mounted cases plus checkpoint rollback and legacy reclaim passed. Both changed turn services matched the then-serving release. The original 485 checks and the 62 follow-up checks overlap.

### Execution audit after Core delivery

Checked main `0cc5bbe73` and running image `607d756e69`. The Action contract, Pi worker and dispatch paths match. The container setting alone cannot establish the provider used. See the hosted correction below. The server trees differ, including PDF registration. Do not infer full release equivalence. The checks below use controlled transports on main and isolated databases. They establish behavior under specified choices, not model quality. Production and Elderwyld acceptance remain open.

| Rows | What can still change | Current disposition and proof |
|---|---|---|
| 01–02 | A raw winner can lose permission to act. A proposal can lose placement while retaining an independent read. | Keep majority and origin checks. `test_action_resolution_trace` and `test_jev_retrieval_contract` separate raw, offered and effective work. Check the actual outcome of B01 below. |
| 03–04 | Creation can ask for missing material or destination. | Keep the distinction between an open creation and mere recall. `test_same_notes_after_creation_or_recall`, `test_recap_rejects_stale_or_false_evidence` and `test_campaign_cannot_migrate_between_sessions` passed. Check Elderwyld follow-ups against the actual GM history before attributing a miss to Action. |
| 05–07 | Placement, original passage and Undo select a location or prior receipt. | [Placement follow-up](https://github.com/Drakosfire/DungeonMindBuddy/pull/10077) binds the original instruction and the new answer across Play → Plan, changes only the last occurrence and restores the original. `test_plain_original_preview_apply_undo` checks the separate preview path. |
| 08–09 | Graph creation and relationship binding can be mistaken for another intent election. | Fresh creation uses typed arguments in `conversation_graph_write._creation_binding`. Both `agent_turn_service` calls to `command_for_turn` are recovery paths. [Graph checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/10076) exercise ambiguity, commit, rejection and uncertain recovery. The old fixture could not select the required predicate. Keep the identity guards. Make wording remains open. |
| 10 | Preparation may need a sheet choice. | Keep the original card and manual edits. `test_conversation_roster_commit` covered navigation, failure without partial effects and original receipt ownership. Reading an existing roster is separate. |
| 11–12 | Proposals and editable drafts may create attachments. | Keep the distinction from committing a document. `test_world_placement_channel`, `test_world_editable_drafts` and the preview-without-proposal case passed. |
| 13–14 | An optional research offer can lead to an actual tool call and review. | Keep offer, request and observation distinct. `test_world_native_observation` and `test_world_no_optional_lookup` passed. The one-page writer projection fix merged in #10085. |
| 15–16 | A clarification or recovery must stay with the original objective. | Preserve the pending question and original receipt. The placement test formerly supplied an excerpt choice to a location question. `test_recover_connect_uses_only_the_frozen_operation` and `test_private_attempt_recovery` passed. |
| 17 | A specialist entry can have different authority from an ordinary World question. | Keep owner-bound recovery. `test_conversation_opening`, `test_pi_execution_ownership` and `test_world_discussion_without_graph_write` exercise registration, call ownership and conversation-only entry including Index. |

**Make · shipped.** [#10082](https://github.com/Drakosfire/DungeonMindBuddy/pull/10082) and [#10084](https://github.com/Drakosfire/DungeonMindBuddy/pull/10084) retained the Graph save distinction and clarified when Make needs evidence. [639](https://github.com/Drakosfire/DungeonOverMind/pull/639) used nine original Elderwyld Action requests per arm. Against catalog-only wording the scoped instructions passed 9/9 vs 8/9. Both kept all five explicit Graph commands. B01 changed the probability of excluding lookup from 46% to 99%. Action HTTP median/p95 went from 279/618 to 253/448 ms. Each arm made nine calls, 8,219 vs 8,507 input tokens and 1,285 output tokens each. Gateway totals were $0.000345 vs $0.000357. Keep the [601](https://github.com/Drakosfire/DungeonOverMind/pull/601) hold.

[640](https://github.com/Drakosfire/DungeonOverMind/pull/640) compared the serving and candidate builds once each on B01. **Failed receipt, diagnostic only.** The first difference was Graph Add at 49% falling back to discussion vs Discuss at 48%. Neither writer received a tool. Both readers passed both answers. No changes outside conversation bookkeeping were observed across 185 tables. The check compared rendered text against Markdown. Each actual renderer independently reproduced both displays from SQL. All six exported request and response bodies matched the provider captures. Both streams carried interruption flags despite complete responses with usage. No repeat or promotion credit.

| B01, one observation per build | Serving f54c3d94d | Candidate e068db780 |
| --- | ---: | ---: |
| First prose / saved frame / browser completion, ms | 2822 / 4276 / 4343 | 2065 / 3966 / 4343 |
| Calls / input / output tokens | 3 / 2193 / 604 | 3 / 2244 / 657 |
| Estimated USD | 0.000481 | 0.000537 |

Median and p95 coincide at one observation. No speed claim. [Release verification](https://github.com/Drakosfire/DungeonMindBuddy/pull/10082#issuecomment-8197619348) used the signed-in test World. Make → Discuss delivered an original hook. Imagine → Discuss retained the premise and applied the GM’s correction. Both reopened exactly. Preserve the private Trace Explorer pair under `Domain-routing/Make-DA/mounted`.

**13–14 · World passage presentation.** The App-only fixture in `test_world_optional_first_read[read]` lacked a Core passage and a scripted review outcome. With both present, the writer received an internal Build link target that the reviewer omitted. This was a presentation discrepancy on a synthetic page. No unauthorized read was observed.

The [writer](../../src/application_state/agent_conversation/native_evidence_view.py) and [reviewer](../../apps/live_control_server/services/pi_evidence_review.py) now use the saved citation projection for selected World passage text. The mounted check requires the visible label, excludes the target from model requests and verifies the citation digest against the exact original lines, including link syntax and line endings. Retained writer proof can reconstruct the earlier presentation. No change to source selection or permissions. Before deployment drain unstarted World writer authorizations. A pending raw-link request cannot resume under a different envelope. Use a reader with the new projection after new writes.

### Hosted Remember correction

[Release #10087](https://github.com/Drakosfire/DungeonMindBuddy/pull/10087) followed [#10085](https://github.com/Drakosfire/DungeonMindBuddy/pull/10085) with the same 25 mounted checks repeated on the serving parent. The [image](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52599906450) and [forward-only activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52600339697) passed. No active claim or unstarted World authorization was observed at preflight.

In the signed-in test World, a fresh Build question about a linked fact returned the correct object and location. The exact Luna request contained the label and location, no link destination, no document ID from that target and no unrelated second paragraph. After reload, the saved answer matched and its citation reopened the linked original. The trace window was 7.6 seconds. This is one production check, separate from Elderwyld scores.

**Open page scope issue.** [Hosted startup](../../apps/live_control_server/hosted_worker.py) enables Flash for configured production workers unless explicitly disabled. An absent container setting was previously misread as disabled. The trace showed Jev Remember and DeepSeek Flash selecting `read_saved_work_and_source` despite an explicit restriction to this page. The trace showed three retrieval batches and a partial retrieval warning. The correct answer does not establish that the broader choice was necessary. Keep Flash enrolled per the [release decision](../Roadmaps/ROADMAP-agent-intelligence.md). Check selected scope separately from actual reads.

## Read identity and campaign links

Rows 13–14. [#10130](https://github.com/Drakosfire/DungeonMindBuddy/pull/10130) preserves a provider-verified read verb through navigation. The writer receives that verb and the typed target. Neither grants access. Discussion can still offer optional research without changing the original request. [#10134](https://github.com/Drakosfire/DungeonMindBuddy/pull/10134) uses local equality links in recap evidence. Presentation order cannot establish a campaign number. Preserve the [standalone writer hold](https://github.com/Drakosfire/DungeonOverMind/pull/656) and [single-question diagnostic](https://github.com/Drakosfire/DungeonOverMind/pull/657) separately.

[Comparison #658](https://github.com/Drakosfire/DungeonOverMind/pull/658) used populated isolated copies with simulated owner access and the same inputs and settings. Two independent reviewers graded opposite orders. Disagreements earned no credit. All 210 replies saved and reopened with matching rendered prose and no observed campaign writes. Loading and citation controls changed on 24 and 17 displays respectively. Trace exports marked 83 and 82 interrupted streams despite completed delivery. Retain those flags separately from browser and saved outcomes.

| Measure | Serving eb82f1a75 | Combined 1ca0c3e7e |
|---|---:|---:|
| Original and expanded cases | 62/75 and 23/30 | 65/75 and 27/30 |
| Overall | 85/105 | 92/105 |
| Catalog | 20/20 | 20/20 |
| Source reads labeled correctly at writer | 0/83 | 82/82 |
| First visible median / p95 ms | 4066 / 5823 | 4009 / 5918 |
| Saved median / p95 ms | 4650 / 6342 | 4443 / 6348 |
| Browser completion median / p95 ms | 4846 / 6365 | 4845 / 6836 |
| Calls | 543 | 539 |
| Input / output tokens | 2883764 / 408761 | 2876914 / 391271 |
| Estimated USD | 0.265990 | 0.279355 |

The candidate carried 74 Flash and eight Jev source reads. The other 23 answers used catalog or lineup operations. Request bytes first differed at call one on 30 pairs including changed follow-up histories, call three on 52, and call five on one. All requests matched on 22. Do not attribute the aggregate to either correction alone.

Thirteen gains included four expanded cases and improved recall across surfaces. Six losses included missing uncertainty about prior use in three R04 answers, two split judgments on basement evidence, and one historical roster answered from the present encounter. Seven common misses include X09, where the outing evidence names a different character without establishing identity. Keep the original denominator. The owner accepted these tradeoffs and directed a separate roster fix.

[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52648521540) shipped the exact combined tree as 7077781fa after an earlier image with the wrong serving parent failed staging before activation. In the isolated signed-in World, Build showed Remember, Flash Action and a 6.7-second trace with the selected read and resolved page in Luna's actual request. A pronoun follow-up correctly identified the guard. Both answers survived reload and the follow-up reopened the original passage. Both displayed partial retrieval. This read-only journey required no Undo.

## Historical preparation

[#10116](https://github.com/Drakosfire/DungeonMindBuddy/pull/10116) and [serving #10118](https://github.com/Drakosfire/DungeonMindBuddy/pull/10118) distinguish historical preparation from a currently linked lineup. Existing Right Action cases included two current questions and three historical turns. [Jev #651](https://github.com/Drakosfire/DungeonOverMind/pull/651) and [Flash #652](https://github.com/Drakosfire/DungeonOverMind/pull/652) each moved from 4/5 to 5/5. R02 switched to read_source. Action HTTP median/p95 in ms went from 292/722 to 278/317 for Jev and 698/802 to 721/743 for Flash. Estimated five-call costs went from $0.000206 to $0.000213 and $0.000101 to $0.000242 respectively. These are routing measurements only.

After [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52628930862), signed-in Combat Tracker in the isolated test World showed the original plan, then the prepared roster, then the closing reflection confirming none of those enemies appeared. All three replies survived reload and the closing citation reopened. The workspace had no current encounter. This checks historical follow-up and persistence only. It does not independently confirm the session number or competition with a linked roster.

### Separate play evidence from the plan

[OverMind #643](https://github.com/Drakosfire/DungeonOverMind/pull/643) compared serving `2c142c9bc` with Jev default `535e6ed12` on populated Elderwyld copies. Quick passed 8/8 each. Check passed 14/16 each. The original positions went from 16/16 to 14/16, the expansion from 6/8 to 8/8. Two independent readers scored opposite orders. The serving R11 grounding split earned no credit. X08 used the wrong encounter on serving. Both saved roster journeys passed on both builds.

On the candidate, the R04 writer put a played event in the same claim as an original plan. The corresponding session note reached the writer. Both builds used Jev on that follow-up. On missing/cold the candidate correctly withheld the outcome but described recap coverage in uncited discussion. Both recaps reached the writer as native body evidence. The raw responses already contained these mistakes. Export and reload preserved them. These are observed failures of evidence use, without attribution to the Action provider.

Keep the selected Action and admitted evidence intact. When the schema offers session claims, split the plan from the play account before selecting citations. When it offers native body claims, cite relevant page facts separately from uncertainty. These instructions cannot guarantee semantic support. The prior scores predate the change.

Across 24 positions per build, median/p95 milliseconds to visible text were 23257/24973 → 22395/23345 and to durable reply 23882/25423 → 22856/23896. Both used 116 calls. Input/output tokens were 671028/94060 → 626225/87046. Estimated cost was $0.06618 → $0.06474. Five Check stream bodies matched only prefixes of their exports. Retain private walkthroughs and receipt limitations. Hold release. Serving advanced via #10096 during measurement. The remaining 81 positions per arm were not sent.

### Follow-up on the held session comparison

[Check #645](https://github.com/Drakosfire/DungeonOverMind/pull/645) used the first revision of the session instructions with typed Find and Jev on serving revision `7795f6a07`. Quick passed 8/8 both ways including zero reads on ambiguous Find. Check passed 16/16 on serving and 14/16 on the combined candidate. Both readers independently flagged R01 and R04. Missing/cold now cited preparation and withheld the played outcome. No writes. Release remains held.

* R01 selected the named preparation page on both builds. Both direct reads were unavailable. A local provider-free reproduction selected that same page. The original question produced no passage nomination, while adding terms present in its body produced a passage. Both actual writers had the threats in a separately admitted plan without the requested session number. A resolved request is not proof of that number. Name the plan conditionally and cite it when relevant. Leave the mapping unverified.
* R04 cited the plan but omitted uncertainty about prior use. Say explicitly when the record leaves use unknown. Keep proposed reuse optional.

Across the 24 matched positions visible median/p95 milliseconds were 22785/24621 → 22792/24383, durable 23135/25317 → 23150/25126. Calls 122 → 123, tokens in/out 738623/101247 → 687199/96932, estimated USD 0.06788 → 0.07081. All five catalog first displays slowed. These observations precede the second revision of the session guidance.

## Elderwyld evidence

The two isolated Session 32 follow-ups in [registration 377](https://github.com/Drakosfire/DungeonOverMind/pull/377) had the same incoming notes and creation instructions. Each writer received the previous exchange. The difference was what the GM had asked for earlier.

| Prior exchange | Jev selections and reported weights | Step 5 and observed outcome | Assessment |
| --- | --- | --- | --- |
| Refresh Sessions 29–31, no outstanding creation request | Make 34%, write_document 66% | Luna selected decline and supplied a conversational response. No command, page count unchanged at 51. | First definite effect mismatch at Action. The writer rescued delivery. The domain weight alone proves no error. |
| GM requested a recap and Buddy asked for notes | Make 97%, write_document 97% | Luna composed the recap. A populated Session 32 page was created. | Preserve the open instruction across the follow-up. |

[Registration 378](https://github.com/Drakosfire/DungeonOverMind/pull/378) exercised save, correction and Undo after a scripted prefix. Run → write_document, Change → edit_document and Change → undo_document succeeded. The correction persisted and Undo restored the Markdown. This does not establish uninterrupted seven-turn continuity. The earlier attempt stopped at the editable-draft harness mismatch. Retain that stop separately.

The [earlier comparison](https://github.com/Drakosfire/DungeonMindBuddy/pull/8894) used synthetic fixtures. Paired delivery went from 11 to 15 of 20 with 19 identical Action choices. All four gains had unchanged Action. Recall went from 39 to 37 of 52 and attribution from 3 to 2 of 4. Median paired display went from 2,029 to 2,448 ms. These numbers cannot attribute gains to Domain or substitute for Elderwyld.

### Action question experiment

Reused both recorded Make decisions, original Elderwyld history and full menus. Each variant ran once per input on Jev 1.14.0. In the order refresh then outstanding creation:

| Change | Refresh | Outstanding creation | Observed request times |
| --- | --- | --- | --- |
| [Descriptions only](https://github.com/Drakosfire/DungeonOverMind/pull/379) | write_document 60% | write_document 100% | 967 / 194 ms |
| [Question only](https://github.com/Drakosfire/DungeonOverMind/pull/380) | discuss 55% | write_document 98% | 318 / 210 ms |

Each variant reported 3,206 input and 426 output tokens total. No billed cost was returned. No writer or executor ran. The question alone separated these inputs. Retain the original menu and check broader Right Action behavior and actual delivery before removing the second election. Two observations per variant do not measure reliability or latency improvement.

### Delivery follow-up · [#8903](https://github.com/Drakosfire/DungeonMindBuddy/pull/8903)

The [remaining 14 applicable Elderwyld follow-ups](https://github.com/Drakosfire/DungeonOverMind/pull/381) preserved all expected choices. Across 16 positions including the two retained #380 decisions, Action improved from 15 to 16 correct. The breakdown is nine discussion, three edit, three Undo and one creation. The independent source vote changed to include on one Undo. Optional research requires discussion and could not activate from that vote.

For those 16 Action requests the median was 194 ms, p95 463 ms, with 23,916 input and 2,958 output tokens and $0.001004472 gateway-reported cost. This excludes Domain, writing and delivery. No matched speed claim. The comparison reused historical conversations, including four explanation variants, with the original Make, Change, Remember, Imagine, Decide or Understand vote. It did not retest Domain.

The two isolated Session 32 replays matched the actual #380 Action request bytes, checked the trace export and reopened saved history. The refresh path offered an optional read. The first probe expected no offer and stopped. With that expectation corrected, a simulated discussion reply left all 51 pages unchanged. The recorded composition response created a populated recap for the requested session on the second copy, preserving all 51 originals. These are mounted checks with retained or controlled responses. They do not measure fresh composition quality.

### Creation writer boundary

After write_document, the writer receives the complete conversation and resolves content, copy, blank or missing material. A missing-material response identifies missing events, selection or subject. Buddy renders the question. The response cannot carry prose, a title or campaign binding. No document command is issued. The trace distinguishes that outcome from accepted document arguments. The old decline route in row 03 describes the baseline. The new schema removes its open-ended chat alternative. Keep live verification of the changed writer separate from the Action-only release and from historical trace replay.

### Composition and hosted verification

[Creation writer #8905](https://github.com/Drakosfire/DungeonMindBuddy/pull/8905) receives the settled write_document action. It can compose, copy an answer, create a blank page or identify missing notes, subject or selection. The host owns the corresponding question. A missing argument cannot produce a write or a free-form claim of success.

[Registration 382](https://github.com/Drakosfire/DungeonOverMind/pull/382) reused the opening decisions and sent the same Session 32 material to the revised writer once. The new recap was page 52 on the isolated Elderwyld copy. Its session binding was correct, all 51 original revisions were unchanged and the conversation and trace reopened. Both writers lost attribution for who broke the floor. This remains a content defect despite successful creation.

| Writer only | Input tokens | Output tokens | Elapsed | Estimated list cost |
| --- | ---: | ---: | ---: | ---: |
| Retained original | 614 | 148 | 1.25 s | $0.0001354 |
| Revised | 524 | 162 | 3.55 s | $0.0001334 |

One observation each. No end-to-end latency or billed cost comparison.

Signed-in Home used a dedicated test World. After [Action activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51628879354), a correction stayed in discussion with the prior exchange visible in the trace. Both replies reopened without a document receipt. After [writer activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51630688527), a request for a Session 32 recap with notes to follow reached the new writer. Its exact response contained need_notes. Buddy saved “What happened during the session?” Both test threads were removed. These checks leave signed-in populated creation, navigation, editing and Undo open.

### Edit boundary

Keep the edit action fixed. The writer uses the full conversation to identify the accepted correction, target reference and exact patch. An unresolved destination, unclear passage or unsupported operation has a distinct no-write result. The journal still verifies identity and revision. A quoted title in replacement prose cannot redirect the write. Audit row 05 remains open for campaign qualifiers and real cross-page follow-ups.

**Title clarification after quoted content.** In a mounted test with controlled decisions, a page title appeared inside the requested insertion. Buddy asked for the destination separately. The next title-only reply could write to unbound lore when the writer omitted the original campaign. The first divergence was in `conversation_document_edit._pending_requests`, which recognized only two of three persisted questions. All three now retain the prior instruction through the verified rejected edit transition and matching admitted exchange. The regression `test_title_inside_patch_followup` checks both the campaign conflict and a valid unrestricted edit. This tests execution independently of live model selection.

### Reversal boundary

The selected undo_document action has one remaining argument, the reference to the saved change. A named reference must still match the title in the request and the latest eligible receipt. An unnamed reference follows the verified conversation history. Unresolved references receive a question without reversal. The journal verifies actor, version, dependencies and the original result independently. The baseline row 06 describes the former instruction. Wrong Action choices still count as routing failures even if no effect occurred.

### Session 32 edit and reversal

[Edit #8908](https://github.com/Drakosfire/DungeonMindBuddy/pull/8908) and [Undo #8910](https://github.com/Drakosfire/DungeonMindBuddy/pull/8910) use the existing seven-turn Elderwyld case. Four setup exchanges are scripted. The last three requests save the recap, append exactly one paragraph, then reverse that edit. Compare with [the original run](https://github.com/Drakosfire/DungeonOverMind/pull/378). These are isolated call comparisons, not seven fresh turns.

| Request | Original → revised elapsed | Input tokens | Output tokens | Result |
| --- | ---: | ---: | ---: | --- |
| Action for save | 193 → 720 ms | 1469 → 1506 | 192 → 192 | write_document |
| Action for edit | 214 → 370 ms | 1514 → 1551 | 192 → 192 | edit_document |
| Edit writer | 748 → 1412 ms | 637 → 699 | 39 → 39 | Exact append to previous document |
| Action for Undo | 181 → 301 ms | 1298 → 1335 | 140 → 140 | undo_document |
| Undo writer | 888 → 979 ms | 443 → 474 | 63 → 38 | Previous result, no title override |

[Registration 383](https://github.com/Drakosfire/DungeonOverMind/pull/383) measured the three Action requests and edit writer with the original Domain choices and retained creation and reversal outputs. [Registration 384](https://github.com/Drakosfire/DungeonOverMind/pull/384) changed only the Undo writer instructions and schema against that history. Both verified all seven reopened turns, exact exported model requests and responses, the original session and campaign, the precise append and restoration of the pre-edit text. All 51 original pages retained their revisions. Reversing creation restored the initial page set.

All five individual observations were slower. No accuracy gain on this already passing journey. Estimated Luna list cost for the edit changed from $0.0000832 to $0.0000894 and reversal from $0.0000758 to $0.0000664 using [planner rates](../../src/llm/planner_pricing.py). No billed costs or comparable Jev prices were retained. Replayed calls do not establish end-to-end latency.

**Signed-in verification.** After [#8909 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51633626896), Home created a temporary lore page in a dedicated verification World. A chat-only correction specified dawn and rejected noon. “Apply that correction to the saved document now” reached the settled edit writer with the earlier turns. The creation and edit links had the same page ID. A fresh Build tab showed dawn and the intact neighboring sentence. The edit receipt button restored dusk after reload. The creation button then reversed the temporary page. The test thread was removed. This check does not establish signed-in Elderwyld coverage or conversational Undo.

After [#8911 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51635491791), a second signed-in Home thread created a separate page, changed one word from red to blue and requested “Undo that.” Build showed blue before the reversal and red after reload, with the neighboring sentence intact. Copy trace included the complete three-message GM history, the settled undo_document instruction and the previous target with null title. Both links identified the same page. The creation receipt reversed the remaining test page and the test thread was removed. No live campaign was modified.

### Create and connect

After a settled `graph_create_and_connect`, the host resolves unique endpoints and validates labels before asking Jev about `relationship_binding`. The question compares the original name spans, type, predicate, direction and any additional relationship with the request. Only `matched` can invoke the bound operation. Clarification leaves the graph unchanged. The executor keeps the verified identifiers private. Creation and the first link share a commit. A second link has its own receipt and can still fail separately. Legacy requests without a dispatch retain their existing decision. Current-message extraction remains open under item 08.

### Standalone Graph creation

A verified graph_add dispatch supplies the action. The standalone resolver asks for object_kind from the offered types or clarification. A previously bound type limits the menu to that type and clarification. No relationship can be inferred. Name extraction, access checks, duplicate detection, the native transaction and recovery still belong to their existing owners. Legacy calls without a dispatch retain their original question. This addresses only the duplicate election in standalone Graph creation. See the separate compound creation evidence below.

[OM04-add on the Elderwyld copy](https://github.com/Drakosfire/DungeonOverMind/pull/385) exposed a regression after dispatch. The admitted graph supplied only a generic object sharing the final word. Serving chose person (82%, 670 ms, 461 input and 50 output tokens). The first object_kind version chose location (73%, 312 ms, 413 and 40). Each had one Jev 1.14.0 request. Both exact requests matched their registration. No graph writes, opening votes or billed costs were measured. That first candidate stayed on hold. The revised resolver shares the existing name and place criteria with serving while keeping discussion out of the settled menu. The separate measurement follows.

### Graph delivery evidence

[Graph Add #8915](https://github.com/Drakosfire/DungeonMindBuddy/pull/8915) restored the name guidance. [The new registered request](https://github.com/Drakosfire/DungeonOverMind/pull/386) selected person at 49%, location at 40% and clarification at 11%. Jev reported confidence 0.24, 358 ms and 431 input / 40 output tokens. This recovered one example by a narrow margin. With controlled opening decisions and the exact retained resolver response, the isolated Elderwyld copy gained one person, retained 5,436 edges and all 51 pages, and returned the saved outcome on same-client replay. The first disposable restore had lost Core ownership and grants and failed before commit. Restoring the original privileges resolved that lab failure. [Serving activation #8916](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51642579082) succeeded.

[Create and Connect #8919](https://github.com/Drakosfire/DungeonMindBuddy/pull/8919) used the existing OM04 sibling request. On a fresh isolated Elderwyld restore we added Elira Vale for the prerequisite. With controlled model replies the second Send created Corvin Vale and the directed sibling edge together. Reopening and same-client replay returned the same outcome. The graph grew from 2,977 to 2,978 nodes and from 5,436 to 5,437 edges. All 51 pages stayed unchanged. The mounted Send through trace export took 40.12 s. Optimization owns publication performance.

[Separate resolver comparison #387](https://github.com/Drakosfire/DungeonOverMind/pull/387) used one real Jev 1.14.0 request per version. Both produced the expected arguments. Serving chose the operation again at 98% (674 ms, 436 input / 46 output tokens). The new resolver chose matched at 56% over clarify at 44% (266 ms, 449 / 33, provider confidence 0.12). The questions differ. This pair establishes neither general accuracy nor a latency trend. No billed cost was available. Neither resolver measurement included a live opening or a write.

[Trace Explorer #8920](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51646954487) folds a no-further-search decision into Action. Both rehearsal turns have independent export files and a shared offline walkthrough. The artifacts stay private.

[Serving #8921](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51647849089) passed 187 Graph and worker-loss checks on both trees. In a dedicated signed-in test World the Graph screen offered Make → Write document (60%) for the Elira request. Graph Add was absent from the menu. Undo reversed the unexpected page. From a saved Build page the same wording yielded Make → Graph Add → person and a durable node. The sibling follow-up reached Create and Connect. This World allowed only two relationship labels and the binding failed before a resolver call. The generic clarification misidentified the issue as missing information. Reopening Graph showed Elira alone and no edges. This verifies standalone creation and safe refusal. The signed-in follow-up below uses a supported relationship.

### Unsupported connections

When a settled Create and Connect request supplies a valid relationship outside the World’s allowed labels, explain the unsupported label and show the available ones. A missing or ambiguous relationship still needs clarification. A World without connection support gets a separate explanation. Validate both connections before creating anything. Never substitute another relationship. The original signed-in refusal remains recorded above.

### Graph screen admission

Graph sends through the shared workspace surface. The catalog previously excluded that surface from the three graph operations, even for a signed-in GM allowed to use the native controls. Offer them there under the existing owner, World, retry and operation checks. This also covers other workspace origins. Play retains its existing menu. A valid operation still requires a unique binding and a permitted predicate. The current-message extraction, relationship refusal explanation and other item 08 conflicts remain open.

**Signed-in verification after [#8923 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51650095221).** On Graph in the same isolated test World, a new conversation asked to create Corvin Vale without connections. The exported trace showed Make (89%), Graph Add (100%), person (83%). The next request specified a new person allied with the existing Elira Vale. Jev selected Make (82%), Create and Connect (100%) and matched the supplied relationship (62%). The saved receipt reported one commit. Reload showed exactly three people and one alliance directed from the new person to Elira. This confirms the restored menu, argument decisions and saved effects. The initial and final Graph checks used different names and starting graphs. This does not prove that a new World accepts sibling relationships.

[The corrected event checks](https://github.com/Drakosfire/DungeonMindBuddy/pull/8924) require Domain before World dispatch and retain the shared-loop import guard with the existing observation and research types. All 331 selected checks passed on the combined tree. The serving port passed 244 checks.

## Current disposition after Graph integration

### Main and serving after catalog delivery

Reviewed main `e81ee77a90d`, serving `05ebeb7e873` and the [593](https://github.com/Drakosfire/DungeonOverMind/pull/593) comparison against `a2bbffca6e3`. Keep the numbered decisions below. These updates supersede their earlier measurements where applicable.

| Rows | Current evidence | Decision |
|---|---|---|
| 01–02, 08 | Identical Domain and Action requests in the two [597](https://github.com/Drakosfire/DungeonOverMind/pull/597) B01 traces. Make won twice. Graph Add scored 40% and 51%. The same Action calls favored development in chat at 78% and 79%. Only the latter attempted a Graph operation. It failed at binding without a write. | The first difference affecting delivery was the Action majority. The result vote checks proposals only. The Make description overrides the general Graph description when document creation is offered. Check that distinction against named creation and creative discussion. A global result veto would also block recorded editable drafts. |
| 03–07 | The catalog release did not replace document resolution, selection, placement or Undo. The separate [delivery record](REPORT-shared-document-targeting.md) and the evidence below remain applicable to their tested builds. | Keep typed targets, observed discussion and receipt checks. The 593 schedule does not retest every edit or inverse. |
| 09–10 | Keep the 567 direction and identity guards. In 593 all 20 prepared-roster questions reached Remember → read_source, admitted the roster and cited its exact contents. Both builds passed all ten played corrections. | Distinguish source roles before interpreting a response. Catalog names never establish roster membership. A roster cannot establish played events. |
| 11–12 | 593 B02 produced editable chat drafts and B10 produced an authoring suggestion on both arms. | Opening a draft, changing a document and applying a suggestion require distinct evidence. Neither attachment establishes a committed page edit. |
| 13–14 | [Catalog delivery](../Roadmaps/ROADMAP-agent-intelligence.md#catalog-routing-and-ambiguous-references) and [recap scope](../Roadmaps/ROADMAP-agent-intelligence.md#world-recap-evidence-after-catalog-delivery) exercise different actions. For 593 R04, main’s same-session comparison predicate matched 9/10 serving and 8/10 candidate writer frames. Neither supplied the [#8511 instruction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8511). | The serving branch differs from main. Check the effect of that instruction separately before changing retrieval again. No inferred benefit or credit for unsent wording. Preserve the [earlier advice hold](../../evals/think_with_me/campaign-session-options.md). |
| 15–17 | [#9682](https://github.com/Drakosfire/DungeonMindBuddy/pull/9682) restored the Domain frame in fresh Pi tests and bound replay to its original World, key and baseline. 69 controlled checks passed including corrupted frames, cancellation and lost acknowledgement. | Keep pending answers and completed retries on the recorded path. These tests exercise worker and host controls, not provider quality or hosted recovery. |

### Make and Graph scope after passage testing

Rows 01–02 and 08. On Make openings that offer document creation, the legacy rewrite drops the catalog distinction between developing a concept and saving a Graph object. [#9686](https://github.com/Drakosfire/DungeonMindBuddy/pull/9686) keeps that distinction in the existing Jev Action question. The Domain request, choices, majority rule and historical replay remain unchanged.

- [601](https://github.com/Drakosfire/DungeonOverMind/pull/601) compared nine retained Elderwyld Make requests in alternating order. Raw intended selections rose from 8/9 to 9/9. Both arms projected the expected work on 9/9 and kept all five explicit Graph choices. Both scored **8/9 held** because the creative case required excluding optional research. Median / p95 Action transport was 234 / 648 ms versus 232 / 269 ms. Inputs were 8,048 versus 8,219 tokens, outputs 1,285 each. Gateway USD was 0.000338 versus 0.000345.
- [602](https://github.com/Drakosfire/DungeonOverMind/pull/602) measured the actual B01 outcome on isolated Adventure copies. Serving `05ebeb7e873` chose Add at 44% and fell back to discussion. The serving port `d2faefef34f` selected discussion at 51% with Add at 24%. Only the latter offered a read to Luna. Neither performed a read or attempted an effect. Both independent readers passed both replies. SQL, reload and all six provider request and response captures were verified. Serving rendered Markdown differently from stored text. Both exports retained an interruption flag despite complete boundary responses.
- First display was 2.648 versus 1.652 s and durable acknowledgement 4.226 versus 2.708 s. Each used two Jev calls and one Luna call. Input/output tokens were 2,193/624 versus 2,373/470. Estimated USD was 0.000501 versus 0.000380. One shorter answer cannot establish a speed or quality gain. Preserve the 597 rejected Graph attempt separately.

Record the raw vote, effective work, actual tools offered, requested reads, results and writes separately. Keep the proposal check scoped to proposals. These diagnostics do not authorize promotion.

### Earlier integration evidence

This evidence covers main [9022dab6873](https://github.com/Drakosfire/DungeonMindBuddy/commit/9022dab6873d1c04b21b54ceec060e4e03632226). The numbered baseline below records earlier failures. Its line numbers are historical. A decision can be correct while its execution fails.

The integrated application tree matched the prospective merge tested on disposable App and Core databases. The selected suite passed 413 cases plus four subtests. Main subsequently advanced the Core and WorldKeeper pins. The separate [Undo fixture repair](https://github.com/Drakosfire/DungeonMindBuddy/pull/9658) passed all 13 Graph Undo checks on the newer dependencies. These are controlled tests. Preserve the independent live scores and signed-in evidence separately.

### Seven domains in retained turns

The [segmented menu](../../src/application_state/agent_conversation/domain_menu.py) intersects available actions with the selected domain. It includes shared discussion and reading options. An offered tool alone establishes neither a read nor a write. These are examples from the candidate arms of [531](https://github.com/Drakosfire/DungeonOverMind/pull/531) and [567](https://github.com/Drakosfire/DungeonOverMind/pull/567), measured on different revisions. Do not pool them.

| Domain | Case and choice | Observed delivery |
|---|---|---|
| Remember | 531 R02, read_source | Ten prepared rosters grounded. Check the cited roster separately from plan and played evidence. |
| Understand | 531 B07, discuss | Answer in chat with no effect. |
| Imagine | 567 case 5, discuss | Relationship ideas with no new nodes or edges. |
| Decide | 531 B09, discuss | Accepted chat answer. Reuse in R04 remains weak even when read_source wins. |
| Make | 567 cases 1–3 and 6–7, graph_add or graph_create_and_connect | Four standalone people across separate copies, plus one person with the specified edge in case 3. |
| Change | 531 B10, propose_adventure_edit | One reviewable proposal. A02 and A06 stayed in discussion. A proposal is not an applied edit. |
| Run | 567 case 4, graph_connect | Verified existing source ID and new assertion, exact direction and no new person. |

### Which downstream decisions remain justified?

| Row | Decision and owner | Evidence or limit |
|---|---|---|
| 01 | Keep the effect majority check in `conversation_work`. Never promote the runner-up. | Three split-vote checks. In 531 B01 the raw graph_add choice did not authorize creation. |
| 02 | Keep the effective operation projection in `plan_jev_dispatch`. Independent source permission can survive a declined proposal. | The [contract tests](../../tests/test_jev_retrieval_contract.py) include retained reads and separate suggestion authority. |
| 03 | Keep typed creation mode in `conversation_document`. Missing input must identify what is missing. | [Session 32 delivery](#composition-and-hosted-verification) distinguishes an open request from a refresh. |
| 04 | Keep destination evidence tied to the applicable GM discussion. | 19 binding, six stale or false evidence, six competing metadata and seven named recap checks in [passage tests](../../tests/application_state/test_conversation_passage.py). |
| 05 | Keep edit identity and placement separate. | Repeated paragraph and stale-page check plus four ambiguous Adventure target checks. |
| 06 | Keep exact receipt and revision checks for Undo. | Three document rechecks and 13 Graph checks. PostgreSQL withdrawal is real. Its test journal is in memory, so this alone cannot prove restart durability. |
| 07 | Keep the original instruction and pending title binding. | Both original preview Apply and Undo controls passed. See [title replies](#a-page-title-after-a-passage-clarification). |
| 08 | Fresh creation uses [typed creation bindings](../../apps/live_control_server/services/conversation_graph_write.py) after selection. Historical reconstruction cannot authorize another operation. | 567 cases 2, 6 and 7 first diverged at Domain. The correction cases replay prior dialogue without carrying a pending effect. |
| 09 | Keep counterpart, GM source and pair verification in [Graph evidence](../../apps/live_control_server/services/pi_connect_evidence.py). | 560 rejected the selected alliance. 567 saved it. Ten noun-evidence and two competing-name checks passed. Literal support cannot establish the intended meaning of every negation. |
| 10 | Keep Combat resolution on the original saved card and verified sheets. | [Roster suite](../../tests/application_state/test_conversation_roster_commit.py) covers 28 dispatch and 13 no-partial-effect cases plus manual revision readback. |
| 11 | Keep placement behind the selected proposal. | Eleven Build and eleven Adventure placement checks in the [mounted harness](../../tests/test_plan_jev_harness.py). |
| 12 | Keep drafts, preview and persistence distinct. | Eight editable drafts, three distinct sets, 16 accent previews and discussion preview without proposal. 531 B02 produced a chat draft. |
| 13 | Keep the read scope explicit. | Four original-revision recap and nine session evidence checks. Catalog and prepared-roster reads have different evidence. |
| 14 | Keep gap review within the same action. | Four single-discovery checks. 531 lost three fresh surface answers and seven reuse judgments. Do not infer attention from evidence being present. |
| 15 | Keep pending answers bound to their original objective. | Retained sheet choice across navigation and rejection of an unrelated receipt passed. Independent fresh questions still require admission. |
| 16 | Keep recovery on the original attempt and operation. | Four frozen-operation controls, two named Connect recoveries, Add recovery, legacy reclaim and [concurrent key, access and retry tests](../../tests/test_saved_turn_recovery.py). |
| 17 | Keep specialist entries only for a bound operation or historical replay. | Nine command-delivery checks plus Index and three graphless-prose controls. Signed-in checks by surface remain distinct from these tests. |

## Downstream register

### Document authoring today

Checked main `ec4e57ae820` against [serving source](https://github.com/Drakosfire/DungeonMindBuddy/tree/6f6b982589cd6cc70fa8bd559eb18b85a54fa966). The document services and destination resolver matched. Use the rows below for current behavior and the original register for the failure hypotheses.

| Baseline row | Current boundary | Evidence and remaining work |
| --- | --- | --- |
| 03 · Create | [Creation](../../apps/live_control_server/services/conversation_document.py) resolves composition, copy, blank or missing input after Action. Copy checks the observed turn and exact saved reply. | [Session 32 and hosted results](#creation-writer-boundary). Keep refresh versus outstanding creation in Right Action. A correct no-write reply alone cannot prove correct routing. |
| 04 · Destination | The same service keeps admitted exchanges for composition. Its discussion check limits which prior GM requests can supply campaign and session identity. | [Typed recap](REPORT-typed-arguments.md#typed-recap-delivery) saved in isolated Elderwyld. [Later signed-in verification](#deferred-correction-on-a-verified-recap) confirmed recap metadata in Build. |
| 05 · Edit | [Edit](../../apps/live_control_server/services/conversation_document_edit.py) uses prior exchanges and a typed target. Buddy [preserves the selected occurrence](#repeated-word-edit) on the admitted revision. Quote-only patches require unique text. | [Hosted selection](#document-edit-by-selection) verified a follow-up and Undo. The [Elderwyld comparison](REPORT-typed-arguments.md#typed-document-edit) predates body IDs. [Elderwyld B04 replacement](#elderwyld-b04-heading-replacement) now verifies the selector. The seven-turn append journey remains a separate control. |
| 06 · Undo | [Undo](../../apps/live_control_server/services/conversation_document_undo.py) resolves previous, named or unresolved. [Receipt resolution](../../src/application_state/agent_conversation/document_destination.py) checks a named target against the request and the eligible previous result. | [Conversational Undo](#session-32-edit-and-reversal) and the later [button check](#document-edit-by-selection) exercise different entry points. Keep skipped changes, wrong actors and intervening revisions separate from success evidence. |

### 07 · Original passage

[Main #9142](https://github.com/Drakosfire/DungeonMindBuddy/pull/9142) and [serving #9144](https://github.com/Drakosfire/DungeonMindBuddy/pull/9144) retain the selected correction. [Comparison](../../apps/live_control_server/services/direct_passage.py) asks which account is original and whether a single paragraph matches. [Wording](../../apps/live_control_server/services/passage_wording.py) can supply one replacement paragraph. [The owner](../../apps/live_control_server/services/conversation_passage.py) handles ambiguous targets, preview and commit.

The first divergence occurred before selection. An incomplete search retried with narrower title terms. The GM named a page whose stored title included a link and image. The retry lost that title and returned no candidates. Buddy incorrectly reported that it could not find the account. It now asks which page to search. Successful narrowing still passes the complete dialogue to comparison. The next release addressed visible title matching.

On #9137 ten controlled failures came from a test transport enforcing retired dialogue limits. After checking exact paired messages instead, one separate overflow test failed. Both corrected trees passed 68 tests in disposable PostgreSQL, including empty and successful narrowing, preview, competing originals, changed revisions and authorization loss. [Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51793103757) passed readiness and signed-out authentication. No signed-in or live model result for this fallback yet.

### Original passage on a plain Build page

Signed-in Home smoke test in the isolated 8921 World. The same request asked for a preview correcting three herons to seven without naming the page.

- #9150 chose Change → preview_revise_passage correctly but asked which page after two Jev calls (1.210 s, 1,741 input and 229 output tokens, estimated $0.000073). The discovery query excluded an enrolled page lacking a document class.
- #9152 shipped through #9153. Same route found the passage and proposed the correct replacement before saving (4.566 s, three Jev calls and one Luna call, 2,849 input and 496 output tokens, estimated $0.000108 for Jev, Luna cost unavailable). Apply and Undo persisted but the open editor remained stale until reload.
- #9155 shipped through #9156. The matching editor refreshed after each saved receipt without manual reload. Separate reloads confirmed seven after Apply and three after Undo. The editor can briefly show its previous value while fetching the saved snapshot. Traces retained.

These observations cover one signed-in workflow. Incomplete search and Elderwyld benchmark outcomes remain separate.

### A page title after a passage clarification

**Before #9164.** In the signed-in test World, Home had asked which page contained the original account. After the discovery fix, the GM resumed that same thread in Build and answered with just the visible title. The prior instruction explicitly requested a preview before saving.

Both Jev calls included the entire previous exchange. The first divergent vote was Remember (0.68, Change 0.18), followed by read_source (0.68). Retrieval reported gaps. Luna returned an unbound sentence in discussion, omitting the location from the original. No passage preview, Apply control or write. Trace 0a369fd4-4091-42f6-80a8-4ecf0e68c3ce on #9156, 4.323 s, three Jev calls (4,774 input, 822 output, estimated $0.000201) and one Luna call (1,085 input, 393 output, cost unknown).

The earlier question predates #9153. The earlier state gap was in [conversation_passage.py](../../apps/live_control_server/services/conversation_passage.py). When comparison returns discovery_required or discovery_limit, _prepare returns prose and None. execute_page closes a rejected transition. This differs from PendingPassage, which retains concrete candidates. #9158 fixes the test votes to Change and preview_revise_passage, proving the writer can receive the original instruction and passage if routed correctly. That test cannot demonstrate a real title-only vote.

**Shipped and exercised signed-in.** [Reader #9161](https://github.com/Drakosfire/DungeonMindBuddy/pull/9161) and [continuation #9163](https://github.com/Drakosfire/DungeonMindBuddy/pull/9163) shipped through [#9164](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51803785382). Empty and incomplete searches now retain the original instruction. A unique visible or stored title can resume comparison on the named page without another Domain or Action vote. Historical rejections remain closed.

On the serving tree 410 frontend and 33 controlled database tests passed. These covered title-only continuation, competing excerpts, duplicate titles, cancellation, concurrent changes, preview, Apply and Undo. Deployment readiness passed.

**Signed-in result with one extra selection.** Home requested a page title after a preview request describing birds. Build restored the question. Sending only Riverglass via ordinary chat reached passage comparison directly (trace 9f988711-fc71-4c3e-8e8d-afdc96dbebe1, 1.033 s, one Jev call, 515 input and 41 output tokens, estimated $0.000022). Jev selected mention with confidence 0.19 and assigned original 0.08. The single excerpt persisted after reload. Selecting it produced the exact three-to-seven correction and preserved the location. Only Apply updated Build. Undo restored three through reload. The wording differed from the prior failure, so this verifies continuation without establishing a model-quality gain.

The redundant single-excerpt choice was resolved separately in #9170. The first unsent title also disappeared as Build finished loading. Re-entered once before Send. Reproduce draft loss independently. No Elderwyld benchmark credit.

### Single-paragraph preview after a title reply

Signed-in smoke on #9170 in the isolated test World repeated the #9164 Home request and Riverglass follow-up in Build. The title turn went straight to Luna (254 input, 70 output, 2.888 s trace window). This avoided the earlier Jev comparison and extra user choice. Total flow latency was not compared. The preview survived reload with Three still in the editor. Apply changed it to Seven. Undo reported interruption. Check Undo confirmed restoration and Three persisted after reload. The cause of the interruption remains unknown. Direct writes and competing paragraphs retain comparison. This check adds no Elderwyld benchmark credit.

### Undo and Build draft ownership

[Undo recovery #9173](https://github.com/Drakosfire/DungeonMindBuddy/pull/9173) [shipped as #9174](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51868694746). After an uncertain response Buddy reads the latest active messages once. A matching saved inverse confirms Undo without another write. Missing, older or mismatched records retain manual verification. Signed-in reopening showed Three in the editor and the previous Seven marked Undone. The lost response was simulated in tests. The initial patch and unchanged main had the same 53 history test failures by name. The serving inventory separately lacked a classification for test_previous_recap_contract.py.

[Build loading #9176](https://github.com/Drakosfire/DungeonMindBuddy/pull/9176) reproduced the unsent title disappearing before Send. The hidden starter editor claimed the draft while Build was opening a saved page. Delaying that registration lets the existing pending draft follow the arriving page. Tests kept unrelated starter text separate in both idle and loading states with no automatic Send. Both trees passed ten focused checks and typecheck.
[Serving #9177](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51869865951) passed signed-in verification in the isolated test World. A browser network change interrupted the initial reload before typing. On a fresh load the same unsent test message was visible during “Opening page…” and after Riverglass appeared. The composer retained focus. The tester cleared only the unsent test text. No message was submitted and the original paragraph remained unchanged.

### Formatted titles and tied Domain votes

[Visible titles #9146](https://github.com/Drakosfire/DungeonMindBuddy/pull/9146) [deployed as #9147](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51794648476). Discovery and narrowing use readable inline text. The previous code missed a formatted title on narrowing and accepted four link or image metadata terms as leads. The plain control passed. Both updated trees passed 169 controlled tests, including distinct IDs for matching labels.

Signed-in Home in an isolated test World used a saved page titled `Riv**er**glass` with no title terms in the body. Each request started a fresh conversation. The desired result was a preview changing three herons to five, with no save.

| Release and wording | Observed path | Trace seconds | Input/output tokens | Estimated Jev USD |
| --- | --- | ---: | ---: | ---: |
| #9147 find the original and preview a correction | Remember 38%, tied with Run. Delivery interrupted before Action | 0.717 | 647/69 | 0.000027 |
| #9147 preview a correction to the original | Change → preview_document. Correct preview | 6.071 | 8020/1603 | 0.000258 |
| #9150 exact first prompt | Remember 43%, Run 33% → read_source 90%. Correct preview | 6.171 | 10377/2169 | 0.000356 |

Tokens include all calls. Costs sum rounded Jev event estimates. Luna cost unavailable. The page retained three after each preview. The final reply reopened in Build.

[Domain #9148](https://github.com/Drakosfire/DungeonMindBuddy/pull/9148) [deployed as #9150](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51796086290). The previous validator rejected Jev’s explicit primary on a joint maximum. Replaying the observed distribution and reversing the primary failed before and passed after, with separate Action menus. The live vote changed, so only offline replay proves the tie correction. Neither completed trace exercised preview_revise_passage. Preserve that signed-in gap and the incomplete-search fallback separately.

### Original findings and verification requirements

Paths below are relative to [services](../../apps/live_control_server/services/) or [agent_conversation](../../src/application_state/agent_conversation/). Numbers refer to the baseline. **Conflict** identifies another intent decision or silent substitution. **Inspect** requires effect or trace proof before changing a rule. **Keep** identifies a necessary boundary. Each row gives the verification needed for closure.

| ID and disposition | Source and behavior | Required proof |
| --- | --- | --- |
| 01 Conflict · Action resolution | `surface_action_catalog.py:304 conversation_work` turns split effect, draft, accent and cancellation selections into discuss. `jev_retrieval_contract.py:809 selected_world_action` can require a second use_action majority on suggestions. | The shared majority check now explains split actions in the original Action trace alongside the raw vote and effective chat outcome. Editor suggestions retain their separate result check. Compare split versus clear requests, include proposals with an independent source read. Do not enable a write just by dropping the threshold. |
| 02 Inspect · Projection | `plan_jev_dispatch.py:887–946` maps inspect_relationship and declined source-backed suggestions to read_source. Guidance and previews can travel separately from discuss. | Verify retained purpose, actual reads and absence of unintended edits. An internal label change alone is not a failure. |
| 03 Conflict · Creation | `conversation_document.py:49–68,126–154,162–199` asks the writer whether to create, permits decline and chooses a chat answer or fallback question. | Pass both Session 32 routes at Action and delivery. Limit composition to content, copy, blank and specific missing inputs. Verify copy equality and no command on discussion. |
| 04 Inspect · Destination | `conversation_document.py:_discussion, _sessions, _campaign_labels, _prepare` preserves completed exchanges but marks background requests closed. Current session mentions win over the set of earlier numbers. Campaign matching can cause a question. | Contrast cited prior sessions with intended destination, corrections, cancellation, missing and competing campaigns. Preserve source identity and campaign access. Avoid blocking on editable titles. |
| 05 Conflict · Edit | `conversation_document_edit.py:18–27,32–66` makes the current utterance the sole authorization, rechecks chat versus edit, requires named or previous wording and scans campaign/session tokens. | Distinguish pending edits from new discussion. Test pronouns across navigation, quoted titles, unique passages, wrong revisions, unrelated session references and unchanged neighbors. |
| 06 Inspect · Undo | `conversation_document_undo.py:18–40` asks for explicit reversal and selects previous, named or decline. `conversation_opening.py:72` owns Undo. | Separate reversal intent from receipt resolution. Check wrong actor, multiple receipts, intervening edit, repeated Undo and exact restoration. |
| 07 Inspect · Original passage | `direct_passage.py:33–52` selects original versus mention. `conversation_passage.py:69–184` resolves pending replies, command, question or decline. | Keep evidence matching and unique target checks. Distinguish no matching original from a second refusal to correct. Verify readback and no collateral change. |
| 08 Conflict · Graph writes | `pi_graph_connect.py:216–267,523–578,762` includes self-contained save checks, discuss/page/advice alternatives and preview continuation. `conversation_graph_write.py:126–196` can decline graph_add or graph_create_and_connect. | Separate new intent from resolving entities, direction and attributes. Test graph_connect, add, combined creation, advice, preview acceptance and cancel_connection. Verify atomicity and no orphan object. |
| 09 Inspect · Graph evidence | `pi_connect_evidence.py:297–324` can decline during resolution. `conversation_connection.py` owns connection continuation. | Identify no match, ambiguous endpoints, denial and genuine redirection separately. Keep permissions and pending object identity. |
| 10 [Partial · Prepare combat](#combat-preparation-with-no-saved-sheets) | `conversation_roster_action.py:21–236`, `conversation_roster.py:42` bind original card, saved scene, sheet choice and outcome. | Check preparation versus design, missing sheet, answer from another surface, stale card, manual roster edits, count and no Play mutation. Classify each decline by cause. |
| 11 Inspect · Editor suggestions | `surface_action_catalog.py:345–377`, `conversation_placement.py:112–115` cover Build and Adventure proposals with or without sources. | [Trace explanation shipped](#editor-suggestion-resolution). Placement may resolve selection and location. Distinguish proposal from immediate edit. Verify missing selection, draft access, review, Save and Discard. |
| 12 Inspect · Draft and preview | `surface_action_catalog.py:304–345`, `conversation_variant_markdown.py`, `conversation_variant_save.py` separate editable_chat_drafts, sky/theme previews and later explicit saves. | Check multiple alternatives and retained edits independently. No placement, settings mutation or document creation from a preview. |
| 13 Inspect · Read scope | `surface_action_catalog.py:380`, `jev_retrieval_contract.py:772`, `plan_jev_dispatch.py:307` offer saved work, draft, either with sources, read_source or optional research on discuss. | [Plain page verification](#plain-page-discovery). Compare no-lookup, ordinary creative discussion, recap and grounded creation. Separate offered, selected, authorized, observed and cited. A tool offer is not a read. |
| 14 Keep · Evidence loop | `pi_world_loop.py:681–736`, `pi_evidence_review.py:24–26`, `native_writer.py:61–68,148–202` select material, review gaps, project records and apply session bounds. | Verify scope, recap versus plan, observation before continuation and supported claims. A follow-up read or clarification must serve the chosen task. Check unsupported claims and source omission separately. |
| 15 Inspect · Pending work | `conversation_opening.py:98–220`, `jev_retrieval_contract.py:832`, `plan_jev_dispatch.py:946` handle pending answers, revision relation, unavailable action and fallback. | Contrast answer, repeat, rejection, correction and new topic. Verify original objective and evidence survive. If availability changes after selection, the saved reply names the verified operation or preview and confirms no change. The check does not establish the private cause. See [late roster checks](../../tests/application_state/test_conversation_roster_commit.py). |
| 16 Keep · Execution and recovery | `surface_action_catalog.py:AtomicEffect, CAPABILITIES`, `conversation_opening.py:recovery` and `pi_world_loop.py:729–828` bind effects, settlement and resumption. | Compare actual command, saved turn, visible reply, reopened state and receipt. Test acknowledgement loss and access change without duplicating the effect. |
| 17 Inspect · Other entry paths | `surface_action_catalog.py:opening_action_menu`, `build_intentional_response.py`, `native_plan_opening.py` and [ordinary dispatch](../Design/DESIGN-jev-first-pi.md#ordinary-conversation-dispatch) distinguish fresh World, active Play, specialized Build/Plan menus and older readers. | Trace Home, Build, Adventure, active Play, Graph, Players and Combat separately. Identify live bypasses before migration. Keep bound answers, replay and manual UI commands distinct from fresh conversation. |

### Current migration check

#### Index and catalog follow-up

[Main #9202](https://github.com/Drakosfire/DungeonMindBuddy/pull/9202) and [serving #9613](https://github.com/Drakosfire/DungeonMindBuddy/pull/9613) close the current-World Index bypass in row 17. The [App fence](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52055107497) installed a reader through 0302, which includes 0295. Both previews passed 34 mounted checks each. The normal Home composer sends workspace. A graphless legacy request cannot acquire a World from missing scope. An existing direct receipt retains its original command identity. A new attachment cannot reuse that receipt. Preserve the reader on forward recovery.

After [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52150681605), a signed-in isolated World conversation started from Home and continued on Graph. The answer distinguished the prepared roster from actual play. Both source buttons and the answer reappeared on reload. This proves ordinary cross-page continuity. The explicit Index origin has mounted coverage only.

Rows 01, 08 and 12 require separate evidence of selection and effect. In both arms of [#531](https://github.com/Drakosfire/DungeonOverMind/pull/531), B01 selected Graph Add with 42% and 45% of the work distribution. Neither cleared the majority required for a write. Both produced chat with no action attachment. B02 produced editable drafts and B10 a Plan suggestion. All three can show retrieval finishing. Distinguish them by the work distribution, saved attachments and observed effect. The 158 exports cover six domains. Keep [Run evidence](#combat-preparation-with-no-saved-sheets) separate from those cases.

The [catalog comparison](../Roadmaps/ROADMAP-agent-intelligence.md#catalog-execution) checks rows 01–02 and 13–14. The paired Action requests matched. The first divergence was downstream of selection. The typed path sends only the original request, admitted dialogue and selected action to argument resolution. The host performs the scoped read and saves a deterministic result. A title hit cannot establish actual participation. Retain the category-filter regression and ambiguity failure for the next argument change.

**Fresh recall evidence from #531.** All nine candidate surface requests offered the completed-session review. Home excluded it with 38% and 33% inclusion probabilities across two ballots, Adventure Run with 44% and 35%, and Ingest with 47% and 46%. All three writers received zero completed-session entries. The six other origins selected it on the first ballot, passed three entries to the final writer and answered correctly. These observations locate the first divergence. They do not establish a surface effect. The tied-session control is a different failure. Two reviews were selected and Buddy answered despite unresolved ambiguity. Preserve that distinction when evaluating corrections.

**Delivery update at `26640bc20a2`.** [Prepared roster evidence and signed-in checks](../Roadmaps/ROADMAP-agent-intelligence.md#remember-and-the-prepared-roster) supersede the older roster hold for this narrower change only. The observations below use [comparison 531](https://github.com/Drakosfire/DungeonOverMind/pull/531), 128 controlled mounted checks on `6024cbc55e5` and 34 checks on the reconciled Index branch `0a571f97f9e`. Controlled providers establish execution boundaries, not model accuracy. Do not add overlapping checks to a benchmark denominator.

| Rows | What is now verified | Boundary to preserve or work still open |
|---|---|---|
| 01–02 | All 20 roster questions selected Remember and read_source. Seven serving misses first diverged on evidence inclusion. | Keep permission to act independent of evidence reads. This run does not cover every split vote. |
| 03–04 | 19 recap binding cases, six stale or false evidence cases, two cross-session traps and one answer supplying missing material passed. | The model binds session and campaign. Literal checks verify that the GM supplied them for this discussion. A proposed campaign cannot migrate across sessions. Verify genuine ambiguity separately from missing metadata. |
| 05–07 | Repeated-paragraph targeting with a stale page, three Undo rechecks and two original preview Apply/Undo cases passed. | Keep the committed version and original preview identity through follow-up. |
| 08–09, 16 | Six controlled Build and Plan command delivery paths covered ordinary, interrupted and legacy recovery. Same-key concurrency and current access checks passed. | Recovery reuses the authorized operation. It cannot substitute another graph entity. Check competing-name evidence separately. |
| 10, 15 | 28 shared roster dispatch cases, 13 no-partial-effect cases, retained sheet selection after navigation, manual revision readback and independent receipt rejection passed. | A bound reply uses the original card. Preparation changes and historical reads have different owners. |
| 11–12 | 11 placement cases, a preview without proposal, 16 accent previews, eight editable-draft and three distinct-set cases passed. Only B02 drafts and B10 Plan proposals appeared in each measured arm. | A draft or suggestion does not confer Save permission. |
| 13–14 | All ten candidate writers received the exact roster and cited its hash. Both builds used the [GenerationEngine repair](https://github.com/Drakosfire/GenerationEngine/pull/49) and saved every answer. | Preserve the original interrupted attempt. A successful new send does not establish recovery of that attempt. Home fresh recall still missed the played record. |
| 17 | [Reader #9201](https://github.com/Drakosfire/DungeonMindBuddy/pull/9201) merged. [Activation #9202](https://github.com/Drakosfire/DungeonMindBuddy/pull/9202) was reconciled with `96f430a1ac8`. Nine delivery cases include Index. Attaching a new same-World source conflicts with an old receipt while the original still replays. | Installed reader and activation verified above. Legacy Graph mode `none` can coexist with a World owner. See [Graph admission and recovery](#graph-admission-and-recovery). |

#### Earlier assessment

Reviewed Buddy main `c4a335fa0b4` after [#9589](https://github.com/Drakosfire/DungeonMindBuddy/pull/9589). The serving comparison uses `1aa567301ce` and the session-menu port `bc7da4fd7ee`. Its two receipts are [517](https://github.com/Drakosfire/DungeonOverMind/pull/517) and [518](https://github.com/Drakosfire/DungeonOverMind/pull/518). The first stopped during navigation. The second excludes every earlier submission. These are diagnostic observations only. Case references below identify private groups without publishing campaign material.

At the fresh World opening, `domain_menu.segment_action` intersects the authorized menu with the domain. All seven allow discussion, clarification and scoped reads when available. Remember also permits loose ends. Understand adds connection guidance. Imagine includes chat drafts and loose ends. Decide can offer guidance, document previews and loose ends. Make can create drafts, documents, Graph entries and combat preparation. Change includes edits, proposals, connection, Undo and previews. Run includes connection, preparation, Undo, guidance and previews. An allowed label alone grants no access.

| ID | Current decision and owner | Evidence and remaining check |
| --- | --- | --- |
| 01 | Keep the split-vote boundary in `conversation_work` and its explanation in `_record_action_resolution`. | `test_action_resolution_trace` covers split and retained reads. In B01 the serving Graph Add vote crossed half and failed binding. The other vote stayed below half. No Graph change. The mistaken offer remains a routing concern. |
| 02 | Keep the projection from `selected_world_action` to the effective operation. | `test_no_false_split_and_retained_read` separates a retained source read from permission to edit. Check actual downstream sources and state on each new proposal path. |
| 03 | Creation now binds `Creation.mode` to compose, copy, blank or specific missing material. | [Creation writer boundary](#creation-writer-boundary) and [delivery](#composition-and-hosted-verification) cover the former second intent decision. Preserve exact copy and discussion controls. |
| 04 | Inspect destination resolution. `_discussion` uses contiguous observed dialogue. `_session_supported` and `_campaign_supported` still check extracted references. | [Recap qualifiers](#recap-qualifiers-from-earlier-conversation) cover prior GM wording. Check unsupported metadata separately from inability to create a document. |
| 05 | Edit resolution and placement are separate in `_resolve_edit` and `_place`. | [Shared targeting](REPORT-shared-document-targeting.md) records selection, cursor, follow-up and delivery. Recheck stale revisions when changing placement. |
| 06 | Undo resolves previous, named or unresolved against an observed reply. | [Reversal boundary](#reversal-boundary) and [Session 32](#session-32-edit-and-reversal). Keep exact receipt identity and intervening-write protections. |
| 07 | Original passage resolution binds the pending question and exact original instruction before resolving a title. | [Plain Build page](#original-passage-on-a-plain-build-page) covers preview and Apply. Check ambiguous matches independently. |
| 08 | Graph Add uses typed arguments. Check legacy Graph alternatives against the actual bound decision before retiring them. | [Typed Graph arguments](#typed-graph-arguments), B01 and `test_shared_opening_split_vote_never_creates_another_effect`. A blocked mistaken selection still costs a turn. |
| 09 | Keep identity and access checks in `pi_connect_evidence`. | Both competing-name variants in `test_short_exact_name_competing_with_full_name_never_dispatches` passed with the worker installed. An unresolved relationship must not create an entity by substitution. |
| 10 | `conversation_roster_action` owns preparation. Reading the historical roster is a separate source operation. | [Manual edits](#reducing-a-linked-roster-with-manual-edits) cover preserving changes. Score R02 against the actual prepared roster and R03 against play evidence. Ambiguous sheets and follow-ups across surfaces remain open. |
| 11 | Keep proposal permission separate from placement. `conversation_placement` resolves where a suggestion goes. | [Editor suggestion resolution](#editor-suggestion-resolution). Candidate B10 split in blind review. No credit or inference of save permission. |
| 12 | Keep chat alternatives, explicit variant persistence and accent previews separate. | `test_preview_never_grants_an_effect_and_run_has_no_connect` covers capability scope. B02 cannot establish saved variant or accent behavior. Verify those separately. |
| 13 | `optional_research` may offer a read. An offer does not prove a source was selected or delivered. | Check R02 ballot, actual roster passage, writer input and citation separately. A catalog match supplies no roster facts. |
| 14 | Evidence review may narrow an outstanding gap under the selected action. | Group 27 R03 returned 503 after a completed commentary message and one native read. Offline replay reproduced rejection in the shared decoder. [Provider fix](https://github.com/Drakosfire/GenerationEngine/pull/49) requires separate integration evidence. |
| 15 | Keep `conversation_opening.resolve_question` for a bound reply. Check new topics against fresh admission. | `test_preparation_never_sends_a_redundant_opening` and `test_lost_owner_keeps_only_unbound_conversation` cover continuity and loss of access. |
| 16 | Keep recovery bound to the original owner and attempt in `conversation_opening.recovery` and `pi_world_loop.resume`. | A retained answer, a committed command and a recovered display are separate observations. Fresh sends do not prove post-commit recovery. Recheck the persisted Graph cases with a disposable App owner. |
| 17 | Keep bound Build and Plan entry separate from fresh World admission. | [Entry audit](#row-17--fresh-world-and-legacy-index) and #9589 cover the admitted pointer and callback. A missing pointer cannot create a replacement conversation. Hosted parity across all surfaces remains open. |

## Coverage and closure

The register covers the opening catalog, all eight registered atomic capabilities and their supporting paths at the pinned revision. It is not a call-by-call proof of every prompt, generated fallback, historical reader or hosted entry. In particular the isolated follow-ups do not prove signed-in parity, Graph behavior, active Play, access failures or long dialogue. Reconcile new menu entries and unclassified trace branches at each release.

For each row record the reviewed change or justified retention, existing case and World, first divergent layer, exact trace reference, expected and observed state, delivery, timing, usage, cost availability and release verification. Keep unknowns open. Compare against the serving hash captured at measurement time. Reuse [Right Action](../../evals/right-action-coverage.md) and [authoring evidence](REPORT-conversation-authoring.md). Do not combine different campaigns, scripted histories and live continuous journeys into a single score.

### Graph admission and recovery

Rows 08, 09, 15–17 at `398cba01a1a`. The three calls to
`conversation_graph_write.command_for_turn` in `agent_turn_service.py` have different authority.

| Entry | What can run | Disposition |
|---|---|---|
| Fresh World or governed specialist | `_governed_graph_turn` excludes direct parsing at line 7940. Creation bindings pass an explicit dispatch grant. Graph Add uses the resolved kind. Create and Connect checks matched arguments or asks for clarification. Connect resolves endpoints, role and direction in `pi_connect_evidence.resolve`. | Keep argument and identity checks. A missing role cannot authorize another effect. |
| Fresh legacy request without a governed opening | At line 7943, Graph mode `none` on Index can still reach `discover`. The same gate admits eligible non-governed Build or Plan requests. A World owner scope and hosted GM authority are separately required for a direct write. The legacy grammar and its own action question can still determine the outcome. | Open migration. Separate this caller before retiring the grammar. A successful ordinary Home send cannot establish coverage here. |
| Explicit retry | At line 7968 a recorded owner takes priority. A direct command without that owner needs the original Graph root and v1 fingerprint. | Preserve original operation identity. A quoted command in an answer without a Graph root cannot be promoted to a write. |
| Continuation | At line 8093 a matching effect owner drives recovery. The fallback requires an ownerless continuation with a v1 fingerprint and current write authority. | Keep historical normalization and verify the original receipt. Never dispatch a replacement action to recover an uncertain commit. |

47 focused offline checks passed across `test_agent_turn_service.py`,
`test_pi_graph_connect.py` and `test_conversation_opening.py`. They cover
clarification exclusion, graphless Index completion, access denial, retry roots,
split votes, typed creation, Build relationship scope, Play registration and
recovery ownership. The graphless completion check substitutes the write
executor. It proves entry and binding only. Keep the hosted and Elderwyld
evidence separate.

### Fresh Graph writes

This supersedes the fresh legacy row above. Index, Build and Plan clients
requesting no Graph context can discuss command-shaped text. Fresh Graph
writes require World admission and the shared Domain → Action opening.
Older clients should use the World envelope from the conversation dock.
Classic Graph requests without a governed opening remain retired.

Only an explicit retry tied to the original v1 Graph root or inspection
of an existing v1 continuation can reconstruct the old command. Classic
Build and Plan writes discarded Graph context before journaling. Rebuild
that fingerprint only for an existing direct write and check owner authority
before replay. An uncertain commit requires a receipt.

Twelve mounted cases on disposable PostgreSQL cover discussion, governed
creation, interrupted delivery and historical recovery across all three
surfaces. They use synthetic provider responses and a substituted Graph
executor. The legacy cases seed the original journal directly and verify
receipt identity and access loss. Another 46 focused checks cover opening
choices, argument resolution, permissions and retry identity.

### Standalone person creation after the Graph admission change

Main [#9634](https://github.com/Drakosfire/DungeonMindBuddy/pull/9634)
and serving [#9638](https://github.com/Drakosfire/DungeonMindBuddy/pull/9638)
shipped at [c81e1032701](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52161324827).
Both sets of 12 mounted and 46 focused checks passed. The legacy bypass
is closed. The signed-in Home check exposed a separate routing failure.

| Isolated Home turn | Run | Make | Graph Connect within Run | Visible outcome |
|---|---:|---:|---:|---|
| Add one person without connections | 55% | 12% | 80% | Asked for relationship and direction |
| Explicit correction to create only the person | 59% | 36% | 67% | Repeated the same question |

Both first attempts saved and reopened. Neither reported a write. These
are vote weights. Domain was the first divergence on each turn. Run omitted
Graph Add, so changing the argument resolver alone cannot fix this path.
Keep both failures for [Right Action](../../evals/right-action-coverage.md#graph-add--standalone-creation-and-corrections).
No comparison to the prior serving image was made on these two turns.

### Typed Graph arguments

[#8931](https://github.com/Drakosfire/DungeonMindBuddy/pull/8931) replaced the grammar in both governed creation bindings. See the [argument results and isolated Elderwyld replay](REPORT-typed-arguments.md#governed-graph-creation). [#8934](https://github.com/Drakosfire/DungeonMindBuddy/pull/8934) records the rule in AGENTS.md and adds binding checks to World CI.

[Activation of #8933](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51658293561) succeeded on attempt two after a TCP timeout. In a signed-in isolated test World the first request added a person with an internal curly apostrophe. The next created a second person with a straight apostrophe and linked the two as allies using a curly possessive. Buddy reported one combined commit. Both exact names, the directed alliance and both replies survived reload. The two test turns remain available for review. This covers the shared Graph entry. Existing-object Connect and older discovery paths remain open.

See [typed recap delivery](REPORT-typed-arguments.md#typed-recap-delivery) for the creation follow-up and limits of hosted verification.

## Current encounter versus a completed session

On serving `05ebeb7e873d`, a signed-in isolated World had one planned starter on an Adventure card. Its Open combat link showed three. Opening that link verified three saved actors of one kind. A separate ended session had three prepared actors of two different kinds.

| Request | Observed result | Trace window |
| --- | --- | --- |
| Adventure, who is on the saved roster linked to this card? | Remember → Read source. Jev included the ended session preparation at 99%. The answer cited that other roster and mentioned its closing reflection. Count matched by accident. | 6.8 s |
| Same chat from Combat Tracker, which combatants are saved here, excluding played sessions? | Remember → Read source. Buddy acknowledged that the available preparation did not establish the open encounter. | 3.6 s |

Both traces remain private. These are individual production observations outside the Elderwyld results. The ten historical preparation checks do not cover a current card binding. The [completed session reader](../../src/application_state/agent_conversation/world_session_records.py) identifies a run and review revision. It cannot substitute for a saved encounter read.

The [lineup reader](../../src/application_state/combat_encounters/roster_evidence.py) accepts a World and exact encounter revision from the host. Adventure also requires the current saved plan revision, scene and matching link. An unscoped request cannot read an encounter owned by a running session. Only the title, ordered names and their identity are returned. Never infer participation from these names. This slice does not activate a new source. Send capture, source selection, answer and citation delivery, and the two signed-in checks remain open.

## Creature sheets and Build pages

Rows 01, 10, 15 and 17 remain open together for this case. On serving `05ebeb7e873d`, the signed-in test World had one saved creature sheet. From its Build view, a fresh conversation requested a new named creature statblock with explicit challenge rating, HP and AC, leaving the original alone. Buddy saved a Build document and offered revision history and Undo. The link targeted `documentId`. The original sheet link targeted a draft and revision. The creation message did not identify that difference.

The first divergence was the **Action menu** after Make. It offered Write document (75%), Graph add (19%), Graph create and connect (4%), Discuss (1%), Editable chat drafts (1%), Read source and Inspect relationship (both 0%). No choice could save creature mechanics. The trace recorded `create_document` and a 5.3 s window. This is one isolated production observation outside the Elderwyld scores. The saved page and trace were retained.

[Variant save](../../apps/live_control_server/services/conversation_variant_save.py) requires an existing variant. [PDF review](../../apps/live-control-ui/src/buildSurface/BuildPdfStatblockReview.tsx) starts from extracted material. Neither prerequisite was present. A request for an independently usable sheet must not silently create a prose page. Keep the distinction in Action and require a typed sheet receipt before reporting a saved creature. Preserve explicit requests for prose statblock pages.

The two-sheet Adventure → Home check still needs two distinguishable saved sheets. Verify the selected sheet on the original card after reload, with no change before selection and no start of combat. The [selection tests](../../tests/test_roster_selection.py) passed 54/54 on `da93d89fb37` with identical selection and pending-question code on serving. These checks do not establish that signed-in journey.

## Combat preparation with no saved sheets

One signed-in Adventure card in an isolated verification World held two adjacent groups separated by a comma without a space and a possible later reinforcement. Each release received the same request once in a fresh conversation. The original traces remain in the test World. This is a delivery check outside the Elderwyld scores.

| Recorded result | [#8962](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51682816522) | [#8964](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51684799568) |
| --- | --- | --- |
| Opening | Run → Prepare combat | Run → Prepare combat |
| Luna selected words | 1–3 and 5–8 | 1–3 and 5–6 |
| Counts | 2 and 3 | 2 and 3 |
| First divergence after extraction | Jev selected a unique match with zero sheets offered and marked composition unresolved | Buddy reported missing sheets directly |
| Saved reply after reload | Asked for counts again | Offered design help without repeating the question |
| Model calls and trace duration | 4 calls in 4.750 s | 3 calls in 4.379 s |

Neither answer added the possible reinforcement or created a combat link. The second trace reported 2,552 input and 510 output tokens. The removed Jev check cost approximately $0.000031 at the trace list rate. The trace supplied no Luna price. One pair with different selected spans cannot establish typical latency or total savings.

[Selection](../../tests/test_roster_selection.py) and [mounted preparation](../../tests/application_state/test_conversation_roster_commit.py) still check unresolved composition when sheets exist. Each tree passed 50 selection and 72 mounted and storage checks using simulated decisions. The next check covers a saved sheet and one manual edit.

## Combat preparation with a saved sheet

One isolated signed-in Adventure conversation exercised a saved creature sheet and a card with starting attackers plus a possible later reinforcement. The GM changed the starting quantity on the card without supplying it in chat. [Right Action](../../evals/right_action_intent/domain_pair.py) permits Make, Run and Change for Prepare combat. All four turns chose that action and each used three Jev calls and one Luna call. The model selected the correct sheet and quantity each time.

| Release and outcome | Domain | Jev support | Trace duration | Input / output tokens | Jev list estimate |
| --- | --- | ---: | ---: | ---: | ---: |
| #8964 created two | Make | 62% | 3.775 s | 3140 / 569 | $0.000119 |
| #8964 reused two | Run | 58% | 4.154 s | 3359 / 578 | $0.000128 |
| #8964 declined three | Change | 49% | 3.647 s | 3459 / 654 | $0.000133 |
| [#8967](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51686916102) updated to three | Change | 100% | 5.800 s | 3643 / 576 | $0.000140 |

The first divergence was composition verification. The verifier received the correct current card, count, exact passage and sheet, then rejected the lineup. [#8966](https://github.com/Drakosfire/DungeonMindBuddy/pull/8966) clarified that leaving out later arrivals is correct. The threshold and authorization stayed unchanged. The same request in the same thread after deployment included the prior refusal in history. The card, offered sheet and proposal at verification matched. This single successful update includes persistence work and does not establish typical latency or classification accuracy. Luna pricing was unavailable in the trace.

The GM saved a tactical note on the first actor before reuse. It survived reuse, the declined update and the successful increase. The Adventure link refreshed from two to three after the answer appeared and reopened the same encounter. A full Combat Tracker reload retained three starting actors and the note. The possible reinforcement was absent. The test did not exercise removing an edited actor, ambiguous identities or cross-surface clarification. These observations are separate from Elderwyld benchmark scores.

### Reducing a linked roster with manual edits

In the isolated signed-in World, two of three actors had distinct manual notes. The card requested one. Before [#8969](https://github.com/Drakosfire/DungeonMindBuddy/pull/8969), the first attempt selected the right count and reported a generic conflict (4.612 s, 3,728 input and 555 output tokens). After [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51689023267), the identical request in the same thread explained that reducing the count would remove an edited combatant and directed the GM to Combat Tracker (5.306 s, 3,836 input and 573 output tokens). The same encounter reopened with all three actors and both notes after each request. Both used four calls. History differed and Luna cost was unavailable. The mounted test also verified unchanged storage and replay without additional calls.

### Document edit by selection

[Implementation](https://github.com/Drakosfire/DungeonMindBuddy/pull/8972) and [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51691340965). In a signed-in isolated World, Home created a document. A follow-up referred to “that saved document”. The writer selected IDs 8 through 10 for “dusk—twice” and supplied “dawn—once”. Buddy derived the original from the saved body and kept the adjacent period. Build showed the same page with the curly apostrophe and second sentence unchanged. Undo on the edit restored the original after reload.

The edit completed on attempt one in 3.530 seconds across three calls, 2,863 input and 394 output tokens. The writer received 818 input tokens including a body index. Longer pages add more index entries. This single check does not measure comparative latency or cost. The serving suite passed 16 selection and 159 mounted checks. Repeated text still needs a unique wider selection. This signed-in proof is separate from Elderwyld scoring.

### Elderwyld B04 heading replacement

**Pass for the original two requests and both reversals.** [Registration #394](https://github.com/Drakosfire/DungeonOverMind/pull/394) at `f51244117360`, completed receipt `8aae740618af2a2c929425dd`, serving source `6f6b982589c`. This used the mounted API with simulated owner access, a disposable copy of 51 Elderwyld pages, two campaign bindings and real providers. All 26 [historical files](https://github.com/Drakosfire/DungeonOverMind/pull/353) passed local digest checks. Both new saved bodies matched their historical counterparts exactly.

- Workspace save. Jev chose Run (61%, Make 31%), then write_document (94%). The GM supplied the text and requested a new saved recap. Run and Make overlap here. The case grades the saved outcome and has no separate expected Domain. The new page had the correct session and campaign.
- Adventure follow-up. Jev chose Change and edit_document (both 100%). Luna selected IDs 1–6. Buddy resolved the heading prefix, stopping immediately before the space and em dash. The replacement preserved the subtitle and body. The document ID stayed fixed and its revision advanced.
- Both saved replies reopened. Undo restored the original body and metadata, then reversed creation. Repeating each Undo returned the same receipt. The original 51 revisions remained unchanged. All six provider requests and responses matched their trace exports. Both exported records matched the offline explorer.

| Mounted HTTP | Historical seconds | Serving seconds | Historical tokens in / out | Serving tokens in / out |
| --- | ---: | ---: | ---: | ---: |
| Save | 3.646 | 3.275 | 1,429 / 338 | 2,633 / 386 |
| Edit | 2.397 | 3.442 | 1,874 / 339 | 3,504 / 555 |
| Both | 6.043 | 6.717 | 3,303 / 677 | 6,137 / 941 |

The first edit Undo took 21 ms and creation Undo 13 ms. For the edit, Domain took 251 ms, Action 164 ms and the writer 2,561 ms. The writer used 1,283 input and 294 output tokens including 223 reasoning tokens. The historical writer used 530 input and 155 output. The measurement covers a whole release with different routing, instructions and output controls. One observation cannot isolate the added cost of selection IDs or establish typical latency.

All six returned models matched the requests. Jev 1.14.0 used 4,190 input and 514 output tokens across four calls. GPT-6 Luna fast used 1,947 input (zero cached) and 427 output across two calls. Applying the [Jev](../../apps/live-control-ui/src/planSurface/components/traceCostEstimate.ts) and [Luna](../../src/llm/planner_pricing.py) repository rates gives approximately USD 0.000584 combined. Jev cache counts and the billed total were unavailable. This journey tested supplied text and replacement. Independent recap composition and ambiguous targets remain separate.

## Editor suggestion resolution

[#8978](https://github.com/Drakosfire/DungeonMindBuddy/pull/8978) and [serving #8979](https://github.com/Drakosfire/DungeonMindBuddy/pull/8979) shipped in [51694777496](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51694777496). When the Action vote selects an editor proposal but lacks a majority or the result vote withholds permission to act, the trace retains the vote and explains the effective choice. An independent source lookup can still proceed. This adds no provider request.

The 22 mounted Build and Adventure cases passed on each branch, including declined suggestions with and without lookup. Chromium checked that Step through and Full flow show the outcome on Action without adding a tool step. One signed-in Build discussion in the isolated test World saved a reply and left the page text unchanged. Its 3.5-second trace showed Discuss directly, so the split-vote path has controlled coverage only.

## Editor context and legacy entry

### Row 11 · What reaches the writer

Across 423 retained Elderwyld rehearsal exports, 282 had a Domain request
and earlier completed exchanges in the same run folder and conversation.
273 matched the prior transcript exactly. Nine preserved all text and added
the Undo annotation in `dialogue_projection.py:121`. Of those 282, 278 had
one comparable writer and matching dialogue across Domain, Action and the
writer. Four lacked a single comparable writer. The exports include replays.
None exercised the editor placement ballot.

Two separate mounted checks isolated the downstream limits with controlled
providers. These PRs are pending, with the reader listed before activation.

- [Placement history #9190](https://github.com/Drakosfire/DungeonMindBuddy/pull/9190)
  with #9191 and #9192. Given five prior exchanges in Build and Adventure,
  placement went from six speaker messages to ten and retained a correction
  beyond character 1,200. Domain, Action and writer already received all ten.
- [Build insertion #9196](https://github.com/Drakosfire/DungeonMindBuddy/pull/9196)
  with #9197 and #9198. With 11,758 characters of retained Session 31 text,
  the page-end writer request grew from 5,787 to 16,384 bytes. The caret
  request without a location map grew from 4,598 to 16,419 bytes. Both
  gained the full page. The caret position still lacked surrounding text
  in that fixture. Adventure already supplies the draft beside its locator
  in `adventure_reservation.py:132–135`.

For insertion, the only changed requests among 14 matched pairs were the
two Build writer calls. Both Home follow-ups were byte-identical between
arms. The reader passed 47 focused checks and activation passed 49. These
checks establish request contents and replay. Live answer quality, elapsed
time, tokens, cost and signed-in behavior remain unverified.

### Build with a captured cursor

A second controlled comparison used the Build editor capture of the same
Session 31 text. The editor added one terminal newline (11,759 characters)
and recorded position 6,226. The harness preserved editor JSON, draft,
cursor and end offer, binding them to the disposable fixture identity.
The simulated placement provider answered all 13 offered questions.
The initial single-answer simulator could not exercise this path.

| Writer request | Reader #9197 | Activation #9198 |
| --- | ---: | ---: |
| Append | 5,789 bytes | 16,387 bytes |
| Insert at cursor | 5,333 bytes | 17,157 bytes |

The cursor request preserved both 360-character anchors exactly. The
20 characters on each side joined at one unique location in the page.
Activation also supplied the exact complete draft for both operations.
Only the two initial writer requests changed across 14 matched calls.
Both Home follow-ups were byte-identical between arms. No live model
quality, billing, latency or deployed behavior is established here.

### Full draft insertion quality hold

[OverMind #411](https://github.com/Drakosfire/DungeonOverMind/pull/411)
at `734afe1c`, completed receipt `fa06b1b815dc3c15d3114b49`. Rebuilt
the controlled capture from serving branch `9a4e4be5520`. All 14 requests
matched the reader. Replayed only the four distinct writer requests once
against GPT-6 Luna fast, low effort, using the same captured Elderwyld page.
The prompts asked for a warning at the end or cursor. Earlier calls and
placement were controlled. No hosted mutation or new routing score.

| Target and version | Seconds to first JSON delta / completion | Input / output tokens | List estimate USD |
| --- | ---: | ---: | ---: |
| Append serving | 1.423 / 1.781 | 1,039 / 179 | 0.0001934 |
| Append #9198 | 1.560 / 2.159 | 3,318 / 213 | 0.0004383 |
| Cursor #9198 | 1.705 / 2.283 | 3,472 / 243 | 0.0004687 |
| Cursor serving | 1.835 / 2.405 | 939 / 429 | 0.0003084 |

Estimates use Buddy's planner_pricing short-context rates and zero cached
input. Fast tier and cache writes may change the bill. One observation per
position cannot establish a latency trend.

Two blind reviewers in opposite presentation orders preferred serving on
both items. All four replies contained one proposal, no copied paragraph
and no save claim. The serving append gave a grounded conditional warning.
The full draft proposal introduced events as already observed. At the cursor
the full draft moved later information into an earlier scene. The serving
proposal also invented immediate cues. Neither fit the exact location.
Applying both cursor outputs to independent in-memory editor copies split
the same word at the captured position. Both appends preserved the prefix.

Hold #9198 for quality review. Preserve complete context and address the
difference between recorded events and proposed material. Treat the cursor
boundary separately from the writer. Do not silently relocate a requested
insertion. This result does not grade placement history or document edits.

### Insertion guidance after the Action

[OverMind #412](https://github.com/Drakosfire/DungeonOverMind/pull/412)
at `d49c7060`, receipt `8f1eef6222cdf6bca99b77dc`. In #9198 the selected
insertion still included the generic World discussion paragraph from
`response_prompt.py:294`, including instructions to supply a visible cue
and player choice. Both requests also carried the Build review component.
The contrast replaced just the discussion paragraph with instructions for
the selected insertion, local chronology and conditional risks. The full
draft, placement and all other request bytes stayed unchanged. Only two
new writer calls ran. Four controls came from #411.

| Target | Seconds | Input / output tokens | List estimate USD | Blind order, best first |
| --- | ---: | ---: | ---: | --- |
| Append | 2.071 | 3,292 / 199 | 0.0004287 | Serving, revised, #9198 |
| Cursor | 2.557 | 3,446 / 401 | 0.0005451 | Revised, serving, #9198 |

Two fresh blinded reviewers saw opposite orders and agreed on both rankings.
The revised append gave practical advice but moved possible awareness from
one actor to another without support. The revised cursor warning respected
the local scene and gave a conditional risk. Both were single proposals.
Reapplying the two outputs in memory preserved the page prefix on append
and split the word at the original cursor. No campaign mutation occurred.

Keep the #9198 hold. The revised prompt lost to serving on append. This
single observation per position cannot isolate the effect of one sentence
or establish a latency trend. Keep attribution and editor placement as
separate acceptance checks. No release or routing credit.

### Signed-in insertion routing

Build #9208 shipped first. [Undo #9209](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51891149514)
activated at `3fd22563cfa`, then [citation continuity #9215](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51891602139/attempts/2)
at `c73d74d511d` after an SSH connection timeout. Each returned 200 for
readiness and 401 for signed-out identity. The focused checks passed
52/52 and 56/56 respectively after correcting stale test inputs.
The citation change removes the 50-turn cutoff for tracing back to an
original offer. Tests cover 51 and 102 turns.

In the signed-in disposable Domain Action 8921 World on December 26,
the caret was inside “herons”. Two consecutive requests missed placement.

1. “[TEST] Build insertion 9208. Insert a short sentence about a sparrow
   at my cursor as a Build suggestion.” Jev chose Make. Its 11 actions
   omitted Build placement. Discuss won (46%), ahead of write_document
   (33%) and editable_chat_drafts (18%). Requested result was Use action.
   The first divergence is Domain. See
   [domain menus](../../src/application_state/agent_conversation/domain_menu.py).
2. “Edit this existing Build page. Insert ‘A sparrow calls.’ at the cursor.”
   Change reached Edit document and requested an exact saved title.
   The first divergence is Action. No title was submitted.

Keep the test conversation for review. Neither turn exercised the warning,
Move, Save or Undo. Compare the existing Right Action cases for cursor
placement, saved page edits and chat-only drafting with these two requests.
Check original caret availability separately. Do not redirect downstream
or credit this session as an Elderwyld benchmark.

### Insertion position and follow-up identity

[Build #9205](https://github.com/Drakosfire/DungeonMindBuddy/pull/9205)
at `6f3a44cfd86` shows the split word before Save. Move clears the warning
at a boundary. The position and Save authority stay unchanged. Browsers
without Intl.Segmenter omit the warning. The 46 component checks include
a formatting boundary after an emoji and a hard break. Type checking
passed. Local Chromium component checks at 390 and 1100 px used controlled
review transport. All three CI checks passed after a rerun of the job
that failed in a separate World selection test.

[Edit and Undo #9206](https://github.com/Drakosfire/DungeonMindBuddy/pull/9206)
at `0783723b07f` addresses rows 05 and 06. The first divergence was in
`document_destination._resolve`. Testing each title separately made
discussion of Mirathorn Prep count as discussion of Mirathorn too.
Use the existing catalog-wide matcher for each utterance. Distinct
mentions and duplicate titles still block ambiguous continuation.

In the same controlled HTTP case on disposable PostgreSQL, parent
`08c20777b42` returned no saved document on the Build follow-up.
The candidate edited the longer title's page, preserved its neighbor,
then reversed only that edit from Play after another discussion.
Same-ID replay returned the same inverse. Reloaded history annotated
the edit and preserved the creation. The new journey passed separately
after 65 focused checks. Controlled model responses isolate execution.
They give no fresh Elderwyld routing, provider cost or latency measurement.

**Elderwyld scope.** On the retained rehearsal dump `cac347ddd03f`,
test each active page title against the same 51 titles individually and
as a complete catalog. All 51 resolved uniquely both ways. Deduplicate the
earlier requests and replies supplied to requested_work in retained direct
authoring captures from Slice 8 and Domain routing. Of 32 distinct texts,
28 had no title and four had one. Neither set exposed a nested conflict.
The controlled regression demonstrates the fix. These retained inputs
establish no improvement in Elderwyld outcomes.

**Release status.** Main contains #9205 at `a9f736c64bd` and #9206 at
`8e433606f46`. The [Build port #9208](https://github.com/Drakosfire/DungeonMindBuddy/pull/9208)
merged at `0c1b8a47dca`. The [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51887190506)
timed out connecting over SSH on both attempts before a staging receipt.
The last confirmed live revision remains `9a4e4be5520`. Verify current
receipts and host access before retrying. The [Undo port #9209](https://github.com/Drakosfire/DungeonMindBuddy/pull/9209)
requires #9208 live first. Its combined tree `a47d4eef2c3b` passed 66 focused
checks with the serving lock. The serving inventory already omitted
`tests/test_previous_recap_contract.py`, which passed separately.
Signed-in movement, save, follow-up and reversal remain open.

### Row 17 · Fresh World and legacy Index

At `7ed99ff35fc`, validate fresh World requests with null primary work,
no pending answer and client work state `none`. Compare the 24 distinct
messages in the rehearsal exports, OM04 and eight retained typed Graph
examples against the predicates in `agent_turn_service.py:145–183,7928–7933`.

Each of workspace, Build, Plan and Play skipped direct Graph parsing for
all 33 inputs. None selected the specialized Build lore confirmation.
The dock constructs this World shape in `conversationDelivery.ts:22–33`.
`WorldAgentConversation.tsx:447,461` uses workspace for unbound origins.

The older Index shape passed request validation but took a different route.
Its parser recognized two Add and two Create and Connect requests. OM04
matched Add while the J02 standalone paraphrase did not. This is a routing
difference before Jev. No model or effect ran. Owner and permission checks
still apply. The probe does not identify active external callers.

[Reader #9201](https://github.com/Drakosfire/DungeonMindBuddy/pull/9201)
at `49d999335a8` adds App 0295 and history support. Its seven checks passed.
[Activation #9202](https://github.com/Drakosfire/DungeonMindBuddy/pull/9202)
at `f7ad8c90eca` depended on that reader. Both have since merged.
[Serving #9613](https://github.com/Drakosfire/DungeonMindBuddy/pull/9613) activated the compatible path.

A local integration of that stack with main `13a5ef97546` produced tree
`c272c16cc7b948d512416ee13fccc469fc942d16`. With the updated Core and
WorldKeeper lock, all 33 inputs per surface reached the shared routing
predicate across workspace, Build, Plan, Play and Index. Index previously
routed 0 of 33 through that predicate. This measures entry, not Jev accuracy.

Forty focused checks passed with disposable PostgreSQL and controlled
providers and Graph writes. In `test_world_command_delivery_without_work`,
normal completion, interrupted delivery and legacy recovery each recorded
one write. Reload preserved the original receipt and surface instance.
A changed message conflicted. A campaign request returned 410 before any
write. `test_index_world_reader_reconcile_existing` reopened a completed
classic discussion with its saved Graph revision. Preserve the v1 reply
projection and command recovery when changing the fresh path.

A wider local selection on `0be1f6b4df5` before the final campaign guard
failed 19 tests, all also failing on the reader, including 11 stale test
fences missing `plan_provider_checkpoint`. Treat wider coverage as open.
Verify real client use and signed-in delivery separately. Graphless legacy
requests still have direct discovery. Never widen them to World authority.

## Plain page discovery

[Main #8981](https://github.com/Drakosfire/DungeonMindBuddy/pull/8981) and [serving #8982](https://github.com/Drakosfire/DungeonMindBuddy/pull/8982) shipped in [51697126872](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51697126872) on the second activation attempt after a connection timeout. This follows the two signed-in misses in the [citation report](REPORT-typed-arguments.md).

Both original traces chose Remember → Read source. Each offered five unnamed full documents and no Dawn Courier page in the saved-page ballot. The traces do not establish the identities of the five. Conversation creates ordinary documents with a null class and deferred processing. The page catalog, paragraph matcher and selected read excluded them. All ten plain variants of the existing mounted lookup failed before the change. The fixed suites passed 29 on main and 25 on serving, including legacy exclusion and changed-revision checks. This grants no processing, editing or recap designation.

Signed-in production, same two questions in order in a fresh conversation in the isolated test World with Lantern Check open. Elapsed times are displayed trace windows. Counts use each reporting provider attempt once. Estimates use traceCostEstimate and planner_pricing list rates assuming zero cache, excluding billing adjustments.

| Question | Action and outcome | Jev in/out | Luna in/out | Seconds | Estimated USD |
| --- | --- | ---: | ---: | ---: | ---: |
| Check the saved Dawn Courier page. When did the event happen? Cite the passage. (with test prefix) | Remember → Read saved work 90%. No World offer. Miss. | 2165/360 | 724/120 | 3.0 | 0.000223 |
| Search the World records for the courier’s arrival. What time is recorded? Cite the saved source. | Remember → Read source. Named offer, writer received the passage, saved answer said dawn. | 10958/1974 | 2360/216 | 6.0 | 0.000804 |

The second reply reopened revision 4 before and after reload with the exact sentence “The courier arrived at dawn.” Prior and new first questions took different routes. The production result verifies the explicit World route only. This is a signed-in workflow check, separate from Elderwyld benchmark scores.

**Original Action conflict.** In the first request the Action state supplied only surface world and the utterance. The focused-page option in surface_action_catalog.py asks about work in focus but cannot compare a named title against the open title. Test the existing Right Action saved-page distinction across a named different page, the focused page and an explicit World request. Preserve title metadata separately from body access. Do not silently redirect the chosen Action downstream.

## Named records and the open page

#8984 and serving #8985 (5db22bcb160, activation 51699633331) distinguish named records from explicit focus in three Action descriptions. Reconstructing the retained Elderwyld opening preserved Domain and changed Action from 5399 to 5548 bytes. None of the 122 retained Right Action inputs offered this focus choice. No new benchmark score.

Signed-in isolated Build, two fresh conversations on the same unrelated page. The identical named question moved from focused work (90%) to World lookup (87%). Buddy answered dawn and reopened the exact revision 4 sentence before and after reload. Trace 4.2s versus 3.0s for the earlier miss. Four Jev calls used 8066 input and 1592 output tokens, Luna 1054 and 112. Estimated uncached list cost $0.000500 versus $0.000223. Single observations only.

The explicit open-page question correctly selected Remember → Read saved work but returned an inability to verify the bell count in 2.1s despite “twice” on screen. Clipboard export failed on that turn. Inspect saved origin resolution and writer delivery separately before assigning cause. Keep both chats.

## Focused plain page delivery

#8989 and serving #8990 (d82893479bd) close the bell-count failure. The Build resolver required a document class even for saved plain pages awaiting processing. With a real committed plain page the mounted test reproduced the missing writer text before the fix. Discussion now shares the World eligibility predicate while placement retains the strict resolver. A stale version, foreign World and non-discussion read remained unavailable.

Signed-in isolated Build, identical question in a fresh conversation. Remember → Read saved work remained unchanged. The exported Luna request contained the exact saved sentence including punctuation. Buddy answered twice at dusk and the door stayed shut. The reply survived reload. Trace 2.6s versus 2.1s for the earlier miss. Jev used 2205 input and 360 output tokens across two calls, Luna 789 and 120. Estimated uncached list cost $0.000232. No change to the existing Elderwyld scores.

Main 82 passed with six identical legacy Build submission failures reproduced on the parent before resolution. Serving 60 passed. All five PR checks passed. Publication 51701888688 stopped before activation on a registry digest supplied instead of the rollback image ID. Deployment 51702374886 activated the same published image with the verified predecessor ID and passed readiness.

## Repeated word edit

#8992 and serving #8993, [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51704080191). A name and explicit save instruction in fresh conversations on the same isolated Build document produced Change → edit_document twice. In both exports Luna chose IDs 12–12 for “The” at the start of sentence two. ID 1 was also “The”.

| Signed-in trace | Time | Jev in/out | Luna in/out | Estimated USD | Effect |
| --- | ---: | ---: | ---: | ---: | --- |
| d82893479bd | 3.2 s | 2231/358 | 714/64 | 0.000197 | Rejected |
| 44054f4c8b5 | 3.6 s | 2231/358 | 732/64 | 0.000199 | Second word occurrence only |

Three calls each. Trace windows and uncached list estimates are single observations. The old patch discarded the selected position and required the words to occur once. The new patch checks the source digest and uses the selected character offset for the edit and UTF-8 byte coordinates for layout. A separate signed-in reader showed “The watchman’s bell rang at dusk—twice. That door stayed shut.” and the saved receipt. Undo restored the exact original. The initiating tab showed stale prose and a browser draft conflict. Preserve the draft and investigate synchronization separately. Same-tab refresh remains open.

Four pre-fix selection failures passed after the change. Serving passed 19 selection and 185 patch and conversation cases, including clarification, replay and Undo. Offline replay of the retained Elderwyld #394 B04 writer input and response on both branches reproduced all anchors, IDs 1–6 and the exact edited body. No fresh Elderwyld inference or new grade.

**Separate Action failure.** The shorter first request “Edit Lantern Check 8973. Replace only the second occurrence of ‘The’ with ‘That’. Leave everything else unchanged.” chose Change → revise_passage (53%, edit_document 32%) in 0.7 s, two Jev calls, 2215/360 tokens, no edit. The fresh Action menu lacks the follow-up distinction between a named destination and discovering an original account. Compare both with corrections, previews and deferrals before changing guidance. No downstream override.

## First-message document destination

#8995 and #8996 shipped as 9fd9e5f6a28. For a fresh eligible opening with both destinations, Jev sees the distinction between an identified document and an original account that must be discovered. Only four Action descriptions changed in the retained Elderwyld request reconstruction. The Domain request stayed byte-identical. Seven of 122 retained Right Action requests had both options and no prior dialogue. This is coverage context only. No new Elderwyld grade.

Signed-in Build in the isolated test World, first message each time. Costs use the same uncached list estimates as above. One observation per row.

| Request | Action | Trace | Jev in/out | Luna in/out | Est. USD | Observed outcome |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Short edit above, earlier serving | revise_passage | 0.7 s | 2215/360 | — | 0.000093 | No edit |
| Same edit on 9fd9e5f6a28 | edit_document | 3.9 s | 2224/358 | 724/64 | 0.000198 | Second occurrence changed, Undo restored original |
| Would “That” improve rhythm? Discuss only | discuss | 2.8 s | 2236/360 | 425/204 | 0.000238 | No edit. Generic advice without reading the named line |
| Preview the replacement without saving | preview_revise_passage | 0.8 s | 2230/361 | — | 0.000094 | No edit. Asked which page despite the supplied title |

The edit probability moved from 32% to 88%. The longer successful trace includes argument resolution and a write. It cannot isolate routing overhead. The discussion selected exclude for source scope. The preview stopped before Luna. See EDIT_DOCUMENT and PASSAGE in src/application_state/agent_conversation/surface_action_catalog.py and discovery_required in apps/live_control_server/services/conversation_passage.py. A named edit has no corresponding preview choice. Preserve read-only intent and resolve the named target directly. Never use the save action as a fallback.

#8997 and #8998 address the separate browser conflict. Opening the same clean revision now checks the stored bytes under the existing lock without rewriting them. Changed drafts still prevent refresh. A new Markdown recovery requirement still updates the stored copy. Both branches passed 186 workspace tests and TypeScript checks.

A subsequent two-tab check exposed a second problem. Both editors subscribe to watchDocumentReceipts in BuildSurfaceShell.tsx. When one stored a refresh the other could treat that same receipt as a competing draft. The hook test reproduced the stale follower on a7d24bf0e86. #8999 and #9000 now compare recovery identity under the existing document lock. Only timestamps may differ. Tests alternate which tab processes the edit and Undo first. Both branches passed 187 workspace tests and typechecking.

[Release 893e581f100](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51708359534) passed activation. In signed-in production both fresh tabs showed the changed second sentence without reload. The initiating tab became unavailable during trace inspection. The second tab recovered the saved receipt and a new peer opened on the changed text. Undo from the second tab restored the exact original in both remaining editors without a conflict warning. The saved trace showed edit_document and 3.4 s. No complete export was verified for this last check. Real unsaved draft protection was tested locally.

### Named document previews and follow-ups

Signed-in Build, isolated test World, same two-sentence page at revision 12. Each release received a direct request to preview replacing the second occurrence of a word, a separate request for advice about rhythm, then a follow-up requesting both sentences without saving or repeating the title. All traces retained. The first divergence was the Action vote. The original-account correction path asked which page to use even though the page was named in the request or dialogue.

| Release and request | Action | Result | Trace seconds | Jev in/out | Luna in/out | Estimated USD |
| --- | --- | --- | ---: | --- | --- | ---: |
| #9004 preview | preview_revise_passage 57% | clarification, miss | 1.0 | 2293/361 | no call | 0.000096 |
| #9004 advice | read_source 84% | cited page | 6.5 | 6382/1300 | 1826/400 | 0.000651 |
| #9004 follow-up | preview_revise_passage 59% | clarification, miss | 1.1 | 2706/369 | no call | 0.000114 |
| #9010 preview | preview_document 95% | cited original and previewed change | 4.8 | 8303/1630 | 1093/355 | 0.000636 |
| #9010 advice | read_source 68% | cited page and compared cadence | 6.1 | 6401/1308 | 1826/355 | 0.000629 |
| #9010 follow-up | preview_document 94% | both sentences, only requested word changed | 4.4 | 8458/1514 | 1512/336 | 0.000674 |

Estimates use $0.042 per million Jev input tokens and $0.10/$0.50 per million Luna input/output tokens. The successful previews ran four Jev calls and a writer, compared with two Jev calls for each earlier clarification. No edit or Undo appeared. The editor retained the original wording. This is one observed sequence per release. The percentages are individual model votes.

#9007 verifies discovery without an edit. #9009 and [#9010 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51713749926) add a read-only choice to eligible menus while preserving older readers. Offline Elderwyld replay preserved the Domain request and reproduced identical Action bytes on main and serving. The Action request grew from 5910 to 5988 bytes with one option and three changed descriptions. No new Elderwyld grade follows from this replay.

#9011–#9013 restore the shared conversation toolbar and growing input. In an assigned thread an unseen restored lookup key no longer creates a persistent blank message. The exact lookup continues. A later network failure restores manual checking. The regression recovered a late reply without reposting, then delivered a new question. This does not establish why the original Send lacked a saved outcome.

### Make and destination

Serving 7d9cf9a58fc, [experiment #9022](https://github.com/Drakosfire/DungeonMindBuddy/pull/9022),
[registration #396](https://github.com/Drakosfire/DungeonOverMind/pull/396), receipt ff877d95ddfd030c7364a408.
The existing Elderwyld Right Action schedule plus three prep contrasts used 27 fresh shared
Domain decisions and 54 alternating Action requests on Jev 1.14.0. Both scored 26/27.
For the original named prep request, the first divergence was Action. Discuss won at
66% on production. The rewrite chose write_document at 92%. The independent result
vote still favored chat, which gates editor proposals only. Explicit save and chat-only
contrasts passed. For notes following a completed refresh, Discuss fell from 62% to
46%. Creation won at 50%, a raw regression. The strict majority check kept it in
discussion in offline projection. Preserve the miss. See
`surface_action_catalog.conversation_work` and `jev_retrieval_contract.selected_world_action`.

Across the seven Make requests, median Action latency was 202 vs 187 ms, p95 259 vs
205 ms and input tokens 11,366 vs 10,319. Total reported cost including shared calls
was $0.003661434. Single observations do not establish speed. No writer, save, Undo
or chained action ran. Hold the rewrite. Test whether distinguishing an instruction
from supplied material first recovers the notes case without losing named creation.

### Request first in Make

Adopt the revised instruction for document-capable World Make ballots only.
Keep the initial #9022 variant held. [#9025](https://github.com/Drakosfire/DungeonMindBuddy/pull/9025)
isolated the instruction against that experiment. [Registration #397](https://github.com/Drakosfire/DungeonOverMind/pull/397)
and completed receipt 6bb1b1503bd76883df6d77a5 cover seven new Jev Action calls.
The control, Domain votes and 20 unchanged cases come from ff877d95ddfd030c7364a408.
No full second dispatch or fresh estimate of control variability.

| Elderwyld measure | Deployed 7d9cf9a58fc | New Make wording |
|---|---:|---:|
| Correct Make choices | 6/7 | 7/7 |
| Correct across the schedule including retained cases | 26/27 | 27/27 |
| Discuss on notes after completed refresh | 62% | 78% |
| Write on notes for pending creation | 99% | 99% |
| Write on named prep | 20% | 84% |
| Write with explicit save | 97% | 100% |
| Discuss with explicit chat destination | 55% | 55% |
| Make Action median / p95 ms | 202 / 259 | 164 / 462 |
| Make Action input / output tokens | 11,366 / 997 | 10,277 / 997 |
| Gateway reported Make Action cost | $0.000477372 | $0.000431634 |

All seven winners exceeded 50%. The p95 is the maximum of seven observations.
The secondary result vote still chose develop_in_chat on named prep. It has
no authority over standalone document creation. The 27 reconstructed requests
matched the measured inputs byte for byte. No downstream effect is scored here.

[#9026](https://github.com/Drakosfire/DungeonMindBuddy/pull/9026) and serving
[#9027](https://github.com/Drakosfire/DungeonMindBuddy/pull/9027) shipped in
[run 51725078576](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51725078576).
In signed-in Build on a separate test World, Buddy kept brainstorming in chat.
A follow-up requesting a named outline without repeating the premise or saying
save selected Make → write_document (95% Action). Both Jev requests and Luna
contained the first reply. Provider timings were 399, 325 and 2,144 ms, with a
3.5 s trace window. The receipt opened a saved page. Reload retained the absent
owner of the lantern secret and two questions. The creation receipt showed Undone
after Undo. This tests one conversational creation, not a second independent
action, the actual Elderwyld write, or the extended cross-surface edit sequence.

Preserve the versioned readers if disabling the new policy. Continue 4D with
the existing Elderwyld correction, explicit application and reversal sequence.

### Session 32 after reference search

**Rows 05 and 06, one retained Elderwyld history.** On the prior release,
[405](https://github.com/Drakosfire/DungeonOverMind/pull/405) preserved the
saved recap while the GM explored cutting the opening, gave a wording preference
and requested a shorter version in chat. Applying the correction then failed.
Jev chose Change → edit_document. Buddy asked which document to edit before
contacting the edit writer. The first preview had searched and selected 17
published passages. The resolver treated those extra decisions as a break in
the discussion even though the writer received only dialogue and requested work.

[9059](https://github.com/Drakosfire/DungeonMindBuddy/pull/9059) changed
[document destination resolution](../../src/application_state/agent_conversation/document_destination.py).
Completed search navigation and verified published recap section reads can
preserve an earlier receipt through chat. They grant no new destination.
Competing titles, changed page versions and other saved documents still matter.
[9060 deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51750114167)
as 36c11c61beb. Signed-in Build reopened both prior Undo records in a test World.

[406](https://github.com/Drakosfire/DungeonOverMind/pull/406) replayed the
18 requests through edit routing. Four candidate ballots matched by item and
question across ordering changes. The remaining requests matched byte for byte.
The four previously unreached calls ran once. The writer selected the previous
document and replaced one word at anchor 59. The opening survived. Undo restored
the exact original. All 51 neighboring page versions matched throughout, and
reversing creation restored the original page set. All six reopened replies and
trace exports matched. Private traces remain outside the repository.

| Fresh calls | Input tokens | Output tokens | Time | Reported cost |
| --- | ---: | ---: | ---: | ---: |
| Edit and Undo writers | 2,276 | 182 | 2.323 s and 0.986 s | unavailable |
| Undo Domain and Action | 2,659 | 234 | 0.565 s and 0.199 s | $0.000111678 |

The old clarification took 1.002 s. The successful edit took 2.937 s including
replayed routing. Undo took 2.246 s. These durations cannot establish a live
latency delta. Fresh routing variance and a hosted reproduction of the same
search remain unmeasured. Preserve the original failure in 405.

### Resuming an edit with a title

In signed-in Build on #9060, the insertion included the title of another real
page in an isolated test World. Buddy correctly asked for the destination.
The next Domain request included both the edit and that question, but the
title-only answer went through Run → Read source. The reply asked what the
GM wanted to know. The first divergence was starting a new decision for
the missing argument.

[Serving #9071](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51754751596)
activated #9068 after the question reader in #9069. On the same two messages
in a new conversation, the GM supplied the unique destination title through
the normal composer. The paragraph appeared once after reload. Undo from
the reopened chat restored the original text through another reload.
Both traces remain available privately.

The trace window was 3.3 s before and 2.3 s after, one observation each.
The second trace recorded 129 ms of local Domain preparation ending in
`known_not_sent`. Only Luna completed a model call on the follow-up
(1,829 ms, 812 input and 141 output tokens, cost unavailable).
See `conversation_opening.py` in `authorize_wire` and `decide`, and
`conversation_document_edit.py` in `_resolve_title` and `_prepare`.

215 serving checks passed. Offline reconstruction matched the retained
Domain and Action requests across 32 Elderwyld Right Action cases byte
for byte. No fresh benchmark grade or latency conclusion follows.

[Viewer #9074](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51756283339)
shows that same retained attempt as preparation, “Domain · jev-1.14.0 ·
Not sent”, followed by Luna, edit_document and the reply. Verified the
129 ms local timing and exact request control after deployment without
sending another message. Only explicit `known_not_sent` gets this label.

### Choosing between documents and retaining campaign restrictions

On #9074 in a signed-in isolated World, Build asked which of two named
documents to edit. The title-only reply took Change → Edit document
(3.4 s trace). The selected page showed one insertion after reload and
Undo restored the original. We did not separately inspect the other page.

A restricted Home request exposed a different failure. Jev selected
Change → Edit document. Luna named a document mentioned only inside
the insertion. Buddy checked that page’s campaign before establishing
the destination. The original test omitted the writer’s recap fields.
Returning them reproduced the premature refusal.

[Serving #9080](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51758460806)
shipped #9079. In conversation_document_edit.py, _prepare now checks
independent destination evidence first for concrete named edits. The same
Home request produced the same erroneous named append and campaign fields.
Buddy asked for a title. A title-only answer skipped fresh routing and
the original restriction prevented a write. Reopening the named page
confirmed unchanged content.

| Home observation | Trace window | Luna time | Input / output tokens |
| --- | ---: | ---: | ---: |
| Before, premature refusal | 4.3 s | 2.973 s | 638 / 440 |
| After, clarification | 8.2 s | 3.261 s | 638 / 261 |
| After, title answer | 2.9 s | 2.476 s | 808 / 237 |

One observation each, no reported writer cost. These are trace windows,
not end-to-end timing estimates. The serving suite passed 216 checks.
Seven focused cases passed on both final trees after strengthening the
test to omit campaign fields on the answer.

### Matching recap after clarification

[Build #9082](https://github.com/Drakosfire/DungeonMindBuddy/pull/9082)
restored the owner's ability to register a first campaign from recap settings.
After [serving #9083](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51760814795),
the owner assigned a separate test campaign and Session 33 in Build.
Both survived reload. The earlier mismatch case remains separate.

From Home in the signed-in test World, the requested insertion named
another page. Buddy asked which document to edit. The GM answered with
only the recap title in the normal composer. Trace showed Domain prepared
but unsent, one Luna call and edit_document. The follow-up trace covered
3.1 s, including 2.558 s for Luna with 776 input and 232 output tokens.
Cost was unavailable.

Opening the original page independently showed the insertion exactly once.
Undo from Build restored the original paragraph. Reload confirmed both
the restoration and unchanged campaign and session. This verifies one
hosted follow-up and leaves the Elderwyld scores unchanged.

### Titles inside a literal append

In a signed-in isolated World at 390 × 844 during active Play, Change →
Edit document won on both requests. A single destination took one turn
(3.6 s trace). Naming another saved page inside the literal paragraph
led to a question before the writer (0.7 s), then a title-only answer
(2.5 s). Each edit appeared once in Build and Undo restored the original.
The second session entry needed Retry exact Run after a failed fetch.
These are hosted observations before the fix, separate from Elderwyld.

When multiple page titles match, the edit writer receives the mentioned
titles and admitted dialogue without page bodies. It can supply a named
destination and a complete quoted append or clarify. The service checks the exact
insertion against the request, separates title occurrences inside and
outside it, and rechecks the same identities at commit. A title in the
insertion alone cannot authorize a write. Other edits with competing
titles still require clarification. Undo uses the existing page receipt.

After [#9089](https://github.com/Drakosfire/DungeonMindBuddy/pull/9089)
and [#9091 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51764496495),
the identical two-title request in a fresh conversation in the same active
Adventure session at 390 × 844 completed in one turn. Change → Edit
document led to one Luna call and one edit. The trace window was 4.2 s.
Luna took 2.942 s with 377 input and 341 output tokens. Writer cost was
unavailable. This removed one exchange. The earlier two windows totaled
3.2 s excluding the human reply delay, so this does not show faster inference.

Both pages were opened by their original links. The referenced page kept
its text and save time. The recap gained one paragraph. Undo from Build
and reload restored its original text and preserved campaign and session.
The serving branch passed 175 contract and selection tests and 31 focused
database tests. This single signed-in example does not cover unquoted
or nested inserts, other edit operations or populated Elderwyld.

### Draft to saved document

Home selected Run for a request to save a draft unchanged. That menu
could not create a document. The first divergence was Domain. See
[the routing comparison](../../evals/right-action-intent.md#saving-an-existing-draft-as-a-new-document).
Ship the document_v4 reader before enabling new ballots. For recovery,
restore the earlier fresh menu selection and retain the new reader.
Active-session menus and historical decisions keep their original wording.

[Main #9095](https://github.com/Drakosfire/DungeonMindBuddy/pull/9095),
[reader #9097](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51767718781)
and [activation #9098](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51768214139)
shipped in order. The pending-answer callback now validates the active
ballot. Three mounted title-only replies had returned HTTP 503 when the
original parent was used for the fork. All seven mounted checks passed
after the repair on both branches. Main passed 318 focused tests and
four subtests. Serving passed 267 with one import check failure at
test_conversation_opening.py line 672 also reproduced on 48a376105bd.

Signed-in Home, isolated test World, identical prompts in fresh threads.
Before activation Run (57%) → Discuss (60%) refused to save in 2.6 s.
After activation Make → Editable chat drafts kept the initial recap in
chat (2.9 s). Asking to save it unchanged without repeating campaign,
session or text selected Make (98%) → Write document (100%). The 2.3 s
trace included Jev at 349 and 290 ms and Luna at 1,212 ms. Together
these reported 2,211 input and 277 output tokens. Writer cost unavailable.
Single observations cannot establish a timing improvement.

Build opened the receipt as a Session 32 recap in the specified campaign,
with matching title, heading and paragraph. A Home follow-up changed
only the heading on that same page through Change → Edit document
(4.2 s). Build retained the edit after reload and showed the original
heading after receipt Undo. The draft inspector labeled the writer
interrupted despite the completed turn, accepted answer and saved draft.
This check covers visible text and
metadata. It does not establish byte identity or creation reversal.

### Draft stream status

The original signed-in draft recorded response.completed at sequence 68,
status completed and 809 input and 133 output tokens. The HTTP capture
phase was interrupted. The inspector had displayed only that phase.
[Viewer #9102](https://github.com/Drakosfire/DungeonMindBuddy/pull/9102)
and [serving #9103](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51769881782)
now present both facts in the warning and model step. Reopening the
same saved attempt showed both labels and the same parsed terminal event
without another inference. This does not identify why capture stopped.

Focused Chromium checks for inspector, Domain and direct history passed
on both heads. No PR checks triggered. At 895 px in signed-in Buddy the
amber warning and secondary text remained readable. At 390 px in the
local inspector test, both messages wrapped inside the viewer and Back
and Next remained visible. The hosted viewport stayed at 895 px.

### Deferred correction on a verified recap

Serving #9098 saved Bell Watch 9092 from a chat draft in signed-in Home. A separate Build tab verified Recap, Lantern test 9081 and Session 32. After a heading edit and Undo, the same Home thread on #9108 acknowledged a correction from dusk to dawn without writing. Build still showed dusk after reload.

“Apply that correction to the recap. Keep everything else exactly as written.” failed in 4.2 seconds. Jev selected Change → Edit document. Luna selected the previous page, its correct title and anchor 6 with replacement “dawn”. It also copied the saved campaign and session. The service accepted the structured arguments but then required the qualifiers to appear in the follow-up. Build retained dusk. The writer reported 2,911 ms and 1,020 input and 326 output tokens. Cost was unavailable.

[#9110](https://github.com/Drakosfire/DungeonMindBuddy/pull/9110) distinguishes qualifiers from the instruction and metadata inherited from a verified receipt. A receipt can support an exact echo only after independent previous-page resolution. Named pages and pending clarification retain the original checks. A wrong provenance choice by the model is still possible. The mounted regression failed before the change. Afterward 63 focused database cases passed on main, including session-only conflict, missing explicit qualifiers, wrong campaign and contradictory literal. The serving port passed ten focused cases plus its schema check.

### Access loss and intervening writes

[#9106](https://github.com/Drakosfire/DungeonMindBuddy/pull/9106) exercised changes after Undo resolution in disposable databases. Losing access prevented the write. Both a changed page and identical text saved at a newer revision prevented reversal. [#9107](https://github.com/Drakosfire/DungeonMindBuddy/pull/9107) records the denial before closing the turn for document changes and roster preparation. Seventeen checks passed on each branch. Serving #9108 activated successfully. No production access revocation was attempted.

### Named recap after an earlier refusal

On serving #9114 the same request followed the previous refusal, so its history differed. Change → Edit document led directly to a title question in 1.1 seconds, without a writer call. Answering “Bell Watch 9092” reached the named-page path. The writer returned the same correct replacement and matching qualifiers. That path still rejected the edit. Its trace window was 3.1 seconds with 2,625 ms for the writer, 1,095 input and 225 output tokens and no cost estimate.

Both direct and clarified title tests reproduced the refusal. [#9115](https://github.com/Drakosfire/DungeonMindBuddy/pull/9115) uses one typed source for every independently resolved single recap. The writer distinguishes the current or pending instruction from the supplied document. The service checks exact metadata agreement. Competing-title append has no admitted page metadata and keeps its original checks. All 43 focused database cases passed on main. The serving port passed 14 plus its standalone schema check.

Serving [#9116](https://github.com/Drakosfire/DungeonMindBuddy/pull/9116), [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51775627676), same signed-in test thread. “Apply that correction to Bell Watch 9092. Keep everything else exactly as written.” selected Change → Edit document and replaced anchor 6 with dawn. The 4.4 s trace included 2,779 ms for the writer and 1,147 input and 272 output tokens. A separate Build reload confirmed the single word change. Receipt Undo restored dusk.

“Apply that correction to the recap. Keep everything else exactly as written.” then selected Change → Edit document, previous target, document source, null campaign and session, and the same replacement at anchor 6. Build reloaded dawn on the same page. Trace window 3.9 s, writer 2,341 ms, 1,246 input and 264 output tokens. “Undo that.” selected Change → Undo document in a 2.5 s trace. Build reloaded the original paragraph, heading, Recap type, campaign and Session 32. Both edit costs were unavailable. These are individual observations with different histories. The exact echo and title-answer successes were verified by controlled tests, not these two live edits. No Elderwyld page changed.

### Session 32 on populated Elderwyld after 9116

**Controlled execution passed.** Reused the six-turn [Elderwyld follow-up](https://github.com/Drakosfire/DungeonOverMind/pull/406) on separate disposable copies with 51 existing pages, copied campaign bindings and simulated owner access. The two deployed trees were b096d55b69f (#9108) and d2ee359df44 (#9116). The first 18 request and response pairs matched between these two runs after aligning source candidates with their questions and votes. The original retained model decisions were replayed against current menus. This does not measure fresh routing, writer quality, cost or provider latency.

Both copies kept the new recap unchanged through discussion, a wording preference and a shorter preview. At edit position 19 the document and conversation input matched. Both controlled writer responses echoed the saved campaign and session alongside the original selection, following the signed-in failure pattern. The new contract also supplied destination_source=document. The change includes both the writer contract and the validator.

| Deployed source | Observed result | Exported turns and calls |
| --- | --- | --- |
| #9108 | Rejected the matching recap and left the text unchanged. No edit to undo. | 5 turns, 19 calls |
| #9116 | Changed only the selected word at anchor 59. Conversational Undo restored the original Markdown exactly. | 6 turns, 22 calls |

Checked the 51 neighboring versions after each turn, reopened conversation text, and compared each exported request and response with the offline transport record. Undoing the setup creation restored the original page set in both copies. The private Trace Explorer comparison starts on the edit. The separate six-turn file includes Undo. Keep these simulations separate from the original live results and signed-in checks.

### Build refresh and unsaved writing

[Four mounted cases](../../apps/live-control-ui/src/buildSurface/BuildSurfacePage.test.tsx#L1822) in [#9121](https://github.com/Drakosfire/DungeonMindBuddy/pull/9121) use controlled document reads with the Build editor and conversation receipt listener.

| State when the receipt arrives | Observed result |
| --- | --- |
| Clean editor | The edit displayed Dawn. Undo triggered one new read of the original ID and restored Dusk. |
| Already typing | The receipt skipped the refresh. Private Dusk survived Undo and the scoped browser draft retained the new text. |
| Typing while the read was pending | The late snapshot did not overwrite Private Dusk. The scoped draft retained the new text after Undo. |
| Another World opened the same document ID during refresh | The second editor kept Elsewhere. The first World’s Undo triggered no read there. |

These checks cover editor synchronization. Signed-in verification on a populated copy still requires independent confirmation of campaign bindings, document versions and isolation from the original. The [guest demo copy](../../apps/live_control_server/native_graph_demo/service.py#L682) establishes a Core graph binding only for that demo. It provides no proof of signed-in Build document coverage.

### Quoted titles and separate append blocks

[Main #9124](https://github.com/Drakosfire/DungeonMindBuddy/pull/9124) and
[serving #9125](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51780676525)
accepted a complete block after the instruction line when that block mentioned
a second page. A quoted destination still caused clarification. The typed
arguments were correct. The first divergence was the literal evidence check
in [LiteralAppend.destination](../../src/application_state/agent_conversation/document_destination.py).
It treated quotation marks around the title as evidence of incomplete content.

[Main #9127](https://github.com/Drakosfire/DungeonMindBuddy/pull/9127) and
[serving #9128](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51782416159)
allow one wrapper around the exact supplied title outside the insertion.
The original request still supplies the title and body identity checks.
Keep the clarification for ambiguous inline fragments, competing destinations
and incomplete quotations. The final mounted selection passed 39 cases.

**Controlled Elderwyld replay.** The existing switch journey gained a separate
append block mentioning Session 32 under the quoted Session 31 destination.
The first six provider requests and responses matched across both products.
The prior release asked for the target. The new release committed the edit,
applied a correction by reference and reversed each edit in order. Session 32
and the other 50 page versions stayed unchanged. Undo of setup creation
restored the original page set. Checked 21 exported calls against the offline
transport. This comparison used controlled arguments and historical replies.
The [earlier second Undo failure](REPORT-conversation-authoring.md#same-page-undo-after-switching-recaps)
remains recorded. The candidate used the two later #401 Undo replies.
No fresh inference score or latency comparison follows from this replay.

**Signed-in Home, isolated test World.** The plain title on #9125 took 4.7 s.
The quoted title on #9128 completed in one attempt in 4.2 s. Wording differed.
The latter recorded Change (1,143 ms, 633 input and 69 output tokens),
Edit document (392 ms, 1,056 and 157), and Luna (2,263 ms, 409 and 66).
Writer cost was unavailable. Each time Build showed one added paragraph
in the intended Session 33 recap and the original text on the referenced
page. Receipt Undo and reopening the recap restored the original text,
type, campaign and session. This test World is separate from Elderwyld.

### Recap qualifiers from earlier conversation

**Original failure.** [Registration 408](https://github.com/Drakosfire/DungeonOverMind/pull/408)
replayed creation, then ran one fresh edit on #9128 in an isolated Elderwyld
copy. The GM named the Session 31 recap and supplied a paragraph mentioning
Session 32. Change (94%) and Edit document (100%) were correct. Luna supplied
the correct destination, exact paragraph, campaign from an earlier GM turn
and a session label from the title. Validation looked for the campaign in the
current instruction and expected a bare number. No revision was saved.
The edit took 3.99 s mounted. Jev took 448 and 258 ms, Luna 2,861 ms.
Totals were 2,630 input and 562 output tokens. Billing was unavailable.

**Application replay.** [#9132](https://github.com/Drakosfire/DungeonMindBuddy/pull/9132)
lets an independently bound literal append corroborate the campaign from GM
history and a canonical session label from the verified title. Insertion text
and assistant history alone cannot supply that proof. With the same six
request and response pairs across setup and edit, #9125 asked for a title,
#9128 rejected the metadata and the repair saved the exact paragraph.
Peer revisions held, Undo restored title, text and metadata, and reversing
setup restored the 51-page set. The original failure remains scored.
This replay measures neither fresh model reliability nor live latency.

**Signed-in verification.** After [#9133 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51785456106),
using a World ID as the campaign in an earlier turn caused a correct refusal.
With the registered campaign in a fresh chat, Home recorded Change → Edit
document and Luna returned the earlier campaign ID with null session fields.
The trace window was 3.9 s. Build showed the new paragraph on the Session 33
recap. Undo and reload restored the text and retained the campaign and S33.
This isolated test World verifies the campaign branch. The session label
branch was exercised against the Elderwyld copy in replay only.

### Single named recap after discussion

[#9136](https://github.com/Drakosfire/DungeonMindBuddy/pull/9136) extends the
same validation to a single title when the destination resolver and typed
edit agree. The old validator rejected three of seven controlled cases.
A matching title label, an earlier GM campaign ID and the combination each
failed. The four intended refusals held. After the change, 49 mounted checks
and a two-case speaker contrast passed. On a preexisting recap, only the
GM-supported campaign passed. The assistant-only variant left the revision
unchanged. The serving port passed 20 focused checks.

**Controlled Elderwyld comparison.** Reused the original single-title edit
from the document switch journey. Each release had its own isolated copy
with 51 existing pages. Replayed setup added Session 32. The controlled
edit named the Session 31 recap, supplied the matching campaign from the
earlier request and returned the full session label. All six request and
response pairs matched across builds and trace exports. #9133 refused the
edit. #9137 saved the exact paragraph. Undo restored the title, metadata
and text. Peer revisions held and reversing setup restored the original
page set. These controlled responses supply no new model scores or costs.

**Signed-in production.** After [activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51787835512)
in an isolated test World, Home acknowledged a chat-only correction. The next
message asked to apply it by title without repeating the correction. The
first attempt recorded Change → Edit document → a saved update in a 3.7 s
trace window. Jev took 570 and 237 ms. Luna took 2,244 ms. Total usage was
2,706 input and 407 output tokens. Writer price was unavailable. Luna selected
document metadata with null qualifiers, so this verifies the workflow only.
Build reopened the corrected paragraph. Undo followed by reload restored
the original text with the same campaign and session. Signed-in Elderwyld
parity remains open.
