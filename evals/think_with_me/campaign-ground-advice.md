# Grounding advice in session records

**Hold [#8602](https://github.com/Drakosfire/DungeonMindBuddy/pull/8602).**
The candidate helped more often, but lost three previously successful reuse
answers and one factual correction. Both targets remain open. Keep the
[reference](campaign-recall-main.md) and [earlier experiment](campaign-session-options.md)
separate. No deployment or promotion.

| Frozen measure | Reference 935b2d5 | Held e0ec7dc | Candidate 62ff7304 | Target |
| --- | ---: | ---: | ---: | ---: |
| Recall | 41/52 | 43/52 | 45/52 | 49/52 |
| Reuse within recall | 5/10 | 5/10 | 7/10 | 9/10 |
| Other recall | 36/42 | 38/42 | 38/42 | |
| Attribution | 2/4 | 2/4 | 2/4 | 4/4 |
| Implicit creativity and factual contrast | 2/3 | 3/3 | 2/3 | 3/3 |

## What changed for the GM

Buddy received a plan, prepared roster and play account for all ten reuse
questions. Nine answers cited all three, up from six in the previous experiment
and down from ten in the reference. The new guidance separates recorded facts
from practical next steps. All four earlier omissions described preparation.
Three placed that claim in uncited advice and one linked a scene note about a
reserve. More retrieval would not supply the missing link in those answers.

Against the reference there were eight gains and four losses. Home R01 was
the first change, a gain. Graph R02 and Combat Tracker cold also gained.
Home, Adventure Run, Graph, Players and Ingest gained reuse passes.

| Remaining recall miss | What the saved answer or trace showed |
| --- | --- |
| Build R04, first miss and loss | Identified both histories but recommended only the reserve. |
| Combat Tracker R04, loss | Cited all three records but offered neither option. |
| Statblock R04, loss | Offered both options. The preparation claim lacked the roster citation. |
| Adventure Prep R03, loss | Added a participant from a different session after a correction. |
| Adventure Prep and Run R01 | Read the next adventure instead of a completed session. Zero session reads on both. |
| Ambiguous cold | Recognized the tie and asked which session, after listing both sets of participants. The frozen check requires clarification before naming any. |

T01 and T03 passed. T02 remains unknown. T04 failed with a sister attribution
error and no exact note reopened. I01 stayed green, I02 gained and I03 lost.

## What the readers could verify

Keep both original verdicts. Two apparent inventions need a better evidence
check in future grading.

- I03 correctly left the bridge incident unresolved. Both readers flagged a
  reference to travel as unsupported. The verified writer request included
  the Market plan with the passage “Travel.” The readers received a wagon
  description and the camping note without the plan. The grade cannot
  establish that Buddy invented that passage.
- Adventure Prep R01 was marked fabricated. The writer had the saved title
  and the next-session text it reported. The reader packet supplied only the
  later text alongside the completed sessions. Regardless of that flag,
  Buddy failed to answer the historical question.

Before another assessment, verify that a reviewer can check an attributed
passage against the authorized input for that turn. Keep the requested
session and expected answer independent of what Buddy happened to retrieve.
Preserve frozen grades and compare any revised method separately.

## Verification and limits

[Buddy #8605](https://github.com/Drakosfire/DungeonMindBuddy/pull/8605)
at `be44f4fba7a4feffc8145c1ec52b259835f00ee8` and
[OverMind #283](https://github.com/Drakosfire/DungeonOverMind/pull/283)
at `c8b8d0770c8bc42975fc76ec1f77bc44b9b0d9e3` bound
`buddy-campaign-ground-advice`. One local operator run, 25 groups, 59
original turns. No repeat or control resend. The candidate includes Build,
recap, chronology, Combat and UI changes since the reference. The models,
profile, worker, prompts from the GM, budgets and scoring schedule remained
fixed. This descriptive comparison cannot isolate the advice instruction.

The final writer received session advice on 42 turns, including all ten R04
turns. The time tie component appeared only on ambiguous cold. After removing
both additions and normalizing whitespace, instructions still differed on
Adventure Prep R04 and I03. Neither new component reached I03.

All 59 observer chains and delivery checks passed. No assisted reload,
hard delivery failure or monitored campaign write. Two readers graded in
opposite orders. A third resolved disputed fields on seven recall positions.
All 139 review receipts replayed. Completed receipt
`cf0ea11d666b70ccc11837d3`, private report SHA256
`80ce05227034b7249367014cebaff103a1e031cf0b9d4900de58327f6bb39a1b`.

| Product traffic, 59 turns | Reference | Candidate |
| --- | ---: | ---: |
| First prose median / p95 ms | 2221 / 3251 | 2039 / 3431 |
| Visible completion median / p95 ms | 2586 / 3921 | 2489 / 4083 |
| Reuse completion median / p95 ms | 3559 / 3934 | 3796 / 6661 |
| Jev 1.14.0 / GPT-6 Luna calls | 163 / 62 | 161 / 64 |
| Input / output tokens | 412375 / 63733 | 413748 / 62919 |
| Priced calls | 0/225 | 0/225 |

Nearest-rank p95. For ten reuse observations it is the slowest answer.
Dollar cost unavailable. No hosted or Elderwyld outcome is inferred.

## Review evidence for future comparisons

Historical readers keep their original packets. A separately registered
diagnostic may opt in with `writer_sources=True` on
`full_report.early_recall`, `journey_batch` and `journey_report`. Use the
same setting throughout and a fresh private review directory. Changing
packets invalidates review receipt replay. Do not reuse a score from one
method as a result under the other.

The optional supplement verifies the scheduled turn, completed answer and
last writer request before either reader sees it. For Adventure and Build it can supply
the saved title and excerpt. Unavailable reads add no evidence. For attribution and bridge questions
it can supply the original travel plan. Only recognized fixture values
are included. An empty supplement says nothing about other reads. Session
outcomes, source attribution and citation reopening keep their own checks.

Offline inspection of the reference, earlier experiment and grounded advice
run found two, four and four turns respectively with these extra facts.
The reference bridge writer received only the camping note. Both experiments
also received the travel plan. No grades were changed.
