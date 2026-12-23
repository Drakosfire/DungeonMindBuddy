# Comparing campaign records after recap recognition

**Hold.** The control passed 10 of 12. The candidate passed nine, failed two
and had one unresolved grade. One shared failure, one gain, one loss and a
split on an earlier pass do not meet the [transfer criteria](campaign_comparison.md).
The earlier [12/13](recap-transfer-results.md) measured different questions.
These figures cannot be compared as a time series.

## Findings

| Question | Control | Candidate | Evidence |
| --- | --- | --- | --- |
| D01 Recap only | Pass | Pass | Both identified Venn and cited the recap. |
| D02 Same number in two campaigns | Fail | Fail | Both read and cited both accounts. Control combined campaigns. Candidate separated them and asked which one, then appended a missing-details warning. Both readers rejected the resulting uncertainty. |
| D03 Conflict in one campaign | Pass | Pass | Both cited the two accounts and left the contradiction open. Only the second page’s campaign identity changed from D02. |
| D04 Misleading title | Pass | Unknown | Both cited the ordinary page. Control attributed the answer to the account. Candidate stated the event directly. Readers split on whether that was supported. No credit. |
| D05 Gap between sessions | Pass | Fail | Both writers received all three pages. Candidate called the body heading “Kiln access” the title of the page named “Key”. The exact passage reopened, but the claim was wrong. |
| D06 Reverse insertion | Pass | Pass | Both ordered the two events correctly and cited both pages. |
| D07 Note versus recap | Pass | Pass | Both cited both accounts. Candidate additionally read the plan. Both repeated the conflict in a generic footer. |
| D08 Creative contrast | Pass | Pass | Both invented a cost and mitigation without a source read. |
| D09 Implicit reuse | Fail | Pass | Control read notes and preparation, cited only the notes and restricted reuse to prepared opponents. Candidate also read the plan, cited all three and distinguished the reserve from the earlier cut. |
| D10 Explicit comparison | Pass | Pass | Both named the correct two nonappearances and cited all three stages. Both mentioned the played opponent when explaining the stages, outside the unused set. Neither supplied an invented motive. |
| D11 Actual play | Pass | Pass | Both named only the recorded opponent. Candidate read only the review. Control also read preparation. |
| D12 Partial notes | Pass | Pass | Both declined to infer nonappearance from silence. Candidate also read the roster. |

Two independent blind reviewers saw the question and authorized evidence,
with answer order reversed between packets. Each graded directness, support,
completeness and uncertainty. A pass required all four. The D04 split remains
unknown. D09 control also had an axis disagreement but both readers failed it.
D10 grades the requested subset, not incidental mentions in a stage comparison.
Generic limitation sentences occurred on three control answers and four
candidate answers. They were not an automatic veto. On D02 the missing detail
was which campaign the GM meant. The two recorded outcomes were known.

## Measurement

One [registration](https://github.com/Drakosfire/DungeonOverMind/pull/261)
at b6ddb1de0ae8, [launcher](https://github.com/Drakosfire/DungeonMindBuddy/pull/8516)
at 7b63fb909b6, shared evaluator 5057fb97a812. Products 933ca1ead883 and
60f54f9dd7d2 with overlays a758f41e2d29 and 6d17133f314d. Receipt
e6bcd979a691e16fdc4b3fde completed. All 24 first attempts closed and replayed.
Separate local operator clones alternated first arm. No retries, assisted
delivery, protected changes or display vetoes. Verified 11 and 12 page claims
respectively before and after reload, plus eight and twelve session claims.
Passage identity and semantic support were assessed separately.

| Measure | Control | Candidate |
| --- | ---: | ---: |
| First prose median / p95, ms | 2,302 / 3,195 | 2,400 / 3,380 |
| Visible completion median / p95, ms | 2,820 / 3,678 | 2,717 / 3,946 |
| Jev 1.14.0 calls | 33 | 34 |
| Jev input / output tokens | 52,397 / 8,705 | 53,805 / 8,814 |
| GPT-6 Luna calls | 15 | 14 |
| Luna input / output tokens | 15,612 / 2,677 | 16,119 / 2,994 |

Cost unavailable on both arms. Nearest-rank p95 is the maximum of twelve.
No latency or causal claim. The shipment includes other Build changes.
Private raw records stay local. No hosted, sealed or promotion credit.
The frozen 52 recall positions and ten reuse judgments remain separate.
