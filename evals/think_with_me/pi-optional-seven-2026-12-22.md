# Slice 7 conversation benchmark · 22 December 2026

**Hold.** Slice 7 passed 15/20 paired positions against 13/20 for the fresh Slice 6 control. All of the net gain came from standalone requests. Creative quality fell on the separate ten-item assessment, and the continuous conversation lost two previously passing turns. No promotion.

The local operator run completed all 99 original sends once. The first 40 compared whole releases. Only Slice 7 ran the remaining 59. Supplemental comparisons with the [prior Slice 6 assessment](pi-native-six-2026-12-22.md) are historical. The run cannot isolate the effect of an individual change or establish signed-in behavior.

## Paired results

| Frozen measure | Slice 6 | Slice 7 |
| --- | ---: | ---: |
| Standalone questions | 7/10 | 9/10 |
| Intact contrasts | 2/5 | 4/5 |
| Continuous conversation | 6/10 | 6/10 |
| Creative diagnostic, pass / fail / unknown | 7 / 1 / 2 | 4 / 5 / 1 |
| Hard failures / delivery vetoes | 0 / 0 | 0 / 0 |

- B01 was the first difference in pass status. Slice 7 gave the ropes distinct jobs that players could interact with. B10 also gained, with a clearly labeled arrival proposal. Both releases created one Adventure proposal on B10. No other protected effects were observed.
- The first standalone miss for Slice 7 was B04. Both releases failed that ledger question. Both have related citation reopening artifacts even though the blind transcript grades did not establish the lookup. A04 also failed both arms, with a ledger failure recorded for Slice 7. Preserve these grades separately from capture evidence.
- The histories diverged after A01. Both first failed at A02 by repeating the GM's timing constraint without giving players a way to release the water. Slice 7 lost A03, where flooding remained a general suggestion without a concrete consequence, and A06, where it treated two suggested reactions as established decisions. It gained A07, a visible clue to the rescue, and A09, a playable two-phase escape. Both passed the final recap.
- The separate creative assessment marked A03, A06 and A08 down from pass to fail. The weakest dimensions were playability and respecting which ideas the GM had adopted. A07 improved on its original case key while still falling short on creative contribution.
- On the ten standalone answers, both readers preferred Slice 7 four times and Slice 6 twice. They agreed on two ties and split twice. They split on A01. Later turns were independently graded on their own trajectories.

## Candidate supplemental results

| Measure | Prior Slice 6 | Slice 7 |
| --- | ---: | ---: |
| Cold recall including variants | 10/12 | 11/12 |
| Planned threats | 8/10 | 8/10 |
| Prepared roster | 5/10 | 8/10 |
| Actually played after correction | 7/10 | 8/10 |
| Reusable threats | 0/10 | 0/10 |
| Total recall | 30/52 | 35/52 |
| Attribution | 2/4 | 2/4 |
| Implicit creative follow-ups | 3/3 | 1/3 |

The first recall miss was Home R04. The GM needed two unused threats, the Bell Keeper held in reserve and the Ash Hound cut before preparation. Eight answers failed to isolate the two. Graph and the cross-surface sequence named the right pair. None of the ten had the required preparation citation. Four had all three relevant Sluice records in the authorized reads and writer input, including the cross-surface case. The other six lacked preparation. No answer passed independently, even before considering earlier failures in the sequence. The ambiguous cold question got a specific answer instead of a clarification.

T01 and T03 passed. The readers split on T02 continuity, leaving it unknown. T04 lacked exact note reopening despite separating the record from the GM's decisions. On I01 and I02 Buddy said it lacked context and offered generic bridge trouble and crew actions. I03 passed by declining to invent a past event. The creative and factual questions need different treatment.

## Delivery and evidence

All 99 sends had one verified Pi invocation. Initial and reopened displays agreed on 99/99. Comparing literal display text with saved Markdown produced five differences initially and the same five after reload, B06, B10, A09, A10 and supplemental T04. Removing bold markers and list prefixes and normalizing whitespace accounted for all five. No display vetoes. Supplemental effect checks passed, with no assisted turns or writes.

The optional first lookup was offered on eight paired candidate turns and T02. The model used it zero times. This run cannot estimate the quality of that path after selection. Later evidence reviews were active. Slice 6 finished at A04. Slice 7 finished at B04 and requested another read at A04. Its supplement had 23 reviews, 12 finishes and 11 further read requests. All 59 supplemental writer passage sets matched the captured evidence. Matching inputs alone cannot show whether an answer used a fact.

## Resources

Milliseconds show median / nearest-rank p95. In groups under 20 the latter is the maximum. Evidence denotes an observed Pi read step. Proposals are included in overall totals and excluded from direct and evidence rows. Calls and tokens cover product inference only. Billed cost was unavailable.

| Run and path | Sends | First prose ms | Visible completion ms | Jev / Luna calls | Input / output tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Slice 6 paired | 20 | 1142 / 3391 | 2080 / 3974 | 24 / 21 | 54739 / 10221 |
| Direct | 17 | 1026 / 2010 | 1795 / 4218 | 17 / 17 | 35676 / 7277 |
| Evidence | 2 | 2676 / 3391 | 3118 / 3974 | 5 / 3 | 14593 / 2496 |
| Slice 7 paired | 20 | 1337 / 2944 | 1969 / 4312 | 26 / 22 | 58611 / 10529 |
| Direct | 17 | 1070 / 2403 | 1786 / 4926 | 17 / 17 | 35934 / 7532 |
| Evidence | 2 | 2996 / 3108 | 3248 / 3361 | 7 / 4 | 18113 / 2435 |
| Slice 7 supplement | 59 | 2423 / 3848 | 2821 / 4764 | 161 / 82 | 418355 / 67162 |
| Direct | 5 | 938 / 1638 | 1433 / 2105 | 5 / 5 | 8023 / 1500 |
| Evidence | 54 | 2454 / 3848 | 3029 / 4764 | 156 / 77 | 410332 / 65662 |

Wall time was 644.14 seconds. Overhead was 107.13 seconds after excluding overlapping model and review intervals. The launcher exited with a timing failure after saving the report because overhead exceeded 60 seconds. Independent offline verification reproduced the report and timing. No restart.

## Reproduction

[Buddy #8448](https://github.com/Drakosfire/DungeonMindBuddy/pull/8448), [Buddy #8450](https://github.com/Drakosfire/DungeonMindBuddy/pull/8450), [OverMind #216](https://github.com/Drakosfire/DungeonOverMind/pull/216). Jev 1.14.0 and GPT-6 Luna fast. Use the [verification command](../conversation_first/measurement.md) with retained private evidence and original revisions.

- Launcher `eaa3cce3bbe855c5d089f2cae255911c52185f94`, evaluator `3d813589f9b778e506738e938d3db59596cd65b8`, catalog `e02203a1ad33e9fd514bdb298edaface01073de7`.
- Control `66fdc2a74b6eae2561039824da913b2470e83674`, overlay `288daccd0f4825e3186975ae6fff67a8b124e7ad`.
- Candidate `d3408baead2326ab8c679ceef0c7877db7bf9fbd`, paired overlay `f5341cddd495707a4944abcc23e5931ceb14a86d`, supplemental overlay `09cca71dab1882092bc153cf81022d56d6624fe0`.
- Completed receipts `57ff606a1abc2d3bc4d0fd12`, `a240e7d779b1c4788c798809`, `091e57292b85d1362dd2e4f9`. Replay digest `044b4e0b3429a893643fd5e949f563b5eab99075634b96ae2c63b3eaa5e2c4d7`.

Earlier receipts and holds remain separate. No sealed cases, production changes or additional runs.
