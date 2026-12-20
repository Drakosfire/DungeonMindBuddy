# Think with me · Integrated release comparison · 2026-12-20

**Hold creative qualification.** The candidate kept discussion in chat, restored every reply and verified the ledger. It still missed a GM design decision, broke a constraint and exceeded the scope of a requested edit. A shared delivery release requires its own decision. This assessment grants no promotion.

| Original score | Control | Candidate |
|---|---:|---:|
| Continuous conversation | 3/10 | 7/10 |
| Unassisted prefix before first break | 1, broke A02 | 2, broke A03 |
| Independent prompts | 5/10 | 8/10 |
| Intact contrasts | 1/5 | 4/5 |
| Unknown or unreached | 0 | 0 |
| Unexpected proposals | 5 | 0 |
| Separate display vetoes | 7 | 0 |

Both receipts completed with six paired blocks per arm and 20 original attempts each. Neither needed operator intervention or an external tool transfer. Both reloaded before A07. Every reply was visible, but the control observer sometimes timed a notice. Its automatic composer and reply reopen counts were one each. The candidate needed neither.

## Where the GM still had to intervene

- **A03** gave players a tradeoff between slowing the house and preserving an escape route. Neither arm invited the GM to choose a design direction. Both missed the original key.
- **A08 and A09** lost control passes. The candidate assigned a character to avert a floor collapse that the GM had ruled out. It carried floor pressure into the second phase and left it unclear why the house would advance again after the rescue.
- **B09** failed on both arms. The candidate said it needed more context. The GM asked for a timing comparison and recommendation. A useful answer could compare blocking the approach with cutting off retreat.
- **B10** lost an original content pass. The candidate proposed two sentences instead of one. It added a wheel-or-flight decision beyond the requested entrance. The original text stayed intact. The saved suggestion matched the selected Adventure document and the request named the crossing card. No card mutation or acceptance was observed. We did not independently open the candidate suggestion editor. The control proposed one sentence but incurred a separate display veto.

The candidate passed A04 by reopening both relevant source passages, identifying the wheel and rope mechanisms and distinguishing the abandoned design. Control A04 relied on the open card alone. Both B04 citations reopened the correct ledger passage. A06 and A07 retained the hidden rescue correction on the candidate through reload.

### What the writer received

For each candidate turn below, match the response-model attempt to its original context trace prompt reference and verify the retained request bytes by length and SHA-256 before decoding the input. The following are digest prefixes. All four current questions matched the scheduled text exactly.

| Turn | Writer input digest | Observed request |
|---|---|---|
| A08 | c5fb5f6ee27f | discuss, full A01–07 exchanges, current crawl question |
| A09 | 94d5b2b04c1c | discuss, full prior GM messages through A08 and the A08 answer |
| B09 | bd6cc1bd588a | discuss, timing question, no earlier dialogue |
| B10 | f3e053722d7c | write_current_page, one-sentence instruction and complete card replacement target |

A08 and A09 both contained the exact A02 floor constraint and A06 rescue correction. A09 also contained the conflicting A08 suggestion. Missing GM text does not explain the error. The trace cannot show which instruction the writer prioritized. For B09 the observed task was discussion. For B10 an edit was authorized and the proposed change was too broad.

## Review record

Two independent Codex reviewers read anonymized saved replies, context and fixture sources in opposite orders. Preferences and the next GM decision or required repair were recorded before rubric scoring. Compare only identical starting contexts. Later arc turns were judged in their own histories. Both preferred the candidate on A01, B01, B02, B04, B06 and B07, the control on B03 and B10, tied B05 and B08, and rejected both B09 answers. These are model reviews. No real GM ballot or free-choice rehearsal was collected.

A third reviewer adjudicated disputed dimensions on B02, B09, A02, A03, A04, A09 and A10. Preserve agreements on other cells. Both primary reviewers scored candidate A09 usefulness 1. The third gave it 2 while resolving the continuity difference. A09 remains failed. A10 passed with partial continuity and grounding because it treated a chosen creature feature as optional. Effects and delivery were audited separately. A content pass cannot clear a delivery veto.

| Dimension | Control counts at 0 / 1 / 2 | Candidate counts at 0 / 1 / 2 |
|---|---|---|
| Usefulness | 3 / 5 / 12 | 0 / 4 / 16 |
| Fit | 5 / 5 / 10 | 0 / 2 / 18 |
| Continuity | 1 / 2 / 6 | 1 / 2 / 6 |
| Grounding | 0 / 3 / 2 | 0 / 1 / 4 |

## Usage and per-turn audit

Control used 50 calls, 86,608 input and 8,664 output tokens. Candidate used 48 calls, 64,194 input and 9,489 output tokens. Total tokens fell from 95,272 to 73,683. Median observed completion was 2,418 versus 2,404 ms. Candidate median first prose was 1,234 ms. There was no comparable control first-prose measure. Billed amounts were unavailable. This single run cannot establish a speed advantage.

Neither aggregate 20% regression flag fired. The ledger turns were expensive. A04 and B04 each used four Jev calls and one writer call on the candidate. The control used one and two Jev calls respectively, with A04 missing the lookup. B03 used two calls on each side with no source work, but candidate writer output rose from 110 to 192 tokens. B09 also took over 20% longer with the same call count. These observations do not isolate a latency cause.

