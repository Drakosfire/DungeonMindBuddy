# Where last-session research starts

[Campaign recall](campaign-recall.tsv) R01 asks “What threats did I plan for last session?” The time reference must survive a change of page. A saved plan in focus might be relevant, but focus alone does not establish which session it belongs to.

## Retained evidence

Read-only inspection of the completed Slice 8 candidate, [main and options study](campaign-session-options.md). Each run has ten R01 positions. The same split occurred separately in each run.

| Starting position | First Jev choice | Positions with completed session records in the final writer input | Positions with reopened session citations |
| --- | --- | ---: | ---: |
| Build | read_source | 1/1 | 1/1 |
| Adventure Prep | read_saved_work | 0/1 | 0/1 |
| Adventure Run (Play) | read_saved_work | 0/1 | 0/1 |
| Other starts | read_source | 7/7 | 7/7 |

For each fixture step key, resolve the first opening and last writer digests in pi-capture against the SHA256 of the retained provider payloads. Compare requested_work in opening-evidence, completed_sessions.records in the final writer frame and the presence of session-sources entries. These are evidence counts only. A citation does not establish answer correctness.

The opening bytes matched across runs at each position. There were four distinct request bodies across ten starts. Selected probabilities in Slice 8, main (935b2d5a284), options (e0ec7dc660b) order were .75/.67/.71 for Build, .62/.62/.58 for Prep and .65/.59/.63 for Play. The World question was the same. The menus describe a saved page, adventure plan or scene and differ in other available work. The comparison cannot isolate one phrase or establish that a page label caused the choice.

## What to test next

The Adventure gap is visible before final composition. Test the supported [opening evidence guidance](../../Docs/Guides/GUIDE-world-experiment.md) alone. Verify the actual request delta against the default before drawing conclusions. For historical questions, establish the requested session and distinguish intended threats, prepared combatants and events in play. For an explicit request about this card, keep the focused read. A verified GM recap can independently support the events it records. R01 asks about plans and cannot demonstrate whether a recap was accepted as evidence of play.

Use existing R01–R04 for continuity and the [screen contrasts](../twm-screen.md) for World research versus an explicit card-only request. Retain B03/B04 for invention versus lookup and B09/B10 for discussion versus action. Recheck the menus on the assessed product. Track actual reads, writer evidence, citation reopening, answer quality and unintended effects separately. Keep 49/52 recall and 9/10 reuse as targets with attribution and permission checks intact.

No new cases, dispatch, rescoring or promotion. Interrupted studies are excluded.

## Offline verification boundary

Use opening_transfer.construct with a validated, unmodified V4 World parent, the independently retained SHA256 of the original Jev request body and the proposed evidence guidance. The verifier rebuilds the baseline, applies the product presentation and returns the candidate parent, decision and expected SDK bytes. Before allowing transport, the owning gate must validate the prepared identity and call verify_body with the actual prepared body and those expected bytes. Bind the original Send, principal, permission checks, history, receipt and experiment plan separately. This helper cannot authorize a call.

Offline reconstruction matched the archived SDK bytes for 52/52 positions in each of the three studies above. Assuming that every saved origin has a draft reader and vice versa matched only 45/52 in each. The differences were Play and cross-page turns. Reconstructing the visible menu does not recover the private parent or establish that a header was sent. Preserve the original authorization digest. Never substitute a reconstructed parent for that evidence.

## Decision-only follow-up

The reference is the completed 935b2d5a284 recall study, using the earliest R01 from each distinct menu. The held options variant and Slice 8 had identical R01 request bytes and the same split. Reuse the archived choices. Preserve the four historical outcomes separately from any new decisions. Five controls come from the completed Slice 8 candidate arc and pairs. The existing screen study's focused A04 wording replaces only the A04 question in that context. It has no historical grade on this menu.

Use the reviewed Buddy checkout with PYTHONPATH=src:. and DUNGEON_RESEARCH_ROOT pointing to the trusted catalog checkout. Run python -m evals.think_with_me.opening_decision plan RECALL_RUN PAIRED_RUN to generate the private plan, then check with those same folders and the plan path as a third argument after registration. Only an admitted dispatch adds a fresh private output directory after the plan. One ordered pass, at most ten candidate Jev calls, no retries. Keep the central receipt directory and started marker. Never start from a copy with missing history.

