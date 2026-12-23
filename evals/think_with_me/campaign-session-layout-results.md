# Grouping evidence by session did not improve reuse

**Hold.** Five of ten reuse answers passed, three failed and two had split grades. The strongest retained run passed eight. All six factual controls passed, including clarification of a tie. Keep the [mounted reference](campaign-context-recall.md#latest-supplied-group-experiment) at 47/52 recall and 8/10 reuse.

## What the GM would notice

- Players gained a pass. Adventure Run and Combat Tracker lost passes. Adventure Run recommended only the reserve option and cited only the plan. Combat Tracker offered both options with a playable hook, but omitted the required roster citation. That missing citation alone costs a pass under the existing benchmark.
- Statblock still missed. It described the cut option without recommending it.
- Home and Ingest moved from pass to unknown. Readers disagreed whether calling an unused opponent a returning threat implied a previous appearance. Preserve both judgments. A GM could reasonably distinguish returning to the plan from returning to the fight.

## Evidence and scope

[Buddy #8752](https://github.com/Drakosfire/DungeonMindBuddy/pull/8752) and [OverMind #340](https://github.com/Drakosfire/DungeonOverMind/pull/340) changed only the layout of existing records in the first writer input. Each group held its own plan, preparation and review entries when present. Reversing the layout restored the exact SDK bytes for all 16 requests from receipt `9bab0d921bafe0d1eedbd52a`. The instructions, output schema, prior dialogue and authorized evidence stayed fixed.

Receipt `e8e3e9cf55d4d4295f2528a7` completed 16 GPT-6 Luna fast requests at low effort. No control resend, retries, tools, browser, campaign writes or hosted tests. Every quote resolved against the original ledger. That check establishes a text match only. Two independent readers assessed content in opposite orders. A separate pair saw only the claim, title, record class and exact quote.

Of 37 reuse claims, both readers supported 16, found 14 exceeded the record’s authority and judged five insufficient. Two were split. None of the ten answers had independent support for every cited claim. This audit is separate from the frozen grades. In Graph, the plan listed a threat. Buddy attached that plan to a sentence also asserting preparation and reserve status. The other evidence existed, but the quote alone could not establish those facts.

## Resources and decision

| Measure | Retained writer | Grouped writer |
|---|---:|---:|
| Input tokens | 34,975 | 34,065 |
| Output tokens | 5,932 | 6,327 |
| Median provider duration | 2.532 s | 2.452 s |
| Nearest-rank p95 | 3.419 s | 4.774 s |

Grouped time to first prose was 1.462 s median and 3.439 s p95. Total provider time was 36.405 s. Dollar prices unavailable. Separate samples cannot establish a latency change or isolate the cause of each regression.

The comparison failed the 9/10 threshold, retention of prior passes and independent support requirements. Do not ship this grouping. Investigate whether the existing citation representation lets a GM inspect all premises behind a single recommendation. Check saved and reopened evidence separately before changing the writer again.
