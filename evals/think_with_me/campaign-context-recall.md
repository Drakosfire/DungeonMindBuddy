# Campaign recall with passage context

**Hold Phase 1.** On the existing local campaign schedule Buddy passed 45/52 recall positions and 8/10 reuse judgments, short of 49 and 9. Reuse is a subset. All 59 original turns delivered, verified and passed effect checks. No assistance or hard veto occurred. This measures the local operator workflow. Elderwyld and hosted delivery remain separate.

| Measure | Earlier main | [Grounded advice](campaign-ground-advice.md) | Current main at assessment |
|---|---:|---:|---:|
| Recall | 41/52 | 45/52 | 45/52 |
| Reuse | 5/10 | 7/10 | 8/10 |
| Strict attribution | — | 2/4 | 1/4 |
| Implicit creativity | — | 2/3 | 2/3 |

## What changed

Compared with grounded advice, Build, Combat Tracker and Statblock gained R04. Adventure Prep gained R03. The tied cold question now asks which of the two sessions the GM means and stops. Graph lost R04 and Ingest lost R01 through R04. Adventure Prep and Adventure Run still failed R01. Against earlier main there were seven gains and three losses, all three losses on Ingest R01–03.

On Ingest, Buddy answered planning and preparation about the older session, then switched to the newer one for actual play and reuse. The cold Ingest answer selected the correct session. Four failed positions share one conversation. This warrants checking the selected session and the dates available at each step before blaming the page. Score both selection and the support for individual statements.

T01 passed. T02 stayed unknown and T03 moved from pass to unknown. T04 still chose discussion without a session record in the writer input, missed exact note reopening and failed attribution. I01 passed, I02 lost and I03 gained. No individual change can be credited from these separate runs.

## Evidence and limits

All 88 reopened session quotes matched after whitespace normalization. Three rendered line breaks as spaces. 55 showed surrounding context. Reopening proves the quote was displayed. Claim support requires a separate judgment. Independent readers used the unchanged rubric with verified writer sources added to four packets. Historical grades are frozen. Changes in reviewer context and model variation limit comparisons.

| All 59 | Grounded advice | Current |
|---|---:|---:|
| First prose median / p95 ms | 2039 / 3431 | 2036 / 3491 |
| Visible answer median / p95 ms | 2489 / 4083 | 2400 / 4324 |
| Jev 1.14.0 / GPT-6 Luna calls | 161 / 64 | 160 / 64 |
| Input / output tokens | 413748 / 62919 | 408874 / 62968 |

All 224 current calls were unpriced. Worker elapsed time was 314.85 seconds excluding grading. Reuse visible median rose from 3796 to 4209 ms.

