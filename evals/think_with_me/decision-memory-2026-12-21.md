# Decision memory · 21 December 2026

**Reject this record format for writer use.** All 53 supporting phrases matched the attributed speaker exactly once. All three records still mixed a GM instruction with an assistant observation under one status. A matching quote proves who said those words. It cannot show that the GM agreed to everything in a combined claim.

The GM wanted to keep the wheel as written. The writer also needed to know what the wheel did, which sources had been checked and which possibilities remained open. Those are distinct questions. Both independent readers identified the mixed attribution in all three records. They found no adoption of the proposed combat tactics and no missed rescue correction. The house’s motive remained secret and predation stayed rejected.

| Prior development history | Entries / quotes | What failed |
| --- | ---: | --- |
| #8187 control, challenge | 6 / 18 | Entry 3 marked a conclusion about the gate as decided alongside the GM instruction. It cited message 9 before message 8 and ended with assistant support. The automatic check rejected it. |
| #8158 candidate, preservation | 7 / 19 | Entry 4 treated the GM instruction as a report. Both readers also flagged ambiguity in marking an already negated floor constraint as rejected. A reversal was possible, not proven. |
| #8187 candidate, limited source | 7 / 16 | Entry 4 attached a finding about the limits of the notes to a GM decision. Its only quote supported the instruction. The assistant report appeared separately in entry 5. |

Two records passed the mechanical trace check. None met the [registered semantic requirements](../twm_memory.md). Retain the original judgments and uncertainties. The limited source history cannot establish a campaign-wide absence. No added source was fetched. See [the original recap analysis](recap.md) and [the unplayed flood choice](flood-choice.md).

## Incremental cost

Each history received one additional GPT-6 Luna reader call. Percentages compare reader tokens with the earlier A10 writer’s total tokens and reader elapsed time with that writer’s provider duration. These are separate observations, not a measured change in end-to-end response time.

| History | Reader input / output | Seconds | Earlier writer tokens / seconds | Extra tokens / time |
| --- | ---: | ---: | ---: | ---: |
| #8187 control | 1,549 / 887 | 4.815 | 3,019 / 3.690 | 80.7% / 130.5% |
| #8158 candidate | 1,569 / 1,013 | 5.585 | 2,996 / 3.670 | 86.2% / 152.2% |
| #8187 candidate | 1,600 / 860 | 4.139 | 2,860 / 2.586 | 86.0% / 160.0% |

Every comparison exceeds 20%. Re-reading all 18 messages with instructions and schema used 4,718 uncached input tokens. Producing 20 entries with 53 support phrases used 2,760 output tokens including model overhead. Cached input was zero. Requested and returned model was gpt-6-luna. Billed cost was unavailable. A second full reader is expensive even before any additional writer input.

## Verification and decision

[Buddy #8222](https://github.com/Drakosfire/DungeonMindBuddy/pull/8222) and [OverMind #174](https://github.com/Drakosfire/DungeonOverMind/pull/174) registered buddy-think-memory-record. Completed receipt `53cc40924b0859bd2d2a19a3`. Three requests, one attempt each, no tools, retries, writer continuation, campaign changes or sealed cases. Two independent readers saw the records in opposite orders, recorded first impressions and then checked the claims. Their original notes are private.

To verify offline, match each retained wire body digest to the receipt’s ordered evidence, decode its 18 dialogue rows, and run [trace](../twm_memory.py) on the stored record. Compare the locations with the original result. Check the quote speaker, order and claim separately. Compare usage with the original A10 response model call. Do not resend the histories.

The next useful diagnostic is to separate one instruction from one observation and test whether either can acquire the other’s authority. Include a player choice that has yet to occur. Preserve rejected options without double negation. Do this offline before considering any further reader. No change to the [development hold](screen-action-pair-2026-12-20.md), rubric or runtime.

## Which GM words were identical?

All nine GM messages matched in order across the three histories. Four exact quoted GM spans appeared in every record. The wheel instruction in message 9 belonged to entries labeled decided, reported and decided in study order. The other three spans shared a decided label. One of those spans is a question about the other players. Labels apply to whole entries and matching labels alone cannot prove a commitment. The assistant replies differed. This comparison cannot separate wording effects from sampling variation.

For offline replay run `python -m evals.think_with_me.reader_audit OBSERVATIONS RECEIPT` with the private observations directory and original completed receipt file. The [audit](reader_audit.py) checks the pinned receipt and result bytes, binds the original request bodies, reproduces the stored quote checks including the failed one and compares shared spans by exact position. It reports one-based message numbers and zero-based half-open character ranges without dialogue. It does not assign new grades or call providers.
