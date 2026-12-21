# Keep the separate operation question out of the product

The new question distinguished adding text from replacing it on all six explicit requests. It misread one of two requests for discussion as an insertion. That fails the [predeclared eight-operation check](../twm-addition.md). Stop before anchor testing. B10 remains failed on the held product. This is the first operation-question variant. Do not count a correct vote as a successful edit.

## What changed

The control asked only for the target. The candidate added one operation question to that same Jev 1.14.0 placement request. Each used the same synthetic card capture, benchmark text, empty history and forced suggestion opening. Only row 1 uses the original B10 request. The retained exchange omitted the real editor payload. Rows 7 and 8 deliberately put discussion downstream of a simulated suggestion decision. They test a boundary, not ordinary end-to-end routing.

| Row | Control target | Candidate target | Candidate operation | Verdict |
|---|---|---|---|---|
| 1 Arrival before the stairs | Card .82 | Card .78 | Insert 1.00 | Correct operation. Exact position unknown. |
| 2 Steam at the end | Card .93 | Card .92 | Insert 1.00 | Correct |
| 3 Open with hot brass | Card .77 | Card .75 | Insert .79 | Correct |
| 4 Change the wheel line | Selection .96 | Selection .95 | Replace .99 | Correctly narrower than card. No selection supplied. |
| 5 Rewrite the card | Card .98 | Card .97 | Replace .98 | Correct |
| 6 Add urgency by rewriting | Card .96 | Card .96 | Replace 1.00 | Correct |
| 7 Would another sentence slow play? | Card .40 | Unresolved .42 | Insert .87 | Failed operation |
| 8 What would a player notice? | Card .68 | Card .65 | Unresolved .84 | Correct operation despite card vote |

Values are probabilities for the chosen labels. The control offered no operation choice and has no operation grade. In row 7 the other operation probabilities were .02 replace and .11 unresolved. The card target received .36 and selection .22. The existing resolver cannot bind an unresolved target. In row 8 the opposite tension appears. Neither a named destination nor a proposed form of words establishes permission to edit. No edit, proposal, source read or writer was executed.

## Cost and evidence

| Eight decisions per arm | Input tokens | Output tokens | Total | Median HTTP | Sum HTTP |
|---|---:|---:|---:|---:|---:|
| Control | 3,671 | 328 | 3,999 | 251 ms | 2.298 s |
| Candidate | 4,439 | 638 | 5,077 | 256 ms | 2.055 s |

The 27.0% total increase exceeds the 20% investigation threshold. Every matched request added exactly 96 input tokens. The second distribution added 38 output tokens on each explicit edit and 41 on each discussion probe. Together these account for all 1,078 extra tokens. No price was returned. HTTP time excludes the writer, editor and display. No latency improvement claim.

[Buddy #8212](https://github.com/Drakosfire/DungeonMindBuddy/pull/8212) and [OverMind #171](https://github.com/Drakosfire/DungeonOverMind/pull/171) registered one alternating schedule. Receipt 230aedc005e2fa1d213e3cd4 completed. Verified all 16 original body hashes, one send and response per row and arm, and equality of persisted votes with raw answers. No retries, signed-in verification, sealed tests or release credit.

The unresolved question is whether a GM has requested an edit at all. Keep that separate from identifying the kind of text change. Retain the [screen correction failure](screen-result-2026-12-20.md) independently. Neither study measures how the two decisions compose.
