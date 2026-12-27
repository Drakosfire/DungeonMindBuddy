# Shared document targeting

A selection can supply inspiration while the destination is a different document. A follow-up move uses the previous edit identity and a destination in the current revision. The GM can undo each change independently.

## Evidence from isolated Elderwyld copies

| Comparison | What changed | Timing, tokens and estimated cost |
| --- | --- | --- |
| [Build 419](https://github.com/Drakosfire/DungeonOverMind/pull/419) | Serving appended outside the section, leaving the dependent move unscored. Candidate passed 11 checks. The positive fixture grouped existing material under Encounters. The original missing-heading case remains separate. | Combined Luna time 8.50 → 4.06 s. Input/output 17,135/2,060 → 17,424/1,114. $0.002231 → $0.001786. |
| [Adventure 421](https://github.com/Drakosfire/DungeonOverMind/pull/421) | Six passes, five failures and one unscored check → 12 passes. | HTTP insert/move 5.32/2.05 → 3.12/1.66 s. Four Jev decisions reused. Including original decision times would give approximately 4.04/2.14 s. Input/output 17,545/1,016 → 11,347/979. $0.001749 → $0.001111. |
| [Action 511](https://github.com/Drakosfire/DungeonOverMind/pull/511) | Four of four on both menus with Domain fixed. Historical comparison with 496. | Median 161 → 214 ms, including a 749 ms observation. Input 6,425 → 6,821, output 978 each. $0.000270 → $0.000286. |

These clocks cover different operations. They cannot establish a common end-to-end latency improvement. Keep the [423 hold](https://github.com/Drakosfire/DungeonOverMind/pull/423) and earlier failed attempts separate.

## Serving evidence

- [Combined deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52071626644). In a signed-in disposable World, selected text from one Build page inspired an encounter at the end of another page’s Encounters section. A follow-up from Adventure moved it above the first encounter. Reload and two independent reversals preserved the source and restored the destination. Trace windows were 4.8 and 4.2 seconds. The actual Session 32 and 33 documents stayed in the isolated comparison.
- [Paragraph placement](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52073807259). A signed-in amendment to draft 2 followed by a move from Home survived reload. Both reversals restored the original Markdown. Draft 1 and the page stayed unchanged. An already open editor retained the older revision until reopened.

## Coverage boundaries

Controlled browser checks used simulated providers across desktop and narrow entry points. Eighteen of twenty passed initially. Two Play checks passed after restoring the worker. The combined release retained twenty private trace exports across nine workflows. Signed-in checks above are a separate sample.

Build pages, Adventure cards, Play notes and reflections, Combat notes and numbered drafts have distinct owners. A change to prose cannot advance play or alter combat mechanics. Statblock flavor and rules text belong to the structured definition editor. Sheet fields belong to import review or a read-only sheet. Neither exposes a revisioned Markdown destination here. Graph facts, media and roster identities retain their own operations.

## Follow-up at review time

[Open draft refresh #9503](https://github.com/Drakosfire/DungeonMindBuddy/pull/9503) protects unsaved typing while refreshing a clean editor on a newer receipt. The [#9504 activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/52075555794) timed out before connecting in attempts 1–3. Attempt 4 succeeded with the same image. Signed-in verification confirmed the clean editor refreshed automatically after amendment and again after a move from Home. The move trace recorded move_paragraph_id and 4.1 seconds. Reload preserved the result. Undo closed the editor. Reopening confirmed the intermediate text, then a second Undo and reload restored both drafts with the Build page unchanged. The serving integration includes Play changes whose separate main reconciliation remains open in #9472, #9480 and #9492.
