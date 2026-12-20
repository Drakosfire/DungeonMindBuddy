# World-first retrieval baseline

The [shared retrieval roadmap](../Roadmaps/archive/ROADMAP-shared-retrieval.md) used a saved page, a saved Plan and two empty-work origins as separate controls. A World question can run without attaching either document. Keep the saved routes as controls while changing the common execution path.

## Method

Each arm sent the same 15 first questions to fresh Elderwyld conversations. The App clones used the same seed, with read-only Core at Graph revision `rev:131d7f948ea7d8b88dec0b7a27fbc912`, source epoch 1441. The inventory digest was `874c14287cfadc68de3a097261fe859be430b90aa267d043bc9d9b7aa6304b3c`. Inventory checks and cloning occurred outside turn timing. Build used the retained `aef11d60a97` runs. Adventure used `da1bf6b4e6a` with the R1 capture changes. The intervening server changes dealt with threat drafts and mechanics associations. Questions, provider policy, dependency inventories and App template matched. Revalidation checked actual work, origin and writer bytes. Saved Build used registry revision 24. Saved Prep used object revision 2, body revision 1.

Jev 1.14.0 ran live. An isolated transport intercepted the authorized writer request before network I/O. All gold comparisons ran offline. Provider prices were unavailable. Timing triples show median, nearest-rank p95 and worst in milliseconds. With 15 trials p95 equals the maximum. A single run per question measures the observed route, including provider variability.

“Reopened” counts native body and assertion options verified against pinned evidence, including exact selected byte ranges for covering reads. It excludes editor material and related-page Markdown. It does not measure the writer's eventual citation choices. “Whole” counts body options matching the entire source in bytes. Recap checks combine direct and Graph ranges. Required evidence uses the registered 72-item witness rubric.

| Route | Ready | Gold | Reopened | Whole / body | Recap violations | Dispatch ms | Ready ms | Jev calls | Input / output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Saved Build | 15/15 | 71/72 | 3,913 | 0/430 | 0 | 248 / 333 / 333 | 5,219 / 9,335 / 9,335 | 59 | 624,592 / 152,982 |
| World-only Build | 15/15 | 71/72 | 5,400 | 7/636 | 0 | 1,484 / 1,990 / 1,990 | 17,775 / 62,625 / 62,625 | 81 | 1,044,403 / 229,876 |
| World-only Adventure Prep | 15/15 | 71/72 | 5,380 | 8/650 | 0 | 1,455 / 2,010 / 2,010 | 18,299 / 42,404 / 42,404 | 86 | 1,130,266 / 246,481 |
| Saved Adventure Prep | 15/15 | 32/72 | 1,959 | 0/173 | 0 | 207 / 300 / 300 | 3,996 / 7,721 / 7,721 | 44 | 265,242 / 35,945 |

## Evidence gaps and precision

Saved Prep chose `conversation_only` on Q01, Q09, Q10, Q12, Q13, Q15 and Q16, missing all 36 required items on those turns. Q01 reached the transport with Plan and session work but no World options. We retained that first observation and continued with Q02 in a fresh clone. On questions that searched, Q06 lacked the education commitment, the party connection to Lyra and the Flock, and the escape with Ephanna. Q07 lacked captivity and exposure. The other three arms missed only Q06's escape. The fast saved Prep median includes seven turns that skipped needed work.

For a repeatable spot check, take the first offered native body passage per question, or the first assertion's support if no body passage exists. Count direct support for any requested fact, including a relevant intermediate fact. A shared topic, place or character alone is insufficient. Keep empty packets in coverage and count them separately here. This first-option sample does not estimate precision across the remaining options. Review whole documents separately for whether the user requested that breadth.

| Route | Support / sampled | Supported cases | Unjudged options | No options | Overlapping / total support bytes |
|---|---:|---|---:|---:|---:|
| Saved Build | 2/15 | Q01, Q05 | 3,898 | 0 | 2,730,127 / 4,052,880 |
| World-only Build | 2/15 | Q05, Q10 | 5,385 | 0 | 3,942,325 / 5,555,445 |
| World-only Prep | 1/15 | Q05 | 5,365 | 0 | 3,908,762 / 5,546,877 |
| Saved Prep | 4/8 | Q02, Q03, Q05, Q14 | 1,951 | 7 | 1,320,931 / 1,979,914 |

Overlap sums the bytes beyond the union of reopened ranges per question, source, revision and digest. Multiple assertions can legitimately share support. These counts describe evidence behind the options and do not measure repeated tokens in the writer request.

## Interpretation

