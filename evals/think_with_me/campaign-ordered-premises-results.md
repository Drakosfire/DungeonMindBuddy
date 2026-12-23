# Separate premises improved source coverage but missed the reuse target

**Hold.** Seven reuse passes out of ten, down from eight on the [retained reference](campaign-context-recall.md#latest-supplied-group-experiment). All six factual controls passed. Keep 47/52 mounted recall and 8/10 reuse as the reference. No promotion.

## Where it helped and where it broke

Nine reuse answers chose the comparison format. Each gave a plan, roster and scene note in order. Eight reference answers cited all three classes. Statblock gained a pass. Players again used only a plan and missed. The two losses had all three citations.

- Adventure Prep correctly described the records and then suggested that a threat appear again. That implied an appearance the records never established.
- Ingest recommended the reserve threat and described the cut threat without offering it as another option.

Both independent readers agreed on the content grades in opposite orders. The comparison format also appeared once on a factual question. No extra tool calls or saved changes occurred.

## Does each quote support the statement?

Two separate readers independently judged the title, source class, exact quote and claim in opposite orders. All 28 quotations resolved in the original ledger. Only nine supported the full claim according to both readers. They agreed 18 were insufficient and split on one. No answer had independent support for every cited claim. Preserve the split as unknown. This is an additional diagnostic, separate from content scores.

| Source | Supported | Insufficient | Split |
|---|---:|---:|---:|
| Original plan | 6 | 3 | 1 |
| Prepared roster | 2 | 7 | 0 |
| Scene note | 1 | 8 | 0 |

For example, one sentence gave both the reserve and cut decisions, but its quotation stopped after the reserve decision. The original short-context helper returned the complete adjacent text within the same passage for all eight insufficient notes and seven insufficient roster excerpts. That is an offline projection. It does not prove the additional text resolves every issue, that a roster is exhaustive, or that a GM saw that context. No browser ran here.

The [grouped input study](campaign-session-layout-results.md) had 14 consensus source-authority violations. Here neither reader pair agreed on such a violation for any claim. The studies used different panels and generations. The result cannot isolate the cause. Attaching the right source class still leaves incomplete quotations and unsupported implications in proposed ideas.

## Reproduction and resources

[Buddy #8756](https://github.com/Drakosfire/DungeonMindBuddy/pull/8756) and [OverMind #341](https://github.com/Drakosfire/DungeonOverMind/pull/341) bound the existing ten reuse and six factual positions to the actual SDK request hashes from receipt `9bab0d921bafe0d1eedbd52a`. The optional comparison and usage instruction were tested together. All original input frames stayed fixed. Reversing the change reproduced every request byte. Receipt `98ac925a366c7ee68a73172e` closed 16 distinct GPT-6 Luna fast requests at low effort without retries or control resend. All outputs passed the extended schema, binding and original schema after projection. The experiment measures final writing only.

| Measure | Retained | Ordered premises |
|---|---:|---:|
| Input tokens | 34,975 | 42,110 |
| Output tokens | 5,932 | 5,860 |
| Median provider seconds | 2.532 | 2.163 |
| Nearest-rank p95 seconds | 3.419 | 2.859 |

First nonblank premise or ordinary segment text appeared at 1.483 s median and 2.104 s p95. Total provider time was 32.465 s. Dollar prices unavailable. Separate runs cannot establish a speedup.

The 9/10 requirement, preservation of passes and independent grounding all failed. Before extending the output schema, check how much of the missing evidence is already available in the short passage. Keep factual support separate from whether the GM receives both options.
