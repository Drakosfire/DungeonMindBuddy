# More reasoning did not recover reuse

**Hold. Keep the current setting.** In one isolated comparison medium effort used 2.29 times the output tokens and passed seven of ten reuse questions. The [strongest retained reference](campaign-context-recall.md#latest-supplied-group-experiment) passed eight. Both passed all six factual controls. Preserve 47/52 and 8/10 as the mounted reference. No mounted, hosted or promotion credit.

## Why test the writer?

The [explicit citation result](campaign-plan-citation-results.md) and the reference had identical target-session record projections across all ten corresponding reuse questions. Across the ten newer requests, seven parsed final writer bodies matched after removing only prior assistant prose. Four passed and three failed. The retained history in every case contained the exact three earlier exchanges. No pair across runs had identical whole requests. This evidence cannot distinguish history effects from sampling.

We used the reference's ten actual reuse requests and six existing controls, in the order of the [advice study](campaign-ground-advice.md#historical-implications-of-advice). The response SDK reproduced all 16 original request hashes. Changing only reasoning effort from low to medium and reversing it restored every original byte. One medium call per input, no low resend, no Jev, tools or effects. Both thresholds of at least nine reuse passes and no lost passes were missed.

## Where the answers broke

* First loss, Build. The answer described both threats, preparation, reserve and the cut. It never recommended what to reuse. Combat Tracker lost the same way.
* Players still failed. It explicitly offered both options with a useful example but cited no prepared roster. Statblock gained the sole new content pass.
* The other six reuse judgments stayed passing. Both content readers agreed on all 16 outcomes. The separate quotation panel agreed on all 33 reuse statements. All quotations located exact passages. Only 24 supported the whole attached assertion. Six crossed source authority and three lacked sufficient evidence in isolation. The latter include distinctions such as a session title versus proof that it was the most recent session.
* Four answers supported every cited statement individually. Three of those also passed the reuse content and required-source checks. Players illustrates why these checks differ. A prepared roster can establish preparation, but attaching the reserve decision to that same roster entry still exceeds its authority even when a separate sentence cites a play note.

These are diagnostic judgments. Two readers per dimension worked independently in opposite orders. No prior answer was regraded. The frozen campaign score checks answer content and required source classes together. The additional per-claim check uses only the title, record class and exact excerpt.

## Costs and limits

| Final writer only | Retained low | Medium |
|---|---:|---:|
| Input tokens | 34,975 | 34,975 |
| Output tokens | 5,932 | 13,581 |
| Median provider duration | 2.532 s | 4.667 s |
| Nearest-rank p95 | 3.419 s | 7.838 s |

Medium reported 10,373 reasoning tokens. First prose median 3.942 s and p95 6.981 s. Total elapsed across calls 68.815 s. Dollar prices unavailable. Retained provider timings and isolated call measurements come from different runs. No browser timing or causal latency claim.

The next design question is how to express a recommendation that combines multiple records without squeezing all its premises into a sentence attached to one quote. Preserve precise quotations. Test whether a reader can verify every premise and immediately identify the proposed choices. Do not use additional reasoning effort as the default fix.

[Buddy #8735](https://github.com/Drakosfire/DungeonMindBuddy/pull/8735) at `9b0939fdf2d`, [OverMind #335](https://github.com/Drakosfire/DungeonOverMind/pull/335) at `40f9a78f`. Original receipt `9bab0d921bafe0d1eedbd52a`, diagnostic `bc6333b70956b48fc6aeb7eb`. GPT-6 Luna fast, 16 distinct provider requests and responses, no retries.
