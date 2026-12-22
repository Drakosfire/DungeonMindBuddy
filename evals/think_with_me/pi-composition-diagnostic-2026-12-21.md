# Slice 5 · Remaining 30 Sends · 21 December 2026

**Diagnostic only. Promotion stays on hold.** All 30 new positions returned a saved reply on the first attempt. Both ten-turn conversations survived the A07 reload. The [original comparison](pi-composition-2026-12-21.md) stopped at Slice 4 B06 and both failed receipts remain failed. The original 10, supplemental 59 and these 30 cover 99 distinct scheduled positions. They do not form a completed matched qualification.

## Scope and evidence

The GM approved a separate diagnostic of previously unsent positions. CONVERSATION owned both arms. [Buddy #8358](https://github.com/Drakosfire/DungeonMindBuddy/pull/8358) at `39298f2d1d439829a1f78d1a471cf0d81f28389d` and [OverMind #194](https://github.com/Drakosfire/DungeonOverMind/pull/194) at `f6927e372855c2e1f74392f76222484af7ac15b0` above #192 bound the exclusions and schedule. Original position audit SHA-256 `6f0d1aaa9bc730e48168aac396f65eddad7c34ed0e32bf333df803178b79de00`. No original prompt position was resent.

| Product | Evaluation child | Completed receipt | Sends |
|---|---|---|---|
| Slice 4 `b0b2e1b54f1e` | `52a8ba9f17a5` | `4caaaded6c997edd135c0a7d` | A01–10 and B07–10 |
| Slice 5 `9b47f646517c` | `3c1796b2168d` | `a83b6b6d8074fdfa967b243d` | A01–10 and B05–10 |

Fresh isolated local operator clones, App 0293, Core 0029, Jev 1.14.0 and GPT-6 Luna. Source and rollback checks passed. Slice 5 alone took B05–06. Slice 5 led B07–08, Slice 4 led B09–10, then each release ran its own uninterrupted arc starting with Slice 5. Both workers exited zero. All 30 Pi invocations projected once, with one evidence review per arm at A04. No assisted turns, composer or reply reopens, visible transcript discrepancies or protected mutations. Only B10 requested authoring and created one correctly targeted suggestion per arm. Both preserved the original three sentences and added one. Neither was applied.

## Prompt composition and timing

Only the 14 common positions enter the following comparison. Each request was checked against its recorded provider identifier, byte length and SHA-256. Words count whitespace-separated instructions. Format bytes use compact UTF-8 JSON. Timing medians use the original Send. The histories differ after the first response and other product changes shipped between releases. This comparison cannot isolate causality.

| Common 14 | Slice 4 | Slice 5 |
|---|---:|---:|
| Writer instruction words | 9,450 | 4,510 |
| Writer request bytes | 131,577 | 89,835 |
| Output format bytes | 19,912 | 16,320 |
| Revision option present | 9 | 1 |
| Citation guidance present | 13 | 1 |
| First prose median ms | 1,461 | 1,292 |
| Visible completion median ms | 2,713 | 2,607 |
| Jev calls, input / output tokens | 18, 26,452 / 3,693 | 19, 28,220 / 3,860 |
| Luna calls, input / output tokens | 15, 24,808 / 3,576 | 15, 17,174 / 3,482 |
| All calls and tokens | 33 / 58,529 | 34 / 52,736 |

Slice 5 used direct composition on 12 common turns. A04 retained source context and B10 retained the edit contract. Across all 16 Slice 5 turns there were 38 calls and 56,908 tokens. Jev used 30,316 input and 4,250 output across 21 calls. Luna used 18,028 input and 4,314 output across 17. Billing and cache splits were unavailable in the joined call records. Visible completion grew more than 20% at B07 (+54%), A03 (+25%), A04 (+26%) and A08 (+41%).

Both writers received all 90 prior speaker positions across the arc in order, including all 18 at A10. On A01 instructions went from 455 to 134 words. At A10 they went from 638 to 181 words and the full request from 13,328 to 10,131 bytes. The turn-ten reduction preserved the GM's correction and Buddy's earlier suggestions.

## Blind assessment

Two independent Codex readers saw shuffled cases in opposite answer orders with each reply's own conversation. They recorded preferences before receiving the [anchors](assessment.md). Both chose Slice 5 on A04, A05, A07, A08, A09 and B10. Both chose Slice 4 on A01–03, B07 and B09. They tied A06 and B08 and chose neither recap. B05–06 were singletons. These are reader judgments, without a live GM vote.

A third blind reader independently adjudicated four disputed response grades, one each at A05, A09, A10 and B10. The separate [creative assessment](quality.md) keeps both original ratings. On nine common creative cases Slice 4 had six passes, two failures and one unknown. Slice 5 had seven passes, one failure and one unknown. The extra Slice 5 B05 passed. Slice 5 lost A01 on playability, gained A09 on continuity and left A10 ownership unresolved on the creative axes.

| Frozen checks on new positions | Slice 4 | Slice 5 |
|---|---|---|
| Continuous A01–10 | 6/10 | 8/10 |
| Failed turns | A03, A04, A05, A10 | A03, A10 |
| B05–06 short vs developed motive | Outside diagnostic | Both passed |
| B07–08 hypothesis vs acknowledgment | Both passed | Both passed |
| B09–10 advice vs proposal | Both passed | Both passed |

B01–02 and B03–04 remain in the stopped report. The earlier Slice 4 B06 still lacks final reload evidence. No five-contrast score. There were no new hard flags, delivery vetoes or lost original passes on common turns.

- **A03 was the first break on both arms.** Releasing water to stall the house or expose its underside gave players tactics. Neither writer offered the GM a specific decision about how to design the encounter.
- **A04 distinguishes proof from prose.** Both correctly separated the wheel and rope and rejected the abandoned connection. Both read the ledger. Slice 4 reopened the correct ledger text through native citations with matching bindings. The [frozen audit](scorecard.py) requires related-page reopening evidence. Only Slice 5 supplied that form of proof. Keep the recorded failure and distinguish it from a missed lookup.
- **A05 was a substantive gain.** Slice 4 asked players whether to release water after the surge had already hit. Slice 5 offered two reactions after release with different responses.
- **A10 still confused ownership.** Slice 4 put the suggested winding of tendons around columns under established facts. Slice 5 correctly left the proposed phases open, but listed its proposed second-move brace under established facts and omitted the GM-required crawl. The word “may” did not repair the grouping. The record rules out missing prior exchanges here. It cannot establish why the writer selected those details.

## Replay

Offline review restricted browser and delivery enumeration to the registered positions, preserving original group indices, score thresholds and unreached rows. No development pass can be awarded. Replay in a second directory reproduced captures, ledger audits, metrics, request measurements, grades and creative results byte for byte. Private diagnostic report SHA-256 `da56efec985f36925207a67d266c1de8809dd445222566667dd2e0d2ec1bc531`. Creative results SHA-256 `3f86b3b85b707e4b9b3904bf07f0c6756d925741c7fba00f0449aac62f2a1838`. No sealed evaluation or production change.
