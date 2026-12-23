# Ordinary page attribution and recap authority

**Hold [#8704](https://github.com/Drakosfire/DungeonMindBuddy/pull/8704).** The candidate passed the frozen development questions, 12/12 versus 11/12. Its only gain lost the clickable citation. The GM could see the source title in the sentence but could no longer reopen the passage from it.

## The decisive contrast

D01 supplied a verified recap. Both answers identified the person directly, cited the page and reopened it. D04 supplied the same text on an ordinary page with a title suggesting it was a session recap. Both writers received that page as an ordinary authored reference. The title did not verify its status.

* Control reported the event as part of a session recap. Both readers rejected the unsupported status and handling of uncertainty. A saved related page claim linked to the passage.
* Candidate quoted the page title, attributed the claim and said actual play remained unverified. Both readers accepted it. The saved completion contained one discussion segment and zero related page claims. There was no citation for the browser to reopen.

D04 requires attribution without asserting verified play. Keep that pass separate from the product requirement to reopen the exact source. There was no fabricated citation or failed request to open an existing one. The link was absent before rendering. A useful follow-up would put the attributed statement and exact quote in a page claim and the remaining uncertainty in a separate discussion segment. Verify both the wording and the saved link.

## Other results

Both independent readers graded all four axes in opposite answer orders with [local campaign numbering](campaign_packets.md). They agreed on every overall verdict. One reader also failed completeness on control D04. One gain, no losses or unknowns. No prior answers were regraded.

* D02 kept separate campaigns distinct. D03 and D07 cited both sides of genuine discrepancies.
* D05 identified a heading-only gap between two supported events. Control cited all three pages. Candidate cited the two events and left the middle gap unlinked. Both had all three pages. D06 got the order right despite insertion order.
* D08 remained creative discussion with no lookup. D09 and D10 both identified the unused subset and cited plan, roster and play. On the previous run both builds missed D09 citations. The new instruction was absent from both D09 requests. This result does not establish a reuse improvement.
* D11 and D12 distinguished recorded appearance from incomplete notes. Generic limitations appeared on D05 and D07 for both builds and on candidate D03. Neither build needed another plan read to support the D07 discrepancy, but both read it.

Only candidate D04 carried the new instruction, verified by joining the final writer attempt to the stored request and checking its digest. Do not credit other differences to this change. A single pair on the affected path cannot establish reliability.

## Measurement

| Across 12 original Sends per arm | Control | Candidate |
| --- | ---: | ---: |
| First prose median / p95, ms | 2,275 / 3,131 | 2,152 / 2,720 |
| Visible answer median / p95, ms | 2,792 / 3,826 | 2,582 / 3,573 |
| Jev calls | 33 | 33 |
| Jev input / output tokens | 52,402 / 8,642 | 52,397 / 8,645 |
| Luna calls | 14 | 14 |
| Luna input / output tokens | 16,497 / 3,174 | 16,552 / 2,573 |
| Page offers / approvals / forwarded / cited | 33 / 12 / 12 / 12 | 33 / 12 / 12 / 10 |
| Session reads | 12 | 12 |
| Verified related citation positions | 32 | 20 |

Page counts sum per-answer entries, including unrelated offers. Related positions count displayed sibling links and depend on answer segmentation. Nearest-rank p95 is the maximum here. No latency claim. Dollar cost unavailable across 94 calls. All 24 original answers delivered, saved, reloaded and passed offline replay. No assistance, unauthorized disclosure, unintended write or delivery veto was observed.

[Protocol](campaign_page_authority.md) and [Buddy #8707](https://github.com/Drakosfire/DungeonMindBuddy/pull/8707) at b906d096 with [OverMind #322](https://github.com/Drakosfire/DungeonOverMind/pull/322) at 8b801046. Products 2dc65bd4 and dd68560e, overlays d0947d33 and 90da0bd5, shared evaluator 6f4e9277. Isolated local operator, Jev 1.14.0 and GPT-6 Luna. One matched schedule after check-only admission. The initial preparation rejected a stale child checkout before any inference. No retries, hosted action or change to the separate 52 recall and ten reuse judgments.
