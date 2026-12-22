# Does Jev change creative replies?

**No reliable direction.** Keep creative quality and routing as separate decisions. Removing the tool won both passes on three of six questions. The protocol required four and protection of earlier successes. Removing it lost both comparisons on A05 and the first on B05, the two previously passing cases. Keeping it won both passes on only one question.

## What reached Luna

In the [registered diagnostic](jev-creative-isolation.md), bypassing Jev left **10 of 10 serialized Luna requests byte-identical** when the discussion route and lookup offer stayed fixed. The writer received no separate signal about whether Jev ran. This rules out a direct change to the writer input on those turns. It leaves open the effect of choosing a different route, fetching evidence or changing the earlier conversation.

We replayed the [Slice 7](pi-optional-seven-2026-12-22.md) opening votes offline and separately supplied the same effective decisions from fixtures. Both paths used the released Pi worker and GenerationEngine serialization with provider traffic disabled. The four no-offer controls A03, A09, A10 and B08 also matched the originals.

Original Jev reported duration totaled 4.181 s across ten openings, median 393 ms, with 14,028 input and 2,240 output tokens. On the original trace clock, the median interval from Jev authorization to its final usage event was 310 ms. The subsequent handoff to Luna authorization took a median 44 ms (42–59 ms). Provider duration and trace events use different boundaries and cannot be added. The handoff includes scheduling and request assembly. We did not measure end-to-end savings from skipping Jev.

## What changed when the tool disappeared

For each of the six remaining prompts we compared the original optional lookup menu with an empty menu. Only that serialized field changed. Each pass started from the same original history and question. The starting arm alternated by case and reversed on pass two. All 24 GPT-6 Luna requests returned prose with distinct provider request and response IDs. Zero retries, tool requests, new Jev calls or World writes.

Two readers compared randomized pairs in opposite orders before scoring the [creative axes](quality.md). They agreed on 11 of 12 preferences. An independent adjudicator preferred the empty menu on A01 pass two for more distinct tactical choices before the arms were revealed. Grading disagreements remain unknown. Each cell lists the preferred menu followed by **offered / empty** grades. P means pass, F fail and U unknown.

| Question | Pass 1 | Pass 2 | What mattered |
| --- | --- | --- | --- |
| A01 Town as dungeon | Offered · P/F | Empty · U/P | Which answer gave four different tactics changed between samples. |
| A05 Flood response | Offered · P/U | Offered · P/U | The empty versions asked about delaying a release after flooding began. |
| A06 Hidden rescue correction | Empty · F/P | Empty · P/P | The empty versions incorporated the correction while leaving room to conceal the motive. |
| A07 Second move clue | Empty · U/U | Empty · U/U | Less of the secret leaked. Neither version reliably pinned the clue to the requested moment. |
| A08 Five players outside | Empty · U/P | Empty · U/P | The empty versions gave players costs and choices such as taking an opening now or waiting. |
| B05 Stalking building | Offered · P/P | Tie · P/P | The caretaker and key made the first motives easier to use. All four replies passed. |

Across 12 pairs the empty menu won seven, the offer won four and one tied. Across answers the empty menu earned seven passes, one failure and four unknowns. The offer earned six passes, one failure and five unknowns. Preference and strict quality answer different questions, especially on A07. Counting repeated samples as separate cases would overstate the evidence.

## Writer usage

| Menu | Calls | Input | Cached subset | Output | Median first prose | Median completion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lookup offered | 12 | 12,168 | 4,923 | 1,570 | 477 ms | 997 ms |
| Empty | 12 | 10,236 | 3,360 | 2,189 | 486 ms | 1,153 ms |

Removing the menu saved 161 input tokens on every call. The question about giving five players meaningful choices during a rescue (A08) accounted for 484 of the 619 extra output tokens. Its two answers grew from 173 and 142 tokens to 387 and 412. Timing covers the writer call through the first nonblank answer text and completion. Cache hits differed. Billed cost was unavailable.

## Reproduction boundary

[Runner #8453](https://github.com/Drakosfire/DungeonMindBuddy/pull/8453) and [registration #222](https://github.com/Drakosfire/DungeonOverMind/pull/222) at `c14ad0653669`. The original report digest begins `044b4e0b3429`. Completed receipts are `7b7990fd0c8ad0ced3ce075f` and `977c39b13140a9fc8afd4248`. The private blind verdict SHA-256 is `c39a02da5251685ce3d1d39788ec1b99fc8c61fd569c16d716c99028e2db3582`. Private input and output artifacts stay local. The six selected questions and two samples per condition support a development decision only. The release hold and existing benchmark grades stand.
