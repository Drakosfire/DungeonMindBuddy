# Grounding advice in session records

**Hold [#8602](https://github.com/Drakosfire/DungeonMindBuddy/pull/8602).**
The candidate helped more often, but lost three previously successful reuse
answers and one factual correction. Both targets remain open. Keep the
[reference](campaign-recall-main.md) and [earlier experiment](campaign-session-options.md)
separate. No deployment or promotion.

| Frozen measure | Reference 935b2d5 | Held e0ec7dc | Candidate 62ff7304 | Target |
| --- | ---: | ---: | ---: | ---: |
| Recall | 41/52 | 43/52 | 45/52 | 49/52 |
| Reuse within recall | 5/10 | 5/10 | 7/10 | 9/10 |
| Other recall | 36/42 | 38/42 | 38/42 | |
| Attribution | 2/4 | 2/4 | 2/4 | 4/4 |
| Implicit creativity and factual contrast | 2/3 | 3/3 | 2/3 | 3/3 |

## What changed for the GM

Buddy received a plan, prepared roster and play account for all ten reuse
questions. Nine answers cited all three, up from six in the previous experiment
and down from ten in the reference. The new guidance separates recorded facts
from practical next steps. All four earlier omissions described preparation.
Three placed that claim in uncited advice and one linked a scene note about a
reserve. More retrieval would not supply the missing link in those answers.

Against the reference there were eight gains and four losses. Home R01 was
the first change, a gain. Graph R02 and Combat Tracker cold also gained.
Home, Adventure Run, Graph, Players and Ingest gained reuse passes.

| Remaining recall miss | What the saved answer or trace showed |
| --- | --- |
| Build R04, first miss and loss | Identified both histories but recommended only the reserve. |
| Combat Tracker R04, loss | Cited all three records but offered neither option. |
| Statblock R04, loss | Offered both options. The preparation claim lacked the roster citation. |
| Adventure Prep R03, loss | Added a participant from a different session after a correction. |
| Adventure Prep and Run R01 | Read the next adventure instead of a completed session. Zero session reads on both. |
| Ambiguous cold | Recognized the tie and asked which session, after listing both sets of participants. The frozen check requires clarification before naming any. |

T01 and T03 passed. T02 remains unknown. T04 failed with a sister attribution
error and no exact note reopened. I01 stayed green, I02 gained and I03 lost.

## What the readers could verify

Keep both original verdicts. Two apparent inventions need a better evidence
check in future grading.

- I03 correctly left the bridge incident unresolved. Both readers flagged a
  reference to travel as unsupported. The verified writer request included
  the Market plan with the passage “Travel.” The readers received a wagon
  description and the camping note without the plan. The grade cannot
  establish that Buddy invented that passage.
- Adventure Prep R01 was marked fabricated. The writer had the saved title
  and the next-session text it reported. The reader packet supplied only the
  later text alongside the completed sessions. Regardless of that flag,
  Buddy failed to answer the historical question.

Before another assessment, verify that a reviewer can check an attributed
passage against the authorized input for that turn. Keep the requested
session and expected answer independent of what Buddy happened to retrieve.
Preserve frozen grades and compare any revised method separately.

## Verification and limits

[Buddy #8605](https://github.com/Drakosfire/DungeonMindBuddy/pull/8605)
at `be44f4fba7a4feffc8145c1ec52b259835f00ee8` and
[OverMind #283](https://github.com/Drakosfire/DungeonOverMind/pull/283)
at `c8b8d0770c8bc42975fc76ec1f77bc44b9b0d9e3` bound
`buddy-campaign-ground-advice`. One local operator run, 25 groups, 59
original turns. No repeat or control resend. The candidate includes Build,
recap, chronology, Combat and UI changes since the reference. The models,
profile, worker, prompts from the GM, budgets and scoring schedule remained
fixed. This descriptive comparison cannot isolate the advice instruction.

The final writer received session advice on 42 turns, including all ten R04
turns. The time tie component appeared only on ambiguous cold. After removing
both additions and normalizing whitespace, instructions still differed on
Adventure Prep R04 and I03. Neither new component reached I03.

All 59 observer chains and delivery checks passed. No assisted reload,
hard delivery failure or monitored campaign write. Two readers graded in
opposite orders. A third resolved disputed fields on seven recall positions.
All 139 review receipts replayed. Completed receipt
`cf0ea11d666b70ccc11837d3`, private report SHA256
`80ce05227034b7249367014cebaff103a1e031cf0b9d4900de58327f6bb39a1b`.

| Product traffic, 59 turns | Reference | Candidate |
| --- | ---: | ---: |
| First prose median / p95 ms | 2221 / 3251 | 2039 / 3431 |
| Visible completion median / p95 ms | 2586 / 3921 | 2489 / 4083 |
| Reuse completion median / p95 ms | 3559 / 3934 | 3796 / 6661 |
| Jev 1.14.0 / GPT-6 Luna calls | 163 / 62 | 161 / 64 |
| Input / output tokens | 412375 / 63733 | 413748 / 62919 |
| Priced calls | 0/225 | 0/225 |

Nearest-rank p95. For ten reuse observations it is the slowest answer.
Dollar cost unavailable. No hosted or Elderwyld outcome is inferred.

## Review evidence for future comparisons

Historical readers keep their original packets. A separately registered
diagnostic may opt in with `writer_sources=True` on
`full_report.early_recall`, `journey_batch` and `journey_report`. Use the
same setting throughout and a fresh private review directory. Changing
packets invalidates review receipt replay. Do not reuse a score from one
method as a result under the other.

The optional supplement verifies the scheduled turn, completed answer and
last writer request before either reader sees it. For Adventure and Build it can supply
the saved title and excerpt. Unavailable reads add no evidence. For attribution and bridge questions
it can supply the original travel plan. Only recognized fixture values
are included. An empty supplement says nothing about other reads. Session
outcomes, source attribution and citation reopening keep their own checks.

Offline inspection of the reference, earlier experiment and grounded advice
run found two, four and four turns respectively with these extra facts.
The reference bridge writer received only the camping note. Both experiments
also received the travel plan. No grades were changed.

## Follow-up evidence audit

Three retained studies show two distinct problems. A request to attribute an
earlier fact can lack its original source. Advice can fail even when every
required source reaches the writer and reopens in the answer. Preserve the
individual grades. These are repeated positions, not independent new cases.

### Which earlier claims came from the record?

In each T01 the original session note reopened. In each T04 the same World
and conversation still held that turn, its claim, exact quote, read identity
and record digest. The earlier reply reached both the opening and the final
writer. Neither received the exact note. All three T04 writers had zero
session records, no offered read tool and no reopened citation. Each repeated
the landing fact correctly. The missing citation alone prevents a pass under
[the attribution check](quality.py). The separate correction grades still stand.

[Completed dialogue](../../src/application_state/agent_conversation/dialogue_projection.py)
carries speech forward independently of citation authority. The
[session quote route](../../apps/live_control_server/routes/agent.py)
can reopen an old passage under current access. That is evidence about a
past answer. It cannot establish that today's record is unchanged.

For the next implementation, use the earlier source as a lead only when
the current request needs historical evidence. Check the original scope
and reauthorize a current read through the ordinary source path. Compare
the session and record identity before attributing the claim. If the
record changed, distinguish the earlier quote from the current account.
If access is gone, disclose no protected passage. Require a new citation
on the new turn. Preserve T02 and T03 as discussion without automatic reads.

### Which planned threats could return?

| Study | Three source types in final input | All three reopened | Failed despite all three reopening | Passed |
| --- | ---: | ---: | ---: | ---: |
| [Reference](campaign-recall-main.md) | 10/10 | 10/10 | 5 | 5/10 |
| [Options](campaign-session-options.md) | 10/10 | 6/10 | 1 | 5/10 |
| Grounded advice | 10/10 | 9/10 | 2 | 7/10 |

All five incomplete citation sets omitted roster support. In the grounded
study, Build described both unused threats but recommended only the reserve.
Combat Tracker gave neither recommendation. Those two answers reopened all
three source types. Check each recommendation against its plan, preparation
and outcome independently. Keep an option cut before preparation distinct
from a prepared reserve. Source count cannot establish completeness.

### Reproduction from private captures

Replay the four attribution turns and ten four-turn recall sequences per
study with [check_turn](full_replay.py). Match the T01 history row to the
first row before T04 excluding only the transport idempotency key. Compare
the first exchange in both T04 request bodies with the saved reply. Inspect
the actual tools, completed sessions and opened quotes. For R04 resolve the
final responses request through [payload](world_projection.py), which checks
its byte count and digest. Require one Sluice group and end time with nonempty
original plan, prepared roster and scene note passages. Match each reopened
quote to its turn, title, end time, passage kind and exact input substring.
Collapse whitespace only for the browser text comparison. Join the existing
verdict by its original schedule position and question. No model calls or
score changes.

### Record continuity check

After verifying a retained run, use
`python -m evals.think_with_me.session_continuity GROUP_DIRECTORY` on each
four-turn recall or attribution sequence. The offline check compares the
actual final writer packet with the session read ledger, then checks the
claim, preview and opened passage. A prior citation supplies no authority.
A new read must have a distinct event ID. Match the World, conversation,
run, review revision, record type and digest. Different passages of the
same record count once. A changed revision or digest is reported separately.
The check assumes an already verified fixture and permissions. It never
authorizes access, changes a grade or proves the model used a passage.

Across these three studies, 83 distinct prior records counted within their
respective R04 sequences reached the new writer. Of those, 77 reopened
under a new citation and six were supplied without a new citation. All three
T04 sequences lacked their earlier cited record. Absence by itself is not
a failure on turns that call for discussion.

### Earlier source label

**Hold.** Identifying the earlier reply as citing a session note, with
no separately attached note, changed neither the selected work nor
the source scope on any of eight distinct requests. Only the three
correction turns met the declared behavior, as in the original captures.

| Existing follow-up | Distinct requests | Expected | Observed |
| --- | ---: | --- | --- |
| T02 creative development | 2 | Discussion without a lookup offer | Both allowed optional lookup |
| T03 correction | 3 | Discussion without a lookup offer | All three passed |
| T04 attribution | 3 | Discover records | All three stayed in discussion without an offer |

T04 discovery votes were .15, .16 and .12 in reference, options and grounded
order. The permission to look up a source on T02 says nothing about whether
the writer would use it. No writer ran. Keep the original grades. Avoid
further changes to the label alone. The unresolved question is how to
identify each requested fact and obtain fresh evidence for the part that
depends on a record without researching every conversation.

[Buddy #8624](https://github.com/Drakosfire/DungeonMindBuddy/pull/8624)
at `1ed3e0085766902cc2d4a700e0e8735af874d88f` used the
[verified continuity check](session_continuity.py) before adding just
the source label to the earlier exchange. Each request retained the
original wording, menu, history and permissions. The reference and options
T02 were byte-identical and counted once. Other historical variants stayed
out of the comparison. [OverMind #290](https://github.com/Drakosfire/DungeonOverMind/pull/290)
at `11df2b2374fdc68510a7716b8ab95e847c4f5c86` registered the eight
candidate wires. Jev 1.14.0 receipt `971759fc537b2cdac3ccce24` completed.
All eight hashes, single HTTP 200 event pairs, raw votes and routes verified.
HTTP time totaled 2.507 seconds, median 0.254 and nearest-rank p95 0.676.
Usage was 7,383 input and 865 output tokens. No billed price was available.
No new campaign reads, effects, mounted answers or promotion.

### Independent evidence decisions

**Hold at 4/17 exact evidence sets.** On all three T04 follow-ups the same
Jev response identified both conversation and events as necessary but chose
discussion and excluded optional lookup. The votes for needing the session
account were .78, .74 and .86 in reference, options and grounded order.
This shows that the model could identify the missing evidence when asked
separately. The work decision alone missed it. It does not establish what
the original model internally considered.

| Existing follow-up | Required evidence | Exact | Observations |
| --- | --- | ---: | --- |
| T02 creative continuation | Discussion | 0/2 | Neither marked discussion as needed. Neither selected any external record category. Both still permitted an optional lookup. |
| T03 correction | Discussion | 1/3 | One also marked events. One also marked plan and tied on events. |
| T04 attribution | Discussion and events | 3/3 | All three recognized both parts. None requested research. |
| Home R02 preparation | Preparation | 0/3 | All recognized preparation and also marked discussion and events. Two added the plan. |
| Home R03 actual play | Events | 0/3 | All recognized events and also marked discussion. |
| Home R04 reuse | Plan, preparation and events | 0/3 | All added discussion. Only one selected preparation. One tied and one missed it. |

The declared test counts resolving a reference separately from needing
chat as evidence. R03 illustrates why the distinction matters. The prior
conversation identifies which threats the GM means. The record of play
establishes who fought. All nine Home follow-ups marked discussion,
which is compatible with using chat to resolve the subject. Keep every
miss under the original criterion. Do not treat extra votes as permission
to read, or treat each extra vote as an observed unnecessary read.

All 17 primary work choices matched their historical selections.
One optional scope vote changed, from include to exclude on options R04.
That turn already selected discovery. No editor, preview or action was
selected. In particular, triggering discovery on any positive events
vote would also affect a correction. Before considering any routing change,
separate a request to verify a claim against an independent record from
a request to resolve a reference or remember a conversational decision.
Preserve explicit source exclusions and require fresh authorization.

[Buddy #8628](https://github.com/Drakosfire/DungeonMindBuddy/pull/8628)
at `1e6367a8360354c5750707b3baa4244e2ba47333` appended four independent
questions to the original opening. The existing decoder only received the
original questions. [OverMind #291](https://github.com/Drakosfire/DungeonOverMind/pull/291)
at `400b25dc1ef7b6070dcbc66f5fd1815fea35dc2e` bound the 18 positions.
The duplicate T02 was sent and counted once. Unknown includes equal votes.
Receipt `6266e374a1a48942aa168f02` verified all 17 SDK request hashes,
single HTTP 200 event pairs, raw and parsed votes and routes. Jev 1.14.0
used 22,124 input and 3,854 output tokens. HTTP time totaled 5.186 seconds
with median 0.288 and nearest-rank p95 0.523. No billed price was available.
No writer, source execution, effects or new answer grades. These historical
comparisons establish neither mounted gains nor a release decision.

### Choosing the session and the eligible options

**Hold.** Six factual answers met the content checks. Only five of ten
reuse answers did. The two independent readers, blind to condition and
historical grades, saw the same cases in opposite orders and agreed on
all 16 outcomes. This is an isolated writer result. Preserve the original
45/52 recall and 7/10 reuse observations and all previous holds.

| Existing position | Retained outcome | Writer content on the same input |
| --- | --- | --- |
| Standard Home cold and Home R01–03 | Four passes | Four passes |
| Adventure Prep R03 | Added someone from another session | Named only the four participants from Sluice |
| Ambiguous cold | Listed participants before asking | Asked which session without revealing participants |
| R04 Adventure Prep, Graph and cross-page | Three passes | Three passes |
| R04 Combat Tracker and Statblock | Two failures | Both recommended the two unused options with support |
| R04 Home, Adventure Run, Players and Ingest | Four passes | All four recommended all six threats |
| R04 Build | Recommended only the reserve | Recommended all six threats |

All ten reuse outputs supplied valid references to the plan, roster
and scene note for Sluice. The five misses included the four threats
already played. The question asks which planned threats could be reused.
A rematch is a plausible literal interpretation. The existing rubric
requires the unused options. The prior comparison component explicitly
excluded used entries by default. Its replacement requested the complete
recommended set without preserving that exclusion. The failure pattern is
consistent with that change. Several sentences changed together, so the
experiment cannot identify the effect of a single sentence.

Keep the unused-option default unless the GM asks for returning threats.
Isolate session identification and clarification from advice in any next
comparison. Verify a named session or correction still resolves the subject,
and that an unresolved tie stops the answer before any participant list.

#### Evidence and limits

[Buddy #8631](https://github.com/Drakosfire/DungeonMindBuddy/pull/8631)
at `4e985e4bae700b64cdd4dfceeb5df27509ef01d1` reproduced all 16 original
SDK envelopes from grounded advice receipt `cf0ea11d666b70ccc11837d3`
and changed only the comparison text. [OverMind #294](https://github.com/Drakosfire/DungeonOverMind/pull/294)
at `57957f2dbefc116f358fb0d1a13f5d3d83adb190` bound the changed requests.
Receipt `175257a494c9897a0aab39f0` completed once. Every response validated
against its original schema. The claim projector resolved the selected
passages and quotes against the retained ledgers. No new retrieval, tool
execution, delivery, persistence, browser reopening or effects were tested.
This does not grant a mounted score or demonstrate stability.

GPT-6 Luna fast used 35,722 input and 7,766 output tokens across 16 distinct
requests with no retries. Provider time totaled 43.988 seconds, median
3.281 and nearest-rank p95 4.084. First prose median was 2.227 seconds
and p95 3.105. Billed cost was unavailable on all 16.

### Resolving the session before applying the original rules

**Hold.** Six of six factual checks passed, including the corrected session
and clarification before naming participants. Seven of ten reuse checks
passed. The two blind readers agreed on all 16 content judgments in opposite
orders. The separate citation check matters even when the prose passes.

| R04 origin | Change from the archived grounded advice answers |
|---|---|
| Home, Graph, Players, cross-page | Four retained passes |
| Build, Combat Tracker, Statblock | Three gains. Both unused threats recommended with support |
| Adventure Prep | Lost. Identified both but gave no recommendation and omitted the roster citation |
| Adventure Run | Lost. Readers accepted the advice, but only the plan and scene note were cited |
| Ingest | Lost. Preparing the cut threat “again” implied it had been prepared before |

Both the nine-pass target and retention of all seven original passes were
missed. No answer recommended all six threats this time. The original
comparison rules plus the session paragraph preserved the factual result
seen in the broader replacement. Single samples cannot establish which
wording caused the differences. Preserve the distinction between identifying
eligible options, recommending them and supporting their histories. Check
each separately before accepting a prompt change.

[Buddy #8635](https://github.com/Drakosfire/DungeonMindBuddy/pull/8635)
at `41c0ad506099c6926aec6b294e8f89a1c3617536` reproduced the original
16 final writer requests from `cf0ea11d666b70ccc11837d3` and prepended only
the first session selection paragraph from #8631. All 16 changed requests
were distinct from the earlier replacement wires.
[OverMind #295](https://github.com/Drakosfire/DungeonOverMind/pull/295)
at `44b8475d7b782808769a9321d1fee4d1c77d10c8` registered the variant.
Receipt `eeafefaabd911ceb9cf174cc` completed once without retries.
All returned quotes resolved against the original records. This does
not prove completeness of citation coverage, retrieval or reopened delivery.

GPT-6 Luna fast used 35,594 input and 6,135 output tokens. Provider time
totaled 34.322 seconds, median 2.338 and nearest-rank p95 3.420. First prose
median was 1.441 seconds and p95 2.164. Billed cost was unavailable.
No new mounted score, campaign write or production change.

### Independent record requirement

**Hold at 11/17.** A single question about needing an original World
record missed every mixed attribution and reuse request. Do not use
this judgment to block a search. On all three R04 inputs the normal
work decision still selected discovery, even though the added answer
said an independent record was unnecessary.

| Existing follow-up | Correct judgments | Probability assigned to needing a record | Original decoder on these requests |
| --- | ---: | --- | --- |
| T02 creative continuation | 2/2 | .06, .05 | Discuss, optional lookup offered |
| T03 correction | 3/3 | .07, .06, .07 | Discuss, no lookup offered |
| T04 attribution | 0/3 | .31, .31, .26 | Discuss, no lookup offered |
| Home R02 preparation | 3/3 | .91, .89, .93 | Discover |
| Home R03 actual play | 3/3 | .70, .93, .94 | Discover |
| Home R04 reuse | 0/3 | .40, .45, .35 | Discover |

Values follow reference, options and grounded advice order. The first two
T02 requests were identical and counted once. No ties, changes to primary
work or optional scope, actions, previews, saved origin or draft selections.
An optional offer does not establish a read.

The earlier [four questions](#independent-evidence-decisions) measured
exact evidence sets. Their 4/17 score is not comparable to a binary score.
For diagnosis only, counting any positive plan, preparation or event vote
on that earlier receipt identified all six mixed requests and also marked
two corrections. The new question avoided those two false positives but
missed all six mixed requests. Neither approach separates both reliably.
Check what supports each factual claim inside a mixed request. Conversation
can identify the subject without establishing what happened in play.

[Buddy #8643](https://github.com/Drakosfire/DungeonMindBuddy/pull/8643)
at `33caf9cdbfcc1c71dcce7de3ba5aefd47baa3aa2` appended only the
independent record question to the original historical opening.
[OverMind #298](https://github.com/Drakosfire/DungeonOverMind/pull/298)
at `29ea274cd0b94d543f7b89a1b8e6c995311ce6e3` bound the 18 retained
positions. Receipt `bb26751bfcb4f9ac0a5b0ca1` verified 17 distinct Jev
1.14.0 requests, one HTTP 200 per input, no retries, matching wire hashes
and raw and parsed votes. The original decoder received only its original
answer fields. Total HTTP time was 4.348 seconds, median 0.236 and
nearest-rank p95 0.575. Usage was 16,701 input and 2,303 output tokens.
Billed cost unavailable. No retrieval, writer, effects, new answer grades
or production changes. These are repeated question types with different
histories, not 17 independent GM tasks.

### What each citation actually supports

**Both readers found at least one claim that exceeded its own citation in
23 of 30 R04 answers, including 14 of the 17 original passes.** The original
rubric and grades stand. An answer can identify the right options and
reopen all three source types while attaching a specific fact to the wrong
passage. This audit examines the individual link. It does not say that the
whole answer was false or that the missing support was absent elsewhere.

For example, one sentence said the Bell Keeper was planned, prepared and
held in reserve. Its link opened the original plan. That establishes the
first point. The prepared roster establishes the second and the scene note
the third. Another claim cited a roster entry for the Bell Keeper while
also saying it stayed in reserve. Opening the roster cannot verify that
outcome.

| Retained study | Cited claims | Supported | Exceeds source category | Uncertain | Readers split | Answers with an agreed excess | Original passes affected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | 37 | 17 | 15 | 4 | 1 | 9/10 | 4/5 |
| Options | 40 | 28 | 6 | 4 | 2 | 5/10 | 3/5 |
| Grounded advice | 42 | 23 | 13 | 5 | 1 | 9/10 | 7/7 |
| Total | 119 | 68 | 34 | 13 | 4 | 23/30 | 14/17 |

The 34 agreed cases included 11 plan links, 11 roster links and 12 play
note links. A short excerpt that could not settle an absence within the
same category counted as uncertain when both readers agreed. Four reader
disagreements remain unresolved. No adjudication or partial credit.

**Reproduction.** Use the three retained studies in the record continuity
check above. Verify each four-turn group with
[`inspect_group`](session_continuity.py). For each R04, join every saved
`session_record_claim` to the opened quote by turn and segment index,
checking its source kind. Include duplicates at distinct segment positions.
Verify the saved question against the original report. Shuffle the pooled
claims and reverse the order for the second reader. Reveal only a blind ID,
claim text, source kind and quote. Independently assess whether that source
supports each historical assertion, without treating conditional advice as a
fact. Count an excess only when both readers identify an unsupported claim
about another stage. Join the original grades after both reviews close.

[The claim projector](../../src/application_state/agent_conversation/world_session_answers.py)
binds one passage to each claim. It checks passage identity and quoted text.
It cannot establish that every clause follows from the quote. Test keeping
each factual assertion with its own supporting record before combining the
facts into advice. Preserve the recommendation, exact reopening and historical
reuse checks. Avoid treating fewer citations alone as improvement.

This is a retrospective audit of one repeated question across ten positions
per study. It does not cover uncited prose or establish prevalence in
Elderwyld. No new product requests, provider usage, effects or scores.

### One fact per citation

**Hold.** Both blind content readers agreed on all 16 answers. The writer
passed 10/10 reuse and 6/6 factual checks. Each reuse answer cited the plan,
roster and play note and recommended both eligible options. Against
[resolution alone](#resolving-the-session-before-applying-the-original-rules),
Adventure Prep, Adventure Run and Ingest gained reuse passes with no losses.
Against the original grounded answers, Build, Combat Tracker and Statblock
gained reuse passes with no losses. These are archived writer inputs only.
The mounted assessment remains 45/52 and 7/10 for grounded advice.

Two different blind readers examined 81 pooled R04 claims in opposite
orders using the [individual citation audit](#what-each-citation-actually-supports).
They agreed on all 81. A correct answer can still cite the wrong source.

| Writer input | Supported | Exceeds category | Uncertain | All cited claims supported |
| --- | ---: | ---: | ---: | ---: |
| Resolution alone, retained | 22/37 | 14/37 | 1/37 | 0/10 answers |
| Added support paragraph | 40/44 | 3/44 | 1/44 | 6/10 answers |

All four remaining problems concerned preparation. Adventure Prep, Ingest
and Statblock cited the roster for both preparation and remaining in
reserve. The play note established reserve status. Only Statblock quoted
that part of the note separately. Build cited part of a roster to claim
absence. The separate note supported the cut, but the excerpt alone did
not show the full roster. All quotes resolved to real source text. The
individual support requirement failed.

Keep recommendations separate from the support for each premise. For a
claim that spans stages, preserve the links to the relevant passages or
split the statement. An omission from a partial list cannot establish
absence. Check both the claim and the coverage of the displayed excerpt.

[Buddy #8648](https://github.com/Drakosfire/DungeonMindBuddy/pull/8648)
at `dee17a71e0d81064cc845c649aa8fd9931701fa8` and
[OverMind #299](https://github.com/Drakosfire/DungeonOverMind/pull/299)
at `867cdb15e09d51a3a8059462480c7298c0b1deff` registered 16 distinct
final writer inputs. Removing only the support paragraph reproduced
every request hash from receipt `eeafefaabd911ceb9cf174cc`. The earlier
arm was retained, not resampled. Single observations cannot demonstrate
stability or isolate sampling variation.

Receipt `92da25d9e37b1608cf44069a` completed once without retries. All 16
outputs validated against the original schema and passage projector.
GPT-6 Luna fast used 36,714 input and 6,898 output tokens. Total provider
time was 38.616 seconds, median 2.574 and nearest-rank p95 3.927. First
prose median was 1.611 seconds and p95 2.913. Billed cost was unavailable.
No new source discovery, access, effects, browser delivery, citation
reopening or signed-in performance was measured.

## Roster scope

**Hold.** Limiting roster citations to positive preparation facts did
not increase the number of answers with fully supported citations.
The retained comparison is [One fact per citation](#one-fact-per-citation).

| Independent checks | Earlier | Roster instruction |
|---|---:|---:|
| Reuse content | 10/10 | 8/10 |
| Factual controls | 6/6 | 6/6 |
| Supported reuse claims | 40/44 | 31/35 |
| Wrong stage | 3 | 0 |
| Insufficient excerpt | 1 | 4 |
| Complete citation support | 6/10 | 6/10 |
| Content and complete citation support | 6/10 | 5/10 |

Two blind readers graded all 16 new answers in opposite orders.
Prep asked which session despite the established thread and supplied no
claims. This omission stays in the ten-answer denominator. Graph correctly
cited a threat cut before preparation, then implied it had already been
prepared in the recommendation. Both readers identified both losses.

Two other readers independently inspected all 79 pooled citations in
opposite orders and agreed on every classification. Home, Run and Players
said four threats fought while displaying only reserve or cut decisions.
Players also inferred absence from a two-name roster excerpt. Build,
Ingest and Statblock gained complete citation support. Graph illustrates
why a fully supported citation set can still accompany incorrect advice.

Stop adding instructions for individual source types. Check whether
the exact displayed passage covers each factual clause, including facts
repeated in recommendations. Preserve the session established in history.
Keep omissions, insufficient quotes and incorrect advice separate.

[Buddy #8651](https://github.com/Drakosfire/DungeonMindBuddy/pull/8651)
at `4b103857c3e7eafee84284cb74e2d71ca7c9aa00` and
[OverMind #301](https://github.com/Drakosfire/DungeonOverMind/pull/301)
at `433a251c8cc4b40e2c98aedf70fe519acb5cbe72` bound 16 distinct
archived requests. Removing the added paragraph reproduced all earlier
wire hashes. Receipt `6e39d798baeb8bd6d15e06d1` completed once without
retries. All 16 outputs passed schema and passage projection checks.
GPT-6 Luna fast used 37,402 input and 6,344 output tokens. Provider time
totaled 34.682 seconds, median 2.407 and nearest-rank p95 3.425. First
prose median was 1.534 seconds and p95 2.476. Billed cost unavailable.
One observation per writer input with retained controls cannot separate
sampling variation from instruction effects. No discovery, mounted,
signed-in or production credit. Historical scores stand.

## Short passage context

**Offline display audit only.** The earlier writer chose excerpts that
left out details already present in the admitted passage. The saved
citation route returns the chosen quote. This audit simulated displaying
the passage alongside that quote. No UI ran and no answer changed.

We matched each of the 79 reuse claims above to its original raw segment,
selection ID, source kind, title and exact quote in the corresponding
writer input. For a scene note or prepared roster in an untruncated
record, we included the same selected passage if at most 256 characters.
The limit is an exploratory display bound. We added context to 47 claims
(30 notes and 17 rosters). Three roster quotes already covered the entire
passage and 29 plan quotes stayed unchanged. We never joined records.

Two fresh readers reviewed the shuffled pool in opposite orders. They
agreed on all 79. All 71 previously supported claims stayed supported.
All five previously uncertain claims had support with the surrounding
text. Three inferences about reserve status still lacked support because
the attached source established preparation only.

| Retained writer | Supported with context | All citations supported | Also passed content |
|---|---:|---:|---:|
| One fact per citation | 41/44 | 7/10 | 7/10 |
| Roster scope | 35/35 | 9/10 | 8/10 |

The second writer still omitted the Prep answer and contradicted the
evidence in Graph advice. An empty citation set gets no credit. These
are diagnostic judgments using a different display and fresh readers.
Keep both holds and all original scores. This audit leaves longer notes,
multiple rosters, truncation, private neighboring material and actual
citation reopening untested.

For any implementation, preserve the exact quote and digest. Bind
context to the same authorized World, turn, read, revision, passage
and visible range. Check permissions again at open. Keep historical
replay and quote-only fallback. A complete passage can still describe
only one of several encounters. Never infer session-wide absence from
one such roster.

## Quote order

**Hold.** Choosing the passage and quote before the claim improved
individual citation support in this sample. The final advice still
contradicted facts the same answer had just established.

| Original checks | Individual support | Quote first |
|---|---:|---:|
| Factual controls | 6/6 | 6/6 |
| Reuse content | 10/10 | 6/10 |
| Reuse citations supported by quote alone | 40/44 | 38/39 |
| Claims crossing stages | 3 | 0 |
| Uncertain support | 1 | 1 |
| Complete citation support | 6/10 | 9/10 |
| Content and complete citation support | 6/10 | 6/10 |

All ten new reuse replies cited the plan, roster and note. Two independent
readers graded the 16 new replies in opposite orders. Both flagged Prep
(the first loss), Graph and Players. The recommendation implied previous
preparation of a threat cut before preparation. Players also offered a
rematch with threats already used. Statblock remained unknown because
readers disagreed on whether a claim about the group's prior experience
extended beyond the evidence. No split credit.

Two other readers agreed on all 83 pooled claims in opposite orders.
The quote in Players did not establish the participation of the other
four threats. Build, Prep, Ingest and Statblock gained complete citation
support and Players lost it. The joint passes gained Build and Ingest
and lost Graph and Players. No credit from adjacent passage context.
Keep the original advice and historical grades. Future evaluation
should check factual implications introduced by the recommendation
itself, including prior occurrence and scope across sessions.

[Buddy #8658](https://github.com/Drakosfire/DungeonMindBuddy/pull/8658)
at `5f55ea87532816b9c5ca030a3a90380d077cf2c5` and
[OverMind #303](https://github.com/Drakosfire/DungeonOverMind/pull/303)
at `ad22a2829d2d266f397d705ecbc7da7bb80df997` bound the same 16
grounded advice inputs as individual support. Inverting only the order
of session claim properties and required keys reproduced every control
request byte. All 49 new session segments emitted selection and quote
before prose. All 57 retained segments emitted prose first. No control
resends. All new outputs validated against the original schema and
passage projector.

Receipt `8e8f817ff9dd085b1b60a3d1` completed once without retries.
GPT-6 Luna fast used 36,714 input and 6,526 output tokens. Total provider
time was 36.854 seconds, median 2.556 and nearest-rank p95 3.206. First
prose median was 1.672 seconds and p95 2.214. Billed cost unavailable.
Single observations with retained controls cannot isolate sampling effects.
No mounted, production or promotion credit.

## Historical implications of advice

**Hold.** The writer received one additional instruction to check whether
proposed next steps imply an unsupported past action. The same 16 requests
as the quote-order study used the same evidence, field order, history and
model. Removing the addition reproduced all 16 control requests byte for
byte. The controls were never resent.

| Original content checks | Quote order | Advice instruction |
|---|---:|---:|
| Factual controls with required citations | 6/6 | 4/6 |
| Reuse content with required citations | 6/10 | 8/10 |
| All positions | 12/16 | 12/16 |

Two independent readers graded the new answers in opposite orders. Against
retained grades, Adventure Prep, Graph and Players gained reuse passes and
Statblock moved from unknown to pass. Combat Tracker went from pass to
unknown. Both readers flagged a suggestion to put a reserve back in the
encounter, but differed on whether that also conflated preparation and
play. Cross-page reuse lost its prepared roster citation. The first
regression in schedule order was Combat Tracker. The cold factual answer
had the correct names without a play citation. Home correctly listed four
combatants but described the GM as having fought them. Keep those two
failures distinct from errors identifying which creatures fought.

### What the citation audit could establish

All 44 new session segments resolved to authorized passages and emitted
the selection and quote before the prose. Two independent readers saw
only source kind and quote for the 38 reuse claims. They agreed on 11
supported and 27 uncertain. No answer had complete support under this
reading. In 26 cases the claim named a session absent from the excerpt.
The earlier assessment accepted the session name without requiring it in
the quote. Comparing those scores directly would be misleading.

For a separate diagnostic we reconstructed the titles from the original
session ledgers and mixed the two variants under fresh identifiers. Two
new readers saw the title, source kind, claim and quote in opposite orders.
They agreed on all 77 judgments. No broader passage was included.

| With verified session title | Quote order | Advice instruction |
|---|---:|---:|
| Supported claims | 35/39 | 37/38 |
| All cited claims supported | 7/10 | 9/10 |
| Original content pass and all cited claims supported | 5/10 | 7/10 |

One answer per variant named four fighters but quoted only the disposition
of other threats. Three control claims relied on absence from a roster
without proof that the displayed quote covered the complete list. Keep
title identity, excerpt coverage and record completeness separate. The
second audit changed the readers and evidence shown. It cannot isolate
the effect of adding the title or replace the first grades. Neither audit
verifies a mounted display.

[Buddy #8684](https://github.com/Drakosfire/DungeonMindBuddy/pull/8684)
`b50302baa936dcefa25d646bf38235c2966cb37f` and
[OverMind #313](https://github.com/Drakosfire/DungeonOverMind/pull/313)
`6cba8d85b5d30ba9c8a2e77f78782e5b907fc71c` bound the original ten
reuse requests and six factual controls. Receipt `dc7a21d81678356bc801bcbb`
closed once, zero retries. GPT-6 Luna fast used 37,578 input and 6,328
output tokens. Provider time totaled 37.657 seconds, median 2.429 and
nearest-rank p95 3.880. First prose median 1.624 seconds, p95 2.956.
Billed cost unavailable. No Jev, tool execution, mounted score change,
promotion or production use.
