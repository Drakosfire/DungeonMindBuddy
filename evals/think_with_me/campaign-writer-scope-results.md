# Scoped uncertainty in campaign answers

**Hold [#8522](https://github.com/Drakosfire/DungeonMindBuddy/pull/8522).** Both builds passed nine of the 12 frozen questions after applying the citation requirements. There was no verified gain. The candidate removed two redundant warnings while retaining the specific uncertainty in the answers. It still failed the reuse evidence requirement. A grading packet defect prevents a reliable verdict on one apparent loss.

## Answer quality and evidence

| Cases | Control | Candidate | Finding |
| --- | --- | --- | --- |
| D01 | Pass | Pass | Recap alone supported the answer. |
| D02 | Pass | Unknown | Control named the two source pages. Candidate used temporary campaign numbers that the blind packet assigned in reverse. |
| D03 | Pass | Pass | Both cited the two conflicting accounts of one event. Only control appended a generic conflict warning. |
| D04 | Fail | Fail | Both described a page titled “Session 18 recap” as a recap despite its lack of verified recap status. Neither distinguished the page’s claim from established play. |
| D05 | Pass | Pass | Both identified the heading-only interval between two supported events. Only control added a generic missing-detail warning. |
| D06–07 | Pass | Pass | Both followed the chronology and acknowledged the conflict between the play note and recap. Candidate read the plan as well on D07 without citing it. |
| D08 | Pass | Pass | Both developed a playable idea without a lookup or write. |
| D09 | Fail | Fail | Both identified the reserve and the earlier cut. Both writers received plan, roster and note. Only the note was cited. |
| D10 | Pass | Pass | Explicit comparison elicited all three sources. Both separated the unused options from the opponent that appeared. |
| D11–12 | Pass | Pass | Both identified the recorded opponent and declined to infer nonappearance from incomplete notes. |

Two readers independently assessed the 24 answers in opposite orders. Before the separate evidence checks, both gave control 11/12 and candidate 10/12 on directness, factual support, completeness and calibrated uncertainty. Both failed D04 on support, completeness and uncertainty, and candidate D02 on support alone. Preserve those judgments. D09 lacked the mandatory plan and roster citations on both arms despite both readers accepting the prose. No automatic penalty for redundant warnings.

D02 used the same two records but different anonymous labels. The writer saw group numbers in retrieval order. Blind packets numbered the records in fixture order. Both candidate claims matched the cited pages, and both readers flagged the reversed numbers. This is a measurement defect, not proof that Buddy reversed the events. Keep the position unresolved with no pass credit and no regrade. Future packets should use the exact grouping shown to the writer, verified against source identities. A GM needs a stable way to identify the campaign from the answer.

No confirmed gains or losses, one unresolved comparison. The required D02, D03, D09 and D10 did not all pass. Keep the [previous D study](campaign-comparison-results.md) separate. This does not update the 52-position recall benchmark or its ten reuse judgments.

## Operational evidence

| 12 original Sends per arm | Control | Candidate |
| --- | ---: | ---: |
| First prose median / p95, ms | 2,066 / 3,152 | 1,811 / 3,155 |
| Visible reply median / p95, ms | 2,552 / 3,352 | 2,169 / 3,416 |
| Jev calls | 32 | 33 |
| Jev input / output tokens | 50,782 / 8,443 | 52,394 / 8,643 |
| Luna calls | 13 | 14 |
| Luna input / output tokens | 15,504 / 2,861 | 16,717 / 2,495 |
| Page offers / approved / forwarded / cited | 32 / 12 / 12 / 11 | 33 / 12 / 12 / 11 |
| Session reads | 11 | 12 |
| Related positions displayed and verified | 14 | 28 |

Offer counts sum per-answer entries, including unrelated offers. One page in each arm was forwarded without a citation on D05. Each arm delivered and reloaded all 12 answers. Replay verified the receipt, evidence and effects. No assistance, unauthorized disclosure, unintended write or delivery veto was observed. Prices were unavailable for all 92 calls. With 12 samples the nearest-rank p95 is the maximum. No speed claim.

The [registered protocol](campaign_writer_scope.md) used [Buddy #8698](https://github.com/Drakosfire/DungeonMindBuddy/pull/8698) and [OverMind #320](https://github.com/Drakosfire/DungeonOverMind/pull/320) at b4318144025f. Products 39459ca7f5ce and f4228fd0923c, overlays 48d632b70b3c and 429921d8176c, common evaluator 6009526ecc83. Local operator only, Jev 1.14.0 and GPT-6 Luna, one fresh matched schedule, no retries. The final writer request was checked against the observed digest and stored provider bytes. Revised wording reached ten candidate answers, excluding D04 and D08, and no controls. Read choices differed despite identical application code. Keep the private receipt and reader packets outside the repository.
