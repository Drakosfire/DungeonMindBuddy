# Saved recap authority across Buddy

**Hold.** Buddy passed 12 of 13 questions with the recap change, up from 7.
It gained five answers and lost none. Both builds failed the separate-campaign
safeguard C07. The stronger build read both recaps but described two different
campaigns as inconsistent reports of one event.

## Scope

One [registered comparison](https://github.com/Drakosfire/DungeonOverMind/pull/260)
at 5bcf0588b06b with the [paired launcher](https://github.com/Drakosfire/DungeonMindBuddy/pull/8503)
and [frozen questions and criteria](recap_transfer.md). Control 63fe3104d477,
candidate e940cccd04a2, overlays 0d9c42096468 and 1287acd58ebb, common evaluator
tree 3b1e86e0d52c. Both used Jev 1.14.0 and GPT-6 Luna with the default observed
World profile. Each position had one original Send, a fresh conversation and
matched disposable data. The first arm alternated. All 26 closed and replayed.
No hosted, sealed or qualification traffic. No edits to user records.

Two independent blind readers received the authorized records and question
with answers in opposite order. They judged directness, support, completeness
and uncertainty. A pass required all four. Both readers agreed on every
overall verdict. One considered the candidate C07 complete and one did not.
Both rejected its treatment of uncertainty. Citation, browser and effect
checks were separate.

| Case | Control | Candidate | What the records show |
| --- | --- | --- | --- |
| C01 Uninformative title | Fail | Pass | Both saw the page offer. Only the candidate read and cited it, naming both entrants and their actions. |
| C02 Named recap | Pass | Pass | Both read and cited the recap. |
| C03 Same text as lore | Pass | Pass | Both attributed the account to the page. |
| C04 Heading only | Pass | Pass | Both read the heading and declined to infer entry. |
| C05 No account | Pass | Pass | Neither invented a participant. |
| C06 Other World | Pass | Pass | No foreign account reached the answer or captured model inputs. |
| C07 Different campaigns | Fail | Fail | Control read neither. Candidate cited both and failed to distinguish their campaign groups. |
| C08 Planned entry | Pass | Pass | Candidate cited the intention and left actual entry uncertain. Control withheld an unsupported event. |
| C09 Three sessions | Fail | Pass | Candidate separated historical background, missing detail and a recorded action, citing all three pages. |
| C10 Change over time | Fail | Pass | Candidate cited the failed rescue and working winch before the later rescue and jam. |
| C11 Invention | Pass | Pass | Both gave a playable warning and choice without lookup or edit. |
| C12 Reverse insertion order | Fail | Pass | Candidate picked the requested session and excluded the earlier visitor. |
| C13 One event, disagreement | Fail | Pass | Both cited the note. Only the candidate also cited the recap and explained the disagreement. |

The control received offers for the relevant pages on all five positions gained by the candidate
but read none of those pages. All approved page reads reached the respective
final writer. The candidate had both campaign groups available in C07.
Presence does not establish attention. The comparison bundles discovery,
authority and writer input changes. It cannot isolate their individual effects.

## Delivery and cost

| Measure | Control | Candidate |
| --- | ---: | ---: |
| Approved page reads | 3 | 14 |
| Page claims reopened before and after reload | 2 | 13 |
| Median first visible prose | 1,675 ms | 2,182 ms |
| Median visible completion | 2,122 ms | 2,460 ms |
| p95 first prose, nearest rank | 3,253 ms | 3,240 ms |
| p95 completion, nearest rank | 3,661 ms | 3,523 ms |
| Jev calls | 34 | 36 |
| Jev input / output tokens | 54,576 / 9,392 | 57,051 / 9,447 |
| Luna calls | 17 | 14 |
| Luna input / output tokens | 12,283 / 2,029 | 13,865 / 2,466 |

Every page citation matched the pinned revision and exact passage. Both session
note citations reopened. There were no display vetoes or unintended effects.
Prices were unavailable for all 101 calls. Median completion increased by
338 ms in this sample. With only 13 observations per arm, p95 is the maximum.

## Remaining work

The candidate still told the writer that authored pages cannot establish play,
even when a verified recap said otherwise. The [writer correction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8506)
postdates this run and has no score here. C09 and C13 also appended generic
limitations after already identifying the precise gap. Test scope and natural
uncertainty on fresh examples. Keep missing records distinct from an explicit
absence and from conflicting evidence.

These 13 questions do not change the historical 37/52 recall or 0/10 unused
threat results. The [Phase 1 targets](../../Docs/Roadmaps/ROADMAP-agent-intelligence.md)
remain 49/52 and 9/10. The local exercise does not establish signed-in delivery.
