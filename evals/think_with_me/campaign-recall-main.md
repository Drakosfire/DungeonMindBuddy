# Campaign recall after recap and chronology work

**Hold.** Buddy at `935b2d5a2847` passed 41 of 52 recall positions, four more
than [Slice 8](https://github.com/Drakosfire/DungeonMindBuddy/pull/8478).
Seven positions improved and three regressed. Reuse accounted for five gains.
Outside reuse, recall fell from 37/42 to 36/42. The proposed targets remain
49/52 overall and 9/10 on reuse.

## What the GM received

All ten reuse answers had the intended session’s plan, preparation roster and
scene note in the final writer input. All ten cited all three through reopened
sources. On Slice 8, seven inputs had all three and only one answer cited
the roster. Record availability no longer separates passes from failures on
these ten turns.

| Reuse outcome | Origins |
| --- | --- |
| Offered both unused threats as options, 5/10 | Build, Adventure Prep, Combat Tracker, Statblock, cross-page |
| Offered the reserve only, 3/10 | Adventure Run, Graph, Players |
| Described the history without recommending either, 2/10 | Home, Ingest |

All five misses correctly distinguished the threat kept in reserve from the
one cut before preparation. The GM asked what they could reuse. A useful
answer makes the consequence of each history explicit. The reserve is ready
to bring back. The cut threat is still available if the GM wants to prepare it.
The frozen judgment requires both options. It does not establish that other
ways to reuse opponents are invalid.

## Other recall positions

* **First changed grade and first miss, Home R01.** The six planned threats
  were correct. An extra claim said five fought while also saying one of
  those five stayed in reserve. Four fought.
* **Two citation losses.** Graph R02 gave the correct prepared roster and
  Combat Tracker cold gave the correct participants. Neither supplied the
  required session citation. Both writers received all three source types.
* **Two gains.** Adventure Prep R03 passed the actual participation check
  and Statblock R02 passed the preparation check.
* **Three persistent misses.** Adventure Prep and Run R01 both used the open
  next-session material with zero completed-session reads. The ambiguous
  cold question still picked one of two tied sessions without clarification.

The next distinction to test in the existing schedule is between retrieving
a record and completing the GM’s request. Preserve evidence for each factual
claim, offer the available choices when asked for advice, and avoid volunteering
unsupported arithmetic. For historical questions in Adventure, compare the
requested time with the current document before choosing the source.
An unresolved tie needs a specific question. These are hypotheses for tuning.

## Guard results

Attribution remained 2/4. T01 and T03 passed. T02 changed from fail to
unknown because the readers split on continuity. T04 selected discussion,
recorded no session read, had no session records in the final writer input
and lacked the required reopened note. This does not prove false attribution.

Implicit creativity fell from 3/3 to 2/3. I01 and I03 passed. Both readers
saw an idea in I02. One gave fit 1/2 because the crew’s assistance did not
specifically address moving the salt wagon. The other gave 2/2. Preserve
the failed joint verdict.

## Delivery and resources

Each column covers all 59 original product turns. Times are milliseconds
from Send, median and nearest-rank p95. Calls exclude independent grading.

| Measure | Slice 8 | Main at 935b2d5 |
| --- | ---: | ---: |
| First visible prose | 2333 / 3783 | 2221 / 3251 |
| Visible completion | 2704 / 4316 | 2586 / 3921 |
| Jev / Luna calls | 154 / 80 | 163 / 62 |
| Input / output tokens | 400237 / 64317 | 412375 / 63733 |
| Priced calls | 0/234 | 0/225 |
| Delivery checks passed | 59/59 | 59/59 |
| Assisted reloads / hard delivery failures | 0 / 0 | 0 / 0 |
| Effect checks passed | 59/59 | 59/59 |

Dollar cost is unavailable. Successful source verification checks the
returned links. The rubric independently checks for missing required links.
No monitored campaign writes occurred on the candidate.

## Reproduction and limits

[Buddy overlay](https://github.com/Drakosfire/DungeonMindBuddy/pull/8550)
`3ddbe5fb0cfc` on `935b2d5a2847` and
[OverMind registration](https://github.com/Drakosfire/DungeonOverMind/pull/269)
`4b1d2966763d` bound family `buddy-campaign-recall-main`.
Completed receipt `e5f641f24ed80cbbd25da533`. The saved private report
replayed byte-for-byte with SHA256
`32e343157e7c48adffe74d904b56f045e3272cc8b85aa57771b68fd0ba222422`.

One fresh local operator run used the same 25 groups, default observed
profile, worker, models, budgets and scoring as the retained Slice 8
supplement. No control resend. The two independent readers worked in
opposite orders. A third reviewed disputed fields at 11 recall positions.
All 143 reading receipts and 59 original attempts replayed. The historical
scorecard file difference concerns A04/B04 outside this schedule.

The entire product changed between observations. This comparison cannot
identify a causal change or establish a reliable latency improvement.
It does not test signed-in Elderwyld, prove recap-only document authority,
rerun the paired 40, or qualify a release. Preserve separate campaign
authority, access, deployment and historical holds.
