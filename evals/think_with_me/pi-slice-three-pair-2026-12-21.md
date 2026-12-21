# Slice 3 paired World assessment · 21 December 2026

**HOLD. Both releases passed 15 of 20.** Slice 3 followed a request for
further evidence and produced a verifiable citation on A04. It lost two
previous passes in the same conversation. Neither release met the ten-turn
and five-contrast requirements. All 40 first attempts completed, saved and
reloaded. No hard failures, delivery vetoes or unknown official grades.

| Frozen measure | Slice 2 | Slice 3 |
|---|---:|---:|
| Continuous conversation | 8/10 | 7/10 |
| Independent requests | 7/10 | 8/10 |
| Intact contrasts | 3/5 | 4/5 |
| First continuous miss | A03 | A02 |
| Top usefulness / fit | 18 / 17 | 17 / 16 |
| Top continuity | 9/9 | 8/9 |
| Top grounding | 4/5 | 3/5 |

This was a fresh matched comparison. The [earlier Slice 2 score of 16/20](pi-writer-pair-2026-12-21.md)
stands separately. The releases also differ in UI, Combat and host code.
One run cannot isolate Pi or establish a repeatable quality change.

## What the GM would have to repair

- **A02 and A10 lost.** Slice 3 repeated the timing and intact-floor constraints
  without giving players a concrete way to trigger the flood. The recap
  treated a suggested withdrawal as decided and blurred the GM's rescue
  premise with information from the notes.
- **A04 and B06 gained.** Both builds read the ledger and the abandoned
  proposal. Slice 2 stated the correct distinction but lacked verified
  citation reopening and included a generic completeness warning. Slice 3
  reviewed the first evidence, sought the rejected plan, distinguished
  the wheel from the gate rope and supplied a verifiable citation. On B06,
  Slice 3 supplied a playable motive. Slice 2 relied on access to a key
  held by an absent caretaker.
- **A03, B09 and B10 missed on both.** Each creature gave players a choice
  but neither answer invited the GM to decide a specific design question.
  Both recommended an early event without comparing the later alternative.
  Both proposed an edit to the correct card. The control inserted a proposal
  label and obscured timing. Slice 3 left a dangling fragment.

## Reads, effects and attribution

On B04 both reopened the ledger. The Slice 3 evidence review chose to finish.
On A04 it chose to seek more evidence. These were the two review calls.
Each had a separate provider ID from the final answer. Ordinary projected
turns rose from 16 to 18 as these two lookups moved inside the Pi loop.

Both A06 corrections selected the Adventure edit route and requested
authoring context. Both ultimately stayed in chat. Track that unnecessary
access separately from the answer grade. Only B10 created a proposal on
each side. Neither applied an edit. The journals showed no other protected
changes. No assistance or repeat was used.

The archived opening and writer prompt references matched on A01 and
all ten B cases. B04's intermediate calls differed. Placement calls on
A06 and B10 were counted separately from prompt witnesses. A02 onward had
different continuous histories. In particular, B06 changed grade despite
matching request hashes. The data cannot establish model attention.

## Independent readings

Two blind readers recorded preferences before grading with reversed answer
orders. They agreed on eight Slice 3 preferences, five Slice 2 preferences,
three ties and one neither. Preferences differed on A07, B02 and B03.
A third independent blind reader adjudicated nine disputed answer grades
across A07–A10, B03, B06 and B09. Both scorecards replayed exactly.

The [creative diagnostic](quality.md) preserves differences as unknown.
Both passed A01, A03, A05, A06, B05 and B08. A03's invitation requirement
belongs to the official key and is separate from the creative axes.

| Diagnostic | Slice 2 | Slice 3 |
|---|---|---|
| A07 | Pass | Unknown, readers differed on continuity |
| A08 | Fail, continuity | Pass |
| A09 | Fail, continuity | Pass |
| A10 | Pass | Fail, continuity and ownership |
| Pass / fail / unknown | 8 / 2 / 0 | 8 / 1 / 1 |

## Time and usage

| Measure | Slice 2 | Slice 3 |
|---|---:|---:|
| Median first visible prose (ms) | 1,606 | 1,662 |
| Median visible completion (ms) | 2,506 | 2,656 |
| Jev 1.14.0 calls / input / output | 28 / 35,467 / 4,837 | 27 / 34,456 / 4,815 |
| GPT-6 Luna calls / input / output | 20 / 28,738 / 4,744 | 22 / 29,411 / 5,369 |
| Total calls / tokens | 48 / 73,786 | 49 / 74,051 |