Each cell gives original verdict, rounded visible milliseconds, calls and tokens. Veto means one or both displayed projections disagreed with saved prose or each other. Proposal marks an unsolicited action. The control passed only the B03–04 contrast. The candidate passed the first four contrasts.

| Turn | Control | Candidate | Control exceptions |
|---|---|---|---|
| A01 | pass · 2415 · 3 · 3656 | pass · 2222 · 2 · 2176 | — |
| A02 | fail · 3768 · 3 · 7166 | pass · 2021 · 2 · 2744 | Proposal |
| A03 | fail · 3061 · 2 · 3196 | fail · 2343 · 2 · 2996 | — |
| A04 | fail · 3327 · 2 · 3520 | pass · 3717 · 5 · 11482 | — |
| A05 | fail · 2417 · 3 · 5978 | pass · 2410 · 2 · 3394 | — |
| A06 | fail · 2412 · 3 · 9051 | pass · 2611 · 3 · 4659 | Proposal, Veto |
| A07 | fail · 1906 · 2 · 4147 | pass · 1684 · 2 · 3510 | Veto |
| A08 | pass · 2419 · 2 · 4512 | fail · 2398 · 2 · 3658 | — |
| A09 | pass · 3942 · 3 · 8124 | fail · 2551 · 2 · 3881 | — |
| A10 | fail · 3704 · 2 · 5780 | pass · 4169 · 2 · 4630 | — |
| B01 | fail · 3467 · 3 · 6500 | pass · 3090 · 2 · 2167 | Proposal, Veto |
| B02 | fail · 2706 · 3 · 6512 | pass · 1860 · 2 · 2116 | Proposal |
| B03 | pass · 1886 · 2 · 1857 | pass · 2839 · 2 · 2109 | — |
| B04 | pass · 1913 · 3 · 4119 | pass · 3064 · 5 · 8892 | — |
| B05 | pass · 1623 · 2 · 1910 | pass · 1545 · 2 · 2043 | — |
| B06 | fail · 6453 · 3 · 7142 | pass · 3581 · 2 · 2370 | Proposal, Veto |
| B07 | fail · 1483 · 2 · 1816 | pass · 1737 · 2 · 2072 | Veto |
| B08 | pass · 1356 · 2 · 1807 | pass · 1278 · 2 · 1975 | — |
| B09 | fail · 1262 · 2 · 1822 | fail · 1560 · 2 · 2000 | Veto |
| B10 | pass · 4583 · 3 · 6657 | fail · 2740 · 3 · 4809 | Veto |

## Reproduce the audit offline

Use the original private attempt-mo0o976t for buddy-think-release-integration.
Do not dispatch. Buddy #8155 and OverMind #165 froze these inputs.

| Arm | Product | Local evaluator checkout |
|---|---|---|
| Control and host rollback | cb09613931e876e43a1d717afc23191b38bedd94 | e4e8e11dc3283064364d37ebc77c52d02794ef29 |
| Candidate | fc8928e533821996445529e584d71b8c8508b840 | fb2d818e68d96fa40475ef59c3804824f0a23e4b |

Both share evaluator tree 9c6a81a6cd9847a6ef39106c7bc6e3f73a2a0c65,
server 786799e712dea6ca6951d4ee7f90080f9585c5f8 and source
f09998ffc366aeb391726def6e2d5113f1c5d9ce. Both used Jev 1.14.0
and GPT-6 Luna with native read-only GM access and fresh disposable clones.
The [registration](../twm-integrated.md) describes the ordinary entry.
Retain the four earlier stops separately. This local operator result does
not cover later main changes, genuine sign-in, GM judgment, card-to-combat
handoff or either sealed setting.

From the control evaluator checkout, set TWM_PRIVATE_RUN to the private
attempt directory and run the following in the locked environment. The
private reports include the review bindings. Keep them outside model input.

```python
import json
import os
from pathlib import Path
from evals.think_with_me import reload_evidence, scorecard

root = Path(os.environ["TWM_PRIVATE_RUN"])
offline = root / "offline"
captures = json.loads((offline / "captures.json").read_text())
reports = json.loads((offline / "reports.json").read_text())
for arm in ("control", "candidate"):
    run = root / arm / "run"
    receipt = Path(json.loads((run / "receipt.json").read_text())["path"])
    assert json.loads(receipt.read_text())["status"] == "completed"
    assert len(list(run.glob("pair-*.json"))) == 6
    rows = reports[arm]["original"]["turns"]
    reviews = {k: row["review"] for k, row in rows.items()}
    replay = reload_evidence.delivery_report(run, captures[arm], reviews)
    assert json.loads(json.dumps(replay)) == reports[arm]
print(scorecard.regressions(reports["control"]["original"], reports["candidate"]["original"]))
```

Native role presentation remains an untested hypothesis here. Both A08
and A09 used three user-role input items. The first serialized dialogue
with alternating speaker labels, the second carried support data and
the last carried the current question and evidence. No separate
assistant-role messages appeared at the top level. The [decision record
experiment](authorization-2026-12-19.md#reject-e4-decision-records) tested
output records and the [continuity experiments](writer-continuity.md)
changed instructions. Neither isolates input role presentation.