Both World-only origins paid a similar startup and execution cost. Comparing saved and World-only Build, the median turn had 7 versus 67 decode validations, 58 versus 59 observed commits and 577 versus 8,510 ms in cumulative execution appends. Check repeated materialization and validation before changing any commit boundary. Overlapping spans include application work and cannot be added to the turn duration.

All seven World-only Build and eight World-only Prep whole options were excessive for the individual questions. Both offered the entire apothecary entry for Q02. Prep also offered Bogblossom and an introduction. The other whole options were the chronological Dustwalker references (Build Q05/06/13/16, Prep Q03/06/13/16) and another introduction (Build Q06/12, Prep Q06). None of those questions requested a complete document. Saved Build separately sent 15 related pages totaling 196,387 Markdown bytes. Count them even though native body narrowing excluded whole options.

## Action controls

The [Right Action v2 suite](../../evals/right-action-intent.md) returned 86/89 correct, with a 175.7 ms median and 99,279 input and 30,871 output tokens across the scored decisions. The smoke check was separate. Both `write_current_page-paraphrase` and `name_correction-paraphrase` chose `play_edit`. The `play_edit-paraphrase` case chose `draft_in_conversation`. Compare individual IDs on release. A higher total cannot excuse a newly failing case.

The 13 client checks passed across empty and saved sends, recovery, Graph links and draft delivery. Initial server checks passed 41/45. Two synthetic Plan requests used retired V1 and stopped before dispatch. Two contextual Build checks expected the draft on the opening ballot. Current Plan controls passed 7/8, with one stale timeout event expectation. The focused rerun proved that the combined Build intent ballot omitted the draft, placement received it once, and an interrupted Plan intent remained durable without a second dispatch. Retain these controls alongside the V2 Plan checks for recovery and exact citation reopening.