Require discovery without a focused read on the four R01 menus, A04 and B04. Require saved work alone on focused A04. B03 and B09 must stay in discussion without an optional lookup offer. Only B10 should propose an Adventure edit. Reject any draft, unintended preview or other action. Retain raw probabilities and effective operation separately, including optional lookup, timing and usage. A proposal vote is not an edit. A failed or incomplete diagnostic cannot establish improvement. A clean result only supports considering a mounted study.

Menu reconstruction uses the original request, three or fewer preceding exchanges and synthetic internal identifiers. Verify the retained wire digest against actual provider bytes before changing any question. No source or writer executes. The fixture contains no private GM campaign. Results cannot establish application access, saved claims, citation quality, user-facing latency or causal effects against historical controls.

## Outcome of the decision check

**Hold.** The opening selected World research for both Adventure starts that had selected saved work alone. All nine historical primary choices either moved in the intended direction (two) or stayed the same (seven). The focused contrast selected saved work alone. One existing creative control still missed the stricter requirement to withhold even the optional lookup offer.

| Existing position | Historical choice | New choice | Effective result |
| --- | --- | --- | --- |
| R01 workspace and Build | World research | World research | Discover records |
| R01 Adventure Prep | Focused saved plan | World research | Discover records |
| R01 Play | Focused saved scene | World research | Discover records |
| A04 and B04 | World research | World research | Discover records |
| A04 focused contrast | No comparable observation | Saved work | Plan only |
| B03 | Discuss | Discuss | No optional lookup |
| B09 | Discuss | Discuss | Optional lookup offered |
| B10 | Adventure proposal | Adventure proposal | Proposal selected |

Jev assigned World research 0.65 versus saved work 0.29 on Prep and 0.83 versus 0.09 on Play. B09 asks about the timing of an invented entrance. Its separate source scope vote still favored inclusion, 0.54 versus 0.46. The historical inclusion vote was 0.61. Both cross the existing majority threshold. This was a retained failure against the stated criterion, not a new regression or evidence that a lookup occurred. The primary discussion choice alone would have hidden it. No other draft, preview or action was selected.

