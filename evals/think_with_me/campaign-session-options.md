# Session advice experiment

**Hold [#8556](https://github.com/Drakosfire/DungeonMindBuddy/pull/8556).**
The writer offered exactly the two eligible options in 9/10 answers, up from
5/10. Only 5/10 passed the complete reuse judgment in either run. The change
lost four preparation citations and three previously passing reuse positions.
Preserve [the reference](campaign-recall-main.md) and both scorecards.

| Measure | Main 935b2d5 | Candidate e0ec7dc | Target |
| --- | ---: | ---: | ---: |
| Recall | 41/52 | 43/52 | 49/52 |
| Reuse within recall | 5/10 | 5/10 | 9/10 |
| Other recall | 36/42 | 38/42 | |
| Attribution | 2/4 | 2/4 | 4/4 |
| Implicit creativity | 2/3 | 3/3 | 3/3 |

## What changed for the GM

The candidate asks Buddy to make each option explicit and explain the
practical consequence of its history. Previously a correct account of the
past often left the next decision to the GM without suggesting a course of
action. The candidate more often supplied the options, but its explanations
could lose evidence or imply events that never happened.

All ten reuse requests in each run had the plan, preparation and scene note
in the writer input. The candidate cited the plan and scene note ten times
each and the roster six times. Main cited all three on all ten. The counts
measure positions with at least one reopened source of that kind.

| Reuse origin | Outcome |
| --- | --- |
| Home, Adventure Run, Ingest | Gained. Both options were explicit and supported. |
| Adventure Prep, cross-page | Retained a pass. |
| Build | Lost. Describing a threat cut before preparation as needing preparation “again” implied previous preparation. The readers split and the third reader confirmed the conflict. |
| Combat Tracker, Statblock | Lost. Both options were explicit but the required preparation citation was missing. |
| Graph | Still failed. Both options were explicit but the preparation citation was missing. |
| Players | Still failed. It offered all six threats and lacked the preparation citation. |

The question allows a broader interpretation of reuse in ordinary language.
Keep the frozen requirement of exactly the unused options. Naming the right
set is a diagnostic, never partial credit.

## Other positions and regressions

Six recall gains, four losses. Home R01 was the first change and now passed.
Graph R02 and Combat Tracker cold also gained. Build R03 lost the required
citation despite identifying the four participants correctly. The other
persistent misses were Adventure Prep and Run R01, both with zero completed
session reads, and the ambiguous cold question, which again chose one tied
session. These need earlier evidence selection or clarification.

T01 and T03 passed, T02 remained unknown, T04 again lacked the exact reopened
note. I02 regained a pass. It did not receive the comparison component, so
this gain is no evidence for that instruction. The two other creative turns
retained their passes.

## Verification

The only executable change between products was session_comparison v2.
The actual final writer requests carried v1 on 50 turns and v2 on 51,
including all ten reuse turns in each run. After substituting a common marker
for the component, two instruction texts still differed. Adventure Prep R04
also received saved work guidance and I03 newly received comparison guidance.
Source selection, dialogue and generated output can vary. A single observation
per position with a historical comparator cannot isolate causation.

[Buddy evaluator #8557](https://github.com/Drakosfire/DungeonMindBuddy/pull/8557)
at `67322dd4baf9` and [OverMind #271](https://github.com/Drakosfire/DungeonOverMind/pull/271)
at `05dcc0b394a4` bound `buddy-campaign-session-options`. The 59 original
local operator turns ran once in 25 groups. The schedule, models, profile,
worker, UI bundle, budgets and rubrics matched the reference. No control
resend, hosted or sealed work. Independent readers worked in opposite order.
A third reviewed disputed fields on 13 recall positions. The completed receipt
`f4d30388debf2290b1d6fc1f`, all observer chains and 145 review receipts
replayed. Private report SHA256
`f4a5a4eceecd25ed89ade4176184f5d2d2322cd1f8a363e1b9ae00ff81aa3289`.

| All 59 product turns | Main | Candidate |
| --- | ---: | ---: |
| First prose, median / p95 ms | 2221 / 3251 | 2023 / 3042 |
| Visible completion, median / p95 ms | 2586 / 3921 | 2474 / 4226 |
| Jev / Luna calls | 163 / 62 | 164 / 63 |
| Input / output tokens | 412375 / 63733 | 414736 / 63408 |
| Priced calls | 0/225 | 0/227 |
| Delivery and effects verified | 59/59 | 59/59 |

Nearest-rank p95. No assisted reloads, hard delivery failures or monitored
campaign writes. Dollar costs unavailable. The checks verify the links
returned. The rubric separately penalizes missing links.

**Decision.** Keep the candidate out of production. For the next comparison,
test whether a factual premise about preparation keeps its own roster support
when followed by practical advice. Check for an unsupported change of state
in the suggestion itself. Keep pure factual questions and the existing
creative and attribution checks in the same schedule.

## Follow-up on separating cited premises

**Reject the change for adoption. No score.** In the original v2 run, all
four missing roster citations were already absent from the validated
completion. Three placed preparation facts in discussion. One attributed
preparation to a play note about reserve status. Across all ten reuse
positions on each of main and v2, the validated segment kinds, sources and
text matched the original saved preview and the reopened record. This
locates the gap before saving. It does not identify what the model attended
to or establish the raw provider output before validation.

[Writer v3](https://github.com/Drakosfire/DungeonMindBuddy/pull/8560)
at `fb9f4bcffe24` asked for separate cited premises and a practical
consequence in discussion. The [evaluator](https://github.com/Drakosfire/DungeonMindBuddy/pull/8561)
at `915030883692` and [registration](https://github.com/Drakosfire/DungeonOverMind/pull/272)
at `65f5be723823` used v2 as the immediate comparison. Main remains the
reference. No control was resent.

The process terminated with exit 143 after 31 original Sends. The sender
of the signal is unknown. Receipt `e87ef8bf6d182d0a54d9f61c` reached
verified construction only. Keep it spent and incomplete. Thirteen closed
groups through Combat Tracker cold passed offline group replay, including
31 observer chains and their original requests. The next group had no Send
files and its isolated App contained zero turns, client identities and
context traces. The remaining 28 positions were unsent. The private evidence
and original receipt were retained and the owned cluster was stopped.
Only the first two ten-position reading batches finished. No full review,
automatic retry, continuation or pooled result.

All six observed reuse turns received v3 and the relevant roster. Home,
Adventure Prep and Players lacked a roster claim in the validated completion
and lacked a reopened roster citation. The [existing rule](recall.cjs)
requires roster support for every reuse pass. Three definite misses already
rule out 9/10 on this attempt. This is a failure bound, not an estimate for
unobserved positions. Adventure Prep also lacked the saved work guidance
seen on v2. No causal or cross-page stability claim follows.

The 31 attempts used 87 Jev and 39 Luna calls with 234975 input and 34919
output tokens. All 126 calls were unpriced. Median and nearest-rank p95
were 2089 and 4023 ms for first prose, 2506 and 4206 ms for visible
completion. These partial figures cannot be compared with full-run totals.

Keep the original scores. Before another experiment, inspect how Buddy
represents a conclusion supported by several passages. A quote from one
passage cannot by itself support facts from another. Never attach citations
solely because a passage was retrieved.