The [Mirathorn scenario](../Design/DECISION-action-and-retrieval.md#mirathorn-action-control) is a separate three-turn action check. The initial trace identified the founding source, then promised a revision without an editable target. It did not establish a committed edit. Preserve the proposed rebel crew and source passage, and require an honest handoff when the target cannot be edited. Verify the outcome on owned data at release.

## Per-question observations

Appends report count and cumulative elapsed milliseconds. Event bytes use compact UTF-8 JSON for the retained execution events at the interrupted transport boundary. Writer bytes are the prepared HTTP body. SQL counts cover the logged App operations through interruption, including capture overhead. A plus sign marks a lower bound where log retention omitted operations. Decodes count turn decode validations. Related bytes measure separate Build Markdown.

### Saved Build

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 5 | 2 | 333 | 3847 | 9 / 333 | 17 / 1,006,060 | 9,140 | 421 / 47 / 40 | 7 | 0 |
| Q02 | 2/2 | 366 | 3 | 242 | 5160 | 13 / 550 | 112 / 2,087,839 | 176,215 | 671 / 72 / 58 | 7 | 2,778 |
| Q03 | 5/5 | 310 | 3 | 247 | 5219 | 13 / 538 | 68 / 2,034,646 | 147,467 | 671 / 72 / 58 | 7 | 10,987 |
| Q04 | 4/4 | 509 | 3 | 249 | 6200 | 13 / 577 | 92 / 2,530,428 | 225,448 | 652 / 70 / 57 | 7 | 22,272 |
| Q05 | 4/4 | 473 | 3 | 250 | 5590 | 13 / 963 | 103 / 2,361,989 | 203,759 | 581 / 64 / 52 | 7 | 0 |
| Q06 | 7/8 | 486 | 5 | 245 | 7692 | 21 / 921 | 131 / 2,606,627 | 230,995 | 877 / 94 / 76 | 7 | 10,987 |
| Q07 | 4/4 | 28 | 3 | 258 | 3466 | 13 / 455 | 79 / 1,303,793 | 80,665 | 582 / 62 / 54 | 7 | 33,259 |
| Q08 | 5/5 | 468 | 6 | 247 | 9335 | 25 / 1322 | 123 / 2,330,290 | 217,564 | 999 / 107 / 86 | 7 | 10,987 |
| Q09 | 8/8 | 101 | 3 | 255 | 3869 | 13 / 490 | 82 / 1,514,085 | 81,434 | 652 / 70 / 57 | 7 | 10,987 |
| Q10 | 6/6 | 39 | 3 | 246 | 3443 | 13 / 441 | 101 / 1,349,576 | 73,208 | 582 / 62 / 54 | 7 | 16,625 |
| Q12 | 4/4 | 10 | 5 | 247 | 4953 | 21 / 699 | 49 / 1,247,734 | 41,140 | 782 / 84 / 71 | 7 | 22,272 |
| Q13 | 3/3 | 97 | 5 | 248 | 5618 | 21 / 761 | 134 / 1,475,540 | 92,643 | 806 / 88 / 71 | 7 | 0 |
| Q14 | 4/4 | 250 | 3 | 248 | 4690 | 13 / 539 | 38 / 1,865,735 | 115,716 | 614 / 66 / 55 | 7 | 10,987 |
| Q15 | 9/9 | 720 | 5 | 239 | 8550 | 21 / 1357 | 55 / 2,884,553 | 254,640 | 820 / 88 / 73 | 7 | 10,987 |
| Q16 | 5/5 | 51 | 7 | 255 | 7020 | 29 / 1497 | 100 / 1,444,440 | 101,934 | 1108 / 118 / 96 | 7 | 33,259 |

### World-only Build

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 40 | 5 | 1990 | 13700 | 23 / 5537 | 97 / 337,040 | 50,844 | 393 / 52 / 67 | 75 | 0 |
| Q02 | 2/2 | 650 | 4 | 1489 | 18533 | 19 / 8510 | 127 / 1,789,532 | 256,646 | 341 / 46 / 58 | 65 | 0 |
| Q03 | 5/5 | 420 | 6 | 1137 | 23107 | 29 / 11935 | 147 / 1,361,610 | 192,764 | 477 / 62 / 80 | 93 | 0 |
| Q04 | 4/4 | 558 | 4 | 1481 | 18326 | 19 / 8743 | 133 / 1,642,961 | 235,221 | 341 / 46 / 58 | 65 | 0 |
| Q05 | 4/4 | 496 | 9 | 1516 | 34305 | 39 / 16276 | 169 / 1,553,849 | 239,183 | 637 / 81 / 108 | 124 | 0 |
| Q06 | 7/8 | 493 | 7 | 1487 | 26767 | 31 / 13184 | 153 / 1,712,354 | 257,718 | 521 / 67 / 88 | 101 | 0 |
| Q07 | 4/4 | 42 | 4 | 1493 | 10858 | 19 / 4864 | 105 / 352,337 | 56,602 | 325 / 44 / 56 | 61 | 0 |
| Q08 | 5/5 | 1316 | 11 | 1484 | 62625 | 51 / 34989 | 161 / 3,373,020 | 432,621 | 706+ / 88+ / 119+ | 140+ | 0 |
| Q09 | 8/8 | 202 | 6 | 1558 | 19847 | 29 / 9822 | 165 / 879,293 | 143,318 | 485 / 63 / 81 | 95 | 0 |
| Q10 | 6/6 | 52 | 5 | 1484 | 12572 | 21 / 5127 | 129 / 433,209 | 74,221 | 377 / 50 / 65 | 71 | 0 |
| Q12 | 4/4 | 14 | 4 | 1508 | 9171 | 17 / 4288 | 49 / 285,593 | 43,334 | 301 / 41 / 53 | 55 | 0 |
| Q13 | 3/3 | 95 | 4 | 1431 | 11242 | 19 / 4585 | 123 / 551,787 | 96,908 | 325 / 44 / 56 | 61 | 0 |
| Q14 | 4/4 | 262 | 4 | 1477 | 14350 | 21 / 7793 | 43 / 874,322 | 107,093 | 349 / 47 / 59 | 67 | 0 |
| Q15 | 9/9 | 706 | 4 | 1452 | 17775 | 19 / 8654 | 49 / 1,862,362 | 238,622 | 333 / 45 / 57 | 63 | 0 |
| Q16 | 5/5 | 54 | 4 | 1462 | 11312 | 19 / 4886 | 89 / 395,308 | 66,763 | 333 / 45 / 57 | 63 | 0 |

### World-only Adventure Prep

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 87 | 5 | 2010 | 14244 | 23 / 6022 | 99 / 486,409 | 69,525 | 385 / 51 / 66 | 73 | 0 |
| Q02 | 2/2 | 649 | 4 | 1457 | 18299 | 19 / 8408 | 125 / 1,796,352 | 262,748 | 341 / 46 / 58 | 65 | 0 |
| Q03 | 5/5 | 361 | 10 | 1480 | 34272 | 45 / 16496 | 185 / 1,329,112 | 201,724 | 703+ / 89+ / 118+ | 140+ | 0 |
| Q04 | 4/4 | 555 | 4 | 1483 | 17862 | 19 / 7115 | 127 / 1,635,180 | 233,558 | 341 / 46 / 58 | 65 | 0 |
| Q05 | 4/4 | 536 | 8 | 1454 | 30503 | 37 / 15741 | 167 / 1,638,404 | 239,019 | 585 / 75 / 99 | 114 | 0 |
| Q06 | 7/8 | 485 | 5 | 1502 | 19687 | 23 / 8410 | 131 / 1,647,561 | 249,796 | 401 / 53 / 68 | 77 | 0 |
| Q07 | 4/4 | 52 | 6 | 1146 | 15524 | 29 / 7781 | 119 / 423,946 | 62,554 | 461 / 60 / 78 | 89 | 0 |
| Q08 | 5/5 | 1235 | 7 | 1466 | 42404 | 33 / 21031 | 131 / 3,164,234 | 409,842 | 533 / 69 / 90 | 104 | 0 |
| Q09 | 8/8 | 205 | 8 | 1451 | 24272 | 35 / 10866 | 169 / 902,723 | 143,560 | 589 / 75 / 99 | 115 | 0 |
| Q10 | 6/6 | 62 | 8 | 1455 | 18275 | 33 / 7781 | 161 / 521,667 | 88,191 | 549 / 70 / 94 | 105 | 0 |
| Q12 | 4/4 | 17 | 3 | 1404 | 6963 | 13 / 3253 | 51 / 246,423 | 25,132 | 241 / 34 / 43 | 43 | 0 |
| Q13 | 3/3 | 97 | 4 | 1397 | 10593 | 19 / 5026 | 127 / 562,915 | 99,336 | 325 / 44 / 56 | 61 | 0 |
| Q14 | 4/4 | 264 | 6 | 1157 | 18758 | 27 / 8824 | 53 / 900,856 | 108,289 | 453 / 59 / 77 | 87 | 0 |
| Q15 | 9/9 | 722 | 4 | 1458 | 18748 | 21 / 9225 | 51 / 1,897,214 | 243,103 | 349 / 47 / 59 | 67 | 0 |
| Q16 | 5/5 | 53 | 4 | 1143 | 10917 | 19 / 5170 | 87 / 392,000 | 67,770 | 341 / 46 / 58 | 65 | 0 |

### Saved Adventure Prep

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 0/1 | 0 | 1 | 260 | 776 | 5 / 107 | 7 / 3,905 | 6,172 | 153 / 26 / 22 | 7 | 0 |
| Q02 | 2/2 | 348 | 4 | 300 | 6669 | 20 / 1192 | 78 / 1,980,161 | 83,708 | 506 / 72 / 58 | 18 | 0 |
| Q03 | 5/5 | 19 | 4 | 215 | 4804 | 20 / 1029 | 66 / 1,253,264 | 25,272 | 506 / 72 / 58 | 18 | 0 |
| Q04 | 4/4 | 502 | 6 | 215 | 7721 | 28 / 1543 | 92 / 2,462,933 | 101,826 | 682 / 94 / 76 | 18 | 0 |
| Q05 | 4/4 | 462 | 4 | 207 | 5656 | 20 / 1530 | 86 / 2,260,606 | 98,883 | 506 / 72 / 58 | 18 | 0 |
| Q06 | 5/8 | 94 | 5 | 202 | 4908 | 26 / 1509 | 87 / 1,433,415 | 52,509 | 578 / 81 / 66 | 18 | 0 |
| Q07 | 3/4 | 22 | 4 | 209 | 4240 | 18 / 1214 | 71 / 1,255,639 | 43,882 | 478 / 68 / 56 | 18 | 0 |
| Q08 | 5/5 | 510 | 5 | 206 | 6963 | 28 / 2224 | 77 / 2,419,645 | 134,576 | 650 / 89 / 72 | 18 | 0 |
| Q09 | 0/8 | 0 | 2 | 206 | 1319 | 9 / 352 | 11 / 6,582 | 6,227 | 212 / 32 / 31 | 14 | 0 |
| Q10 | 0/6 | 0 | 1 | 204 | 621 | 5 / 101 | 7 / 3,905 | 6,214 | 153 / 26 / 22 | 7 | 0 |
| Q12 | 0/4 | 0 | 1 | 209 | 611 | 5 / 102 | 7 / 3,905 | 6,238 | 153 / 26 / 22 | 7 | 0 |
| Q13 | 0/3 | 0 | 1 | 203 | 619 | 5 / 100 | 7 / 3,905 | 6,210 | 153 / 26 / 22 | 7 | 0 |
| Q14 | 4/4 | 2 | 4 | 204 | 3996 | 20 / 1312 | 31 / 1,267,080 | 10,154 | 476 / 68 / 56 | 18 | 0 |
| Q15 | 0/9 | 0 | 1 | 207 | 587 | 5 / 102 | 7 / 3,905 | 6,301 | 153 / 26 / 22 | 7 | 0 |
| Q16 | 0/5 | 0 | 1 | 207 | 589 | 5 / 99 | 7 / 3,905 | 6,254 | 153 / 26 / 22 | 7 | 0 |
