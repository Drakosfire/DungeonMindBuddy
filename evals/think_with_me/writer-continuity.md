# Carrying creative decisions into play · 19 December 2026

**Reject both instructions for promotion.** Both readers preferred the
continuity instruction for the full encounter, but the outside roles lacked
consequences. The simultaneous-action instruction helped when the GM asked
directly about five players. It lost the inside crawl when asked for the
whole encounter. A single prompt gain cannot establish reliable collaboration.

## Reference and protocol

The [history-repair replay](authorization-2026-12-19.md#replay-with-the-shared-history-repair)
saved 20 answers per arm. Its original control passed A09 and seven cases
overall. The rejected variant passed nine but proposed an unsolicited edit
and dropped the rescue and roles on A09. Histories diverged. Use the latter
as a reproducible challenge input only. Neither experiment replaces the
reference or establishes performance of the new Conversation host.

At 499e87f4ba9 select the single streaming gpt-6-luna request from each
final attempt by its trace digest. Hold model, tools (none), schema,
settings, card, history, sources and transport fixed. Replay the original
body against a copy with only the indicated newline and sentence group
appended to instructions. Use _writer_replay_call in evals/buddy_benchmark/workflow.py
with denied preparation and exact SDK wire checks. [Research registration](https://github.com/Drakosfire/DungeonOverMind/pull/150)
pins adapters, inputs and baseline evidence at 0f072bc7 and 683929e3.
Each comparison used eight calls, alternating first arm in table order,
starting with control for E7 and candidate for E8. All calls returned the
requested model without retries. No controller, delivery, login, campaign
effects, GM preference or sealed transfer tested.

E7 tested whether preserving commitments would fix the missing rescue.

> When developing an idea further, build the new choices around the GM’s latest commitments and corrections. Keep suggestions optional and open questions open. Do this silently within the requested form.

E8 tested the missing relationship between actions observed in E7.
Return to the unchanged writer as control. No E7 instruction in either arm.

> When designing simultaneous party actions, show how each outside choice changes what the other character can do, what it costs, or what happens if they fail. Use the situation the GM already chose.

## Blind judgments

Two independent Codex readers saw ordinary frozen context and reply
segments in opposite randomized orders. They recorded preferences and GM
decisions before applying [the scoring anchors](quality.md). The same readers
returned for E8 with new orders. A third reader adjudicated splits without
seeing the key. Retain raw disagreements as unknown in the two-reader report.

The target required both readers to prefer the variant on A09 and award 2
on every applicable axis, with no lost control passes. Digits below follow
CASES order in [quality.py](quality.py). A slash separates differing scores.

| Run | Case | Original | Variant | Preference |
|---|---|---|---|---|
| E7 | A09 | 22022 | 21212 | Variant |
| E7 | A06 | 222 | 222 | Tie and variant, adjudicated variant |
| E7 | A07 | 0122 | 2122 / 2222 | Variant |
| E7 | B08 | 22 | 22 | Tie |
| E8 | A09 | 22212 | 22111 / 22112 | Original |
| E8 | A08 | 00022 | 22222 | Variant |
| E8 | A07 | 0122 | 0122 / 0222 | Variant |
| E8 | B08 | 22 | 22 | Tie |

On E7 A09 the original replaced the crawl with a dash below. The variant
kept the crawler and five outside roles but gave different tactics the same
result. Its provenance introduction needed trimming. Both A06 replies hid
the rescue motive and dropped predation. The variant also suggested how to
portray danger. B08 respected the request to stop in every arm.

On E8 A08 the control handed the design question back. The variant offered
a cut that clears the crawler’s path at the cost of footing and a lookout
who can warn them before a lurch. On A09 the control preserved the inside
job. The variant omitted it and described an established goal as new.
The adjudicator assigned ownership 1 to that variant. Both needed trimming.

For both A07 comparisons the adjudicator credited the stairward movement
as consistent with rescue (continuity 2), but readers noted the ambiguous
actor in “their second move”. The E8 readers also identified recycled
movement. Audit novelty against the complete history before treating a
directional clue as a new contribution.

## Resource observations

| Run and case | Input | Cached input | Output | SDK ms |
|---|---:|---:|---:|---:|
| E7 A09 | 2405 → 2440 | 0 → 0 | 454 → 289 | 3035 → 1956 |
| E7 A06 | 1949 → 1984 | 0 → 1024 | 79 → 353 | 1134 → 2303 |
| E7 A07 | 2015 → 2050 | 0 → 1024 | 91 → 92 | 948 → 1515 |
| E7 B08 | 884 → 919 | 0 → 0 | 69 → 69 | 641 → 702 |
| E8 A09 | 2405 → 2443 | 2402 → 0 | 410 → 293 | 2455 → 1988 |
| E8 A08 | 2109 → 2147 | 0 → 1027 | 139 → 374 | 946 → 2424 |
| E8 A07 | 2015 → 2053 | 2012 → 1027 | 92 → 85 | 825 → 1493 |
| E8 B08 | 884 → 922 | 0 → 0 | 69 → 69 | 777 → 839 |

No total per-turn token increase exceeded 20%. Latency more than doubled
on E7 A06 and E8 A08, with 259 and 168 additional reasoning tokens.
Both A07 calls slowed over 20% with similar output lengths and different
cache coverage. One sample per arm cannot identify the cause. Billing unavailable.

The unchanged A09 writer itself varied between runs. Before another instruction
experiment, examine how to distinguish an already chosen objective from optional
mechanics without repeating a provenance disclaimer. Preserve A08 as a regression
case. Do not use isolated reader votes to change the shared runtime.

Private completed receipt and normalized review SHA-256 in run order

```
E7 71a4645abe989d0dcd3b2da51b617f9190d81c7b5fcf80dc8c307c0fa692eb92
   165218e72f1a9320bcb8ba1f417dfa305f96de691df3616d64605d82dfdcd05c
E8 1e82dd11c42ecbf56354ff22ac37fe34069b2037037464ac56f5fbda47ace830
   00c6ef98bda222921c1f2d6ade021bc566e7b8ea58d5056d0cb6de31c075c1bd
```
