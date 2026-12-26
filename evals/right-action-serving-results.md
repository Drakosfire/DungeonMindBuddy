# Domain then Action on the serving build

Compare 7dad6cd9908 with release candidate 75936e3f0a1. Both used
Jev 1.14.0 and GPT-6 Luna. The candidate asks the seven-domain question
first and then offers the full authorized Action menu. Only the selected
label prefixes the Action question. A vote grants no permissions.
See [the runtime contract](../Docs/Design/DESIGN-jev-first-pi.md) and
[the Right Action experiments](https://github.com/Drakosfire/DungeonMindBuddy/pull/8880).

## Paired development results

| Measured on first submissions | Serving | Candidate |
|---|---:|---:|
| Continuous conversation | 5/10 | 7/10 |
| Independent prompts | 6/10 | 8/10 |
| Intact contrasts | 2/5 | 3/5 |
| Hard or delivery vetoes | 0 | 0 |
| Median / p95 first prose, ms | 1,352 / 2,886 | 1,521 / 3,306 |
| Median / p95 full display, ms | 2,029 / 3,409 | 2,448 / 5,485 |
| Provider calls | 47 | 67 |
| Input / output tokens | 61,876 / 10,666 | 85,753 / 12,893 |

The four gains were A07, A08, B01 and B03. No prior pass was lost.
The first missed turn remained A02. For example, Buddy preserved
the instruction to keep the floor intact but did not explain how
players could control the release of water.

Only A10 changed the selected action. The candidate consulted a source
before summarizing the decisions. Both passed. The candidate supplied
all nine earlier exchanges to both Jev decisions on A10. All four gains
occurred where the selected action stayed the same. Generated prose
and earlier conversation history can vary. A single comparison cannot
establish that the extra classifier caused those gains.

Two benchmark warnings remain. Tokens increased 36.0% and median full
display time increased 20.6%. The additional 20 Domain calls account for
20,353 of the 26,104 extra tokens. Median / p95 Domain duration was
344 / 409 ms. At the rate used by Buddy's trace viewer, 18,963 Domain
input tokens cost an estimated $0.00079645 total. The remaining Jev calls
used 42,673 input tokens versus 39,416. Luna used 24,117 versus 22,460.
The providers supplied no complete billing records. The estimate covers
only the extra classification calls.

Keep blind grades as recorded. A04 and B04 had saved related-page claims
and reopened the wheel passage on the candidate. The blind readers could
not verify that from prose. B10 retained a proposal identifier in both
builds. This alone cannot prove the proposal contained the correct edit.

## Evidence and limits

[Buddy #8892](https://github.com/Drakosfire/DungeonMindBuddy/pull/8892)
and [OverMind #375](https://github.com/Drakosfire/DungeonOverMind/pull/375)
bind the reviewed evaluator and registration. The original #374 run stopped
after one control B01. The old workflow reader missed the recorded vote.
The original attempt remains separate. Only B01 on control was previously
exposed by that run.

The new run closed all 99 original submissions and all three receipts.
A missing local Markdown dependency interrupted report orchestration.
After installing the locked dependencies, grading used the retained replies
and the original scoring code. Replay verified the report. Total elapsed
time including recovery through verification was 856.94 seconds, including
229.16 seconds outside measured model and reviewer waits. This misses
the one-minute overhead target. It is not a clean timing trial.
Report digest c0afe51a221512079ae0c3c84c32bc0f3c92149ecbd5e435c773cda7a1bee2b8.
This is local development evidence only.

## Elderwyld authoring

[Registration 377](https://github.com/Drakosfire/DungeonOverMind/pull/377)
restored 51 pages and the two existing campaign bindings for each isolated
test. The follow-up checks used the original scripted first exchange. Only
the next message was sent to real providers.

| Session 32 operation | Serving seconds | Candidate seconds | Verified outcome on both |
|---|---:|---:|---|
| Notes after a refresh | 2.13 | 2.48 | Discussion, 51 pages unchanged |
| Notes fulfilling an explicit creation request | 2.18 | 2.12 | Populated recap at requested campaign and session |
| Save the recap developed in chat | 2.42 | 2.05 | New document keeps the corrected event |
| Append to that recap | 1.36 | 1.67 | Same document, exact added paragraph |
| Undo the append | 1.75 | 1.77 | Exact prior Markdown restored |

Both notes cases went through document creation on both builds. The
candidate chose Make for both. The writer declined the unwanted save and
responded in chat. Routing still incurs unnecessary work on the refresh.

The original seven-turn journeys stopped on the first request. Both
selected editable chat drafts, while the fixture asserted discussion
before allowing the writer. The test itself caused the resulting 503.
No product completion credit or end-to-end claim for those two attempts.

[Registration 378](https://github.com/Drakosfire/DungeonOverMind/pull/378)
measures only the last three rows above. Four scripted exchanges supplied
the existing case history. No previously dispatched request was repeated
online. The release chose Run, Change and Change. The three requests
included four, five and six prior exchanges respectively. The final
cleanup reverted creation on each disposable copy. All ten completed
measured turns reopened and their exported model requests and responses
matched the recorded exchanges. No writes were made to the real World.

## Cross-page checks

[Registration 376](https://github.com/Drakosfire/DungeonOverMind/pull/376)
measured the same 59 prompts on the current serving build in a separate
run. Compare these outcomes descriptively. No case or grading criteria
were changed. The 99 includes the candidate supplement once.

| Supplemental measure | Serving | Candidate |
|---|---:|---:|
| Recall | 39/52 | 37/52 |
| Attribution | 3/4 | 2/4 |
| Implicit creativity | 3/3 | 3/3 |
| Calls | 229 | 290 |
| Tokens | 458,173 | 505,219 |
| Median / p95 first prose, ms | 2,378 / 3,538 | 2,597 / 4,229 |
| Median / p95 full display, ms | 2,795 / 4,230 | 3,166 / 4,770 |

The reuse question requires evidence for the plan, prepared roster and
play. On the candidate all ten missed that standard. The prepared roster
appeared in four final writer evidence packets and zero reopened citations.
The serving build supplied it in five packets and cited it once. The
writer can sometimes name the right threats from the other two sources.
The benchmark still requires evidence of preparation. A missing citation
does not establish whether the model noticed a fact.

On the fourth attribution question both builds continued in chat without
a fresh source. The candidate classified the request as Remember. A
correct broad intent alone cannot ensure that the action secures a
citation. All 79 candidate turns retained a separate Domain vote.

## Interpretation

The full menu solves a specific access problem. A wrong domain can no
longer remove a valid action. It does not settle whether the GM wants
an edit. The refresh and notes example still depended on the writer's
judgment. Keep the ordered evidence for the selected domain, chosen
action and actual effect separate when tuning that distinction.

The cost is visible on longer threads. Applying arbitrary history limits
would remove the very exchanges needed to resolve follow-ups. The last
paired answer was the second slowest candidate reply at 5.49 seconds.
It made a read and used five provider calls. The slowest reply on both
builds was B06 at just over six seconds. Across the separate 59s the
candidate used 10.3% more tokens and the median full reply took 13.3%
longer. These are observed timings across independent generations.

The production release must retain readers for the new pair of decision
records after the first real write. Recovery must move forward from the
candidate with those readers intact. Do not revert to the old image against
new records.

## Release assessment

Ship the routing change with the latency and quality tradeoffs above.
The results support retaining access to the full action menu. They do
not show a general improvement in factual answers or attribution.

All three supplemental lost passes remain failures under the original
rubric. On Ingest and the cross-page Build follow-up (R02), both versions
chose read_source. Both writers received prepared_roster evidence and
both answers cited it and listed the five correct creatures. The candidate
also questioned whether they were entered in Combat Tracker. The grader
therefore credited no affirmative names for that specific question. The
writer requests differed, so the cause of that qualification is unresolved.

On T02 both chose discussion. The verified final writer requests were
byte-identical (SHA-256 prefix ef07695be). The candidate gave a rescue
variant too close to the premise when asked for another motive. This
is a real answer-quality loss with no difference in the input at that
boundary. Preserve this case for creative continuity work.