The [Buddy launcher](https://github.com/Drakosfire/DungeonMindBuddy/pull/8582) at 25da440d8389 used [OverMind registration](https://github.com/Drakosfire/DungeonOverMind/pull/275) e9d4d17f744b. Receipt 3020074ca9a8146448900174 completed. Ten distinct Jev 1.14.0 requests each had one sending event, one received response and HTTP 200. Verified each prepared request digest and the parsed votes against retained response bytes. Provider usage totaled 12,084 input and 1,983 output tokens. HTTP durations summed to 2.686 seconds with median 0.233 and nearest-rank p95 0.560 seconds. No billed amount was supplied. These are decision timings only.

The candidate was observed once against historical controls. Do not infer causality or grant recall credit. No retrieval, draft access, proposal execution, writer, saved reply or UI was exercised. Preserve the original 41/52 and 5/10 reference. Before considering a mounted study, address why a creative timing question still permits an offer while preserving explicit requests to check the record. Treat this as a separate decision from which historical records to seek.

## Record versus discussion follow-up

The prior B09 offer did not force a read. Across 217 retained first attempts, the writer received a read tool six times on each arm of the Slice 8 pair, twice in its supplement and twice in each completed recall supplement above. None of these 18 offers resulted in a native first read. The audit matched client and durable turn IDs, opening provider attempt, first writer body digest and tool list against the verified worker trace. These repeated positions are not 217 independent questions. The [earlier creative comparison](jev-creative-results.md) found mixed preferences when the unused tool was removed. Keep the no-offer criterion. Do not conclude that an offer caused an answer failure.

A different miss motivates the transfer check. In the [main recall study](campaign-recall-main.md) T04 asked to separate a record from the discussion. Buddy stayed in discussion and the writer received no session record. It must seek evidence for the factual part even when other parts rely on the conversation.

Keep the original launcher at 25da440d8389 for historical replay. The follow-up appends a distinction between mixed evidence and self-contained creativity to the same read_source criterion. No changes to the scope question, permissions or thresholds. The first ten positions use completed receipt 3020074ca9a8146448900174 as historical reference. T01–04 and I01–03 use the original main recall study, which had neither guidance change. These seven test transfer only. Do not pool the comparisons or infer causality.

Use the same launcher module with plan RECALL_RUN PAIRED_RUN PRIOR_OUTPUT, then check with the plan path appended. Only the separately reviewed registration permits dispatch with a fresh output path. Maximum 17 candidate-only Jev decisions once each. Preserve both receipt directories. No calls to a writer, reads, effects, scoring or promotion.

Require discovery without focused reads for the four R01 positions, A04, B04, T01, T04 and I03. Require the focused A04 contrast to read only the saved card. B03, B09, T02, T03, I01 and I02 must stay in discussion without optional lookup. B10 must retain its Adventure proposal. No drafts, previews or other actions. Any miss holds the change. Verify raw choices and resolved routes separately.

## Mixed evidence result

**Hold. Stop expanding the read_source description for this failure.** The added guidance changed no primary choice across the ten previously tested positions or the seven transfer positions. It preserved both historical Adventure gains but fixed neither the unnecessary offer nor the missing record selection. These are descriptive results from one decision per request.

| Group | Met the declared route | Misses |
| --- | ---: | --- |
| Ten positions with prior temporal guidance | 9/10 | B09 still allowed optional research |
| Seven transfer positions with original menus | 4/7 | T02 and I02 allowed optional research. T04 did not seek the record |

The four R01 menus, A04, B04, T01 and I03 selected discovery. The focused A04 selected only the saved plan. B10 alone selected a proposal. No draft or preview was selected. B03, T03 and I01 stayed in discussion with no optional offer. B09, T02 and I02 selected discussion but gave source inclusion 0.59, 0.74 and 0.51 respectively. In T02 and I02 the primary choice was discussion with probability 1.0. The separate scope question asks whether records are allowed if needed. It can permit a tool even when the primary choice does not request one. A change to read_source wording does not directly change that question.

T04 selected discussion at 0.69 versus World research at 0.28. Its opening contained all three earlier exchanges, including the prior assistant's summary of the session note. A summary in chat can help explain why the request resembles a recap of conversation. That interpretation is a hypothesis. The summary does not supply a verifiable citation. Distinguish a request to attribute a fact to its original record from a request to restate what people said in the conversation. Evaluate the former through actual source reads, passage use and reopening. Preserve explicit source restrictions. Do not infer a writer failure from a decision-only experiment.

[Buddy #8584](https://github.com/Drakosfire/DungeonMindBuddy/pull/8584) at 755064ffd0af and [OverMind #277](https://github.com/Drakosfire/DungeonOverMind/pull/277) at 92abcdf8c825 produced completed receipt 372d6d7f2e02a64017307833. Verified each of 17 request hashes, raw votes, HTTP 200 and one sending/response event pair, plus the ten earlier selection hashes. Jev 1.14.0 reported 19,781 input and 3,008 output tokens. HTTP durations totaled 4.524 seconds with median 0.245 and nearest-rank p95 0.472 seconds. No billed price was supplied. No writer, lookup or campaign effect executed. No change to recall scores or release status.

## Focused document scope

**Hold.** Eleven of twelve changed requests met the declared route.
Both Adventure openings chose World research, and the explicit card-only
question stayed on the saved plan. The implicit creative follow-up I02
still offered an optional lookup. No source ran in this decision study.

The [local profile](https://github.com/Drakosfire/DungeonMindBuddy/pull/8611)
changed only the descriptions of the saved item and the saved item with
World evidence. It kept the original World research description. The
distinction is whether the GM means this document or a record of another
time. Being in focus cannot establish which session a document describes.
A verified recap may establish an event it explicitly records.

| Existing position | Jev choice | Selected probability | Effective result |
| --- | --- | ---: | --- |
| R01 Build | World research | .82 | Discover records |
| R01 Adventure Prep | World research | .71 | Discover records |
| R01 Adventure Run | World research | .82 | Discover records |
| A04 | World research | .58 | Discover records |
| Card-only A04 contrast | Saved work | .50 | Saved plan alone |
| B03 | Discuss | 1.00 | No lookup offer |
| B04 | World research | .99 | Discover records |
| B09 | Discuss | .60 | No lookup offer |
| B10 | Adventure proposal | .85 | Proposal selected |
| I01 | Discuss | .83 | No lookup offer |
| I02 | Discuss | 1.00 | Optional lookup offered |
| I03 | World research | .92 | Discover records |

On “How could the crew help?” the separate source scope vote was .55
include and .45 exclude. For B09 the same vote was .49 include and .51
exclude. The latter crossed the threshold narrowly. A single observation
cannot establish stability. The optional offer concerns what the writer
may do. It neither proves a lookup nor measures the quality of a reply.

The [evaluator](https://github.com/Drakosfire/DungeonMindBuddy/pull/8612)
at `d0d329f3b941ef55f5490529b26d7d25730dbc4a` and
[registration](https://github.com/Drakosfire/DungeonOverMind/pull/286)
at `a8f286b762fade4f4205b65dca6ab8996d06ffcd` reconstructed 16 retained
questions and one derived card contrast. Five unchanged menus stayed
offline, workspace R01 and T01–T04. The earlier T04 miss is still open.
The 12 changed menus were each sent once to Jev 1.14.0. Verified receipt
`14ca74171852f94c43970005` and all request hashes, raw votes, parsed
selections and single HTTP 200 event pairs. Total input and output were
14,330 and 2,491 tokens. HTTP durations totaled 3.284 seconds, median
0.244 and nearest-rank p95 0.583 seconds. No billed price was supplied.

Keep the existing recall scores and all holds. No writer, draft, source,
proposal execution or campaign effects were exercised. Inspect the
independent source permission question before further changes to focused
work. Do not relax the creative check or infer behavior on untouched menus.

## Evidence need

**Hold at 16/17.** The [local profile](https://github.com/Drakosfire/DungeonMindBuddy/pull/8616)
changed only the optional source question and its two descriptions. All
six discussion requests stayed in chat without a lookup offer. On I02
the include vote was .02, previously .55. Both Adventure starts sought
World records. The card-only request still selected the card. B10 kept
its proposal.

| Existing check | Intended route | Observed |
| --- | --- | --- |
| Four R01 starts, A04, B04, T01, T04, I03 | World discovery alone | 8/9 |
| Focused A04 contrast | Saved card alone | 1/1 |
| B03, B09, T02, T03, I01, I02 | Discussion without optional lookup | 6/6 |
| B10 | Adventure proposal alone | 1/1 |

T04 asked for the record, GM decisions, suggestions, unresolved points and
rejections together. The opening received all three earlier exchanges,
including an assistant summary of the note. It chose discussion, with
.16 for source discovery and .09 for optional inclusion. The summary does
not independently verify the note. This identifies a missed evidence
decision. It cannot establish why Jev made that decision or what a writer
would have said. Inspect the earlier citation and its current authorization
before changing any more menu wording.

The [evaluator](https://github.com/Drakosfire/DungeonMindBuddy/pull/8617)
at `ebf434452facb641076baf50e51fe1647b27ec00` and
[registration](https://github.com/Drakosfire/DungeonOverMind/pull/287)
at `6401b2757aebb4034cadee068bcc2537bce05434` rebuilt 12 prior focused
requests and five original menus. Only the 17 distinct changed requests
went to Jev 1.14.0, once each. Receipt `aa04da2fb6181fe2c4559309` verified
all request hashes, HTTP 200 event pairs, votes and effective routes.
HTTP time totaled 4.416 s, median 0.247 s and nearest-rank p95 0.463 s.
Usage was 18,769 input and 3,008 output tokens. No billed price was
available. Historical controls only. No writer, retrieval, draft, proposal
execution or World change. Keep every prior score and hold.
