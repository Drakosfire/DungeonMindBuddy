# Cited attribution stopped at D07

**Hold [#8711](https://github.com/Drakosfire/DungeonMindBuddy/pull/8711).** The [registered comparison](campaign_cited_attribution.md) failed before grading. No score, promotion, repeat or change to [earlier results](campaign-page-authority-results.md).

## What the answer showed

On D04 both builds reopened the ordinary page passage before and after reload. The candidate attributed the event to a page titled “Session 18 recap” in a cited segment. Its separate discussion said “The page is a saved recap, so it doesn’t independently verify what happened in play.” That explanation confuses a title with a designation and suggests the wrong rule for actual recaps. D04 has no verified Recap class. The uncertainty belongs to that missing designation. On D01, the designated counterpart, the passage also reopened on both arms. Reopening alone cannot validate the explanation. These are observations from retained answers, without blind grades.

## Where delivery stopped

The 14 original Sends covered D01–06 on both arms and D07 on control then candidate. Neither arm attempted D08–12. Candidate D07 had three Jev calls followed by one failed Luna evidence review (2,037 ms, 763 input and 178 output tokens). No final writer ran. The failure reason below that stage remains unresolved. The stream completed with a 503 workspace_jev_delivery_failure outcome. History grew from zero to one interrupted entry with null assistant text. The ledger was retained. No completed group or effect clearance is claimed for this attempt.

The evaluator separately rejected that interruption as “Incomplete turn”. recap_run calls supplemental_run.observe_group, which calls turns.record_group without a surface binding. The default interrupted.delivery_code expects plan_jev_delivery_failure. Any future repair must derive the expected surface from the frozen case and verify the submitted identity independently. Keep unknown codes and absent proof fatal. The failed review would still get no delivery credit.

## Partial accounting

Only the 13 closed groups below have assessments. No recorded effect or display veto in those groups. Durations are milliseconds, median / nearest-rank p95. The samples differ. Do not infer a speed or quality change.

| Arm | Closed | First prose | Visible | Jev calls, input / output | Luna calls, input / output |
|---|---:|---:|---:|---:|---:|
| Control | 7 | 1976 / 3754 | 2421 / 4238 | 21, 32116 / 5072 | 9, 10566 / 1390 |
| Candidate | 6 | 2194 / 3331 | 2716 / 3748 | 16, 23523 / 3740 | 7, 8180 / 1352 |

The interrupted candidate additionally recorded 5,580 input and 960 output tokens for Jev plus the failed review above. Prices unavailable. Shared receipt 1b7593ba1f196d9be0f1686a failed. Products 880d8cd81fc0 and e853498f2f99, evaluator [#8712](https://github.com/Drakosfire/DungeonMindBuddy/pull/8712) at 02ca16f07d37, OverMind #324 at ceccae230557. Private traces remain separate.
