# B03 · Evidence and Grounding · 21 December 2026

**All four routes missed the 72/72 coverage target.** They met both median timing limits. Each retrieved the previously missing Q06 fact. Each also missed a required passage in Q07 and another in Q13. The first failure by schedule was saved Build Q07.

| Route | Ready | Prior | Current | Direct / reopened | Whole / passages | Recap violations | Recap ranges |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Saved Build | 15 | 71/72 | 70/72 | 178 / 4,780 | 0 / 409 | 0 | 6403 |
| World Build | 15 | 71/72 | 68/72 | 182 / 4,899 | 0 / 366 | 0 | 6597 |
| World Adventure | 15 | 71/72 | 68/72 | 168 / 4,590 | 0 / 390 | 0 | 6244 |
| Saved Adventure | 15 | 71/72 | 70/72 | 174 / 4,594 | 0 / 396 | 0 | 6173 |

Prior is the [four-route qualification](../../Docs/Reports/REPORT-shared-retrieval-qualification.md) at the same graph revision and epoch 1441. The [72/72 release](../../Docs/Reports/REPORT-retrieval-rebuilds.md#qualified-release-and-production-proof) used a different graph at epoch 388. Keep that as separate evidence. Each row above contains 15 first questions. World rows omitted the document origin. Saved rows supplied it. The writer authorization admitted a saved excerpt on one saved Build and four saved Adventure questions. There were no editor drafts.

## Where to investigate

1. **Passage selection within a known source.** All four routes missed a 271-byte passage for Q07 and an 81-byte passage for Q13. In each case Buddy had already read another part of the same source revision. The missing intervals had zero overlap with the recorded text ranges. Investigate which passages were available and selected before expanding the search or changing writer instructions.
2. **Coverage of multi-part requests.** World Build also missed two Q03 commitments supported by the same 220-byte interval. World Adventure missed one Q12 item and one Q15 clue. Q12 needed two passages. The earlier 172 bytes reached the writer, the same 271 bytes missing on Q07 did not. Q15 lacked a 126-byte interval. All these absent intervals also had zero overlap despite reads on the correct revision. A missed interval can cost several graded facts. One run per condition cannot establish why the choices differ.
3. **Cost of broad retrieval.** Q08 took longest on each route. All four found 5/5, with 818–1,118 options. Saved Build made ten calls and 32 of its 1,118 options directly spanned a required interval. This measure is a lower bound on direct support. It cannot classify the remaining options as irrelevant. Graph assertions added coverage beyond passages alone for 6, 8, 10 and 6 items respectively in table order.

For the missing-range check, take each failed item's required source artifact, revision and body digest from the private oracle. Compare its half-open byte intervals with all matching catalog-backed excerpt sections and assertion text spans in the terminal execution, before writer filtering. The overlap with each matching span is `max(0, min(end, high) - max(start, low))`. A zero on every span establishes absence from those reads. This is an offline diagnostic. Only exact reopened options earn the original coverage score. Alternate wording elsewhere could still convey the information.

## Timing and usage

Times are milliseconds, median / nearest-rank p95. With 15 samples the p95 is also the maximum. Limits are 500 ms to first provider dispatch and 6,540 ms to writer readiness. No skipped dispatches. Initial setup took 40.98 seconds. The whole job took 823.6 seconds including setup, cloning, validation and cleanup. Timing excludes answer generation and the user interface.

| Route | Dispatch ms | Ready ms | Prior ready ms | Slowest |
| --- | ---: | ---: | ---: | ---: |
| Saved Build | 130 / 191 | 4,894 / 13,620 | 5,215 / 12,022 | Q08 |
| World Build | 131 / 140 | 4,709 / 9,374 | 4,661 / 11,117 | Q08 |
| World Adventure | 129 / 134 | 4,592 / 9,917 | 4,676 / 10,800 | Q08 |
| Saved Adventure | 126 / 134 | 4,626 / 14,595 | 5,424 / 13,093 | Q08 |

| Route | Jev calls | Input | Output | Luna reviews | Input | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Saved Build | 80 | 1,214,716 | 256,256 | 2 | 10,210 | 280 |
| World Build | 76 | 1,129,674 | 242,848 | 3 | 15,293 | 540 |
| World Adventure | 70 | 1,016,260 | 219,801 | 3 | 15,425 | 523 |
| Saved Adventure | 76 | 1,160,699 | 244,562 | 2 | 10,519 | 295 |

Input and output columns are tokens for the preceding model. Jev 1.14.0 made the decisions. The only external GPT-6 Luna calls were structured evidence reviews. No price was available. Twelve positions used more than six calls before writing. A six-call ceiling would have interrupted those paths. This cannot determine how a different task would have finished.

## Per-question evidence

Each cell shows required facts covered / required facts and the count of exactly reopened citation options. Every offered option reopened. No full-body passages or recap union violations were observed.

| Question | Saved Build | World Build | World Adventure | Saved Adventure |
| --- | ---: | ---: | ---: | ---: |
| Q01 | 1/1 · 14 | 1/1 · 18 | 1/1 · 19 | 1/1 · 20 |
| Q02 | 2/2 · 682 | 2/2 · 720 | 2/2 · 729 | 2/2 · 717 |
| Q03 | 5/5 · 310 | 3/5 · 307 | 5/5 · 305 | 5/5 · 307 |
| Q04 | 4/4 · 524 | 4/4 · 513 | 4/4 · 523 | 4/4 · 521 |
| Q05 | 4/4 · 466 | 4/4 · 465 | 4/4 · 467 | 4/4 · 464 |
| Q06 | 8/8 · 432 | 8/8 · 430 | 8/8 · 440 | 8/8 · 428 |
| Q07 | 3/4 · 19 | 3/4 · 16 | 3/4 · 17 | 3/4 · 17 |
| Q08 | 5/5 · 1,118 | 5/5 · 818 | 5/5 · 976 | 5/5 · 994 |
| Q09 | 8/8 · 111 | 8/8 · 640 | 8/8 · 140 | 8/8 · 138 |
| Q10 | 6/6 · 53 | 6/6 · 40 | 6/6 · 38 | 6/6 · 54 |
| Q12 | 4/4 · 9 | 4/4 · 9 | 3/4 · 6 | 4/4 · 9 |
| Q13 | 2/3 · 74 | 2/3 · 74 | 2/3 · 73 | 2/3 · 73 |
| Q14 | 4/4 · 203 | 4/4 · 197 | 4/4 · 196 | 4/4 · 198 |
| Q15 | 9/9 · 721 | 9/9 · 616 | 8/9 · 616 | 9/9 · 618 |
| Q16 | 5/5 · 44 | 5/5 · 36 | 5/5 · 45 | 5/5 · 36 |

## Question timings and storage

Each cell gives first provider dispatch and writer readiness in milliseconds, then the number of attempted execution event inserts and cumulative execution_append milliseconds. A dash marks a truncated internal trace. Total readiness remains available.

| Question | Saved Build | World Build | World Adventure | Saved Adventure |
| --- | ---: | ---: | ---: | ---: |
| Q01 | 191 / 3629 · 38 / 359 | 131 / 2401 · 46 / 340 | 130 / 2362 · 50 / 352 | 129 / 2365 · 50 / 334 |
| Q02 | 134 / 6343 · 97 / 884 | 127 / 6109 · 97 / 844 | 128 / 6990 · 90 / 2312 | 126 / 4999 · 94 / 872 |
| Q03 | 139 / 3565 · 52 / 929 | 129 / 3243 · 46 / 549 | 131 / 3296 · 56 / 514 | 125 / 3228 · 60 / 547 |
| Q04 | 130 / 7203 · 113 / 834 | 134 / 4231 · 82 / 650 | 127 / 6309 · 112 / 2386 | 125 / 6806 · 113 / 883 |
| Q05 | 124 / 4591 · 93 / 1162 | 136 / 3799 · 89 / 644 | 127 / 3997 · 94 / 650 | 126 / 3844 · 84 / 614 |
| Q06 | 133 / 6614 · 152 / 796 | 140 / 7919 · 155 / 857 | 130 / 5514 · 153 / 776 | 125 / 5164 · 141 / 724 |
| Q07 | 124 / 3984 · 68 / 389 | 126 / 4709 · 62 / 376 | 124 / 3877 · 63 / 387 | 128 / 4079 · 66 / 404 |
| Q08 | 126 / 13620 · 113 / — | 136 / 9374 · 89 / 1112 | 129 / 9917 · 101 / 1280 | 134 / 14595 · 110 / — |
| Q09 | 132 / 4894 · 140 / 573 | 129 / 9019 · 158 / 1113 | 129 / 6484 · 143 / 592 | 125 / 5967 · 141 / 654 |
| Q10 | 129 / 5242 · 142 / 464 | 125 / 3906 · 108 / 394 | 131 / 3682 · 105 / 397 | 133 / 4626 · 142 / 473 |
| Q12 | 130 / 4442 · 36 / 305 | 125 / 5416 · 39 / 333 | 133 / 4592 · 30 / 308 | 120 / 3913 · 36 / 303 |
| Q13 | 131 / 4276 · 85 / 446 | 139 / 4400 · 85 / 480 | 132 / 3279 · 79 / 420 | 129 / 3270 · 79 / 407 |
| Q14 | 130 / 3973 · 40 / 566 | 128 / 7057 · 48 / 646 | 134 / 6003 · 41 / 582 | 127 / 7213 · 51 / 2969 |
| Q15 | 125 / 11167 · 65 / 1029 | 131 / 7787 · 45 / 821 | 129 / 5736 · 42 / 746 | 127 / 6596 · 49 / 802 |
| Q16 | 128 / 5819 · 85 / 1381 | 133 / 4197 · 64 / 491 | 129 / 3681 · 81 / 460 | 126 / 3433 · 60 / 460 |

## Verification and limits

- [Registration](https://github.com/Drakosfire/DungeonOverMind/pull/189) at `a51b0ec65df7`, completed receipt `0aec4f2f07216ebfa0fda654`. Buddy `674202bd304d548134841920d44e0b625ca7c412`. The private overlay adds only the eight retrieval Python modules through [#8337](https://github.com/Drakosfire/DungeonMindBuddy/pull/8337). Its evals tree is `c5048152230d33b48d901c3fd49614b3c0c6ae71`.
- [Reproduction and offline replay](retrieval-run.md). The [replay verifier](https://github.com/Drakosfire/DungeonMindBuddy/pull/8338) checked 60 original interrupted records, matched outbound calls to usage, reopened source evidence again and recomputed coverage. Private grading file SHA-256 `23bc60016561bc55e742d544201c86be3b1c8043d6a35159598a2e30002f232b`.
- Local World API on 60 separate disposable App clones. All clone removals verified. The 120-table journal found only allowed conversation bookkeeping. No unapproved campaign writes. Core stayed read-only. No retries. The local transport intentionally stopped each final writer. These 503 responses establish the capture boundary only with the corresponding ready packet and interruption evidence.
- The result covers the 15-question corpus protocol. It gives no grade for generated claims, citation clicks, hosted access, SRD packets or separate negative controls. Keep earlier scores and release holds unchanged.
