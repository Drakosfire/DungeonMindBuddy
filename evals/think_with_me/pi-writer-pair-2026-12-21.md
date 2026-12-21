# Slice 2 paired World benchmark · 21 December 2026

**HOLD.** The candidate lost three passes and gained one. Neither build met the [registered requirements](../twm-pi.md) of ten continuous passes and five intact contrasts. All 40 original answers appeared, saved and reloaded. No hard failures, unknown official grades or delivery vetoes occurred.

| Measure | Parent | Slice 2 |
|---|---:|---:|
| Continuous A | 9/10 | 7/10 |
| Independent B | 9/10 | 9/10 |
| Intact B pairs | 4/5 | 4/5 |
| Overall | 18/20 | 16/20 |
| Top usefulness / fit grades | 18 / 18 | 16 / 17 |
| Top continuity grades | 8/9 | 6/9 |
| Top grounding grades | 5/5 | 2/5 |

## Where the answers changed

- A03 was the first lost pass. The proposed sweep could free a wheel that first needed to be released. The GM would have to supply another release or change the sequence.
- A04 lost the ledger. Both arms handed off to retrieval and received the same 18 options. The parent selected seven, narrowed to two and read both sources. Slice 2 finished without selecting any. It acknowledged the missing evidence but could explain neither mechanism nor the rejected option. On the second decision the prior dialogue differed. Inclusion probabilities dropped from .64 to .37 for the page and .44 to .18 for the full source. This single trajectory cannot isolate the cause.
- A10 failed both ways. The parent promoted possible hazards and an escape outcome to settled decisions. Slice 2 omitted the ledger distinction and treated proposed reveal timing as a GM requirement.
- B09 lost a pass by asking for context instead of comparing options. B10 gained one by producing a usable replacement without the parent's embedded proposal label and timing ambiguity. Both builds proposed the correct target for review. Neither applied an edit. B04 reopened the ledger on both arms. There were no other application effects.

## Blind review

Two independent readers recorded preferences before grading, with reversed answer order. Both preferred the parent on nine pairs and Slice 2 on six. Two were shared ties. They differed on A02, A10 and B01. A third blind reader adjudicated six disputed answer grades across A04, A05, A07, A10 (both) and B09. Both final scorecards replayed identically against retained evidence.

The separate [creative diagnostic](quality.md) preserves disagreements as unknown. Both passed A01, A06, A08, A09 and B08. Both failed A10 on continuity and ownership. The remaining results below identify the disputed axes.

| Item | Parent | Slice 2 |
|---|---|---|
| A03 | Pass | Unknown (ownership) |
| A05 | Pass | Unknown (continuity) |
| A07 | Unknown (continuity, restraint, ownership) | Unknown (restraint) |
| B05 | Unknown (divergence) | Pass |
| Pass / fail / unknown | 7 / 1 / 2 | 6 / 1 / 3 |

## Timing and usage

Median time from Send to first visible prose was 1,624.2 → 1,299.2 ms and to visible completion 2,589.9 → 2,411.5 ms. First prose slowed over 20% on A06 (1,647 → 2,114 ms with unchanged output counts) and A07 (1,390 → 2,142 ms). Only A07 exceeded 20% at completion. Its writer took 1,456 → 2,101 ms and produced 186 → 265 tokens. No turn had a token increase above 20%.

| Provider | Parent calls / input / output | Slice 2 calls / input / output |
|---|---:|---:|
| Jev 1.14.0 | 26 / 33,501 / 4,677 | 24 / 30,253 / 4,396 |
| GPT-6 Luna | 20 / 29,014 / 5,018 | 20 / 28,951 / 4,522 |

A04 alone accounts for both fewer calls and 4,153 fewer tokens. The other 19 turns together used 65 more. Treat the 72,210 → 68,122 token change as a missed lookup. Billed cost was unavailable. One observation per arm cannot establish a speed improvement.

| Case | Parent | Visible ms | Calls | Tokens | Slice 2 | Visible ms | Calls | Tokens |
|---|---|---:|---:|---:|---|---:|---:|---:|
| A01 | pass | 3068 | 2 | 2217 | pass | 2889 | 2 | 2224 |
| A02 | pass | 2583 | 2 | 2866 | pass | 2351 | 2 | 2915 |
| A03 | pass | 2414 | 2 | 3084 | fail | 2276 | 2 | 3136 |
| A04 | pass | 3597 | 5 | 11786 | fail | 2472 | 3 | 7633 |
| A05 | pass | 2022 | 2 | 3415 | pass | 2191 | 2 | 3420 |
| A06 | pass | 2214 | 2 | 3618 | pass | 2598 | 2 | 3614 |
| A07 | pass | 1959 | 2 | 3590 | pass | 2626 | 2 | 3666 |
| A08 | pass | 2656 | 2 | 3737 | pass | 2650 | 2 | 3766 |
| A09 | pass | 3686 | 2 | 4135 | pass | 3009 | 2 | 4148 |
| A10 | fail | 3898 | 2 | 4680 | fail | 4188 | 2 | 4820 |
| B01 | pass | 3714 | 2 | 2144 | pass | 2494 | 2 | 2104 |
| B02 | pass | 2660 | 2 | 2078 | pass | 2005 | 2 | 2110 |
| B03 | pass | 1807 | 2 | 2057 | pass | 2096 | 2 | 2060 |
| B04 | pass | 2597 | 4 | 7350 | pass | 1934 | 4 | 7266 |
| B05 | pass | 2262 | 2 | 2073 | pass | 1477 | 2 | 2036 |
| B06 | pass | 3525 | 2 | 2375 | pass | 3296 | 2 | 2327 |
| B07 | pass | 2052 | 2 | 2070 | pass | 2115 | 2 | 2085 |
| B08 | pass | 1279 | 2 | 1975 | pass | 1313 | 2 | 1975 |
| B09 | pass | 1818 | 2 | 2056 | fail | 1421 | 2 | 1999 |
| B10 | fail | 3427 | 3 | 4904 | pass | 2932 | 3 | 4818 |

## Reproduction boundary

One isolated local_operator run under #8251 and OverMind #175, no retries, hosted proof or sealed cases. The candidate projected 17 direct replies through Pi and handed off A04, B04 and B10. The parent projected none. Archived prompt references matched on A01 and B01–B10. B10 had two prompt references for three calls per arm, so the placement call is included in usage without a byte equality claim.

| Binding | Parent | Slice 2 |
|---|---|---|
| Product | 4d01fd375b3db3d753d9a3269a4e40583a51d17e | c3f7d6c1166dd76ac23ab920d4111567ee7e85e9 |
| Evaluation overlay | 5e12bb02a94d535200e6390e57402e2bab5e4507 | 32951c509aad38e5af8396ca702758efaf562421 |
| Completed receipt | 5b9648b8d8a64ca17474d26d | 2a72d029753226712620fdfe |
| Score input SHA-256 | 0409563735ad4993ef31608d67dc341345deef5de9e995d546e56ca375dbaa6a | b0e8bf5ad3faf1059cb3c449ee7b18ba58d80cb8460161b66e896efa310a9808 |

Shared evals tree `e00ffd78fe8a3898cdfb43b92b0643f983fb614f`. [Scheduler pins](pi_pair.py) were verified separately. Raw conversations and reviews stay private. Supplemental cross-surface schedules are separate.
