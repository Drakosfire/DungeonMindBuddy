# Campaign recall with passage context

**Hold Phase 1.** On the existing local campaign schedule Buddy passed 45/52 recall positions and 8/10 reuse judgments, short of 49 and 9. Reuse is a subset. All 59 original turns delivered, verified and passed effect checks. No assistance or hard veto occurred. This measures the local operator workflow. Elderwyld and hosted delivery remain separate.

| Measure | Earlier main | [Grounded advice](campaign-ground-advice.md) | Current main at assessment |
|---|---:|---:|---:|
| Recall | 41/52 | 45/52 | 45/52 |
| Reuse | 5/10 | 7/10 | 8/10 |
| Strict attribution | — | 2/4 | 1/4 |
| Implicit creativity | — | 2/3 | 2/3 |

## What changed

Compared with grounded advice, Build, Combat Tracker and Statblock gained R04. Adventure Prep gained R03. The tied cold question now asks which of the two sessions the GM means and stops. Graph lost R04 and Ingest lost R01 through R04. Adventure Prep and Adventure Run still failed R01. Against earlier main there were seven gains and three losses, all three losses on Ingest R01–03.

On Ingest, Buddy answered planning and preparation about the older session, then switched to the newer one for actual play and reuse. The cold Ingest answer selected the correct session. Four failed positions share one conversation. This warrants checking the selected session and the dates available at each step before blaming the page. Score both selection and the support for individual statements.

T01 passed. T02 stayed unknown and T03 moved from pass to unknown. T04 still chose discussion without a session record in the writer input, missed exact note reopening and failed attribution. I01 passed, I02 lost and I03 gained. No individual change can be credited from these separate runs.

## Evidence and limits

All 88 reopened session quotes matched after whitespace normalization. Three rendered line breaks as spaces. 55 showed surrounding context. Reopening proves the quote was displayed. Claim support requires a separate judgment. Independent readers used the unchanged rubric with verified writer sources added to four packets. Historical grades are frozen. Changes in reviewer context and model variation limit comparisons.

| All 59 | Grounded advice | Current |
|---|---:|---:|
| First prose median / p95 ms | 2039 / 3431 | 2036 / 3491 |
| Visible answer median / p95 ms | 2489 / 4083 | 2400 / 4324 |
| Jev 1.14.0 / GPT-6 Luna calls | 161 / 64 | 160 / 64 |
| Input / output tokens | 413748 / 62919 | 408874 / 62968 |

All 224 current calls were unpriced. Worker elapsed time was 314.85 seconds excluding grading. Reuse visible median rose from 3796 to 4209 ms.

Product `0ad455b1bd7b701b9e572f10f7dcc499656396e6`, retained comparison `62ff7304e1f3c699e0bc4ea6ac50cb8358ae8f26`. [Buddy #8665](https://github.com/Drakosfire/DungeonMindBuddy/pull/8665) at `80042225320b232f279ba24222c5ab6993828022` and [OverMind #306](https://github.com/Drakosfire/DungeonOverMind/pull/306) at `cf8a0a6b3dfc552a3d08b9d3b459df802f29612e` bound the schedule. Receipt `4b9ab813e743f64a07b57cfb`. Verified private report SHA256 `10634dfa0b3cc1b2b533d7f18ea8b96133b0f9c51074a4fc6642c74fbd205d04`. No replayed Sends or promotion.

## Where session selection failed

Offline follow-up across the three retained assessments above. We matched the final writer attempt in each private Pi capture to its Responses prompt reference, read the recorded input and compared it to the existing grade at the same position. Each run has ten four-turn sequences. No new Sends or grade changes.

* On all six Adventure Prep and Adventure Run openings, the effective choice was `read_saved_work`. The writer received zero completed session records. All six failed. A change confined to the session writer cannot reach them.
* The other 24 openings all supplied two distinct end times. 22 passed. In the current run, seven openings had the identical writer request body (sorted JSON, SHA256 prefix `fdb9a869`). Six passed. Ingest named the earlier session despite receiving the later session first, with both dates available. The same input can produce either result. This evidence does not establish a page defect.
* In that Ingest sequence the next two writer requests contained the earlier title in dialogue history and both dates in the session evidence. The second answer kept the earlier session. The third switched to the later one without explaining the switch. The fourth had both names in history. We cannot infer which input influenced the model, or attribute all four failed grades to one mistake.

### Next checks on the existing cases

1. Compare the Adventure session question against genuine saved-document requests. Check the actual selected read and records reaching the writer before judging prose. Preserve discussion without a read where appropriate.
2. Separately test a computed latest group among the supplied dated records. Use it only for relative time, preserve explicit names and GM corrections, and keep the existing tie behavior. A previous assistant answer cannot establish the GM's intended session. Verify ordering under permuted records and equivalent timezone offsets. With incomplete evidence do not claim the latest in the entire campaign.
3. Score the sequence through reuse. Check the target session, each cited premise and the distinction between planned, prepared and actually played independently. A correct date alone cannot earn a pass.