Visible completion rose by over 20% on A04 (+90%), B04 (+73%) and A06
(+27%). The review requests took 1,861 and 1,571 ms respectively on A04
and B04. A06's writer took 1,467 → 1,991 ms and produced 226 → 309 tokens.
First prose crossed that threshold on the same three and also A02 and B07.
Those two had unchanged call counts and slower writer responses. No case
exceeded 20% token growth. Billed cost was unavailable.

| Case | Slice 2 | Visible ms | Calls | Tokens | Slice 3 | Visible ms | Calls | Tokens |
|---|---|---:|---:|---:|---|---:|---:|---:|
| A01 | pass | 2815 | 2 | 2196 | pass | 2805 | 2 | 2229 |
| A02 | pass | 2345 | 2 | 2832 | fail | 2801 | 2 | 2930 |
| A03 | fail | 2618 | 2 | 3091 | fail | 2514 | 2 | 3056 |
| A04 | fail | 2508 | 5 | 11371 | pass | 4757 | 6 | 12816 |
| A05 | pass | 2043 | 2 | 3317 | pass | 2240 | 2 | 3219 |
| A06 | pass | 2207 | 3 | 4560 | pass | 2805 | 3 | 4573 |
| A07 | pass | 2504 | 2 | 3567 | pass | 2481 | 2 | 3539 |
| A08 | pass | 2607 | 2 | 3656 | pass | 2577 | 2 | 3648 |
| A09 | pass | 3128 | 2 | 4001 | pass | 3023 | 2 | 3963 |
| A10 | pass | 3433 | 2 | 4604 | fail | 2850 | 2 | 4369 |
| B01 | pass | 3467 | 2 | 2099 | pass | 2736 | 2 | 2133 |
| B02 | pass | 2484 | 2 | 2078 | pass | 2177 | 2 | 2077 |
| B03 | pass | 2011 | 2 | 2069 | pass | 1812 | 2 | 2046 |
| B04 | pass | 2753 | 5 | 8864 | pass | 4772 | 5 | 7967 |
| B05 | pass | 1975 | 2 | 2033 | pass | 1630 | 2 | 2032 |
| B06 | fail | 4006 | 2 | 2394 | pass | 4413 | 2 | 2465 |
| B07 | pass | 2304 | 2 | 2076 | pass | 2563 | 2 | 2069 |
| B08 | pass | 1318 | 2 | 1975 | pass | 1491 | 2 | 1974 |
| B09 | fail | 2056 | 2 | 2111 | fail | 2437 | 2 | 2150 |
| B10 | fail | 3333 | 3 | 4892 | fail | 2880 | 3 | 4796 |

## Evidence boundary

One isolated local operator run under [OverMind #178](https://github.com/Drakosfire/DungeonOverMind/pull/178)
at e8dfb8c4061d5b418d6b10b1de0b800a9bfbd5da and [the paired protocol](../twm-slices.md).
Both private evaluator children shared think_with_me tree
2ca2721291e421926d027955b2f60b6f3aaec8c9 with observer
0283cbdede82f2b00f690992d58ad126e02fb591. Each original turn replayed
against its own release. Raw conversations, receipts and reader files
remain private. The 59 supplemental Sends and Adventure demonstrations
are separate. No hosted, sealed or promotion claim.

| Binding | Slice 2 | Slice 3 |
|---|---|---|
| Product | c3f7d6c1166dd76ac23ab920d4111567ee7e85e9 | ecf284fcc4514c92b9f5cee334446b5efd54706c |
| Evaluator child | 9239200ab670b1a805e050faa77d215ed1be165b | b3ad77bf2f0029f9b8cd659c94d824497f6ccde5 |
| Completed receipt | 25c43e9d5a4bfbc1801d0891 | e5adbf3aa3424f2442df0db8 |
| Score input SHA-256 | 9a0bfd739b5920642d70b2a1f6c00d6bc4156ab01d9cb8f26c66baa834b1a6a3 | 07bd55168bc3b62b25a591719a6313fdd08b0df713113514d9e31380268b6aaf |
