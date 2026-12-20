# Shared retrieval qualification

Compare the [four original arms](REPORT-world-first-retrieval-baseline.md) using the [roadmap gates](../Roadmaps/archive/ROADMAP-shared-retrieval.md#before-and-after). Each arm sent the same 15 first questions through Buddy with isolated App state, the same work pins and read-only Elderwyld Graph `rev:131d7f948ea7d8b88dec0b7a27fbc912` at epoch 1441. The writer transport stopped at the prepared request. Jev 1.14.0 ran live. Gold stayed local. No price was available.

Each timing cell shows median / nearest-rank p95 / worst in milliseconds. At 15 questions p95 equals the maximum. Inventory checks and cloning sit outside the timed turn. Independent capture jobs shared local hardware during parts of qualification. Individual timings include provider variance. Every case dispatched Jev. Reopens count every native assertion and passage option and require the exact source version and bytes. Whole-body and recap checks use the original definitions.

| Route | Ready | Gold | Reopened | Whole / body | Recap violations | Dispatch ms | Ready ms | Jev calls | Input / output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Saved Build | 15/15 | 71/72 | 4,149 | 0/476 | 0 | 232 / 293 / 293 | 5,215 / 12,022 / 12,022 | 71 | 804,822 / 187,076 |
| World-only Build | 15/15 | 71/72 | 5,014 | 0/481 | 0 | 194 / 251 / 251 | 4,661 / 11,117 / 11,117 | 80 | 979,815 / 199,389 |
| World-only Adventure Prep | 15/15 | 71/72 | 5,275 | 0/479 | 0 | 192 / 262 / 262 | 4,676 / 10,800 / 10,800 | 68 | 782,223 / 164,548 |
| Saved Adventure Prep | 15/15 | 71/72 | 4,434 | 0/536 | 0 | 219 / 590 / 590 | 5,424 / 13,093 / 13,093 | 87 | 1,061,810 / 220,663 |

## Evidence quality and cost

The only missing item on each final arm was Q06, escape with Ephanna. This was already missing on the reference Build arm. Keep the earlier 72/72 target open. All seven saved Prep questions that previously skipped research now have all their required evidence. No source-specific exceptions or changes to the rubric were made.

We counted how many offered options contain at least one entire registered witness interval for their own question, source revision and digest. This is a reproducible lower bound on direct support, not a semantic judgment of every option. An option outside those intervals may contain useful context. Apply the same test to the original captures. The [baseline](REPORT-world-first-retrieval-baseline.md#evidence-gaps-and-precision) also has a separate manual first-option sample.

| Route | Before | After | Median writer request bytes before → after | Median execution append ms before → after |
|---|---:|---:|---:|---:|
| Saved Build | 165/3,913 (4.22%) | 168/4,149 (4.05%) | 115,716 → 129,058 | 577 → 525 |
| World-only Build | 177/5,400 (3.28%) | 174/5,014 (3.47%) | 143,318 → 138,302 | 8,510 → 687 |
| World-only Adventure Prep | 183/5,380 (3.40%) | 179/5,275 (3.39%) | 143,560 → 138,924 | 8,408 → 687 |
| Saved Adventure Prep | 65/1,959 (3.32%) | 193/4,434 (4.35%) | 10,154 → 114,398 | 1,029 → 610 |

The saved Build arm no longer attached optional related Markdown to any question. Saved Prep pays more to acquire the evidence it previously skipped. Thousands of options remain available. The exact-reopen rate measures citation integrity and does not establish answer quality.

## Qualification repairs

At `8ce7ff6de0f` the first matrix delivered 71/72 on saved Build, 66/72 on saved Prep and 68/72 on each World-only arm. Saved Prep missed both Q06 party association and escape, plus one item each about captivity on Q07, the distribution junction on Q09, Lyra on Q12 and repeated exposure on Q13. Removing the extra Prep filter recovered five. Retaining the checkpoint brought the median below budget. Both World arms missed the Q03 education and travel commitments and the Q13 exposure in addition to Q06. Offering the existing keyword choices at first source selection recovered three.

The final comparison retains the unchanged saved Build measurement from `8ce7ff6de0f`, uses the saved Prep runtime merged in `11791f75f81` and reruns both World arms with the keyword repair. The saved Build questions did not take the Prep ranking branch or the deferred World opening. Saved Prep had already acquired its lexical search before keyword selection. After capture, the keyword exception was limited to the digest of a proven empty discovery. All 30 World discovery decisions had that digest. Neither saved arm issued a discovery decision. The guard preserved the measured ballots.

## Action controls

[Right Action v2](../../evals/right-action-intent.md) scored 86/89 both times. The isolated benchmark, prompt, action menu, model and inputs were unchanged. The name correction and Play edit paraphrases still failed. The current-page paraphrase improved. The identity review paraphrase changed to a relationship review, a new observed miss. Keep that miss in the score. Five alternating repeats per changed case returned both outcomes for each, with 4/5 correct identity reviews and 2/5 correct page writes. The live runs therefore differ case by case. To isolate code effects, replay each complete response set through both the R1 and candidate classifiers. All 89 serialized requests matched (ordered request inventory SHA-256 `075cc50f2425f900bd364181fe740358c92a97fb5e0d431d9c23ed0b8c187df6`). Both replays produced identical decisions and dispositions across revisions, with zero code regressions. No writes run in this classifier check.

| Jev 1.14.0 | Median ms | Input | Cached | Output |
|---|---:|---:|---:|---:|
| Before | 175.7 | 99,279 | 0 | 30,871 |
| After | 180.45 | 99,279 | 0 | 30,872 |
| Ten repeats | 179.74 | 11,580 | 0 | 3,462 |

The focused server run passed 53 controls including empty-work recovery, first save, deliberate Graph writes, dirty and saved Build, Run edition and audience checks. Eight native Prep, six authoring and 13 client cases passed. Two retired harness cases now exercise the current Prep factory boundary and World HTTP follow-up. The suite sizes differ from R1 because of replacement and additional controls. Delivery after a lost response is tested by recovering the committed answer with its original key, rejecting the wrong conversation and replaying without another writer call.

## Mirathorn in isolated conversations

On 2026-12-13, the [World conversation harness](../../tests/test_plan_jev_harness.py) ran with the deployed server code, live Jev and the configured OpenAI writer. A local variant used disposable App databases and an in-memory source containing the founding passage under *The City of Mirathorn* and an unrelated section. It kept the Graph unavailable and forbade loading editor work. These were action checks, separate from the writer-off matrix.

Both Build and Prep started with no saved work. Each answered the airship question with passage citations and distinguished the unproven temple and crystal connection. The second message named the source and requested a gnomish crew of secret rebels escaping on a long-haul flight in a world where airships were neither rare nor common. Both responses supplied replacement wording and disclosed that the source could not be changed. On “Do it” both repeated their proposed meaning and named the founding passage without claiming a save. Prep omitted the repair and the Empire from its proposed rewrite. The check establishes continuity of the requested change, not fidelity to every unchanged fact.

All eight turns returned HTTP 200 with no primary work and an unchanged source head. Follow-ups read history once. On each third turn, outcome recovery and replay returned the original answer with no additional history read. An explicit fourth request for a dusk opening with an editable draft yielded a one-sentence proposal on each surface. The harness did not apply a browser edit. The disposable databases were removed.

| Origin | Jev 1.14.0 calls | Jev input / output | GPT-6 Luna calls | Writer uncached / cached input | Writer output / reasoning subset |
|---|---:|---:|---:|---:|---:|
| Build | 6 | 8,248 / 1,117 | 4 | 3,966 / 0 | 1,210 / 716 |
| Prep | 6 | 8,164 / 1,117 | 4 | 3,871 / 0 | 1,006 / 568 |

Jev cache counts and provider prices were unavailable.

## Production

On 2026-12-13 UTC [publication 49082160195](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49082160195) built `c33251c6733db41f3e6a64ed125d488218eb0677`. [Deployment 49082392374](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/49082392374) confirmed staged and live image `sha256:ebc73f35f35a941175287f25219b77b7ec23a7ba7b10c059f5bfd3fe0b19e09e` from registry digest `sha256:fb9b89798080ff3e6fb5712d7d91c276f3973debcd9b936e0b446c2370938ba7`. Preserved guest settings and document digest from `3404978a653c`. Use forward recovery because the prior reader cannot decode the new selector. Readiness and signed-out authentication passed. The final Play follow-up passed 30 scene, source, authorization and recovery controls.

### Signed-in Elderwyld checks

On December 13, 2026, sent the same Mirathorn founding question from a new Build page and a new Adventure plan. Each used its own World conversation. The browser measured elapsed time from Send to the reply DOM, before paint.

| Surface | Baseline trace | Release trace | Context ready | First usable reply | Saved reply rendered |
|---|---:|---:|---:|---:|---:|
| Build | 43.1 s | 16.5 s | 14.157 s | 17.598 s | 22.114 s |
| Adventure Prep | 54.5 s | 9.7 s | 6.959 s | 9.038 s | 11.793 s |

One sample per surface and revision. Baseline Build prose was visible by 47.02 s. Prep disconnected during baseline timing. Its saved trace recovered, but its browser render time is unknown. Trace windows and writer-off medians measure different intervals.

After reload each chat showed one question and one answer. Both answers distinguished the founding flight from the unproven temple and crystal connection. All three citation buttons reopened only *Origin and History* in *The City of Mirathorn*, including the airship repair through the break with the Empire. The label still said **Full document**. Prep initially showed “Opening section…” for over three seconds. Both citations subsequently opened the correct text.

**Revision handoff.** Build initially asked for the already cited passage. On “Do it” it supplied replacement wording, located the founding passage and disclosed that it could not save. It described the rebels repairing the ship secretly. Prep explicitly called them secret rebels and omitted the repair. Both retained the gnomish crew, escape, long flight and airship frequency. Neither claimed an edit or put the revision into the empty editor.

**Supported edit.** “Start this page with exactly this sentence” in Build and “Start this plan with exactly this sentence” in Prep inserted the requested sentence into each editor. Build undo returned to an empty page. Prep automatically saved a new Plan. Undoing its only sentence produced an empty-Markdown validation error. Restored the test sentence, confirmed save, moved that Plan to Trash and verified it left the list.

**Limits.** “Start this empty page…” returned chat prose on both surfaces. The [editor command matcher](../../apps/live-control-ui/src/agentInteraction/workingTarget.ts) is unchanged from R1 and excludes this wording. The isolated control supplied the opening intent directly. A subsequent free-form “Start this page with a sentence about dusk” in Prep returned a discussion segment and correctly left the plan unchanged. Track command recognition and proposal reliability separately from retrieval. Keep the literal edit as a positive control.

Buddy permanently deleted the four owned test conversations (13 turns), with zero failures or skips. After reload, none of the four titles appeared in Recent. The temporary Core container and credential were removed. All disposable App receipts recorded cleanup.

The seven changed server service files shrank by 75 lines relative to `da1bf6b4e6a`. The application-state files grew by 116 lines including decision descriptions, retained receipt validation, shared passage handling and checkpoint rules. Overall server code grew by 41 lines. The simplification is concentrated in source navigation and execution ownership.

## Per-question observations

Appends give count and cumulative duration. Spans can overlap. Event bytes use compact UTF-8 JSON. A plus sign indicates a lower bound where the main trace overflowed. All reopens compare the selected ranges, including passage subsets of a broader read.

### Saved Build

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 32 | 3 | 293 | 4209 | 13 / 440 | 77 / 1,271,484 | 45,105 | 581 / 64 / 52 | 7 | 0 |
| Q02 | 2/2 | 370 | 3 | 217 | 4998 | 13 / 510 | 119 / 2,106,884 | 177,679 | 638 / 70 / 55 | 7 | 0 |
| Q03 | 5/5 | 312 | 3 | 224 | 4799 | 13 / 479 | 71 / 2,034,988 | 139,067 | 638 / 70 / 55 | 7 | 0 |
| Q04 | 4/4 | 508 | 3 | 216 | 5854 | 13 / 525 | 89 / 2,503,532 | 199,358 | 619 / 68 / 54 | 7 | 0 |
| Q05 | 4/4 | 474 | 3 | 226 | 5414 | 13 / 510 | 105 / 2,364,123 | 204,857 | 581 / 64 / 52 | 7 | 0 |
| Q06 | 7/8 | 543 | 5 | 219 | 7309 | 21 / 839 | 128 / 2,755,297 | 233,768 | 825 / 90 / 72 | 7 | 0 |
| Q07 | 4/4 | 28 | 3 | 229 | 3542 | 13 / 415 | 77 / 1,274,295 | 44,578 | 543 / 60 / 50 | 7 | 0 |
| Q08 | 5/5 | 518 | 8 | 235 | 12022 | 33 / 2304 | 128 / 2,514,823 | 219,262 | 1229 / 133 / 104 | 7 | 0 |
| Q09 | 8/8 | 192 | 12 | 232 | 11983 | 49 / 1867 | 166 / 1,896,303 | 129,058 | 1443+ / 155+ / 117+ | 1+ | 0 |
| Q10 | 6/6 | 37 | 3 | 257 | 3921 | 13 / 440 | 95 / 1,320,629 | 53,468 | 543 / 60 / 50 | 7 | 0 |
| Q12 | 4/4 | 10 | 5 | 266 | 4731 | 21 / 664 | 48 / 1,224,394 | 17,618 | 749 / 82 / 68 | 7 | 0 |
| Q13 | 3/3 | 97 | 6 | 241 | 6311 | 25 / 886 | 136 / 1,476,662 | 91,887 | 928 / 101 / 81 | 7 | 0 |
| Q14 | 4/4 | 260 | 3 | 251 | 4431 | 13 / 513 | 37 / 1,880,210 | 106,860 | 600 / 66 / 53 | 7 | 0 |
| Q15 | 9/9 | 720 | 6 | 255 | 9907 | 25 / 2384 | 58 / 2,883,573 | 242,957 | 928 / 101 / 81 | 7 | 0 |
| Q16 | 5/5 | 48 | 5 | 232 | 5215 | 21 / 766 | 80 / 1,404,969 | 60,980 | 825 / 90 / 72 | 7 | 0 |

### World-only Build

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 26 | 3 | 251 | 3341 | 17 / 687 | 64 / 1,246,273 | 34,001 | 433 / 61 / 47 | 7 | 0 |
| Q02 | 2/2 | 701 | 5 | 199 | 6761 | 25 / 779 | 128 / 2,868,180 | 268,490 | 667 / 91 / 69 | 7 | 0 |
| Q03 | 5/5 | 311 | 3 | 191 | 3868 | 17 / 495 | 68 / 2,048,125 | 138,302 | 478 / 67 / 50 | 7 | 0 |
| Q04 | 4/4 | 520 | 7 | 194 | 7628 | 33 / 1239 | 124 / 2,630,940 | 217,047 | 841 / 113 / 87 | 7 | 0 |
| Q05 | 4/4 | 474 | 3 | 192 | 4615 | 17 / 549 | 104 / 2,356,833 | 201,975 | 433 / 61 / 47 | 7 | 0 |
| Q06 | 7/8 | 434 | 8 | 198 | 7818 | 37 / 1249 | 158 / 2,495,767 | 201,934 | 973 / 130 / 99 | 7 | 0 |
| Q07 | 4/4 | 26 | 5 | 197 | 4086 | 25 / 490 | 80 / 1,329,344 | 37,308 | 637 / 87 / 67 | 7 | 0 |
| Q08 | 5/5 | 1063 | 7 | 191 | 11117 | 39 / 1575 | 94 / 3,641,368 | 347,081 | 901 / 121 / 91 | 7 | 0 |
| Q09 | 8/8 | 127 | 8 | 194 | 6455 | 39 / 784 | 178 / 1,739,908 | 124,084 | 1018 / 136 / 102 | 7 | 0 |
| Q10 | 6/6 | 34 | 3 | 194 | 2703 | 15 / 326 | 88 / 1,306,969 | 47,379 | 403 / 57 / 45 | 7 | 0 |
| Q12 | 4/4 | 9 | 4 | 194 | 2779 | 19 / 360 | 41 / 1,207,977 | 13,805 | 475 / 66 / 53 | 7 | 0 |
| Q13 | 3/3 | 92 | 8 | 196 | 5647 | 39 / 1025 | 133 / 1,465,061 | 82,326 | 973 / 130 / 99 | 7 | 0 |
| Q14 | 4/4 | 188 | 4 | 191 | 3654 | 23 / 531 | 38 / 1,707,851 | 90,272 | 580 / 80 / 60 | 7 | 0 |
| Q15 | 9/9 | 622 | 7 | 192 | 6649 | 33 / 898 | 67 / 2,701,728 | 227,202 | 811 / 109 / 85 | 7 | 0 |
| Q16 | 5/5 | 387 | 5 | 191 | 4661 | 25 / 660 | 70 / 2,261,788 | 171,157 | 652 / 89 / 68 | 7 | 0 |

### World-only Adventure Prep

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 23 | 3 | 262 | 3752 | 17 / 687 | 58 / 1,235,741 | 30,010 | 433 / 61 / 47 | 7 | 0 |
| Q02 | 2/2 | 700 | 4 | 193 | 6791 | 21 / 706 | 122 / 2,865,580 | 277,575 | 610 / 84 / 62 | 7 | 0 |
| Q03 | 5/5 | 310 | 3 | 197 | 3838 | 17 / 820 | 66 / 2,044,275 | 138,924 | 478 / 67 / 50 | 7 | 0 |
| Q04 | 4/4 | 512 | 3 | 188 | 4711 | 17 / 913 | 96 / 2,526,741 | 206,796 | 463 / 65 / 49 | 7 | 0 |
| Q05 | 4/4 | 476 | 3 | 193 | 4487 | 17 / 562 | 108 / 2,368,911 | 205,171 | 463 / 65 / 49 | 7 | 0 |
| Q06 | 7/8 | 435 | 7 | 190 | 7464 | 33 / 1178 | 154 / 2,478,418 | 205,709 | 871 / 117 / 89 | 7 | 0 |
| Q07 | 4/4 | 30 | 5 | 201 | 4026 | 23 / 437 | 88 / 1,344,071 | 42,260 | 607 / 83 / 65 | 7 | 0 |
| Q08 | 5/5 | 1290 | 5 | 190 | 10800 | 27 / 1105 | 75 / 4,104,986 | 403,230 | 637 / 87 / 67 | 7 | 0 |
| Q09 | 8/8 | 126 | 6 | 191 | 5420 | 31 / 653 | 169 / 1,718,842 | 123,438 | 784 / 106 / 80 | 7 | 0 |
| Q10 | 6/6 | 37 | 3 | 189 | 2729 | 15 / 326 | 96 / 1,343,366 | 54,063 | 418 / 59 / 46 | 7 | 0 |
| Q12 | 4/4 | 9 | 4 | 197 | 2828 | 19 / 371 | 41 / 1,207,977 | 13,805 | 475 / 66 / 53 | 7 | 0 |
| Q13 | 3/3 | 92 | 6 | 189 | 4278 | 29 / 557 | 125 / 1,448,756 | 84,041 | 724 / 98 / 76 | 7 | 0 |
| Q14 | 4/4 | 199 | 6 | 192 | 4915 | 31 / 661 | 48 / 1,740,291 | 94,234 | 739 / 100 / 77 | 7 | 0 |
| Q15 | 9/9 | 648 | 5 | 192 | 5570 | 25 / 1142 | 61 / 2,734,718 | 236,296 | 607 / 83 / 65 | 7 | 0 |
| Q16 | 5/5 | 388 | 5 | 190 | 4676 | 25 / 996 | 76 / 2,233,313 | 171,523 | 652 / 89 / 68 | 7 | 0 |

### Saved Adventure Prep

| Case | Gold | Reopened | Jev calls | Dispatch ms | Ready ms | Appends / ms | Events / bytes | Writer bytes | Selects / mutations / commits | Decodes | Related bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q01 | 1/1 | 78 | 4 | 283 | 4486 | 21 / 440 | 83 / 1,406,261 | 56,414 | 585 / 83 / 61 | 7 | 0 |
| Q02 | 2/2 | 375 | 4 | 222 | 5371 | 24 / 610 | 136 / 2,169,318 | 157,228 | 648 / 89 / 67 | 7 | 0 |
| Q03 | 5/5 | 351 | 11 | 221 | 10711 | 53 / 1899 | 178 / 2,292,897 | 120,369 | 1229+ / 165+ / 118+ | 1+ | 0 |
| Q04 | 4/4 | 512 | 6 | 219 | 7126 | 29 / 802 | 110 / 2,599,445 | 143,404 | 776 / 107 / 80 | 7 | 0 |
| Q05 | 4/4 | 481 | 5 | 223 | 6299 | 27 / 732 | 127 / 2,431,445 | 162,664 | 714 / 98 / 74 | 7 | 0 |
| Q06 | 7/8 | 408 | 7 | 221 | 6836 | 35 / 870 | 141 / 2,358,015 | 141,046 | 921 / 126 / 93 | 7 | 0 |
| Q07 | 4/4 | 35 | 7 | 223 | 5424 | 32 / 601 | 108 / 1,336,171 | 67,895 | 827 / 114 / 86 | 7 | 0 |
| Q08 | 5/5 | 1073 | 8 | 216 | 13093 | 50 / 2022 | 119 / 3,746,619 | 217,452 | 1083 / 143 / 110 | 7 | 0 |
| Q09 | 8/8 | 160 | 8 | 209 | 7345 | 41 / 832 | 193 / 1,847,212 | 122,425 | 1050 / 141 / 106 | 7 | 0 |
| Q10 | 6/6 | 36 | 3 | 216 | 3033 | 15 / 304 | 95 / 1,317,220 | 53,830 | 438 / 64 / 48 | 7 | 0 |
| Q12 | 4/4 | 10 | 6 | 209 | 4736 | 27 / 492 | 51 / 1,283,259 | 41,093 | 699 / 97 / 75 | 7 | 0 |
| Q13 | 3/3 | 89 | 5 | 207 | 4406 | 25 / 485 | 119 / 1,448,692 | 75,398 | 657 / 92 / 69 | 7 | 0 |
| Q14 | 4/4 | 2 | 3 | 217 | 1742 | 14 / 206 | 24 / 184,609 | 10,154 | 376 / 56 / 43 | 7 | 0 |
| Q15 | 9/9 | 717 | 6 | 590 | 6806 | 28 / 1241 | 50 / 2,867,986 | 114,398 | 680 / 95 / 73 | 7 | 0 |
| Q16 | 5/5 | 107 | 4 | 217 | 3944 | 22 / 460 | 78 / 1,552,275 | 94,789 | 576 / 81 / 61 | 7 | 0 |
