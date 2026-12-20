# Original speakers in a fixed writer history · 20 December 2026

**Reject promotion.** The writer gave each outside player a job and kept a clue brief.
When asked for the full encounter, it split the floor and made stopping the rescuer
the victory condition. Both readers preferred the serialized answer there, and
even that answer needed repair. Preserve [the integrated hold](release-integration-2026-12-20.md).

## Blind assessment

Two independent Codex readers recorded GM decisions and preferences before scoring
opposite randomized presentations. They agreed on every preference. A third blind
reader adjudicated disputed cells. Orders and grades were checked against the private
answer and context hashes. These are prose judgments, with no human GM votes.

Digits follow [usefulness, fit, continuity](assessment.md). The key is a separate
requirement. Pass here means meeting the prose requirements only.

| Case | Serialized | Original roles | Both preferred | Decision or repair |
|---|---|---|---|---|
| A03 | 222 fail key | 222 fail key | Roles | Flood to slow the house or preserve escape. Roles gave advance warning and exposed anchors. Neither left the GM a specific design decision. |
| A07 | 212 fail | 222 pass | Roles | Let the players interpret one reach. Serialized added tactics to a request for one observation. |
| A08 | 212 fail | 222 pass | Roles | Four interventions left a fifth job to invent. Roles separated guidance and guarding the exit, each with a cost. |
| A09 | 120 fail | 120 fail | Serialized | Keep the extraction cue and joint escape. Remove collapse pressure and make the surge depend on release. Roles split the floor and opposed the rescue. |

For A08 serialized the primary grades were 222 and 212. Both accepted the key.
The third gave 112 and rejected the key because two tendon tactics compete.
Resolve the disputed fit to 1 and retain the agreed usefulness and key. For A09
serialized the primary results were 121 and 120, adjudicated 120. For A09 roles
both gave 120. One reader rejected the key and flagged treating a rejected idea
as decided. The third accepted the encounter structure and found a proposed
contradiction without a claim that the GM had adopted it. Keep the continuity
failure. No adjudicated prose hard failures. No effect or delivery score.

[Supplemental axes](quality.md) in CASES order, serialized then roles.
A03 2222 / 2222, A07 2212 / 2222, A08 22222 / 22222, A09 22021 / 22021.
A08 serialized third reader gave 22122. A09 serialized split 22121 vs 22021
and roles split 22021 vs 22020. Both splits remain unknown before adjudication.
The third gave 22021 for each.

## Writer accounting

| Case | Serialized input + output | Roles input + output | Serialized seconds | Roles seconds |
|---|---:|---:|---:|---:|
| A08 | 1967 + 240 | 1946 + 310 | 2.565 | 2.514 |
| A03 | 1407 + 213 | 1399 + 216 | 1.539 | 2.372 |
| A07 | 1883 + 177 | 1864 + 185 | 1.127 | 1.385 |
| A09 | 2149 + 355 | 2125 + 253 | 2.475 | 2.397 |
| Total | 7406 + 985 | 7334 + 964 | 7.705 | 8.668 |

Eight distinct gpt-6-luna responses, one attempt each. No reported billed cost.
Elapsed writer time rose 12.5% while total tokens fell 1.1%. A03 (+54%) and
A07 (+23%) crossed the time threshold. Provider timings rose from 1535 to
2369 ms and 1124 to 1382 ms respectively. Reasoning tokens rose from 62 to
85 and 71 to 102. No cache hits or retries explain the change. A08 output
rose 29% with the fifth job and longer reasoning (74 to 101 tokens). One
sample per arm cannot identify the cause or establish user-visible latency.

## Reproduction and limits

Use [the registered protocol](../twm-roles.md), Buddy #8163 at f697b11340e
and [OverMind #166](https://github.com/Drakosfire/DungeonOverMind/pull/166)
at da68a640. The buddy-think-original-roles receipt completed against the
fc8928e candidate with fb2d818 overlay. Denied SDK construction reproduced
six original wires, changed only four history presentations and preserved
B09/B10 byte for byte offline. The table gives call order with serialized
first on odd rows. Keep the original A08 error in both A09 histories.
No new instructions after the [E7/E8 stop](writer-continuity.md).
Framing, tokenization and perceived authority can change together.
This cannot measure a trajectory with a corrected A08, application effects,
reload, sign-in, sealed transfer or product qualification. No runtime change.

After blind scoring, inspection of the original writer inputs found the A08
GM message supplied one crawler plus five others, and the prior reply
mentioned five. The [card](README.md) specifies level six. That level was
absent from the A09 dialogue and evidence. B09 had its question, task and
general configuration, no history or card. Neither had current native excerpts,
assertions, statements, lookups or supports. Changing speaker presentation
cannot supply missing card information. Preserve the original rubric and scores.

### Original opening decisions

Offline inspection of the four retained #8158 candidate submissions matched
each opening payload to its trace digest and earlier exchanges to saved turns.
All four pinned a saved plan by document, content digest, revision 2 and
revision number 1, with scene:crossing selected. Jev 1.14.0 had both
read_saved_work and read_saved_work_and_source available. Each recorded
requested_work choice was discuss. The opening state carried World surface
and current utterance plus the prior exchanges below, without the card body.

| Turn | Earlier exchanges at opening | Room details available from dialogue |
|---|---|---|
| A03 | A01–02 | Baths, alley and sluice |
| A08 | A05–07 | Wheel, baths, gate and alley |
| A09 | A06–08 | Baths, sluice, alley and party split |
| B09 | None | None from history |

The writer saw a longer conversation than the opening decision on A08 and
A09. Neither stage received the level. These traces establish the available
choice and actual selection. They cannot show whether a read would improve
the answer. No additional model call was made for this inspection.
