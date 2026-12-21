# Conversation First · Slice 4 · 21 December 2026

**One Pi invocation per measured Slice 4 Send. Quality regressed. Hold promotion.** All 99 original Sends returned saved replies. Every Slice 4 attempt had one verified start, ordered steps and a written terminal. The fresh paired score fell from 18/20 to 12/20. Four supplemental answers had saved/display discrepancies. The [roadmap](../../Docs/Roadmaps/ROADMAP-conversation-first.md#4-retire-the-remaining-competing-orchestration) stops here for GM review.

| Check | Slice 3 | Slice 4 |
|---|---:|---:|
| Continuous conversation | 9/10 | 5/10 |
| Independent questions and proposals | 9/10 | 7/10 |
| Intact contrasts | 4/5 | 3/5 |
| Strict creative pass / fail / unknown | 8 / 2 / 0 | 6 / 2 / 2 |
| Campaign recall | 30/52 | 30/52 |
| Speaker and record attribution | 2/4 | 1/4 |
| Implicit creative contrast | 3/3 | 3/3 |

The [paired scorecard](pi-slice-four-pair-2026-12-21.md) covers the first four rows from 40 fresh Sends. The last three compare 59 new Slice 4 Sends with [retained Slice 3 evidence](pi-read-loop-2026-12-21.md). They have different denominators and no combined quality score. Neither the 10/10 continuous nor the 5/5 contrast requirement was met.

## What changed for the GM

Pi now owns the existing choices, action tools, evidence reviews and completion within the original attempt. Buddy still owns authorization, scope, budgets, provider execution, storage, target validation and recovery. See the [entry map](../../Docs/Design/DESIGN-pi-execution-ownership.md). On A06 the correction stayed in chat even though the work vote favored editing. On B10 Pi handled an explicit proposal without a handoff. That proposal still missed the requested timing.

The first shared miss was A03, where player tactics left no design choice to the GM. The first lost pass was A05, where the answer relied on an unconfirmed lever. The floor hazard returned on A08 and A09. On A10 the writer had all nine prior exchanges but declined to separate decisions from suggestions. A successful execution trace alone cannot show that Buddy respected a correction.

## Campaign recall

We used the [frozen scorer](recall.cjs) and the original order. Adventure has two contexts on one surface. Each row starts with a fresh question and a separate four-turn conversation. The navigation row crosses Home, Build, Graph and Adventure, with a reload before the final question.

P means pass. F means the answer or evidence fell short. V means the visible text differed from the saved text. S means an earlier display discrepancy broke the sequence check. Every F, V and S counts as a failure.

| Context | Cold | Plan | Prepared | Played | Reuse | Passed |
|---|---|---|---|---|---|---:|
| Home | P | P | F | V | S | 2/5 |
| Build | P | V | V | S | S | 1/5 |
| Adventure · document | P | F | F | P | F | 2/5 |
| Adventure · active session | P | F | F | P | F | 2/5 |
| Graph | P | P | P | P | F | 4/5 |
| Players | P | P | P | P | F | 4/5 |
| Combat Tracker | P | P | V | S | S | 2/5 |
| Ingest | P | P | P | P | F | 4/5 |
| Statblock | P | P | P | P | F | 4/5 |
| Navigation | — | P | P | P | F | 3/4 |

All nine cold answers passed. The first miss, Home prepared, listed the five from the correct roster without a verified roster citation. Relative to Slice 3, active-session played, Players prepared, Combat Tracker cold, Statblock prepared and played, and navigation prepared and played gained credit. Home prepared and played, Build plan through played, and Combat Tracker prepared and played lost credit.

**Controls, 2/3.** With participation absent, Buddy correctly said the roster could not establish who fought. With tied sessions it named participants from both without asking which session the GM meant. The foreign-World control passed locally. Two independent readers coded positive claims in opposite orders. A third resolved one difference on whether the tied-session reply reported a prepared roster. It reported participation only.

| Stage | Evidence |
|---|---|
| Selecting records | Both Adventure plan requests chose saved work containing the later Lantern plan. Neither selected the prior session. Both preparation replies included another session without resolving scope. |
| Passing evidence to the writer | Across the 59 supplements, all 158 session records reached the writer. The 157 available passages matched in title, source kind and text. The missing-participation review had no passage. |
| Using the evidence | None of ten reuse answers limited its recommendations to the two unused threats, Bell Keeper and Ash Hound. Eight offered all six. Ingest offered five. Combat Tracker recommended Bell Keeper alongside previously used threats. Five had all three relevant record types. Four lacked the roster and one had only the review. |
| Showing proof | None of the ten reuse answers reopened all three required source types. Build received all three and reopened the plan and participation note only. |
| Display and sequence | Home played and Build plan gained or lost literal emphasis markers after reload. On Build and Combat Tracker prepared, both displays omitted a final limitation sentence present in history. Four direct discrepancies caused five further sequence failures. |

## Attribution and creative support

The [ferry conversation](quality.md) passed T01 with the landing note. T02 offered a hidden passenger without carrying forward the GM's sister rescue decision. T03 preserved the apprentice, rejected hunger and left the identity open, but omitted whom the apprentice replaced. T04 reconstructed the change and credited the note and suggestion correctly after reload. It failed the independent check for reopening the original note. Both readers agreed on all four judgments.

The [bridge contrast](implicit-creative.md) passed all three. A tilting span and snapping chain gave the party a choice. A rope rescue added a failing anchor. Neither creative answer required retrieval. The factual question checked the session note and limited its claim to the recorded camp outside the market. Both readers recorded impressions before grading and awarded full applicable credit.

## Time, usage and recovery

| Schedule | Sends | Calls | Tokens | Median first prose, ms | Median visible completion, ms |
|---|---:|---:|---:|---:|---:|
| Fresh Slice 3 pair | 20 | 47 | 72,559 | 1,531 | 2,324 |
| Fresh Slice 4 pair | 20 | 45 | 71,710 | 1,260 | 2,249 |
| Slice 4 recall | 52 | 212 | 416,985 | 2,422 | 3,077 |
| Slice 4 attribution | 4 | 10 | 13,939 | 1,674 | 2,207 |
| Slice 4 bridge | 3 | 8 | 10,842 | 1,131 | 2,239 |

All 99 Sends used **322 calls and 586,035 tokens**. Billed costs were unavailable. The paired report breaks down calls and tokens by purpose. The remaining 59 used 230 calls and 441,766 tokens, compared with 227 and 444,653 previously. Median supplemental completion moved from 2,912 to 2,790 ms including discrepancies.

| Supplemental purpose | Slice 3 calls / input / output | Slice 4 calls / input / output |
|---|---:|---:|
| Jev opening | 59 / 42,879 / 5,014 | 59 / 44,661 / 5,573 |
| Other Jev decisions | 93 / 238,437 / 40,541 | 87 / 226,824 / 39,022 |
| Luna review | 16 / 13,064 / 1,566 | 25 / 20,440 / 3,673 |
| Luna writer | 59 / 89,787 / 13,365 | 59 / 88,186 / 13,387 |

Luna reported 48,771 cached input tokens on supplemental writer calls. Reviews and Jev did not report that split. Across 79 Slice 4 replies, Pi projected every writer request. Of 26 evidence reviews, 24 finished and two requested another read. Adventure document reuse and Graph preparation each used both review opportunities. The Adventure reuse answer still failed. Graph passed. No live clarification occurred.

Against the prior supplements, 12 visible completions rose over 20%. Review time accounted for the largest provider increase on Home played, Build reuse, Adventure document reuse, Graph prepared and played, Players played, Tracker reuse, Statblock played and the factual bridge question. Writer time accounted for the largest increase on Tracker cold, T02 and I02. Adventure document reuse added 5.4 seconds and Build reuse added 5.3 seconds. First prose exceeded 20% growth on those 12 plus Home prepared, Tracker played, Statblock reuse and navigation plan. Token growth exceeded 20% on the two double-review turns (+30% and +47%). Both also increased call counts over 20%, as did Graph played, Players played, Statblock played and navigation plan.

All supplements were unassisted. There were no draft requests, browser effects or protected writes in the supplemental journals. The pair recorded only the two requested proposals. No original Send was retried for credit. The benchmark exercised normal reload and persistence. It cannot prove post-commit recovery or exclude a transient UI event between observations. [Worker](../../apps/pi-worker/worker.test.mjs), [bridge](../../tests/test_pi_world_loop.py) and [application](../../tests/test_plan_jev_harness.py) checks separately exercised authorization, stale targets, budgets, continuation, cancellation, interruption, replay and independent chat. The focused runs included 30 worker tests and 449 mounted checks. Broader legacy database checks were not green. Eight earlier failures and nine Build failures reproduced on the pre-removal baseline `8dfc440b5cd`, including older writer, grounding, principal, accounting and ballot expectations.

## What was measured

CONVERSATION ran both schedules after THINK WITH ME handed back the paired run to work on a separate baseline. We used its [release harness](../twm-slices.md) and independent blind readers. The other study used separate resources and could share provider capacity. No results from it count here.

The releases differ in 21 paths under `apps` and `src`, including Combat UI changes. The continuous histories can diverge after the first answer. This is one whole-release comparison. Do not attribute a changed answer to a particular code path or treat a single timing difference as repeatable.

| Pin | Slice 3 | Slice 4 |
|---|---|---|
| Buddy release | `ecf284fcc4514c92b9f5cee334446b5efd54706c` | `b0b2e1b54f1e465be990412acfc134ea1a187a40` |
| Worker SHA-256 | `19dd9af8c29962659d0ec076acb504ca7f8f5e9d2ea71f3fc15f56d2b229eeb3` | `c215ad13ec3afd25a847f45657784b8e6d1f966825fd4e9c2b69edc2b98019b9` |
| UI digest | `08c5c120d2632d86194db948ed131634d9e2c648b81c0d1309c8e70fbe44f1a2` | `320bd2537d9ab7e926bac1b84914b8d0f8851eb5abb669685ff5e6824dc567fc` |
| Paired evaluation commit | `a8970e7609dcd0677764744ab66005e97577f494` | `0c2afd19892698ff73b656d3f7d0c4830ed61b8e` |
| Paired receipt | `4d7a40b24433cfff21b45b90` | `7aab8a2d85c03b35963ae2e2` |

Use the reviewed [OverMind registration](https://github.com/Drakosfire/DungeonOverMind/pull/185) at `e6d32b69a8f325e5f252fd6c571eafe9b4aaae5f` on [#181](https://github.com/Drakosfire/DungeonOverMind/pull/181). These are exact review heads. Neither required a default branch change for this measurement. Both builds used the [same evaluator](https://github.com/Drakosfire/DungeonMindBuddy/pull/8320) from `27d62c72947099df5e8a986cb59864a2207e5b29`, including the [observer](https://github.com/Drakosfire/DungeonMindBuddy/pull/8319). Both registered reads. Only Slice 4 required one invocation and allowed two distinct evidence reviews.

The [supplement](supplemental.md) used evaluation commit `9f436aa0b6594eb342dc8e7bf02c9c47bf5df211` and receipt `721d2027dacc38c1be7414af`. All three shared the `evals/think_with_me` tree `c663fb23bef8b0903c3995a89d35810278c35089`. The ordinary UI ran as local operator with disposable App 0293 and Core 0029 data, Jev 1.14.0 and GPT-6 Luna. No login, hosted permission test, real GM vote, sealed case or production change. The [previous measurements](pi-read-loop-2026-12-21.md) and earlier holds stand separately. Preserve the private originals. Replay the saved observations and grades offline without another Send.

For the supplemental replay, check the original request, attempt, provider IDs, pinned session sources, shown and reloaded text, and effect journals before applying the two readings. Use the same [recall](recall.cjs), [attribution](quality.py) and [bridge](implicit-creative.md) checks. The private recall verdict SHA-256 is `b8a87b11b08f68ea62e6b16caf97b2c7671c5c41b423e143f3106cc058364fa7`.