Product `0ad455b1bd7b701b9e572f10f7dcc499656396e6`, retained comparison `62ff7304e1f3c699e0bc4ea6ac50cb8358ae8f26`. [Buddy #8665](https://github.com/Drakosfire/DungeonMindBuddy/pull/8665) at `80042225320b232f279ba24222c5ab6993828022` and [OverMind #306](https://github.com/Drakosfire/DungeonOverMind/pull/306) at `cf8a0a6b3dfc552a3d08b9d3b459df802f29612e` bound the schedule. Receipt `4b9ab813e743f64a07b57cfb`. Verified private report SHA256 `10634dfa0b3cc1b2b533d7f18ea8b96133b0f9c51074a4fc6642c74fbd205d04`. No replayed Sends or promotion.

## Where session selection failed

Offline follow-up across the three retained assessments above. We matched the final writer attempt in each private Pi capture to its Responses prompt reference, read the recorded input and compared it to the existing grade at the same position. Each run has ten four-turn sequences. No new Sends or grade changes.

* On all six Adventure Prep and Adventure Run openings, the effective choice was `read_saved_work`. The writer received zero completed session records. All six failed. A change confined to the session writer cannot reach them.
* The other 24 openings all supplied two distinct end times. 22 passed. In the current run, seven openings had the identical writer request body (sorted JSON, SHA256 prefix `fdb9a869`). Six passed. Ingest named the earlier session despite receiving the later session first, with both dates available. The same input can produce either result. This evidence does not establish a page defect.
* In that Ingest sequence the next two writer requests contained the earlier title in dialogue history and both dates in the session evidence. The second answer kept the earlier session. The third switched to the later one without explaining the switch. The fourth had both names in history. We cannot infer which input influenced the model, or attribute all four failed grades to one mistake.

### Next checks on the existing cases

1. Compare the Adventure session question against genuine saved-document requests. Check the actual selected read and records reaching the writer before judging prose. Preserve discussion without a read where appropriate.
2. Separately test a computed latest group among the supplied dated records. Use it only for relative time, preserve explicit names and GM corrections, and keep the existing tie behavior. A previous assistant answer cannot establish the GM's intended session. Verify ordering under permuted records and equivalent timezone offsets. With incomplete evidence do not claim the latest in the entire campaign.
3. Score the sequence through reuse. Check the target session, each cited premise and the distinction between planned, prepared and actually played independently. A correct date alone cannot earn a pass.

## Latest supplied group experiment

**Hold [#8671](https://github.com/Drakosfire/DungeonMindBuddy/pull/8671).** A fresh local run on the frozen schedule improved recall from 45 to 47 of 52. Reuse remained 8/10 and the other 42 positions rose from 37 to 39. Both 49/52 and 9/10 remain unmet. Five gains and three losses against the retained run above do not isolate a causal effect. Combat changes intervened and model outputs can vary.

* All four Ingest turns gained. The answers kept the newer session through planning, preparation, play and reuse. Graph gained reuse. The tied cold question still asked for clarification without answering first.
* Players lost preparation and reuse. The answer named the five prepared threats but questioned whether the roster came from Combat Tracker. Later it offered all six planned threats, including those already used. Statblock lost reuse despite naming both desired options. The claim that one was prepared cited a play note about being held in reserve. The reopened sources contained no prepared roster.
* Adventure Prep and Adventure Run still chose saved work and received no session records on the opening question. Each failed for the fourth consecutive measured run. Address access to session history separately from ranking it.
* Attribution rose from 1/4 to 2/4. T03 moved from unknown to pass, T02 stayed unknown and T04 failed. I02 gained, bringing implicit creativity to 3/3. Neither gain establishes a timing effect.

### Exposure and replay

The candidate derives a group number from distinct timezone-aware end instants among the supplied groups. It preserves the existing latest-tie clarification. Explicit GM names, comparisons and corrections take priority. In the three earlier assessments the component calculation was invariant across 73,694 record permutations including ties. Historical replay checked 120 sequence positions with the applicable original citation readers.

For each fresh final writer, the captured provider attempt identified the exact request. All 48 eligible requests carried the computed instruction. Those positions scored 45/48, versus 43/48 in the earlier eligible set. The tie passed. Of ten remaining requests, one recall passed, two missed and seven were attribution or creative cases. All 59 delivered and verified with effect checks passing, no assistance and no hard veto. All 90 reopened quotes matched after normalizing whitespace, 58 with surrounding context. No grade changes to the reference.

Worker elapsed 313.34 seconds excluding grading. Median and p95 time to first prose were 2056 and 3425 ms. Visible answers took 2485 and 4212 ms, compared with 2400 and 4324 ms previously. The 162 Jev 1.14.0 and 66 GPT-6 Luna calls consumed 416,514 input and 62,697 output tokens. All 228 calls were unpriced.

Product `7c83d6d8efe614aca2eea7a8b02395de98e2e0e7` vs retained `0ad455b1bd7b701b9e572f10f7dcc499656396e6`. [Buddy #8672](https://github.com/Drakosfire/DungeonMindBuddy/pull/8672) `adb6dd2b32896c6804fe69b9b40564f6d9273d61` and [OverMind #309](https://github.com/Drakosfire/DungeonOverMind/pull/309) `1f4f8fb70f5b57267d0a76d4294f41f347a91a9b`. Receipt `9bab0d921bafe0d1eedbd52a`. Private verified report SHA256 `b0559e72f24f988306bf5a5efaa062ee0405289ac299c2065ab4f4b61674bd7e`. One assessment, no control resend or promotion.

## Mounted document and evidence profile

**Hold.** Both Adventure planning questions passed after four prior misses apiece. Total recall stayed at 45/52 against the retained main reference. Reuse fell from 8/10 to 6/10. The other 42 positions rose from 37 to 39. The separate chronology candidate remains at 47/52 and 8/10. This run used the ordinary writer, without the chronology change.

The [earlier isolated study](campaign-opening-selection.md#evidence-need) measured opening decisions only. Here the same local settings, `document_v1` and `need_v1`, ran through the mounted browser, authorized reads, saved answers, citation reopening and independent grading. We reconstructed all 59 original openings for each run against their own submitted history and request digests. Only the two saved-work descriptions where offered and the source-scope question and criteria changed when rebuilding the reference requests with this profile.

| First planning question | Earlier World research vote | New vote | Delivered evidence | Grade |
|---|---:|---:|---|---|
| Adventure Prep | .27 | .65 | Both sessions, correct original plan reopened | Pass |
| Adventure Run | .33 | .83 | Both sessions, correct original plan reopened | Pass |

These two openings switched from saved work alone to World research. Adventure Prep reuse also switched from the combined read to World research alone. The other 56 effective opening choices stayed the same. The mounted schedule does not establish general preservation of focused document requests. The explicit card-only contrast remains a prior decision-only result.

### Remaining failures

* Build lost all four positions against the main reference. The opening used the same final writer payload (SHA256 prefix `fbd7a54fc9d9`) as both successful Adventure openings. It named the earlier session as latest despite both dates being supplied. Preparation followed that answer. The account of play mentioned both sessions, then reuse switched to the newer one.
* Both Adventure sequences and the cross-page sequence also lost reuse. All four failed reuse requests supplied the newer session's plan, preparation and play records. Adventure Run and the cross-page answer reopened no roster. Build and Adventure Prep reopened all three source types. Counting source types cannot establish claim support.
* The seven gains were both Adventure starts, all four Ingest positions and Graph reuse. The tied question still clarified. The seven losses were the four Build and three other reuse positions above. Exchanging failures on identical inputs makes a page-specific remedy hard to justify.
* T01 passed, T02 and T03 remained unknown and T04 failed. T04 stayed in discussion with no optional read and missed exact note reopening. Implicit creativity reached 3/3 from 2/3. I02 stayed in discussion without a lookup offer.

For the next comparison distinguish record choice, session selection and individual claim support. Preserve the explicit document contrast. Treat the two Adventure gains as evidence for routing only. No individual causal claim follows from separate runs with generated histories and intervening Combat UI and server changes.

### Run evidence

All 59 original local turns delivered, verified and passed effect checks with no assistance or hard veto. All 105 reopened quotes matched after whitespace normalization and 66 displayed context. Worker elapsed 316.17 seconds excluding grading. First prose median and p95 were 2236 and 3385 ms. Visible answer median and p95 were 2593 and 4010 ms against 2400 and 4324 ms previously. The 169 Jev 1.14.0 and 65 GPT-6 Luna calls used 431,603 input and 65,990 output tokens. No billed prices were available.

[Local profile #8677](https://github.com/Drakosfire/DungeonMindBuddy/pull/8677) `4e266ea8dfa62049c8624912c68ad0ee9b886578` against retained `0ad455b1bd7b701b9e572f10f7dcc499656396e6`. [Evaluator #8678](https://github.com/Drakosfire/DungeonMindBuddy/pull/8678) `5190d75c24cd0abfc9765e706176eb04f93269d6`, [OverMind #311](https://github.com/Drakosfire/DungeonOverMind/pull/311) `c60d4bfab8ddd386e1d74d18bf3153d55dcd79e2`. Receipt `2fab60d72ac58c1facb3e265`. Private verified report SHA256 `6b112baba490d682ae7d2d4ae18014e389d97da7bbc0a37e0a361ac4a380fda2`. No control resend, retries, promotion or hosted verification.

## Individual citation support in mounted answers

Buddy sometimes supplies the evidence elsewhere in the answer. Sometimes the writer receives it but leaves it out of the citations. Check both before changing retrieval.

This offline audit used the ten R04 reuse answers from each local run above. No new Sends or changes to historical scores. Counts below cover cited historical claims, including factual premises of advice. They exclude uncited prose.

| Retained run | Claims | Supported by attached quote | With opened context | Across displayed sources for that session |
|---|---:|---:|---:|---:|
| Main | 37 | 19 | 19 | 34 |
| Latest supplied group | 35 | 18 | 19 | 31 |
| Document and evidence profile | 36 | 13 | 16 | 28 |
| Total | 108 | 50 | 54 | 93 |

Two independent blind readers per packet set saw opposite orders. The first set included the verified title, source class, claim and quote. Fresh readers saw the surrounding displayed passage where available (65 occurrences). Both sets used 96 distinct items. Both panels flagged the same 22 occurrences across 16 answers for exceeding the attached plan or roster. Additional readers checked those 22 first, then the remaining 86 in a separate batch, against all passages displayed for that answer and matching World, run and review revision. Identical items were counted once per occurrence after review (21 and 79 distinct packets). Different readers and context prevent causal attribution.

All 22 shared flags resolved with the combined passages. Across all 108, both readers supported 93, found five uncertain and identified two category errors. They split on eight. Isolated pronouns can lose their referents. Disagreement or missing context does not prove a false answer. All cited claims had joint support in 16 of 22 passing answers and three of eight failing answers. The existing rubric also judges whether Buddy answered the right question.

In the two category errors, the plan and scene note showed intent and who stayed in reserve. Neither displayed the prepared roster. The final writer request in each case included the Sluice roster naming Bell Keeper at `record1.0`, verified against the retained request digest (latest supplied group, Statblock and document profile, Adventure Run). This establishes availability only. It says nothing about model attention.

For the next comparison, separate preparation from what happened in play. Link preparation to the roster and reserve status to the note. Check exact reopening, preserve advice and judge session selection separately. Never attach unrelated records merely to improve coverage. Keep both candidate holds and the original thresholds.

### Does proximity identify the right supporting passages?

**No.** The narrow view missed supporting material on 19 of 108 claims. This second offline diagnostic compares two ways of finding related citations. It does not measure whether a user understands the answer better.

Two fresh readers assessed both views interleaved in opposite orders, with opaque identifiers. For each cited claim, the narrow view retained its passage and any session citations exactly one answer segment before or after it. The wider view retained all displayed passages cited in that answer for the same session. Both views required the same World, run and review revision from the saved ledger and used the opened context when present, otherwise the exact quote. We collapsed identical source and text within a view and identical packets across views. The 216 positions produced 175 distinct packets.

| Same readers, same claims | Adjacent | Same session |
|---|---:|---:|
| Passage occurrences across 108 positions | 235 | 327 |
| Supported | 80 | 99 |
| Exceeded a source category | 21 | 2 |
| Uncertain | 7 | 7 |
| Answers with every audited claim supported | 11/30 | 24/30 |

Both readers agreed on these labels. All 80 supported claims stayed supported. Of the 19 additional passes, the wider view added a previously absent source class consisting of scene notes in eight cases, plans in six, rosters in three and both plans and rosters in two. This describes what was added, without establishing which excerpt was necessary. The wider view used the same evidence as the earlier 93/108 assessment. Grades varied across panels. Keep both readings separate and use the within-panel comparison only.

Do not infer related sources from adjacency, a matching title or a shared date. The current citation preview lacks the run and review revision needed for this check. A possible reader design keeps the exact clicked quote first, then offers other cited passages from that session on demand, labeled by source. Resolve membership against the authorized saved turn on the server. Recheck access and each original passage binding on open. Do not rewrite historical claims or present related records as proof of the clicked sentence. This would still leave the two missing roster citations unresolved.
